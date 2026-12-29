# SPDX-License-Identifier: AGPL-3.0-only
"""SEC-023 and SEC-035: a bot can neither void a match it is losing nor have its opponent charged.

The match tests need `BIO_INTEGRATION=1`, the primary Python environment, Gradle offline and bubblewrap.
"""
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from backend.match_runner import launcher as L
from backend.match_runner.tests.test_security_review import END_TURN, EXAMPLE_BOT, HERE, RouterCase, frame, read_frame

TEAM = {"turns": 3, "inits": 1, "exceptions": 0, "game_action_exceptions": 0, "max_turn_seconds": 0.1,
        "total_turn_seconds": 0.2, "max_init_seconds": 0.01}
USAGE = {"peak_rss_mib": 22.5, "peak_vm_mib": 300.0, "peak_threads": 4, "cpu_seconds": 1.5, "wall_seconds": 9.0,
         "teams": {"A": TEAM}}
RESIGN = {"method": 99, "params": []}


class GuardRecords(unittest.TestCase):
    """The records come from a log the bot can write to."""

    def test_a_real_record_is_kept(self):
        self.assertEqual(L.clean_usage(USAGE, "A"), USAGE)
        merged = L.merge_usage({"A": USAGE, "B": None})
        self.assertEqual((merged["peak_rss_mib"], merged["teams"]), (22.5, {"A": TEAM}))

    def test_an_unusable_usage_record_is_left_out_and_the_other_teams_is_kept(self):
        nan, inf = float("nan"), float("inf")
        for bad in ({}, {"a": 1}, [], "x", 5, *({**USAGE, "peak_rss_mib": v} for v in (None, "1", nan, inf, -1, 10**400, [1], True))):
            merged = L.merge_usage({"A": USAGE, "B": bad})
            self.assertEqual((merged["peak_rss_mib"], set(merged["processes"])), (22.5, {"A"}), repr(bad)[:60])
            self.assertIsNone(L.merge_usage({"A": None, "B": bad}))

    def test_unusable_team_numbers_are_left_out(self):
        for teams in (None, [], {"A": []}, {"A": {**TEAM, "turns": "9"}}, {"A": {**TEAM, "turns": float("nan")}}, {"B": TEAM}):
            self.assertEqual(L.clean_usage({**USAGE, "teams": teams}, "A")["teams"], {}, repr(teams)[:60])

    def test_only_the_guards_fields_survive(self):
        self.assertEqual(L.clean_usage({**USAGE, "note": "\ud800\x00"}, "A"), USAGE)
        v = L.clean_violation({"team": "A", "kind": "memory\x00", "unit": "\ud800", "measured": float("nan"), "limit": 512,
                               "round": "7", "robot_id": 3, "note": "x", "usage": {}}, "B")
        self.assertEqual(v, {"team": "B", "kind": "unspecified", "measured": None, "limit": 512, "unit": None,
                             "round": None, "robot_id": 3, "claimed_team": "A"})

    def test_a_deeply_nested_record_is_ignored(self):
        text = 'BIO-GUARD-USAGE {"a":' + "[" * 200_000 + "]" * 200_000 + "}\n"
        self.assertEqual(L.parse_guard_records(text), {})


