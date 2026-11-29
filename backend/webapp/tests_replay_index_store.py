# SPDX-License-Identifier: AGPL-3.0-only
"""Verify migrated replay metadata and recovery against private artifacts."""
import gzip
import hashlib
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
from django.db import connection
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator import replays as P


ADMIN = P.Viewer('admin')


class PostgreSQLReplayIndex(TransactionTestCase):
    def setUp(self):
        config = connection.settings_dict
        dsn = make_conninfo(
            dbname=config['NAME'], user=config['USER'], password=config['PASSWORD'],
            host=config['HOST'], port=config['PORT'],
        )
        self.enterContext(mock.patch.dict(os.environ, {P.REPLAY_INDEX_DATABASE: dsn}))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / 'replays.json'
        self.source = self.root / 'test.bc26'
        self.source.write_bytes(gzip.compress(b'Private test replay'))
        self.digest = hashlib.sha256(self.source.read_bytes()).hexdigest()

    def vault(self):
        return P.Vault(self.root / 'vault', P.ReplayIndex.at(self.path))

    def register(self, vault, tournament, match):
        return P.register_replay(vault, tournament, match, self.source, self.digest, now=lambda: 1300)

    def test_migrated_replay_permissions_and_restored_archive_purge(self):
        legacy = P.Vault(self.root / 'vault', P.ReplayIndex(self.path))
        self.register(legacy, 'active', 'available-match')
        self.register(legacy, 'archived', 'deleted-match')
        self.assertTrue(P.archive_tournament(legacy, 'archived', 'administrator')['replays_deleted'])
        snapshot = self.path.read_bytes()

        for expected in ('Initialized the PostgreSQL replay index.', 'The snapshot is already imported.'):
            output = io.StringIO()
            call_command('import_replay_index', self.path, stdout=output)
            self.assertIn(expected, output.getvalue())
        vault = self.vault()
        self.assertEqual(vault.index.snapshot(), legacy.index.snapshot())
        game = P.fetch_replay(vault, 'available-match', ADMIN)
        self.assertEqual(game.path.read_bytes(), self.source.read_bytes())
        archived = vault.root / 'archived' / 'deleted-match.bc26'
        archived.parent.mkdir()
        archived.write_bytes(self.source.read_bytes())
        with self.assertRaises(P.Gone):
            P.fetch_replay(vault, 'deleted-match', ADMIN)
        self.assertEqual(P.purge_pending(vault), ['archived'])
        self.assertFalse(archived.exists())
        self.assertEqual(P.fetch_replay(vault, 'available-match', ADMIN), game)
        with self.assertRaises(CommandError):
            call_command('import_replay_index', self.path)
        self.assertEqual(self.path.read_bytes(), snapshot)

    def test_concurrent_registration_preserves_the_replay_record(self):
        call_command('import_replay_index', '--empty', stdout=io.StringIO())

        def register(at):
            return P.register_replay(self.vault(), 'active', 'match', self.source, self.digest, now=lambda: at)

        with ThreadPoolExecutor(max_workers=2) as threads:
            attempts = [threads.submit(register, stamp) for stamp in (1000, 2000)]
            records = [attempt.result(timeout=10) for attempt in attempts]
        state = self.vault().index.snapshot()
        self.assertEqual(state['replays'], {'match': records[0]})
        self.assertEqual(records[0], records[1])
        files = (self.vault().root / 'active').iterdir()
        self.assertEqual([path.name for path in files], ['match.bc26'])

    def test_exit_before_commit_leaves_replay_collection_retryable(self):
        call_command('import_replay_index', '--empty', stdout=io.StringIO())
        child = '''
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import psycopg
from backend.match_orchestrator import replays as P

root = Path(sys.argv[1])
connect = psycopg.connect

@contextmanager
def exit_before_commit(*args, **kwargs):
    with connect(*args, **kwargs) as connection:
        yield connection
        if (root / 'vault' / 'active' / 'match.bc26').is_file():
            os._exit(73)

psycopg.connect = exit_before_commit
vault = P.Vault(root / 'vault', P.ReplayIndex.at(root / 'replays.json'))
P.register_replay(vault, 'active', 'match', root / 'test.bc26', sys.argv[2], now=lambda: 1300)
'''
        result = subprocess.run(
            [sys.executable, '-c', child, str(self.root), self.digest], cwd=Path(__file__).resolve().parents[2],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 73, result.stderr)
        vault = self.vault()
        self.assertEqual(vault.index.snapshot(), P._empty_index())
        self.assertEqual(self.register(vault, 'active', 'match')['sha256'], self.digest)
        self.assertEqual(P.fetch_replay(vault, 'match', ADMIN).path.read_bytes(), self.source.read_bytes())
