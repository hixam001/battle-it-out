# SPDX-License-Identifier: AGPL-3.0-only
"""Tournament, deadline and notice recovery using a private PostgreSQL fixture."""
import io
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator.store import StoreError
from backend.submission_registry.registry import Actor
from backend.tournaments import tournaments as T
from .models import TournamentAuditEvent, TournamentState, TournamentStoreRecord


class PostgreSQLTournaments(TransactionTestCase):
    def setUp(self):
        settings = connection.settings_dict
        dsn = make_conninfo(
            dbname=settings['NAME'], user=settings['USER'], password=settings['PASSWORD'],
            host=settings['HOST'], port=settings['PORT'],
        )
        self.enterContext(mock.patch.dict(os.environ, {T.TOURNAMENT_DATABASE: dsn}))
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'tournaments.json'
        self.admin = Actor('admin', 'admin')

    def create(self, tournaments, tid):
        return T.create(tournaments, self.admin, tid, 'Test tournament', '', 2000, 3000,
                        idempotency_key=tid, now=lambda: 1000)

    def extend(self, tournaments):
        return T.extend_deadline(
            tournaments, self.admin, 'cup', T.REGISTRATION, 2500, 'Reopen the fixture', confirm=True,
            notice_request=T.NoticeRequest('extension', lambda: ['roster-a'], lambda: None), now=lambda: 2100,
        )

    def test_import_keeps_tournament_history_and_pending_deadline_notice(self):
        legacy = T.Tournaments(T.TournamentStore(self.path))
        self.create(legacy, 'cup')
        T.approve(legacy, self.admin, 'cup', confirm=True, now=lambda: 1100)
        T.open_registration(legacy, self.admin, 'cup', now=lambda: 1200)
        notice = self.extend(legacy)
        original = self.path.read_bytes()
        tournaments = T.Tournaments.at(self.path)
        with self.assertRaises(StoreError):
            tournaments.store.snapshot()
        for expected in ('Initialized PostgreSQL tournament storage.', 'The snapshot is already imported.'):
            output = io.StringIO()
            call_command('import_tournaments', self.path, stdout=output)
            self.assertIn(expected, output.getvalue())
        self.assertEqual(tournaments.store.snapshot(), legacy.store.snapshot())
        self.assertEqual(TournamentState.objects.get().metadata['audit'], [])
        self.assertEqual(list(TournamentAuditEvent.objects.order_by('sequence').values_list('data', flat=True)),
                         legacy.store.snapshot()['audit'])
        self.assertEqual(self.extend(tournaments), notice)
        event = notice['notification_event_id']
        self.assertEqual(T.pending_notices(tournaments, event)[event]['recipients'], ['roster-a'])
        self.assertTrue(TournamentStoreRecord.objects.filter(section='notice_receipts', record_key=event).exists())
        T.mark_notice_published(tournaments, event)
        self.assertEqual(T.pending_notices(T.Tournaments.at(self.path)), {})
        with self.assertRaises(CommandError):
            call_command('import_tournaments', self.path)
        self.assertEqual(self.path.read_bytes(), original)

    def test_concurrent_creation_keeps_one_record_and_audit_for_each_key(self):
        call_command('import_tournaments', '--empty', stdout=io.StringIO())
        tournaments = T.Tournaments.at(self.path)
        with ThreadPoolExecutor(max_workers=3) as threads:
            results = [threads.submit(self.create, tournaments, tid) for tid in ('cup', 'cup', 'second')]
            views = [result.result(timeout=10) for result in results]
        self.assertEqual(views[0], views[1])
        state = tournaments.store.snapshot()
        self.assertEqual(set(state['tournaments']), {'cup', 'second'})
        self.assertEqual(len(state['audit']), 2)
        self.assertEqual(list(TournamentAuditEvent.objects.order_by('sequence').values_list('sequence', flat=True)),
                         [0, 1])
        self.assertNotIn('notice_receipts', state)

    def test_committed_audit_is_immutable_and_new_events_survive_tournament_deletion(self):
        call_command('import_tournaments', '--empty', stdout=io.StringIO())
        tournaments = T.Tournaments.at(self.path)
        self.create(tournaments, 'cup')
        original = tournaments.store.snapshot()
        existing = TournamentAuditEvent.objects.filter(sequence=0)

        with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
            existing.update(data={'action': 'changed'})
        with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
            existing.delete()
        with self.assertRaisesMessage(StoreError, 'audit history is append-only'):
            with tournaments.store.transaction() as state:
                state['audit'].clear()
                state['tournaments']['cup']['name'] = 'Uncommitted change'
        self.assertEqual(tournaments.store.snapshot(), original)

        T.delete(tournaments, self.admin, 'cup', 'Cancelled draft', confirm=True, now=lambda: 1010)
        after = T.Tournaments.at(self.path).store.snapshot()
        self.assertEqual(after['tournaments']['cup']['status'], T.DELETED)
        self.assertEqual(after['audit'][:-1], original['audit'])
        self.assertEqual(after['audit'][-1]['action'], 'delete')
        self.assertEqual(after['audit'][-1], TournamentAuditEvent.objects.get(sequence=1).data)

    def test_exit_before_commit_leaves_the_draft_retryable(self):
        call_command('import_tournaments', '--empty', stdout=io.StringIO())
        child = '''
import os
import sys
from contextlib import contextmanager

import psycopg
from backend.submission_registry.registry import Actor
from backend.tournaments import tournaments as T

connect = psycopg.connect

@contextmanager
def exit_before_commit(*args, **kwargs):
    with connect(*args, **kwargs) as connection:
        yield connection
        os._exit(73)

psycopg.connect = exit_before_commit
T.create(T.Tournaments.at(sys.argv[1]), Actor('admin', 'admin'), 'cup', 'Test tournament', '', 2000, 3000,
         idempotency_key='cup', now=lambda: 1000)
'''
        result = subprocess.run(
            [sys.executable, '-c', child, str(self.path)], cwd=Path(__file__).resolve().parents[2],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 73, result.stderr)
        tournaments = T.Tournaments.at(self.path)
        self.assertEqual(tournaments.store.snapshot(), T._empty_state())
        self.assertEqual(TournamentAuditEvent.objects.count(), 0)
        self.create(tournaments, 'cup')
        self.assertEqual(len(tournaments.store.snapshot()['audit']), 1)

    def test_import_refuses_orphaned_audit_history(self):
        TournamentAuditEvent.objects.create(sequence=0, data={'action': 'create'})
        tournaments = T.Tournaments.at(self.path)
        with self.assertRaisesMessage(StoreError, 'existing audit history'):
            tournaments.store.initialize(T._empty_state())
        self.assertFalse(TournamentState.objects.exists())
        self.assertTrue(TournamentAuditEvent.objects.filter(sequence=0).exists())
