# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL round-trip, lease ownership and interrupted match transactions."""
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

from backend.match_orchestrator import bracket as B, maps as M, match_store as S, orchestrator as O, tiebreak as T
from backend.match_orchestrator.store import JsonFileStore, StoreError, empty_state
from .models import MatchOrchestrationRecord, SeriesAuditEvent


RESULT = {'outcome': 'completed', 'ok': True, 'classification': 'normal', 'winner': 'A',
          'reason': 'Cheese collected', 'round': 125}


class PostgreSQLMatchStore(TransactionTestCase):
    def setUp(self):
        config = connection.settings_dict
        dsn = make_conninfo(
            dbname=config['NAME'], user=config['USER'], password=config['PASSWORD'],
            host=config['HOST'], port=config['PORT'],
        )
        self.enterContext(mock.patch.dict(os.environ, {S.MATCH_DATABASE: dsn}))
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'matches.json'

    def create(self, store):
        return O.create_match(store, 'match', 'alpha', 'beta', 'Arena', 'alpha-v1', 'beta-v1', now=lambda: 1000)

    def test_import_preserves_brackets_series_maps_and_an_active_attempt(self):
        legacy = JsonFileStore(self.path)
        names = ('Arena', 'TieA', 'TieB', 'TieC')
        catalogue = {name: str(index) * 64 for index, name in enumerate(names)}
        pool = M.create_pool(legacy, 'locked', catalogue, '1.2.6', play=['Arena'],
                             tiebreak_normal=['TieA'], tiebreak_final=['TieA', 'TieB', 'TieC'])
        teams = [{'team': team, 'submission': team + '-v1'} for team in ('alpha', 'beta')]
        bracket = B.create_bracket(legacy, 'cup', teams, pool['maps'], now=lambda: 1000)
        series = T.create_series(legacy, 'series', 'alpha', 'beta', 'Arena', 'alpha-v1', 'beta-v1',
                                 'final', ['TieA', 'TieB', 'TieC'], now=lambda: 1000)
        match = series['games'][0]['match_id']
        O.claim(legacy, match, 'original', lease_seconds=10, now=lambda: 1100)
        before = self.path.read_bytes()

        for expected in ('Initialized PostgreSQL match storage.', 'The snapshot is already imported.'):
            output = io.StringIO()
            call_command('import_match_store', self.path, stdout=output)
            self.assertIn(expected, output.getvalue())
        store = S.match_store(self.path)
        self.assertEqual(store.snapshot(), legacy.snapshot())
        self.assertIsNone(MatchOrchestrationRecord.objects.get(section='series', record_key='series').data['history'])
        self.assertEqual(SeriesAuditEvent.objects.get(series_id='series', sequence=0).data, series['history'][0])
        dsn = make_conninfo(os.environ[S.MATCH_DATABASE], options='-c lock_timeout=2000')
        with mock.patch.dict(os.environ, {S.MATCH_DATABASE: dsn}):
            reader = S.match_store(self.path)
        with store.transaction():
            self.assertEqual(B.get_bracket(reader, 'cup'), bracket)
            self.assertEqual(T.get_series(reader, 'series'), series)
            self.assertEqual(O.get_match(reader, match)['lease']['owner'], 'original')
        self.assertEqual(M.get_pool(store, 'locked'), pool)
        self.assertEqual(O.claim(store, match, 'replacement', now=lambda: 1105), ('skip', 'running_elsewhere'))

        action, attempt = O.claim(store, match, 'replacement', now=lambda: 1111)
        self.assertEqual((action, attempt.attempt), ('run', 2))
        self.assertFalse(O.finish(store, match, 1, 'original', RESULT, now=lambda: 1112)['applied'])
        self.assertTrue(O.finish(store, match, 2, 'replacement', RESULT, now=lambda: 1113)['applied'])
        self.assertEqual(O.get_match(store, match)['attempts'][0]['failure_reason'], 'worker_lost')
        self.assertEqual(O.get_match(store, match)['result']['winner_submission'], 'alpha-v1')
        with self.assertRaises(CommandError):
            call_command('import_match_store', self.path)
        self.assertEqual(self.path.read_bytes(), before)

    def test_official_series_history_remains_after_purge_and_rejects_rewrites(self):
        call_command('import_match_store', '--empty', stdout=io.StringIO())
        store = S.match_store(self.path)
        teams = [{'team': team, 'submission': team + '-v1'} for team in ('alpha', 'beta')]
        maps = {'play': ['Arena'], 'tiebreak_normal': ['TieA'], 'tiebreak_final': ['TieA', 'TieB', 'TieC']}
        B.create_bracket(store, 'cup', teams, maps, now=lambda: 1000)
        with store.transaction() as state:
            state['brackets']['cup']['tournament_id'] = 'cup'
        B.start_round(store, 'cup', 1, 'organizer', now=lambda: 1001)
        B.run_round(store, 'cup', 1, lambda attempt: RESULT)
        sid, = store.snapshot()['series']
        saved = T.get_series(store, sid)
        events = SeriesAuditEvent.objects.filter(series_id=sid).order_by('sequence')
        self.assertEqual(list(events.values_list('data', flat=True)), saved['history'])
        self.assertEqual(saved['history'][-1]['event'], 'completed')
        with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
            events.filter(sequence=0).update(data={'event': 'changed'})
        with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
            events.filter(sequence=0).delete()
        with self.assertRaisesMessage(StoreError, 'series history is append-only'):
            with store.transaction() as state:
                state['series'][sid]['history'].clear()
        self.assertEqual(T.get_series(store, sid), saved)

        self.assertEqual(B.purge_tournament(store, 'cup'), {'brackets': 1, 'series': 1, 'matches': 1})
        self.assertEqual(list(events.values_list('data', flat=True)), saved['history'])
        self.assertEqual(S.match_store(self.path).snapshot()['series'], {})
        with self.assertRaisesMessage(StoreError, 'series ID with retained history'):
            with store.transaction() as state:
                state['series'][sid] = saved
        self.assertEqual(store.snapshot()['series'], {})

    def test_two_connection_claims_keep_one_current_attempt(self):
        call_command('import_match_store', '--empty', stdout=io.StringIO())
        store = S.match_store(self.path)
        self.assertEqual(store.snapshot(), empty_state())
        self.create(store)
        with ThreadPoolExecutor(max_workers=2) as threads:
            claims = [threads.submit(O.claim, store, 'match', owner, now=lambda: 1100)
                      for owner in ('first', 'second')]
            results = [claim.result(timeout=10) for claim in claims]
        self.assertCountEqual([kind for kind, _ in results], ['run', 'skip'])
        self.assertEqual(len(O.get_match(store, 'match')['attempts']), 1)

    def test_process_exit_before_commit_does_not_lose_the_first_attempt(self):
        call_command('import_match_store', '--empty', stdout=io.StringIO())
        store = S.match_store(self.path)
        self.create(store)
        child = '''
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import psycopg
from backend.match_orchestrator import match_store as S, orchestrator as O

connect = psycopg.connect

@contextmanager
def exit_before_commit(*args, **kwargs):
    with connect(*args, **kwargs) as connection:
        yield connection
        os._exit(73)

psycopg.connect = exit_before_commit
O.claim(S.match_store(Path(sys.argv[1])), 'match', 'interrupted', now=lambda: 1100)
'''
        result = subprocess.run(
            [sys.executable, '-c', child, str(self.path)], cwd=Path(__file__).resolve().parents[2],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 73, result.stderr)
        self.assertEqual(O.get_match(store, 'match')['attempts'], [])
        action, attempt = O.claim(store, 'match', 'replacement', now=lambda: 1101)
        self.assertEqual((action, attempt.attempt), ('run', 1))
