# SPDX-License-Identifier: AGPL-3.0-only
"""Opt-in native worker restart rehearsal with a disposable PostgreSQL database."""
import io
import json
import os
import signal
import subprocess
import sys
import time
import uuid
from contextlib import suppress
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator import bracket as B, maps as M, orchestrator as O
from backend.match_orchestrator.tests.test_maps import ENGINE, REAL_JARS
from backend.match_runner import launcher
from backend.services.email_alert_receipts import POSTGRES_ENV
from backend.services.storage_readiness import service_postgres_targets
from backend.services.tests import test_runner
from backend.submission_registry import registry as R
from backend.tournament_flow import flow as F
from backend.tournament_flow.tests.test_flow import DEADLINE
from backend.tournaments import tournaments as T
from backend.tournaments.tests.test_scheduler import ORG
from backend.work_queue import jobs as J
from .postgres_library_suite import IMPORTS

SYSTEMCTL = ('systemctl', '--user')


class WorkerInterruption(test_runner.ServiceFixture):
    def prepare_round(self):
        self.assertTrue(REAL_JARS, 'The pinned Battlecode engine artifact is required.')
        engine = REAL_JARS[0]
        self.service_config = self.dir / 'service.json'
        self.service_config.write_text(json.dumps({'data_dir': str(self.dir), 'engine_jar': str(engine)}))
        catalogue = M.load_engine_maps(engine)
        M.create_pool(self.flow.store, 'recovery-pool', catalogue, ENGINE, play=['DefaultMedium'],
                      tiebreak_normal=['jail'], tiebreak_final=['jail', 'pipes', 'keepout'])
        T.edit(self.treg, ORG, 't1', {'map_pool_id': 'recovery-pool'}, now=self.clock)
        self.register(('ta', 'tb'))
        bot = (launcher.DEFAULT_SCAFFOLD / 'src/examplefuncsplayer_py/bot.py').read_bytes()
        for team in ('ta', 'tb'):
            actor = R.Actor(self.users[team], 'participant', frozenset({team}), frozenset({team}))
            F.upload(self.flow, actor, team, 't1', 'bot.py', bot, idempotency_key=team,
                     deadline_at=DEADLINE, now=self.clock)
        self.assertEqual(self.run_service('worker'), {'ran': 2, 'dead': 0})
        self.assertEqual(self.run_service('maintenance')['opened'], 1)
        F.start_round(self.flow, 't1', 1, ORG.user_id)

    def command(self, role):
        return [sys.executable, '-m', 'backend.services.runner', '--config', str(self.service_config), role]

    def run_service(self, role):
        process = subprocess.run([*self.command(role), '--once'], cwd=test_runner.REPO,
                                 capture_output=True, text=True, timeout=180)
        self.assertEqual(process.returncode, 0, process.stderr + process.stdout)
        return json.loads(process.stdout)

    def start_supervised_worker(self):
        self.unit = f'bio-worker-rehearsal-{uuid.uuid4().hex}.service'
        self.addCleanup(self.stop_fixture_processes)
        environment = (*IMPORTS, POSTGRES_ENV, 'PATH', 'JAVA_HOME', 'GRADLE_USER_HOME', 'GRADLE_OPTS')
        unit_environment = [f'--setenv={name}' for name in environment if name in os.environ]
        subprocess.run([
            'systemd-run', '--user', '--quiet', '--unit', self.unit, '--same-dir',
            '--property=KillMode=mixed', '--property=TimeoutStopSec=infinity',
            '--property=Restart=on-failure', '--property=RestartSec=5',
            *unit_environment, *self.command('worker'),
        ], cwd=test_runner.REPO, check=True, timeout=20)

    def stop_fixture_processes(self):
        subprocess.run([*SYSTEMCTL, 'stop', '--no-block', self.unit], capture_output=True, timeout=15)
        subprocess.run([*SYSTEMCTL, 'kill', '--kill-whom=all', '--signal=SIGKILL', self.unit],
                       capture_output=True, timeout=15)
        for pid in self.fixture_engine_pids():
            with suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        subprocess.run([*SYSTEMCTL, 'stop', self.unit], capture_output=True, timeout=15)
        subprocess.run([*SYSTEMCTL, 'reset-failed', self.unit], capture_output=True, timeout=15)

    def fixture_engine_pids(self):
        replay_arg = b'-Dbc.server.save-file=' + os.fsencode(self.dir) + b'/'
        processes = []
        for path in Path('/proc').glob('[0-9]*/cmdline'):
            try:
                arguments = path.read_bytes().split(b'\0')
            except OSError:
                continue
            if any(arg.startswith(replay_arg) for arg in arguments):
                processes.append(int(path.parent.name))
        return processes

    def active_game(self):
        for path in (self.dir / 'live').glob('*.json'):
            board = json.loads(path.read_text())
            if board['round'] > 0 and not board['finished']:
                return path.stem
        return None

    def unit_property(self, name):
        return subprocess.check_output([*SYSTEMCTL, 'show', self.unit, '--value', f'--property={name}'],
                                       text=True, timeout=5).strip()

    def round_job(self):
        job, = [job for job in J.list_jobs(self.flow.queue) if job['kind'] == J.RUN_ROUND]
        return job

    def wait_for(self, condition, *, timeout, description):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = condition()
            if result:
                return result
            time.sleep(0.1)
        self.fail(f'Timed out waiting for {description}.')

    def exercise(self):
        port = launcher.load_lock()['crossplay_port']
        self.assertFalse(launcher.port_in_use(port), 'The local engine port must be available.')
        self.assertEqual(len(service_postgres_targets(self.dir, include_email_alerts=True)), 8)
        self.prepare_round()
        self.start_supervised_worker()
        match_id = self.wait_for(self.active_game, timeout=120, description='an unfinished native game')
        self.assertTrue(self.fixture_engine_pids())
        self.assertTrue(launcher.port_in_use(port))
        original_pid = self.unit_property('MainPID')
        interrupted = O.get_match(self.flow.store, match_id)
        original_job = self.round_job()
        subprocess.run([*SYSTEMCTL, 'kill', '--kill-whom=main', '--signal=SIGKILL', self.unit],
                       check=True, timeout=15)
        self.wait_for(lambda: not self.fixture_engine_pids() and not launcher.port_in_use(port),
                      timeout=15, description='the old engine and its port to be released')
        self.wait_for(lambda: self.unit_property('MainPID') not in ('0', '', original_pid)
                      and self.unit_property('ActiveState') == 'active',
                      timeout=30, description='the supervised worker restart')
        retained_job = self.round_job()
        self.assertEqual(retained_job['status'], J.RUNNING)
        self.assertEqual(retained_job['attempts'], original_job['attempts'])
        self.assertEqual(retained_job['claim']['worker'], original_job['claim']['worker'])

        # Advance the fixture's lease deadlines without changing either service default.
        with self.flow.queue.store.transaction() as state:
            state['jobs'][original_job['id']]['claim']['expires'] = time.time() - 1
        self.wait_for(lambda: self.round_job()['status'] == J.QUEUED,
                      timeout=30, description='round deferral while the match lease is current')
        self.assertEqual(self.round_job()['failures'], 1)
        self.assertEqual(O.get_match(self.flow.store, match_id), interrupted)
        with self.flow.store.transaction() as state:
            state['matches'][match_id]['lease']['expires_at'] = time.time() - 1
        with self.flow.queue.store.transaction() as state:
            state['jobs'][original_job['id']]['not_before'] = time.time() - 1
        self.wait_for(lambda: self.round_job()['status'] == J.DONE,
                      timeout=180, description='the restarted worker to settle the round')
        self.assertEqual(self.unit_property('NRestarts'), '1')
        subprocess.run([*SYSTEMCTL, 'stop', self.unit], check=True, timeout=25)

        recovered = O.get_match(self.flow.store, match_id)
        self.assertEqual([attempt['status'] for attempt in recovered['attempts']], ['platform_failed', 'completed'])
        self.assertEqual(recovered['attempts'][0]['failure_reason'], 'worker_lost')
        for field in ('map', 'submission_a', 'submission_b'):
            self.assertEqual(recovered[field], interrupted[field])
        self.assertEqual(B.get_bracket(self.flow.store, 't1')['rounds'][0]['status'], B.COMPLETED)
        self.assertEqual(self.run_service('maintenance')['completed'], 1)
        official = self.flow.store.snapshot()
        J.enqueue_round(self.flow.queue, 't1', 1)
        self.assertEqual(self.run_service('worker'), {'ran': 1, 'dead': 0})
        self.assertEqual(self.flow.store.snapshot(), official)
        for team in ('ta', 'tb'):
            self.assertEqual(self.kinds(team).count('match_result'), 1)


class NativeWorkerSupervision(TransactionTestCase):
    def test_abrupt_native_worker_loss_and_supervised_restart(self):
        config = connection.settings_dict
        dsn = make_conninfo(dbname=config['NAME'], user=config['USER'], password=config['PASSWORD'],
                            host=config['HOST'], port=config['PORT'], options='-c lock_timeout=10000')
        with patch.dict(os.environ, dict.fromkeys((*IMPORTS, POSTGRES_ENV), dsn)):
            for command in IMPORTS.values():
                call_command(command, '--empty', stdout=io.StringIO())
            fixture = WorkerInterruption('exercise')
            try:
                fixture.debug()
            finally:
                fixture.doCleanups()
