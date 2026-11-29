# SPDX-License-Identifier: AGPL-3.0-only
"""Replay the worker loss scenario with both lease stores in PostgreSQL."""
import io
import os
from unittest.mock import patch

from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator.match_store import MATCH_DATABASE
from backend.work_queue.jobs import QUEUE_DATABASE


class PostgreSQLWorkerRecovery(TransactionTestCase):
    def test_worker_loss_across_durable_queue_and_match_leases(self):
        from backend.work_queue.tests.test_handlers import RoundJobs

        config = connection.settings_dict
        dsn = make_conninfo(
            dbname=config['NAME'], user=config['USER'], password=config['PASSWORD'],
            host=config['HOST'], port=config['PORT'],
        )
        with patch.dict(os.environ, {QUEUE_DATABASE: dsn, MATCH_DATABASE: dsn}):
            call_command('import_work_queue', '--empty', stdout=io.StringIO())
            call_command('import_match_store', '--empty', stdout=io.StringIO())
            RoundJobs('test_recovering_a_round_from_an_exited_worker_preserves_one_result').debug()
