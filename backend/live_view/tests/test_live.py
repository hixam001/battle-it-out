# SPDX-License-Identifier: AGPL-3.0-only
import base64
import concurrent.futures
import gzip
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from backend.live_view import transport
from backend.match_runner import launcher as L

@unittest.skipUnless(os.environ.get('BIO_INTEGRATION')=='1','set BIO_INTEGRATION=1 for native live-board transport')
class LiveEngine(unittest.TestCase):
    def test_trap_snapshots_follow_pinned_engine_placements_removals_and_triggers(self):
        source = Path(__file__).with_name('TrapSnapshots.java')
        classpath = os.pathsep.join(map(str, (transport.prepare(), transport.engine_jar())))
        fixture = Path(__file__).resolve().parents[3] / 'frontend/tests/fixtures/native-replay.b64'
        with tempfile.TemporaryDirectory() as tmp:
            replay = Path(tmp) / 'native.bc26'
            result = subprocess.run(
                ['java', '--class-path', classpath, str(source), str(Path(tmp) / 'board.json'), str(replay)],
                check=False, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(gzip.decompress(replay.read_bytes()), gzip.decompress(base64.b64decode(fixture.read_text())))
        boards = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([board['round'] for board in boards], [0, 1, 2, 3])
        a_rat = {'x': 2, 'y': 3, 'team': 1, 'kind': 0}
        a_cat = {'x': 5, 'y': 1, 'team': 1, 'kind': 1}
        b_rat = {'x': 5, 'y': 2, 'team': 2, 'kind': 0}
        b_cat = {'x': 2, 'y': 3, 'team': 2, 'kind': 1}
        self.assertEqual(boards[0]['traps'], [])
        self.assertCountEqual(boards[1]['traps'], [a_rat, a_cat, b_rat, b_cat])
        self.assertCountEqual(boards[2]['traps'], [a_rat, a_cat, b_rat])
        self.assertEqual(boards[3]['traps'], [b_rat])

    def test_private_snapshot_changes_during_a_real_game_without_changing_the_engine_result(self):
        lock = L.load_lock()
        family = "%d.%d" % sys.version_info[:2]
        if family not in lock['tested_python']:
            family = lock['primary_python']
        py = L.resolve_python(family, None, lock)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);path=root/'live/board.json'
            args=(L.DEFAULT_SCAFFOLD,py,L.DEFAULT_SCAFFOLD/'src','examplefuncsplayer_py','examplefuncsplayer_py','DefaultSmall')
            baseline=L.run_match(*args,root/'baseline',120,True,True,cgroup=False)
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future=pool.submit(L.run_match,*args,root/'live-match',120,True,True,cgroup=False,live_path=path)
                active_rounds=[]
                saw_cheese_reserve = False
                while not future.done():
                    if path.exists():
                        data=json.loads(path.read_text())
                        if not data['finished']:
                            active_rounds.append(data['round'])
                            saw_cheese_reserve |= any(team['alive_kings'] >= 10 for team in data['teams'])
                        with socket.socket() as probe:
                            self.assertNotEqual(probe.connect_ex(('127.0.0.1',6175)),0,'raw engine WebSocket must not listen')
                    time.sleep(.02)
                result=future.result()
            if result['classification'] != 'normal':
                log = Path(result['logs']['server']).read_text(errors='replace')
                self.fail(f"Live game failed: {result}\nServer log tail:\n{log[-2400:]}")
            self.assertEqual((baseline['round'],baseline['reason']),(result['round'],result['reason']))
            self.assertTrue(result['python'].startswith(f'{family}.'), result['python'])
            self.assertGreater(len(set(active_rounds)),1,'observed actual board changes before game completion')
            self.assertTrue(saw_cheese_reserve, 'native round counters include cheese in the king field')
            board=json.loads(path.read_text());self.assertTrue(board['finished']);self.assertEqual(board['round'],result['round'])
            self.assertEqual(set(board), {'width', 'height', 'round', 'updated_at', 'finished', 'robots',
                                          'walls', 'dirt', 'cheese', 'cheese_mines', 'traps', 'teams'})
            self.assertCountEqual(board['cheese_mines'], [
                {'x': 10, 'y': 19}, {'x': 19, 'y': 10}, {'x': 16, 'y': 17}, {'x': 13, 'y': 12},
            ])
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            for team in board['teams']:
                kings = sum(robot['kind'] == 2 and robot['team'] == team['team'] for robot in board['robots'])
                self.assertEqual(team['alive_kings'] % 10, kings)
            for robot in board['robots']:
                self.assertEqual(set(robot),{'id','x','y','team','kind','health','cheese','dir'})
                self.assertTrue(all(isinstance(v,int) for v in robot.values()))
