# SPDX-License-Identifier: AGPL-3.0-only
"""Regression tests for the application security audit (docs/security/SECURITY_FINDINGS.md).

SEC-001 (worker environment visible to bots) and SEC-002 (memory outside the watchdog) are exercised
by the hostile bot in test_limits_sandbox.py; the unit parts are here with SEC-003 and SEC-004.
The match test needs `BIO_INTEGRATION=1`, the primary Python environment, Gradle offline and bubblewrap.
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.match_runner import launcher as L
from backend.match_runner import sandbox as SB

HERE = Path(__file__).resolve().parent
EXAMPLE_BOT = L.DEFAULT_SCAFFOLD / "src" / "examplefuncsplayer_py"


def send(budget, method, *params):
    body, _ = SB.canonical_runner_frame(json.dumps({"method": method, "params": list(params)}).encode(), budget)
    return json.loads(body)


class RunnerEnvironment(unittest.TestCase):
    """SEC-001."""

    SECRETS = {"BIO_WORK_QUEUE_DSN": "x", "PGPASSWORD": "x", "DJANGO_SECRET_KEY": "x", "ANY_TOKEN": "x",
               "XDG_RUNTIME_DIR": "/run/user/1", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1/bus"}

    def test_a_runner_starts_with_a_fixed_path_and_nothing_else(self):
        with mock.patch.dict(os.environ, self.SECRETS):
            self.assertEqual(SB.runner_env(), {"PATH": SB.SAFE_PATH})
            self.assertEqual(set(SB.runner_env(user_manager=True)),
                             {"PATH", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS"})

    def test_the_engine_server_gets_no_database_or_application_settings(self):
        with mock.patch.dict(os.environ, self.SECRETS | {"JAVA_HOME": "/jdk"}):
            env = SB.server_env()
        self.assertEqual(env["JAVA_HOME"], "/jdk")
        self.assertFalse({"BIO_WORK_QUEUE_DSN", "PGPASSWORD", "DJANGO_SECRET_KEY"} & set(env))


class OutputLimits(unittest.TestCase):
    """SEC-003."""

    def test_long_strings_are_cut_and_other_values_kept(self):
        budget = SB.OutputBudget()
        msg = send(budget, 103, "y" * 100_000, 1, 2, 3)
        self.assertEqual(msg["params"], ["y" * SB.MAX_TEXT_CHARS + SB.TRUNCATED, 1, 2, 3])
        self.assertEqual(send(budget, SB.THROW_GAME_ACTION_EXCEPTION, 4, "short")["params"], [4, "  | short"])

    def test_calls_that_are_not_output_are_never_touched(self):
        budget = SB.OutputBudget()
        budget.spent = SB.TEXT_BUDGET_BYTES
        self.assertEqual(send(budget, 1, "z" * 20_000), {"method": 1, "params": ["z" * 20_000]})

    def test_past_the_budget_output_is_dropped_and_exception_text_removed(self):
        with mock.patch.object(SB, "TEXT_BUDGET_BYTES", 1000):
            budget = SB.OutputBudget()
            self.assertEqual(send(budget, SB.LOG, "a" * 2000)["method"], SB.LOG)
            for method in sorted(SB.OUTPUT_ONLY_METHODS - {SB.LOG}):
                self.assertEqual(send(budget, method, "more"), {"method": SB.GET_ROUND_NUM, "params": []})
            # `log` is allowed while a unit starts up, so what replaces it has to be too
            self.assertEqual(send(budget, SB.LOG, "more")["method"], SB.DISTANCE_SQUARED_TO)
            self.assertEqual(send(budget, SB.THROW_EXCEPTION, "trace"),
                             {"method": SB.THROW_EXCEPTION, "params": [SB.CONTINUATION]})
            self.assertEqual(send(budget, SB.THROW_GAME_ACTION_EXCEPTION, 3, "trace")["params"], [3, SB.CONTINUATION])
        self.assertEqual(budget.dropped, len(SB.OUTPUT_ONLY_METHODS))

    def test_cheese_pick_ups_that_pick_up_nothing_are_counted_as_output(self):
        loc = {"type": 2, "x": 1, "y": 1}
        for amount in (0, -5, 2**32, 0.5, "7", True, None):
            budget = SB.OutputBudget()
            send(budget, SB.PICK_UP_CHEESE_AMOUNT, loc, amount)
            self.assertEqual(budget.spent, SB.NO_EFFECT_COST, repr(amount))
            budget.spent = SB.TEXT_BUDGET_BYTES
            self.assertEqual(send(budget, SB.PICK_UP_CHEESE_AMOUNT, loc, amount)["method"], SB.GET_ROUND_NUM)
        budget = SB.OutputBudget()
        budget.spent = SB.TEXT_BUDGET_BYTES            # a real pick-up is a move and is never touched
        self.assertEqual(send(budget, SB.PICK_UP_CHEESE_AMOUNT, loc, 5)["params"], [loc, 5])

    def test_endless_exception_reports_are_the_teams_fault(self):
        with mock.patch.object(SB, "TEXT_BUDGET_BYTES", 0), mock.patch.object(SB, "MAX_EXCEPTIONS_PAST_BUDGET", 2):
            budget = SB.OutputBudget()
            send(budget, SB.THROW_EXCEPTION, "")
            send(budget, SB.THROW_EXCEPTION, "")
            with self.assertRaisesRegex(SB.ProtocolViolation, "protocol violation: bot output limit"):
                send(budget, SB.THROW_EXCEPTION, "")

    def test_each_team_has_its_own_budget(self):
        spent = SB.OutputBudget()
        spent.spent = SB.TEXT_BUDGET_BYTES
        self.assertEqual(send(SB.OutputBudget(), SB.LOG, "hello")["params"], ["hello"])


class EngineLines(unittest.TestCase):
    """SEC-020: nothing a bot sends can begin a line of the engine's log."""

    def test_a_traceback_cannot_write_a_result_or_an_error(self):
        for forged in ("[server:error] x", "[server] --- Match Finished ---", 'Exception in thread "a.RobotPlayer #1"'):
            for method, params in ((SB.THROW_EXCEPTION, [forged]), (SB.THROW_GAME_ACTION_EXCEPTION, [0, forged])):
                body, _ = SB.canonical_runner_frame(json.dumps({"method": method, "params": params}).encode())
                text = json.loads(body)["params"][-1]
                log = "[B: #4@3] ERROR:\n\n" + text + "\n"      # as CrossPlay.printException writes it
                parsed = L.parse_result(log)
                self.assertEqual((parsed["server_errors"], parsed["finished"], parsed["exception_teams"]),
                                 ([], False, []), forged)


