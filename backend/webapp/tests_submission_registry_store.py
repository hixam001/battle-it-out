# SPDX-License-Identifier: AGPL-3.0-only
"""Check registry migration and crash recovery with private source files."""
import io
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection
from django.test import TransactionTestCase, override_settings
from psycopg.conninfo import make_conninfo

from backend.submission_check import trial as T
from backend.match_orchestrator import orchestrator as O
from backend.submission_registry import registry as R
from .models import IncidentAuditEvent


CAPTAIN = R.Actor('captain', 'participant', frozenset({'alpha'}), frozenset({'alpha'}))
SOURCE = b'def turn():\n    pass\n'
REPLACEMENT = b'def turn():\n    x = 1\n'


class PostgreSQLSubmissionRegistry(TransactionTestCase):
    def setUp(self):
        config = connection.settings_dict
        self.dsn = make_conninfo(
            dbname=config['NAME'], user=config['USER'], password=config['PASSWORD'],
            host=config['HOST'], port=config['PORT'],
        )
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / 'registry.json'
        self.submissions = self.root / 'submissions'

    def submit(self, registry, *, source=SOURCE, key='upload'):
        return R.submit(registry, CAPTAIN, 'alpha', 'cup', 'bot.py', source,
                        idempotency_key=key, deadline_at=2000, now=lambda: 1300)

    def test_import_keeps_retry_key_versions_validation_and_pin(self):
        with mock.patch.dict(os.environ, {R.REGISTRY_DATABASE: ''}):
            legacy = R.Registry(self.submissions, self.path)
        first = self.submit(legacy)
        claim = R.claim_check(legacy, first['id'], now=lambda: 1400)
        R.record_verdict(legacy, claim, {
            'schema': T.SCHEMA, 'status': 'valid', 'sha256': claim.sha256, 'stage': 'trial',
        }, now=lambda: 1500)
        R.pin_tournament(legacy, 'cup', ['alpha'], deadline_at=2000, now=lambda: 2100)
        snapshot = self.path.read_bytes()

        with mock.patch.dict(os.environ, {R.REGISTRY_DATABASE: self.dsn}):
            for expected in ('Initialized PostgreSQL submission metadata.', 'The snapshot is already imported.'):
                output = io.StringIO()
                call_command('import_submission_registry', self.path, stdout=output)
                self.assertIn(expected, output.getvalue())
            registry = R.Registry(self.submissions, self.path)
            self.assertEqual(registry.store.snapshot(), legacy.store.snapshot())
            self.assertEqual(self.submit(registry)['id'], first['id'])
            self.assertTrue(R.active_submission(registry, CAPTAIN, 'alpha')['is_active'])
            self.assertEqual(R.pinned_folder(registry, 'cup', 'alpha') / 'bot.py',
                             R.download(registry, CAPTAIN, first['id']).path)
            self.assertEqual(R.download(registry, CAPTAIN, first['id']).path.read_bytes(), SOURCE)
            self.assertEqual(self.submit(registry, source=REPLACEMENT, key='new')['version'], 2)
            with self.assertRaises(CommandError):
                call_command('import_submission_registry', self.path)
        self.assertEqual(self.path.read_bytes(), snapshot)

    def test_submission_damage_is_audited_through_legacy_import_and_purge(self):
        with mock.patch.dict(os.environ, {R.REGISTRY_DATABASE: ''}):
            legacy = R.Registry(self.submissions, self.path)
        version = self.submit(legacy)['id']
        with legacy.store.transaction() as state:
            state['incidents'].append({
                'at': '2026-12-06T00:00:00Z', 'kind': 'submission_file_damaged', 'submission_id': version,
                'detail': 'private legacy diagnostic', 'alerted': False,
            })
        original = self.path.read_bytes()
        self.enterContext(mock.patch.dict(os.environ, {R.REGISTRY_DATABASE: self.dsn}))
        self.enterContext(override_settings(BIO_DATA_DIR=self.root))
        for expected in ('Initialized PostgreSQL submission metadata.', 'The snapshot is already imported.'):
            output = io.StringIO()
            call_command('import_submission_registry', self.path, stdout=output)
            self.assertIn(expected, output.getvalue())
        self.assertEqual(self.path.read_bytes(), original)
        registry = R.Registry(self.submissions, self.path)
        O.close_incident(R.FileIncidents(registry), 'submission-file-0', 'operator', 'Old damage, handled.')
        folder = self.submissions / version
        folder.chmod(0o700)
        (folder / 'bot.py').unlink()
        with self.assertRaises(R.Unavailable):
            R.download(registry, CAPTAIN, version)
        entries = IncidentAuditEvent.objects.filter(source='submission').order_by('id')
        self.assertEqual(list(entries.values_list('action', flat=True)), ['opened', 'resolved', 'opened'])
        historical, resolution, current = entries.values_list('data', flat=True)
        self.assertEqual((resolution['resolved_by'], resolution['resolution_reason']),
                         ('operator', 'Old damage, handled.'))
        self.assertEqual(historical, {
            'id': 'submission-file-0', 'created_at': '2026-12-06T00:00:00Z',
            'incident_type': 'submission_file_damaged', 'submission_id': version,
            'team_id': 'alpha', 'tournament_id': 'cup',
        })
        self.assertEqual(current['submission_id'], version)
        self.assertNotEqual(current['id'], historical['id'])
        self.assertNotIn('detail', current)
        with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
            entries.filter(incident_id=historical['id']).delete()

        admin = get_user_model().objects.create_superuser('operator')
        actor = R.Actor(str(admin.pk), 'admin')
        R.purge_tournament(registry, actor, 'cup', confirm=True)
        self.assertFalse(registry.store.snapshot()['submissions'])
        self.client.force_login(admin)
        route = '/api/v1/admin/audit-logs/'
        response = self.client.get(route, {'tournament_id': 'cup'})
        self.assertEqual(response.status_code, 200, response.content)
        items = [item for item in response.json()['items'] if item['source'] == 'incident']
        self.assertEqual({item['id'] for item in items},
                         {f"incident-{historical['id']}-0", f"incident-{historical['id']}-1",
                          f"incident-{current['id']}-0"})
        self.assertIn('Old damage, handled.', response.content.decode())
        self.assertTrue(all(item['detail']['submission_id'] == version for item in items))
        self.assertNotIn('private legacy diagnostic', response.content.decode())
        self.assertEqual(self.client.get(route, {'tournament_id': 'other'}).json()['items'], [])

    def test_concurrent_upload_retries_keep_one_immutable_version(self):
        with mock.patch.dict(os.environ, {R.REGISTRY_DATABASE: self.dsn}):
            call_command('import_submission_registry', '--empty', stdout=io.StringIO())
            registry = R.Registry(self.submissions, self.path)
            with ThreadPoolExecutor(max_workers=2) as threads:
                retries = [threads.submit(self.submit, registry) for _ in range(2)]
                self.assertEqual(retries[0].result(timeout=10), retries[1].result(timeout=10))
            state = registry.store.snapshot()
        self.assertEqual(set(state['submissions']), {'alpha-v1'})
        self.assertEqual(len(state['audit']), 1)
        self.assertEqual([folder.name for folder in self.submissions.iterdir()], ['alpha-v1'])

    def test_exit_before_sql_commit_leaves_safe_reusable_upload_path(self):
        child = '''
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import psycopg
from backend.match_orchestrator import orchestrator as O
from backend.submission_registry import registry as R

connect = psycopg.connect

@contextmanager
def exit_before_commit(*args, **kwargs):
    with connect(*args, **kwargs) as connection:
        yield connection
        if (root / 'submissions' / 'alpha-v1' / 'bot.py').exists():     # the file is stored, its record is not
            os._exit(73)

psycopg.connect = exit_before_commit
root = Path(sys.argv[1])
registry = R.Registry(root / 'submissions', root / 'registry.json')
captain = R.Actor('captain', 'participant', frozenset({'alpha'}), frozenset({'alpha'}))
R.submit(registry, captain, 'alpha', 'cup', 'bot.py', sys.stdin.buffer.read(),
         idempotency_key='upload', deadline_at=2000, now=lambda: 1300)
'''
        with mock.patch.dict(os.environ, {R.REGISTRY_DATABASE: self.dsn}):
            call_command('import_submission_registry', '--empty', stdout=io.StringIO())
            result = subprocess.run(
                [sys.executable, '-c', child, str(self.root)], cwd=Path(__file__).resolve().parents[2],
                input=SOURCE, capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 73, result.stderr)
            registry = R.Registry(self.submissions, self.path)
            self.assertEqual(registry.store.snapshot(), R._empty_state())
            orphan = self.submissions / 'alpha-v1' / 'bot.py'
            self.assertEqual(orphan.read_bytes(), SOURCE)
            self.assertEqual(self.submit(registry, source=REPLACEMENT)['id'], 'alpha-v1')
            self.assertEqual(R.download(registry, CAPTAIN, 'alpha-v1').path.read_bytes(), REPLACEMENT)