class LockStep(RouterCase):
    """The engine reads one frame at a time, so a frame sent early would be read as the next robot's own."""

    def turn(self, robot, sock):
        self.engine.sendall(frame({"type": "start_turn", "id": robot, "round": 1}))
        read_frame(sock)

    def spawn(self, robot, team, sock):
        self.engine.sendall(frame({"type": "spawn_bot", "id": robot, "team": team}))
        read_frame(sock)
        sock.sendall(frame(None))
        read_frame(self.engine)
        sock.sendall(frame(END_TURN))
        read_frame(self.engine)
        self.engine.sendall(frame(None))
        read_frame(sock)

    def assert_refused(self, team):
        end = self.wait_end()
        self.assertEqual(end["leg"], f"runner:{team}")
        self.assertIn("before the engine asked", end["how"])

    def test_a_call_queued_behind_the_end_of_the_turn_is_refused(self):
        self.start()
        self.turn(1, self.a)
        self.a.sendall(frame(END_TURN) + frame(RESIGN))
        self.assert_refused("A")

    def test_a_call_after_the_engine_confirmed_the_end_of_the_turn_is_refused(self):
        self.start()
        self.turn(1, self.a)
        self.a.sendall(frame(END_TURN))
        read_frame(self.engine)
        self.engine.sendall(frame(None))
        read_frame(self.a)
        self.a.sendall(frame(RESIGN))
        self.assert_refused("A")

    def test_a_second_call_before_the_answer_is_refused(self):
        self.start()
        self.turn(1, self.a)
        self.a.sendall(frame({"method": 13, "params": []}) + frame(RESIGN))
        self.assert_refused("A")

    def test_an_empty_answer_to_an_ordinary_call_does_not_end_the_turn(self):
        self.start()
        self.turn(1, self.a)
        for _ in range(3):
            self.a.sendall(frame({"method": 10, "params": ["hi"]}))
            read_frame(self.engine)
            self.engine.sendall(frame(None))
            read_frame(self.a)
        self.a.sendall(frame(END_TURN))
        self.assertEqual(read_frame(self.engine), END_TURN)
        self.assertIsNone(self.router.stats["first_end"])

    def test_the_idle_team_is_not_timed_during_a_long_turn_of_the_other(self):
        self.start(deadline=0.6)
        self.spawn(1, 0, self.a)
        self.spawn(2, 1, self.b)
        self.turn(2, self.b)
        for _ in range(5):                  # team B answers in time, but its turn lasts longer than the deadline
            time.sleep(0.25)
            self.b.sendall(frame({"method": 13, "params": []}))
            read_frame(self.engine)
            self.engine.sendall(frame(1))
            read_frame(self.b)
        self.assertIsNone(self.router.stats["first_end"])
        self.assertLess(self.router.stats["thinking_seconds"]["A"], 0.3)

    def test_silence_in_the_start_up_code_is_timed(self):
        self.start(deadline=0.5)
        self.engine.sendall(frame({"type": "spawn_bot", "id": 1, "team": 1}))
        read_frame(self.b)
        self.b.sendall(frame(None))         # answers the notice, then never finishes starting up
        end = self.wait_end()
        self.assertEqual((end["leg"], end["how"][:8]), ("runner:B", "deadline"))


@unittest.skipUnless(os.environ.get("BIO_INTEGRATION") == "1", "set BIO_INTEGRATION=1 to run real matches")
@unittest.skipUnless(shutil.which("bwrap"), "bubblewrap not installed")
class LosingBots(unittest.TestCase):
    """Real sandboxed matches. The hostile bot plays in both slots."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.bots = Path(cls.tmp.name) / "bots"
        shutil.copytree(EXAMPLE_BOT, cls.bots / "examplefuncsplayer_py")
        for name in ("badusage_py", "pipeline_py", "lateclose_py", "leave_py", "stall_py", "initfreeze_py"):
            shutil.copytree(HERE / "bots" / name, cls.bots / name)
        cls.py = L.resolve_python(None, None, L.load_lock())

    def matches(self, bot):
        for side, teams in (("A", (bot, "examplefuncsplayer_py")), ("B", ("examplefuncsplayer_py", bot))):
            with self.subTest(side=side), tempfile.TemporaryDirectory() as out:
                r = L.run_match(L.DEFAULT_SCAFFOLD, self.py, self.bots, *teams, "DefaultSmall", Path(out), 60, True, True)
                json.dumps(r, allow_nan=False)
                yield side, r

    def assert_loses(self, bot, *expected):
        for side, r in self.matches(bot):
            self.assertEqual((r["classification"], r.get("kind"), r.get("loser")), (*expected, side), r)

    def test_a_broken_usage_record_does_not_void_the_match(self):
        self.assert_loses("badusage_py", "bot_crash", "runner_ended_connection")

    def test_a_queued_call_is_charged_to_its_sender(self):
        self.assert_loses("pipeline_py", "bot_crash", "protocol_violation")

    def test_a_bad_call_only_ends_the_senders_robot(self):
        for side, r in self.matches("lateclose_py"):
            self.assertEqual((r["classification"], r["winner"]), ("normal", "B" if side == "A" else "A"), r)
            self.assertEqual(r["exception_teams"], ["lateclose_py"])

    def test_leaving_during_the_opponents_turn_does_not_void_the_match(self):
        self.assert_loses("leave_py", "bot_crash", "runner_ended_connection")

    def test_a_long_turn_is_not_charged_to_the_idle_opponent(self):
        self.assert_loses("stall_py", "bot_crash", "runner_unresponsive")

    def test_freezing_in_the_start_up_code_does_not_force_a_timeout(self):
        self.assert_loses("initfreeze_py", "bot_crash", "runner_unresponsive")


if __name__ == "__main__":
    unittest.main()
