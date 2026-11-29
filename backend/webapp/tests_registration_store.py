# SPDX-License-Identifier: AGPL-3.0-only
"""Private roster migration, registration safety and transaction recovery."""
import io
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.registration import registration as G
from backend.submission_registry.registry import Actor
from backend.tournaments import tournaments as T

from .models import RegistrationStoreRecord


ADMIN = Actor('admin', 'admin')
EMAIL = 'captain@example.test'
ROWS = [{'email': EMAIL, 'team_key': 'alpha', 'team_name': 'Alpha', 'member_number': 1, 'role': 'captain'}]


class PostgreSQLRegistration(TransactionTestCase):
    def setUp(self):
        settings = connection.settings_dict
        dsn = make_conninfo(
            dbname=settings['NAME'], user=settings['USER'], password=settings['PASSWORD'],
            host=settings['HOST'], port=settings['PORT'],
        )
        self.enterContext(mock.patch.dict(os.environ, {G.REGISTRATION_DATABASE: dsn}))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / 'registration.json'
        self.tournaments = T.Tournaments(T.TournamentStore(self.root / 'tournaments.json'))
        T.create(self.tournaments, ADMIN, 'cup', 'Cup', '', 2000, 3000, idempotency_key='cup', now=lambda: 1000)
        T.approve(self.tournaments, ADMIN, 'cup', confirm=True, now=lambda: 1100)
        T.open_registration(self.tournaments, ADMIN, 'cup', now=lambda: 1200)

    def registration(self):
        return G.Registration.at(self.path, self.tournaments)

    def import_roster(self, roster, key):
        return G.import_roster(roster, ADMIN, 'cup', ROWS, idempotency_key=key, now=lambda: 1300)

    def issue(self, roster):
        return G.issue_codes(roster, ADMIN, 'cup', now=lambda: 1400)['issued'][0]['code']

    def claim(self, roster, code, user):
        return G.claim(roster, 'cup', EMAIL, code, user, source='fixture', now=lambda: 1500)

    def test_import_preserves_private_receipts_attempts_and_active_membership(self):
        legacy = G.Registration(G.RosterStore(self.path), self.tournaments)
        summary = self.import_roster(legacy, 'upload')
        code = self.issue(legacy)
        with self.assertRaises(G.Mismatch):
            self.claim(legacy, 'wrong', 'captain')
        self.claim(legacy, code, 'captain')
        source = self.path.read_bytes()

        for expected in ('Initialized PostgreSQL registration storage.', 'The snapshot is already imported.'):
            output = io.StringIO()
            call_command('import_registration', self.path, stdout=output)
            self.assertIn(expected, output.getvalue())

        roster = self.registration()
        self.assertEqual(roster.store.snapshot(), legacy.store.snapshot())
        self.assertEqual(self.import_roster(roster, 'upload'), summary)
        record = RegistrationStoreRecord.objects.get(record_key='cup')
        self.assertIn('admin\0upload', record.data['import_receipts'])
        self.assertNotIn(code, json.dumps(record.data))
        G.confirm_email(roster, 'cup', 'captain', now=lambda: 1600)
        self.assertEqual(G.registered_teams(self.registration(), 'cup'), ['alpha'])
        self.assertEqual(G.memberships(self.registration(), 'captain')[0]['registration_status'], G.REGISTERED)
        with self.assertRaises(CommandError):
            call_command('import_registration', self.path)
        self.assertEqual(self.path.read_bytes(), source)

    def test_concurrent_import_and_claim_keep_one_receipt_and_one_account(self):
        call_command('import_registration', '--empty', stdout=io.StringIO())
        with ThreadPoolExecutor(max_workers=2) as threads:
            imports = [threads.submit(self.import_roster, self.registration(), 'upload') for _ in range(2)]
            self.assertEqual(imports[0].result(timeout=10), imports[1].result(timeout=10))
            code = self.issue(self.registration())

            def claim_account(user):
                try:
                    return self.claim(self.registration(), code, user)['user_id']
                except G.AlreadyRegistered:
                    return None

            claims = [threads.submit(claim_account, user) for user in ('first', 'second')]
            claimed = [result.result(timeout=10) for result in claims]
        self.assertEqual(claimed.count(None), 1)
        state = self.registration().store.snapshot()
        bucket = state['tournaments']['cup']
        self.assertEqual(len(bucket['batches']), 1)
        self.assertEqual(len(bucket['import_receipts']), 1)
        self.assertEqual([event['action'] for event in state['audit']].count('register_claim'), 1)
        invitation, = bucket['codes'].values()
        self.assertEqual(invitation['status'], G.CONSUMED)

    def test_exit_before_commit_leaves_invitation_usable(self):
        call_command('import_registration', '--empty', stdout=io.StringIO())
        roster = self.registration()
        self.import_roster(roster, 'upload')
        code = self.issue(roster)
        before = roster.store.snapshot()
        child = '''
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import psycopg

from backend.registration import registration as G
from backend.tournaments import tournaments as T

connect = psycopg.connect

@contextmanager
def exit_before_commit(*args, **kwargs):
    with connect(*args, **kwargs) as connection:
        yield connection
        os._exit(73)

psycopg.connect = exit_before_commit
root = Path(sys.argv[1])
tournaments = T.Tournaments(T.TournamentStore(root / 'tournaments.json'))
roster = G.Registration.at(root / 'registration.json', tournaments)
G.claim(roster, 'cup', 'captain@example.test', sys.stdin.read(), 'before-exit', now=lambda: 1500)
'''
        result = subprocess.run(
            [sys.executable, '-c', child, str(self.root)], cwd=Path(__file__).resolve().parents[2],
            input=code, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 73, result.stderr)
        self.assertEqual(self.registration().store.snapshot(), before)
        self.assertEqual(self.claim(self.registration(), code, 'after-exit')['registration_status'], G.PENDING)