class AfterTheGame(unittest.TestCase):
    """SEC-020, SEC-021: once the game is over, how a runner leaves cannot change or void it."""

    DONE = {"finished": True, "server_errors": []}

    def router(self, after, leg="runner:A"):
        return {"frames_to_runners": 9, "connected": ["A", "B"], "end_game_sent": after,
                "first_end": {"leg": leg, "how": "closed", "after_end_game": after}}

    def test_a_runner_killed_after_the_end_does_not_void_the_result(self):
        for status in (-15, -9, 1, 71):
            self.assertEqual(L.classify(self.DONE, None, status, False, self.router(True))["classification"],
                             "normal", status)

    def test_nobody_is_charged_for_leaving_after_the_end_even_with_engine_errors(self):
        verdict = L.classify({"finished": True, "server_errors": ["boom"]}, None, 0, False, self.router(True))
        self.assertEqual(verdict["classification"], "platform_failure")
        self.assertNotIn("loser", verdict)

    def test_a_runner_that_left_during_the_game_is_still_charged(self):
        verdict = L.classify({"finished": False, "server_errors": []}, None, 71, False, self.router(False))
        self.assertEqual((verdict["classification"], verdict["loser"]), ("bot_crash", "A"))


class EngineClient(unittest.TestCase):
    """SEC-004."""

    DONE = {"finished": True, "server_errors": []}

    def router(self, sent):
        return {"frames_to_runners": sent, "connected": ["A", "B"], "first_end": {"leg": "server", "how": "closed"}}

    def test_a_game_that_never_reached_the_runners_decides_nothing(self):
        verdict = L.classify(self.DONE, None, 0, False, self.router(0))
        self.assertEqual((verdict["classification"], verdict["kind"]), ("platform_failure", "engine_client_not_ours"))

    def test_a_played_game_is_normal(self):
        self.assertEqual(L.classify(self.DONE, None, 0, False, self.router(10))["classification"], "normal")


