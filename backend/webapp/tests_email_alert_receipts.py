# SPDX-License-Identifier: AGPL-3.0-only
"""Migrate private email-alert receipts and use them across process restarts."""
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
from django.db import connection
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator.store import StoreError
from backend.notifications import notifications as N
from backend.services.email_alert_receipts import FileEmailAlertReceipts, POSTGRES_ENV, PostgresEmailAlertReceipts
from backend.services.runner import Config, Runtime
from .models import EmailAlertReceipt


class EmailAlertReceipts(TransactionTestCase):
    def setUp(self):
        settings = connection.settings_dict
        self.dsn = make_conninfo(
            dbname=settings['NAME'], user=settings['USER'], password=settings['PASSWORD'],
            host=settings['HOST'], port=settings['PORT'],
        )
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.file = self.root / 'email-alerts.json'
        self.config = Config(self.root, self.root / 'unused.jar', '3.15')
        self.adapters = {'send': lambda _message: None, 'address_of': lambda _user: None}

    def failed_delivery(self, runtime, key):
        N.notify(runtime.notifications, 'team_excluded', 'cup', ['member'], {'team': 'ta'}, event_key=key)
        self.assertEqual(runtime.emails()['failed'], 1)
        return N.notification_id(key, 'member')

    def test_migrated_receipt_prevents_redelivery_and_new_receipts_survive_restart(self):
        with mock.patch.dict('os.environ', {POSTGRES_ENV: ''}):
            runtime = Runtime(self.config, self.adapters)
            existing = self.failed_delivery(runtime, 'old')
            received = []
            runtime.adapters['alert'] = received.append
            self.assertEqual(runtime.alerts()['delivered'], 1)
        self.assertEqual([alert['id'] for alert in received], [existing])
        before = self.file.read_bytes()
        with mock.patch.dict('os.environ', {POSTGRES_ENV: self.dsn}):
            for expected in ('Imported 1 receipts. 0 already present.', 'Imported 0 receipts. 1 already present.'):
                output = io.StringIO()
                call_command('import_email_alert_receipts', self.file, stdout=output)
                self.assertIn(expected, output.getvalue())
            self.assertEqual(Runtime(self.config).status()['unalerted_failed_emails'], 0)
            restarted = Runtime(self.config, self.adapters)
            next_delivery = self.failed_delivery(restarted, 'new')
            self.assertEqual(restarted.status()['unalerted_failed_emails'], 1)
            self.assertEqual(restarted.alerts()['delivered'], 1)
            self.assertEqual(Runtime(self.config, self.adapters).alerts()['delivered'], 0)
            config_path = self.root / 'service.json'
            config_path.write_text(json.dumps({'data_dir': str(self.root), 'engine_jar': 'unused.jar'}))
            status = subprocess.run(
                [sys.executable, '-m', 'backend.services.runner', '--config', str(config_path), 'status'],
                cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(status.returncode, 0, status.stderr)
            self.assertEqual(json.loads(status.stdout)['unalerted_failed_emails'], 0)
        self.assertEqual([alert['id'] for alert in received], [existing, next_delivery])
        self.assertEqual(set(EmailAlertReceipt.objects.values_list('delivery_id', flat=True)), {existing, next_delivery})
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(FileEmailAlertReceipts(self.file).delivered(), {existing})

    def test_repeat_and_concurrent_imports_preserve_one_receipt(self):
        store = PostgresEmailAlertReceipts(self.dsn)
        delivery = N.notification_id('event', 'member')
        with ThreadPoolExecutor(max_workers=2) as threads:
            imports = [threads.submit(store.import_receipts, {delivery: 30.5}) for _ in range(2)]
            self.assertCountEqual([result.result(timeout=10) for result in imports], [0, 1])
        store.record(delivery, 31.5)
        self.assertEqual(EmailAlertReceipt.objects.get(pk=delivery).received_at, 30.5)
        other = N.notification_id('other', 'member')
        with self.assertRaises(StoreError):
            store.import_receipts({other: 31.0, delivery: float('nan')})
        self.assertEqual(store.delivered(), {delivery})

    def test_crash_before_commit_leaves_import_safe_to_retry(self):
        delivery = N.notification_id('interrupted', 'member')
        child = '''
import os
import sys
from contextlib import contextmanager

import psycopg
from backend.services.email_alert_receipts import POSTGRES_ENV, PostgresEmailAlertReceipts

connect = psycopg.connect

@contextmanager
def exit_before_commit(*args, **kwargs):
    with connect(*args, **kwargs) as connection:
        yield connection
        os._exit(73)

psycopg.connect = exit_before_commit
PostgresEmailAlertReceipts(os.environ[POSTGRES_ENV]).import_receipts({sys.argv[1]: 31.0})
'''
        result = subprocess.run(
            [sys.executable, '-c', child, delivery], cwd=Path(__file__).resolve().parents[2],
            env={**os.environ, POSTGRES_ENV: self.dsn}, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 73, result.stderr)
        store = PostgresEmailAlertReceipts(self.dsn)
        self.assertEqual(store.delivered(), set())
        self.assertEqual(store.import_receipts({delivery: 31.0}), 1)
        self.assertEqual(store.delivered(), {delivery})
