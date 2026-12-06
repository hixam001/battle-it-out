# SPDX-License-Identifier: AGPL-3.0-only
"""Run the service libraries against a disposable database migrated by Django."""
import io
import os
import unittest
from unittest.mock import patch

from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase
from psycopg import sql
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator import match_store as M, replays as P
from backend.notifications.store import NOTIFICATION_DATABASE
from backend.registration import registration as G
from backend.run_tests import test_modules
from backend.services.email_alert_receipts import POSTGRES_ENV
from backend.services.storage_readiness import service_postgres_targets
from backend.submission_registry import registry as R
from backend.tournaments import tournaments as T
from backend.work_queue import jobs as J


IMPORTS = {
    M.MATCH_DATABASE: 'import_match_store',
    NOTIFICATION_DATABASE: 'import_notifications',
    G.REGISTRATION_DATABASE: 'import_registration',
    P.REPLAY_INDEX_DATABASE: 'import_replay_index',
    R.REGISTRY_DATABASE: 'import_submission_registry',
    T.TOURNAMENT_DATABASE: 'import_tournaments',
    J.QUEUE_DATABASE: 'import_work_queue',
}
LIBRARIES = ('match_orchestrator', 'notifications', 'registration', 'services',
             'submission_registry', 'tournament_flow', 'tournaments', 'work_queue')


class PostgreSQLLibrarySuite(TransactionTestCase):
    def test_service_libraries(self):
        config = connection.settings_dict
        dsn = make_conninfo(dbname=config['NAME'], user=config['USER'], password=config['PASSWORD'],
                            host=config['HOST'], port=config['PORT'], options='-c lock_timeout=10000')
        with patch.dict(os.environ, dict.fromkeys((*IMPORTS, POSTGRES_ENV), dsn)):
            targets = service_postgres_targets('.', include_email_alerts=True)
            names = dict.fromkeys(table for target in targets
                                  for table in (target.record_table, target.state_table, *target.additional_tables) if table)
            tables = [sql.Identifier(table) for table in names]
            reset = sql.SQL('TRUNCATE {}').format(sql.SQL(', ').join(tables))
            ignored_output = io.StringIO()

            class FreshStores(unittest.TextTestResult):
                def startTest(self, test):
                    with connection.cursor() as cursor:
                        cursor.execute(reset)
                    for command in IMPORTS.values():
                        call_command(command, '--empty', stdout=ignored_output)
                    super().startTest(test)

            modules = test_modules([f'backend.{library}.tests.' for library in LIBRARIES])
            suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
            result = unittest.TextTestRunner(resultclass=FreshStores).run(suite)
            self.assertGreater(result.testsRun - len(result.skipped), 0)
            self.assertTrue(result.wasSuccessful(), 'PostgreSQL library suite failed')