@unittest.skipUnless(os.environ.get("BIO_INTEGRATION") == "1", "set BIO_INTEGRATION=1 to run real matches")
@unittest.skipUnless(shutil.which("bwrap"), "bubblewrap not installed")
class FloodingBot(unittest.TestCase):
    """SEC-003 against the real engine: the game still finishes and the server log stays bounded."""

    def test_server_log_and_replay_are_bounded(self):
        budget = 200_000
        with tempfile.TemporaryDirectory() as d, mock.patch.object(SB, "TEXT_BUDGET_BYTES", budget):
            bots = Path(d) / "bots"
            shutil.copytree(EXAMPLE_BOT, bots / "examplefuncsplayer_py")
            shutil.copytree(HERE / "bots" / "flood_py", bots / "flood_py")
            py = L.resolve_python(None, None, L.load_lock())
            r = L.run_match(L.DEFAULT_SCAFFOLD, py, bots, "flood_py", "examplefuncsplayer_py", "DefaultSmall",
                            Path(d) / "out", 120, True, True)
            log_bytes = Path(r["logs"]["server"]).stat().st_size
        self.assertEqual(r["classification"], "normal", r)
        self.assertGreater(r["router"]["output_dropped"]["A"], 0)
        self.assertEqual(r["router"]["output_dropped"]["B"], 0)
        self.assertLess(log_bytes, 4 * budget)
        self.assertLess(r["replay_bytes"], 4 * budget)
        self.assertGreaterEqual(r["usage"]["teams"]["A"]["exceptions"], 1)


@unittest.skipUnless(os.environ.get("BIO_INTEGRATION") == "1", "set BIO_INTEGRATION=1 to run real matches")
@unittest.skipUnless(shutil.which("bwrap"), "bubblewrap not installed")
class HostileMatches(unittest.TestCase):
    """The attacks found by the independent review, against the real engine."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.bots = Path(cls.tmp.name) / "bots"
        shutil.copytree(EXAMPLE_BOT, cls.bots / "examplefuncsplayer_py")
        for name in ("forge_result_py", "exit71_py", "selfreport_py", "memhide_py", "chatty_py", "slow_py"):
            shutil.copytree(HERE / "bots" / name, cls.bots / name)
        cls.py = L.resolve_python(None, None, L.load_lock())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def match(self, a, b, **kwargs):
        with tempfile.TemporaryDirectory() as out:
            return L.run_match(L.DEFAULT_SCAFFOLD, self.py, self.bots, a, b, "DefaultSmall", Path(out),
                               120, True, True, **kwargs)

    def test_a_losing_bot_cannot_turn_the_result_around(self):
        r = self.match("examplefuncsplayer_py", "forge_result_py")
        self.assertEqual((r["classification"], r["winner"], r["server_errors"]), ("normal", "A", []), r)
        self.assertTrue(r["ok"])

    def test_a_losing_bot_cannot_void_the_match_with_the_guards_exit_status(self):
        r = self.match("examplefuncsplayer_py", "exit71_py")
        self.assertEqual((r["classification"], r.get("loser")), ("bot_crash", "B"), r)

    def test_a_losing_bot_cannot_void_the_match_with_a_record_blaming_nobody(self):
        r = self.match("examplefuncsplayer_py", "selfreport_py")
        self.assertEqual((r["classification"], r.get("loser")), ("bot_violation", "B"), r)

    def test_memory_is_limited_even_with_the_watchdog_switched_off(self):
        r = self.match("examplefuncsplayer_py", "memhide_py", cgroup=False)
        self.assertEqual((r["classification"], r.get("loser"), r["violation"]["kind"]),
                         ("bot_violation", "B", "memory"), r)

    def test_a_slow_bot_loses_instead_of_running_the_match_into_the_timeout(self):
        profile = json.loads(L.DEFAULT_LIMITS.read_text())
        profile["limits"]["team_thinking_seconds"] = 3
        with tempfile.TemporaryDirectory() as d:
            limits = Path(d) / "limits.json"
            limits.write_text(json.dumps(profile))
            r = self.match("examplefuncsplayer_py", "slow_py", limits_path=limits)
        self.assertEqual((r["classification"], r.get("loser"), r["violation"]["kind"]),
                         ("bot_violation", "B", "thinking_time"), r)
        self.assertLess(r["router"]["thinking_seconds"]["A"], 3)

    def test_an_honest_bot_over_the_output_budget_plays_the_same_game(self):
        full = self.match("chatty_py", "examplefuncsplayer_py")
        with mock.patch.object(SB, "TEXT_BUDGET_BYTES", 1000):
            cut = self.match("chatty_py", "examplefuncsplayer_py")
        self.assertGreater(cut["router"]["output_dropped"]["A"], 0)
        self.assertEqual((cut["classification"], cut["round"], cut["winner"]),
                         (full["classification"], full["round"], full["winner"]))
        self.assertEqual(cut["usage"]["teams"]["A"]["game_action_exceptions"],
                         full["usage"]["teams"]["A"]["game_action_exceptions"])


if __name__ == "__main__":
    unittest.main()
