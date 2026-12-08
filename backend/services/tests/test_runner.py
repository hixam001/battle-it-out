# SPDX-License-Identifier: AGPL-3.0-only
"""Service boundaries with real stores; one opt-in subprocess/real-engine lifecycle."""
import contextlib
import gzip
import hashlib
import io
import json
import os
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from backend.match_orchestrator import bracket as B, maps as M, orchestrator as O, replays as P
from backend.match_orchestrator.store import JsonFileStore
from backend.match_orchestrator.tests.test_maps import REAL_JARS, make_jar, FILES, ENGINE
from backend.match_orchestrator.tests.test_tiebreak import won
from backend.match_runner.match_log_files import LOG_RETENTION_SECONDS
from backend.notifications import notifications as N
from backend.notifications.tests.test_sources import Sources
from backend.services import runner as S
from backend.submission_registry import registry as R
from backend.tournament_flow import flow as F
from backend.tournament_flow.tests.test_flow import BOT, DEADLINE
from backend.tournaments import tournaments as T
from backend.tournaments.tests.test_scheduler import ADMIN, ORG
from backend.work_queue import jobs as J

REPO = Path(__file__).resolve().parents[3]


class ConfigAndCommands(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "service.json"
        self.body = {"data_dir": "data", "engine_jar": "engine.jar"}
        self.write()

    def write(self):
        self.path.write_text(json.dumps(self.body))

    def command(self, role, *extra):
        return [sys.executable, "-m", "backend.services.runner", "--config", str(self.path), role, *extra]

    def test_paths_are_relative_to_config_even_from_another_working_directory(self):
        config = S.load_config(self.path)
        self.assertEqual(config.data_dir, self.root / "data")
        self.assertEqual(config.engine_jar, self.root / "engine.jar")
        self.assertEqual(config.python_version, "3.15")

    def test_invalid_config_is_refused_before_writing_data(self):
        for key, value in (("unknown", 1), ("python_version", "3.99"), ("interval_seconds", True),
                           ("interval_seconds", float("nan")), ("interval_seconds", 0),
                           ("interval_seconds", -1), ("data_dir", ""), ("adapter_factory", "no-colon")):
            with self.subTest(key=key, value=value):
                self.body = {"data_dir": "data", "engine_jar": "engine.jar", key: value}
                self.write()
                with self.assertRaises(S.ConfigurationError):
                    S.load_config(self.path)
        self.assertFalse((self.root / "data").exists())

    def test_adapter_pair_is_required_and_unknown_keys_are_refused(self):
        for output in ({"send": lambda msg: None}, {"alert": None}, {"unexpected": lambda: None}):
            with self.subTest(output=output), mock.patch.object(S.importlib, "import_module") as imp:
                imp.return_value.factory.return_value = output
                with self.assertRaises(S.ConfigurationError):
                    S.load_adapters("installed_provider:factory")
        adapters = {"send": lambda msg: None, "address_of": lambda uid: None, "alert": lambda inc: None}
        with mock.patch.object(S.importlib, "import_module") as imp:
            imp.return_value.factory.return_value = adapters
            self.assertEqual(S.load_adapters("installed_provider:factory"), adapters)

    def test_same_role_is_excluded_but_other_roles_are_independent(self):
        root = self.root / "data"
        with S.role_lock(root, "maintenance"), S.role_lock(root, "emails"):
            proc = subprocess.run(self.command("maintenance", "--once"), cwd=REPO, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertIn("ConfigurationError", proc.stderr)
        with S.role_lock(root, "maintenance"):
            pass  # lock released by the earlier owner

    def test_status_does_not_import_adapters_or_need_engine_jar(self):
        self.body["adapter_factory"] = "missing_provider:factory"
        self.write()
        proc = subprocess.run(self.command("status"), cwd=REPO, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["open_incidents"], 0)

    def test_check_worker_reports_prerequisites_without_opening_data_stores(self):
        old_umask = os.umask(0o077)
        self.addCleanup(os.umask, old_umask)
        self.body["adapter_factory"] = "missing_provider:factory"
        self.write()
        jar = self.root / "engine.jar"
        installed = make_jar(self.root / "fixture.jar", {"DefaultSmall": b"map fixture"}).read_bytes()
        lock = S.L.load_lock()
        lock["java_engine"] = {"artifact_bytes": len(installed), "artifact_sha256": hashlib.sha256(installed).hexdigest()}
        with mock.patch.object(S.L, "load_lock", return_value=lock), \
                mock.patch.object(S.L, "verify", return_value=[]), \
                mock.patch.object(S.L, "interpreter_version", return_value="3.15.2"), \
                mock.patch.object(S, "sandbox_starts", return_value=True), \
                mock.patch.object(S, "Runtime", side_effect=AssertionError("opened service stores")):
            for catalogue in ("missing", "installed", "different", "damaged"):
                with self.subTest(catalogue=catalogue), contextlib.redirect_stdout(io.StringIO()) as output:
                    if catalogue == "installed":
                        jar.write_bytes(installed)
                    elif catalogue == "different":
                        make_jar(jar, {"DefaultSmall": b"new fixture"})
                    elif catalogue == "damaged":
                        jar.write_bytes(installed.replace(b"map fixture", b"bad fixture", 1))
                    valid_artifact = catalogue == "installed"
                    code = S.main(["--config", str(self.path), "check-worker"])
                    self.assertEqual(code, 0 if valid_artifact else 2)
                    checks = {"python_runtime": True, "engine_artifact": valid_artifact,
                              "engine_catalogue": catalogue in ("installed", "different"), "sandbox": True}
                    if os.environ.get(J.QUEUE_DATABASE):
                        checks["postgres_stores"] = True
                    self.assertEqual(json.loads(output.getvalue()), {"ready": valid_artifact, "checks": checks})
        self.assertFalse((self.root / "data").exists())

    def test_unconfigured_email_command_leaves_outbox_pending(self):
        rt = S.Runtime(S.load_config(self.path))
        N.notify(rt.notifications, "team_excluded", "t1", ["u1"], {"team": "ta"}, event_key="e1")
        before = rt.notifications.store.snapshot()
        proc = subprocess.run(self.command("emails", "--once"), cwd=REPO, capture_output=True, text=True)
        self.assertEqual((proc.returncode, json.loads(proc.stdout)), (0, {"configured": False}))
        self.assertEqual(rt.notifications.store.snapshot(), before)

    def test_sigterm_interrupts_long_idle_wait_and_releases_role(self):
        self.body["interval_seconds"] = 3600
        self.write()
        proc = subprocess.Popen(self.command("emails"), cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ)
            self.assertTrue(selector.select(10), "service did not emit its first pass")
        self.assertEqual(json.loads(proc.stdout.readline()), {"configured": False})
        proc.send_signal(signal.SIGTERM)
        stdout, stderr = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 0, stderr)
        with S.role_lock(self.root / "data", "emails"):
            pass

    def test_loop_honors_once_and_an_already_requested_stop(self):
        action = mock.Mock(return_value={"done": True})
        stop = threading.Event()
        with contextlib.redirect_stdout(io.StringIO()):
            S.run_loop(action, stop, 3600, once=True)
            stop.set()
            S.run_loop(action, stop, 3600)
        self.assertEqual(action.call_count, 1)

    def test_adapter_error_text_does_not_reach_journal(self):
        old_umask = os.umask(0o077)
        self.addCleanup(os.umask, old_umask)
        error = io.StringIO()
        with mock.patch.object(S, "load_adapters", side_effect=RuntimeError("provider secret-example")), \
                contextlib.redirect_stderr(error):
            self.assertEqual(S.main(["--config", str(self.path), "emails", "--once"]), 2)
        self.assertNotIn("secret-example", error.getvalue())
        self.assertIn("RuntimeError", error.getvalue())


class ServiceFixture(Sources):
    def setUp(self):
        super().setUp()
        self.jar = make_jar(self.dir / "engine.jar", FILES)
        self.config = S.Config(self.dir, self.jar, "3.15")
        self.runtime = S.Runtime(self.config)
        self.flow = self.runtime.flow
        self.addCleanup(self.unlock_submissions)

    def unlock_submissions(self):
        for folder in (self.dir / "submissions").glob("*"):
            if folder.is_dir():
                folder.chmod(0o700)


class ServiceFlow(ServiceFixture):
    def test_maintenance_expires_recorded_trial_logs_at_the_cutoff(self):
        cutoff = self.clock() - LOG_RETENTION_SECONDS
        checks = self.dir / "out" / "checks"
        trial = checks / "ta-v1" / "20261127-100005-1"
        trial.mkdir(parents=True)
        expired = ("match-20261127-100005.events.jsonl", "server-20261127-100005.log",
                   "runner-A-20261127-100005.log", "runner-B-20261127-100005.log")
        kept = ("runner-A-20261127-100006.log", "trial.bc26", "other.log")
        for name in (*expired, *kept):
            path = trial / name
            path.write_bytes(b"fixture")
            age = cutoff + 1 if name == kept[0] else cutoff
            os.utime(path, (age, age))
        outside = self.dir / "unrelated"
        external_trial = outside / "20261127-100005-3"
        external_trial.mkdir(parents=True)
        outside_log = external_trial / expired[0]
        outside_log.write_bytes(b"outside fixture")
        os.utime(outside_log, (cutoff, cutoff))
        (checks / "tb-v1").symlink_to(outside, target_is_directory=True)
        (trial.parent / "20261127-100005-2").symlink_to(external_trial, target_is_directory=True)
        link = trial / "server-20261127-100006.log"
        link.symlink_to(outside_log)

        with mock.patch('backend.match_runner.match_log_files._remove_log_files', side_effect=PermissionError):
            report = self.runtime.maintenance(now=self.clock)
        self.assertEqual((report["expired_trial_logs_removed"], report["trial_log_purge_failures"]), (0, 1))
        self.assertTrue(all((trial / name).is_file() for name in expired))

        report = self.runtime.maintenance(now=self.clock)
        self.assertEqual((report["expired_trial_logs_removed"], report["trial_log_purge_failures"]), (4, 0))
        self.assertEqual({path.name for path in trial.iterdir()}, {*kept, link.name})
        self.assertEqual(outside_log.read_bytes(), b"outside fixture")
        self.assertEqual(self.runtime.maintenance(now=self.clock)["expired_trial_logs_removed"], 0)

    def test_maintenance_expires_only_finished_match_logs_at_the_cutoff(self):
        cutoff = self.clock() - LOG_RETENTION_SECONDS
        for mid, started, complete in (("expired", cutoff, True), ("recent", cutoff + 1, True),
                                       ("running", cutoff, False), ("linked", cutoff, True)):
            O.create_match(self.flow.store, mid, "ta", "tb", "DefaultSmall", "ta-v1", "tb-v1", now=lambda: started)
            O.claim(self.flow.store, mid, "fixture-worker", now=lambda: started)
            if complete:
                O.finish(self.flow.store, mid, 1, "fixture-worker", won("A"), now=lambda: started)

        root = self.dir / "out" / "matches"
        names = ("match-20261127-100005.events.jsonl", "server-20261127-100005.log",
                 "runner-A-20261127-100005.log", "runner-B-20261127-100005.log")
        for mid in ("expired", "recent", "running"):
            folder = root / mid / "attempt-1"
            folder.mkdir(parents=True)
            for name in (*names, "replay.bc26", "other.log"):
                (folder / name).write_bytes(b"fixture")
        recent = root / "recent" / "attempt-1"
        (root / "linked").mkdir()
        (root / "linked" / "attempt-1").symlink_to(recent, target_is_directory=True)
        expired = root / "expired" / "attempt-1"
        log_link = expired / "server-20261127-100006.log"
        log_link.symlink_to(recent / names[0])

        state = self.flow.store.snapshot()
        report = self.runtime.maintenance(now=self.clock)
        self.assertEqual((report["expired_match_logs_removed"], report["match_log_purge_failures"]), (4, 0))
        self.assertEqual({path.name for path in expired.iterdir()}, {"replay.bc26", "other.log", log_link.name})
        for mid in ("recent", "running"):
            self.assertTrue(all((root / mid / "attempt-1" / name).is_file() for name in names))
        self.assertEqual(self.flow.store.snapshot(), state)
        self.assertEqual(self.runtime.maintenance(now=self.clock)["expired_match_logs_removed"], 0)

    def test_maintenance_draws_roster_excludes_team_without_bot_and_never_starts_round(self):
        self.register(("ta", "tb", "tc"))
        self.upload("ta"), self.upload("tb"), self.up("outsider")
        self.check()
        self.clock.t = DEADLINE
        result = self.runtime.maintenance(now=self.clock)
        self.assertEqual((result["opened"], result["excluded"]), (1, 1))
        bracket = B.get_bracket(self.flow.store, "t1")
        self.assertEqual(sorted(e["team"] for e in bracket["teams"]), ["ta", "tb"])
        self.assertEqual(bracket["rounds"][0]["status"], "ready")
        self.assertEqual(J.list_jobs(self.flow.queue, J.RUNNING), [])
        self.assertEqual(self.kinds("tc"), ["team_excluded"])
        before = self.center.store.snapshot()
        self.assertEqual(self.runtime.maintenance(now=self.clock)["opened"], 0)
        self.assertEqual(self.center.store.snapshot(), before)

    def test_maintenance_recovers_unqueued_upload_and_defers_draw_while_check_pending(self):
        self.register(("ta", "tb"))
        self.upload("ta"), self.upload("tb")
        self.check()
        actor = R.Actor(self.users["ta"], "participant", frozenset({"ta"}), frozenset({"ta"}))
        R.submit(self.flow.registry, actor, "ta", "t1", "bot.py", BOT + b"# next\n",
                 idempotency_key="next", deadline_at=DEADLINE, now=self.clock)
        self.clock.t = DEADLINE
        result = self.runtime.maintenance(now=self.clock)
        self.assertEqual((result["waiting"], result["opened"]), (1, 0))
        self.assertEqual([j["payload"]["submission_id"] for j in J.list_jobs(self.flow.queue, J.QUEUED)], ["ta-v2"])
        self.check()
        self.assertEqual(self.runtime.maintenance(now=self.clock)["opened"], 1)

    def test_maintenance_finishes_interrupted_purge_without_losing_match_history(self):
        source = self.dir / "sample.bc26"
        source.write_bytes(gzip.compress(b"replay fixture"))
        P.register_replay(self.runtime.vault, "t1", "m1", source, hashlib.sha256(source.read_bytes()).hexdigest())
        with mock.patch.object(P, "purge_tournament", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                P.archive_tournament(self.runtime.vault, "t1", "adm")
        history = self.flow.store.snapshot()
        self.runtime.maintenance(now=self.clock)
        self.assertFalse((self.runtime.vault.root / "t1").exists())
        self.assertEqual(P.tournament_state(self.runtime.vault, "t1")["purge"]["status"], P.PURGE_DONE)
        self.assertEqual(self.flow.store.snapshot(), history)

    def test_archive_cleanup_continues_without_the_engine_catalogue(self):
        self.register(("ta", "tb"))
        self.upload("ta"), self.upload("tb")
        self.check()
        self.clock.t = DEADLINE
        self.assertEqual(self.runtime.maintenance(now=self.clock)["opened"], 1)
        F.start_round(self.flow, "t1", 1, ORG.user_id, now=self.clock)
        self.play_round()
        self.assertEqual(self.runtime.maintenance(now=self.clock)["completed"], 1)
        history = self.flow.store.snapshot()
        mid, = history["matches"]
        live = self.dir / "live"
        live.mkdir()
        archived_board = live / f"{mid}.json"
        archived_board.write_text("{}")
        unrelated_board = live / "other-game.json"
        unrelated_board.write_text("{}")
        source = self.dir / "sample.bc26"
        source.write_bytes(gzip.compress(b"replay fixture"))
        P.register_replay(self.runtime.vault, "t1", mid, source, hashlib.sha256(source.read_bytes()).hexdigest())
        with mock.patch.object(P, "_purge_files", return_value=(0, 0, "interrupted")):
            result = T.archive(self.runtime.tournaments, ADMIN, "t1", self.runtime.vault, confirm=True, now=self.clock)
        self.assertFalse(result["replays_deleted"])
        self.assertTrue(archived_board.exists())
        self.assertTrue((self.runtime.vault.root / "t1").exists())

        self.jar.unlink()
        with self.assertRaises(M.MapError):
            self.runtime.maintenance(now=self.clock)
        self.assertFalse(archived_board.exists())
        self.assertTrue(unrelated_board.exists())
        self.assertFalse((self.runtime.vault.root / "t1").exists())
        self.assertEqual(P.tournament_state(self.runtime.vault, "t1")["purge"]["status"], P.PURGE_DONE)
        self.assertEqual(self.flow.store.snapshot(), history)

    def test_maintenance_collects_an_unindexed_replay_after_restore(self):
        if not isinstance(self.flow.store, JsonFileStore):
            self.skipTest("restore of legacy JSON snapshots")
        self.register(("ta", "tb"))
        self.upload("ta"), self.upload("tb")
        self.check()
        self.clock.t = DEADLINE
        self.assertEqual(self.runtime.maintenance(now=self.clock)["opened"], 1)
        B.start_round(self.flow.store, "t1", 1, ORG.user_id, now=self.clock)
        replay_bytes = gzip.compress(b"replay fixture")
        digest = hashlib.sha256(replay_bytes).hexdigest()

        def play(ctx):
            path = self.dir / "out" / "matches" / ctx.match_id / f"attempt-{ctx.attempt}" / "fixture.bc26"
            path.parent.mkdir(parents=True)
            path.write_bytes(replay_bytes)
            return {**won("A"), "replay": str(path), "replay_sha256": digest}

        B.run_round(self.flow.store, "t1", 1, play, owner="fixture", now=self.clock)
        before = self.flow.store.snapshot()
        mid, = before["matches"]
        old_replay = Path(before["matches"][mid]["result"]["replay"])
        self.assertEqual(self.runtime.vault.index.snapshot()["replays"], {})
        with tempfile.TemporaryDirectory() as directory:
            recovered_root = Path(directory)
            for name in ("matches.json", "tournaments.json", "registration.json"):
                shutil.copy2(self.dir / name, recovered_root / name)
            shutil.copytree(self.dir / "out", recovered_root / "out")
            old_replay.unlink()
            recovered = S.Runtime(S.Config(recovered_root, self.jar, "3.15"))
            self.assertEqual(recovered.maintenance(now=self.clock)["completed"], 1)
            handle = P.fetch_replay(recovered.vault, mid, P.Viewer("admin"))
            self.assertEqual((handle.sha256, handle.path.read_bytes()), (digest, replay_bytes))
            self.assertEqual(recovered.flow.store.snapshot(), before)
            first = recovered.vault.index.snapshot()
            recovered.maintenance(now=self.clock)
            self.assertEqual(recovered.vault.index.snapshot(), first)

    def test_worker_verifies_runtime_and_enables_notifications(self):
        with mock.patch.object(S.L, "verify", return_value=[]), \
                mock.patch.object(S.L, "java_engine_matches", return_value=True), \
                mock.patch.object(S.W, "build_worker") as build:
            self.runtime.worker()
        build.assert_called_once_with(self.dir, python_version="3.15", notify=True, live_dir=self.dir / "live",
                                      engine_jar=self.config.engine_jar)
        with mock.patch.object(S.W, "build_worker") as build:
            with mock.patch.object(S.L, "verify", return_value=["bad package"]):
                with self.assertRaisesRegex(S.ConfigurationError, "runtime verification failed"):
                    self.runtime.worker()
            with mock.patch.object(S.L, "verify", return_value=[]):
                with self.assertRaisesRegex(S.ConfigurationError, "engine verification failed"):
                    self.runtime.worker()  # the fixture JAR does not match the release pin
            build.assert_not_called()

    def test_configured_email_failure_retries_and_dashboard_survives(self):
        self.register(("ta",))
        self.upload("ta")
        self.check()
        sent = []
        self.runtime.adapters = {"send": mock.Mock(side_effect=OSError("offline")), "address_of": lambda uid: "ta@uni.edu"}
        self.assertEqual(self.runtime.emails(now=self.clock)["retry"], 1)
        self.assertEqual(self.runtime.emails(now=self.clock)["retry"], 0)
        self.clock.t += 61
        self.runtime.adapters["send"] = sent.append
        self.assertEqual(self.runtime.emails(now=self.clock)["sent"], 1)
        self.assertEqual(len(sent), 1)
        self.assertEqual(self.kinds("ta"), ["validation_accepted"])

    def test_alerts_heal_stored_incidents_and_no_channel_acknowledges_nothing(self):
        J.enqueue_check(self.flow.queue, "missing", now=self.clock)
        claim = J.claim_next(self.flow.queue, "dead-worker", now=self.clock)
        J.fail(self.flow.queue, claim, "private@example.org", permanent=True, now=self.clock)
        S.S._incident(self.flow, "t1", "tournament_blocked", "secret-example", self.clock())
        P.register_from_result(self.runtime.vault, "t1", "missing-replay", {"replay": str(self.dir / "absent.bc26")})
        self.assertEqual(self.runtime.alerts(now=self.clock), {"configured": False})
        self.assertEqual(self.runtime.status()["unalerted_incidents"], 3)
        received = []
        self.runtime.adapters = {"alert": received.append}
        self.assertEqual(self.runtime.alerts(now=self.clock)["delivered"], 3)
        self.assertEqual(self.runtime.alerts(now=self.clock)["delivered"], 0)
        self.assertNotIn("secret-example", json.dumps(received))
        self.assertNotIn("private@example.org", json.dumps(received))
        self.assertEqual(self.runtime.status()["unalerted_incidents"], 0)

    def test_damaged_submission_files_are_counted_and_alerted_once(self):
        with self.flow.registry.store.transaction() as state:
            # The shape written before CN-224: no identifier, status or alert fields.
            state["incidents"].append({"at": "2026-12-08T00:00:00Z", "kind": "submission_file_damaged",
                                       "submission_id": "ta-v1", "team_id": "ta", "tournament_id": "t1",
                                       "detail": "private-diagnostic", "alerted": False})
        self.assertEqual(self.runtime.status()["unalerted_incidents"], 1)
        received = []
        self.runtime.adapters = {"alert": received.append}
        self.assertEqual(self.runtime.alerts(now=self.clock)["delivered"], 1)
        self.assertEqual(self.runtime.alerts(now=self.clock)["delivered"], 0)
        self.assertEqual(received, [{"id": "submission-file-0", "incident_type": "submission_file_damaged",
                                     "submission_id": "ta-v1", "tournament_id": "t1", "attempt_count": None}])
        status = self.runtime.status()
        self.assertEqual((status["open_incidents"], status["unalerted_incidents"]), (1, 0))

    def test_failed_alert_remains_pending_without_storing_provider_text(self):
        S.S._incident(self.flow, "t1", "tournament_blocked", "blocked", self.clock())
        self.runtime.adapters = {"alert": mock.Mock(side_effect=OSError("secret-example"))}
        self.assertEqual(self.runtime.alerts(now=self.clock)["delivered"], 0)
        self.assertEqual(self.runtime.status()["unalerted_incidents"], 1)
        self.assertNotIn("secret-example", json.dumps(self.flow.store.snapshot()))
        self.runtime.adapters = {"alert": lambda inc: None}
        self.assertEqual(self.runtime.alerts(now=self.clock)["delivered"], 1)

    def test_failed_email_alert_recovers_after_restart_and_is_receipted_only_on_success(self):
        N.notify(self.center, "team_excluded", "t1", ["u1"], {"team": "ta"}, event_key="e1", now=self.clock)
        self.runtime.adapters = {"send": lambda msg: None, "address_of": lambda uid: None,
                                 "alert": mock.Mock(side_effect=OSError("offline"))}
        self.runtime.emails(now=self.clock)
        self.assertEqual(self.runtime.status()["unalerted_failed_emails"], 1)
        self.assertEqual(self.runtime.alerts(now=self.clock)["email_alert_failures"], 1)
        self.assertEqual(self.runtime.email_alerts.delivered(), set())
        received = []
        restarted = S.Runtime(self.config, {"alert": received.append})
        self.assertEqual(restarted.alerts(now=self.clock)["delivered"], 1)
        self.assertEqual(restarted.status()["unalerted_failed_emails"], 0)
        self.assertEqual(restarted.alerts(now=self.clock)["delivered"], 0)
        self.assertEqual(received[0]["incident_type"], "email_delivery_failed")


@unittest.skipUnless(os.environ.get("BIO_INTEGRATION") == "1" and REAL_JARS,
                     "set BIO_INTEGRATION=1 with the pinned engine jar for real service processes")
class RealServiceLifecycle(ServiceFixture):
    def test_worker_drains_one_round_then_restarts_and_archives_one_tournament(self):
        real_jar = REAL_JARS[0]
        catalogue = M.load_engine_maps(real_jar)
        teams = {"t1": ("ta", "tb"), "t2": ("td", "te")}
        main_maps = {"t1": "DefaultSmall", "t2": "DefaultMedium"}
        self.make("t2")
        self.register((*teams["t1"], "tc"))
        self.register(teams["t2"], tid="t2")
        bot = (REPO / "backend/battlecode26-scaffold/src/examplefuncsplayer_py/bot.py").read_bytes()
        for tid, entrants in teams.items():
            pool = f"real-service-{tid}"
            M.create_pool(self.flow.store, pool, catalogue, ENGINE, play=[main_maps[tid]],
                          tiebreak_normal=["jail"], tiebreak_final=["jail", "pipes", "keepout"])
            T.edit(self.treg, ORG, tid, {"map_pool_id": pool}, now=self.clock)
            for team in entrants:
                actor = R.Actor(self.users[team], "participant", frozenset({team}), frozenset({team}))
                F.upload(self.flow, actor, team, tid, "bot.py", bot, idempotency_key=team,
                         deadline_at=DEADLINE, now=self.clock)
        config = self.dir / "service.json"
        config.write_text(json.dumps({"data_dir": str(self.dir), "engine_jar": str(real_jar)}))

        def command(role, *options):
            return [sys.executable, "-m", "backend.services.runner", "--config", str(config), role, *options]

        def run(role):
            proc = subprocess.run(command(role, "--once"), cwd=REPO, capture_output=True, text=True, timeout=240)
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            return json.loads(proc.stdout)

        self.assertEqual(run("worker"), {"ran": 4, "dead": 0})
        for entrants in teams.values():
            for team in entrants:
                self.assertEqual(self.kinds(team), ["validation_accepted"])
        self.assertEqual(run("maintenance")["opened"], 2)
        self.assertEqual(self.kinds("tc"), ["team_excluded"])
        for tid in teams:
            self.assertEqual(B.get_bracket(self.flow.store, tid)["rounds"][0]["status"], "ready")
            F.start_round(self.flow, tid, 1, "org1")
        with subprocess.Popen(command("worker"), cwd=REPO, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as worker:
            try:
                end = time.monotonic() + 120
                while worker.poll() is None and time.monotonic() < end:
                    boards = (json.loads(path.read_text()) for path in (self.dir / "live").glob("*.json"))
                    if any(board["round"] > 0 and not board["finished"] for board in boards):
                        worker.terminate()
                        break
                    time.sleep(0.02)
                else:
                    self.fail("the disposable worker did not publish an active game")
                stdout, stderr = worker.communicate(timeout=240)
                self.assertEqual(worker.returncode, 0, stderr + stdout)
            finally:
                if worker.poll() is None:
                    worker.terminate()
                    try:
                        worker.communicate(timeout=30)
                    except subprocess.TimeoutExpired:
                        worker.kill()
                        worker.communicate()
        jobs = [job for job in J.list_jobs(self.flow.queue) if job["kind"] == J.RUN_ROUND]
        self.assertCountEqual([job["status"] for job in jobs], [J.DONE, J.QUEUED])
        self.assertEqual(sorted(job["attempts"] for job in jobs), [0, 1])
        self.assertEqual(run("worker"), {"ran": 1, "dead": 0})
        self.assertEqual(run("maintenance")["completed"], 2)
        before = self.flow.store.snapshot()
        replay_files = {}
        live_files = {}
        for tid, entrants in teams.items():
            bracket = before["brackets"][tid]
            self.assertIn(bracket["champion"], entrants)
            pairing, = bracket["rounds"][0]["matches"]
            series = before["series"][pairing["series_id"]]
            self.assertEqual({series["submission_a"], series["submission_b"]}, {f"{team}-v1" for team in entrants})
            self.assertEqual(series["games"][0]["map"], main_maps[tid])
            for team in entrants:
                self.assertEqual({n["tournament_id"] for n in self.feed(team)}, {tid})
                self.assertEqual(self.kinds(team).count("match_result"), 1)
            replay_files[tid] = {p: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in (self.dir / "replays" / tid).glob("*.bc26")}
            live_files[tid] = {self.dir / "live" / (game["match_id"] + ".json") for game in series["games"]}
            self.assertTrue(replay_files[tid])
            self.assertTrue(all(p.is_file() for p in live_files[tid]))
        self.assertEqual(run("worker"), {"ran": 0, "dead": 0})
        run("maintenance")
        self.assertEqual(self.flow.store.snapshot(), before)
        self.assertTrue(T.archive(self.treg, ADMIN, "t1", self.runtime.vault, confirm=True)["replays_deleted"])
        run("maintenance")
        self.assertFalse((self.dir / "replays" / "t1").exists())
        self.assertTrue(all(not p.exists() for p in live_files["t1"]))
        retained = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in replay_files["t2"]}
        self.assertEqual(retained, replay_files["t2"])
        self.assertTrue(all(p.is_file() for p in live_files["t2"]))
        self.assertEqual(self.flow.store.snapshot(), before)
