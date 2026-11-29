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

from django.contrib.auth import get_user_model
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

    def test_operations_recovers_after_postgres_queue_disconnect(self):
        self.enterContext(self.settings(BIO_DATA_DIR=self.path.parent))
        call_command('import_work_queue', '--empty', stdout=io.StringIO())
        J.enqueue_check(J.JobQueue(self.path), 'bot-v1')
        admin = get_user_model().objects.create_superuser('ops')
        self.client.force_login(admin)
        url = '/api/v1/admin/operations/'
        unavailable = make_conninfo(os.environ[J.QUEUE_DATABASE], host=str(self.path.parent / 'unavailable'))
        with mock.patch.dict(os.environ, {J.QUEUE_DATABASE: unavailable}):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()['error']['code'], 'SERVICE_UNAVAILABLE')
            self.assertEqual(response['Cache-Control'], 'private, no-store')
            self.assertNotIn(b'unavailable/.s.PGSQL', response.content)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status']['queue']['queued'], 1)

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

    def test_snapshot_reads_committed_metadata_and_records_while_writers_progress(self):
        call_command('import_work_queue', '--empty', stdout=io.StringIO())
        dsn = make_conninfo(os.environ[J.QUEUE_DATABASE], options='-c lock_timeout=2000')
        with mock.patch.dict(os.environ, {J.QUEUE_DATABASE: dsn}):
            reader = J.JobQueue(self.path)
            writer = J.JobQueue(self.path)
        initial = reader.store.snapshot()

        with writer.store.transaction() as state:
            state['seq'] = 5
            self.assertEqual(reader.store.snapshot(), initial)
        committed = reader.store.snapshot()
        self.assertEqual(committed['seq'], 5)

        query = reader.store._query

        def enqueue_between_reads(statement):
            if statement.startswith('SELECT section, record_key, data'):
                J.enqueue_check(writer, 'new-v1', now=lambda: 1000)
            return query(statement)

        with mock.patch.object(reader.store, '_query', side_effect=enqueue_between_reads):
            self.assertEqual(reader.store.snapshot(), committed)
        next_snapshot = reader.store.snapshot()
        self.assertEqual(next_snapshot['seq'], 6)
        self.assertEqual(list(next_snapshot['jobs']), ['j6'])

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
