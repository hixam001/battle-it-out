# SPDX-License-Identifier: AGPL-3.0-only
"""Work queue migration and lease recovery using a disposable PostgreSQL database."""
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
from django.db import IntegrityError, connection, transaction
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator.store import StoreError
from backend.work_queue import jobs as J
from .models import WorkQueueRecord


class PostgreSQLWorkQueue(TransactionTestCase):
    def setUp(self):
        settings = connection.settings_dict
        dsn = make_conninfo(
            dbname=settings['NAME'], user=settings['USER'], password=settings['PASSWORD'],
            host=settings['HOST'], port=settings['PORT'],
        )
        self.enterContext(mock.patch.dict(os.environ, {J.QUEUE_DATABASE: dsn}))
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'queue.json'

    def test_import_preserves_expired_claim_and_rejects_old_completion(self):
        with mock.patch.dict(os.environ, {J.QUEUE_DATABASE: ''}):
            file_queue = J.JobQueue(self.path)
        queued = J.enqueue_round(file_queue, 'cup', 1, now=lambda: 1000)
        old_claim = J.claim_next(file_queue, 'first', lease=10, now=lambda: 1001)
        original = self.path.read_bytes()
        sql_queue = J.JobQueue(self.path)
        with self.assertRaises(StoreError):
            J.stats(sql_queue)
        for expected in ('Initialized the PostgreSQL work queue.', 'The snapshot is already imported.'):
            output = io.StringIO()
            call_command('import_work_queue', self.path, stdout=output)
            self.assertIn(expected, output.getvalue())
        self.assertEqual(sql_queue.store.snapshot(), file_queue.store.snapshot())
        replacement = J.claim_next(sql_queue, 'replacement', now=lambda: 1012)
        self.assertEqual(replacement.job_id, queued['id'])
        self.assertEqual(replacement.attempt, 2)
        with self.assertRaises(J.Stale):
            J.complete(sql_queue, old_claim, now=lambda: 1013)
        J.complete(sql_queue, replacement, {'round_status': 'completed'}, now=lambda: 1013)
        finished = J.get_job(J.JobQueue(self.path), queued['id'])
        self.assertEqual(finished['status'], J.DONE)
        self.assertEqual(finished['failures'], 1)
        with self.assertRaises(CommandError):
            call_command('import_work_queue', self.path)
        self.assertEqual(self.path.read_bytes(), original)

    def test_concurrent_enqueue_and_database_constraint_keep_one_live_job(self):
        call_command('import_work_queue', '--empty', stdout=io.StringIO())
        queue = J.JobQueue(self.path)
        with ThreadPoolExecutor(max_workers=2) as threads:
            results = [threads.submit(J.enqueue_check, queue, 'bot-v1') for _ in range(2)]
            views = [result.result(timeout=10) for result in results]
        self.assertCountEqual([view['created'] for view in views], [True, False])
        self.assertEqual(views[0]['id'], views[1]['id'])
        saved = queue.store.snapshot()['jobs'][views[0]['id']]
        duplicate = {**saved, 'id': 'j2', 'seq': 2}
        with self.assertRaises(IntegrityError), transaction.atomic():
            WorkQueueRecord.objects.create(state_id=1, section='jobs', record_key='j2', data=duplicate)
        self.assertEqual(J.stats(queue)[J.QUEUED], 1)

    def test_process_exit_before_claim_commit_leaves_job_available(self):
        call_command('import_work_queue', '--empty', stdout=io.StringIO())
        queue = J.JobQueue(self.path)
        job = J.enqueue_check(queue, 'bot-v1')
        child = '''
import os
import sys
from contextlib import contextmanager

import psycopg
from backend.work_queue import jobs as J

connect = psycopg.connect

@contextmanager
def exit_before_commit(*args, **kwargs):
    with connect(*args, **kwargs) as connection:
        yield connection
        os._exit(73)

psycopg.connect = exit_before_commit
J.claim_next(J.JobQueue(sys.argv[1]), 'interrupted')
'''
        result = subprocess.run(
            [sys.executable, '-c', child, str(self.path)], cwd=Path(__file__).resolve().parents[2],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 73, result.stderr)
        self.assertEqual(J.get_job(queue, job['id'])['status'], J.QUEUED)
        claim = J.claim_next(queue, 'replacement')
        self.assertEqual((claim.job_id, claim.attempt), (job['id'], 1))
