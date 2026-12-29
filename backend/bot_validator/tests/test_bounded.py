# SPDX-License-Identifier: AGPL-3.0-only
"""The source check in its own process, with limits (SEC-025).

    python3 -m unittest backend.bot_validator.tests.test_bounded -v
"""
import json
import signal
import subprocess
import unittest
from unittest import mock

from backend.bot_validator import bounded as B
from backend.bot_validator import validator as V
from backend.submission_bundle import bundle as BU

TURN = "def turn():\n    pass\n"
SIZE = 256 * 1024       # the largest upload


def nested_finally(depth):
    """A few hundred bytes that compile to code twice as large with every level."""
    return ("def turn():\n" + "".join(f"{' ' * n}try: pass\n{' ' * n}finally:\n" for n in range(1, depth + 1))
            + " " * (depth + 1) + "pass\n")


def item(source, **kw):
    return {"source": source, "policy": None, "require_entry_point": True, **kw}


class Bounded(unittest.TestCase):
    def test_it_answers_exactly_like_the_check_in_this_process(self):
        for source in (TURN, "x = 1\n", "import os\n" + TURN, "def turn(:\n", TURN + "open\n", "\0", TURN + "# \u00e9 \U0001f916\n"):
            with self.subTest(source=source):
                self.assertEqual(B.validate_source(source), V.validate_source(source))

    def test_policy_and_entry_point_are_passed_on(self):
        policy = {**V.load_policy(), "allowed_imports": ["helper"]}
        module, bot = B.check_sources([item("import helper\n", policy=policy, require_entry_point=False),
                                       item("import helper\n", policy=policy)])
        self.assertEqual((module["ok"], module["imports"]), (True, ["helper"]))
        self.assertEqual([e["code"] for e in bot["errors"]], ["E-NO-TURN"])

    def test_a_small_source_that_explodes_is_refused_within_the_memory_limit(self):
        result = B.validate_source(nested_finally(19))
        self.assertFalse(result["ok"])
        self.assertIn(result["errors"][0]["code"], ("E-SYNTAX", "E-COMPLEX"))

    def test_the_largest_ordinary_sources_still_pass(self):
        for unit in ("x = 1\n", "x\n", "x = [1, 2, 3]\n", "def f(): pass\n"):
            with self.subTest(unit=unit):
                start = "x = 1\n" + TURN
                result = B.validate_source(start + unit * ((SIZE - len(start)) // len(unit)))
                self.assertTrue(result["ok"], result["errors"][:1])

    def test_a_file_full_of_mistakes_gives_a_short_report(self):
        result = B.validate_source(TURN + "nope\n" * 50_000 + "import os\n" * 1000)
        self.assertEqual(len(result["errors"]), V.MAX_FINDINGS)

    def test_a_child_that_dies_on_a_source_refuses_it_and_keeps_the_earlier_results(self):
        good = B.validate_source(TURN)
        out = b"ready\n" + json.dumps(good).encode() + b"\n" + b'{"ok": tr'
        with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], -signal.SIGSEGV, out)):
            first, second, third = B.check_sources([item(TURN)] * 3)
        self.assertEqual(first, good)
        self.assertEqual([second["errors"][0]["code"], third["errors"][0]["code"]], ["E-COMPLEX"] * 2)

    def test_a_check_that_could_not_run_blames_nobody(self):
        done = subprocess.CompletedProcess
        for how in ({"side_effect": subprocess.TimeoutExpired("x", 1)}, {"side_effect": OSError(12, "no memory")},
                    {"return_value": done([], 1, b"")}, {"return_value": done([], -signal.SIGKILL, b"ready\n")}):
            with self.subTest(how=how), mock.patch.object(subprocess, "run", **how), self.assertRaises(B.Unavailable):
                B.validate_source(TURN)

    def test_only_a_few_checks_run_at_once(self):
        with mock.patch.object(B, "WAIT_SECONDS", 0.05):
            for _ in range(B.AT_ONCE):
                self.assertTrue(B._slots.acquire(timeout=1))
                self.addCleanup(B._slots.release)
            with self.assertRaises(B.Unavailable):
                B.validate_source(TURN)

    def test_a_bundle_goes_through_the_limits_too(self):
        manifest = b'{"schema":1,"dependencies":{},"files":["bot.py","helper.py"]}'
        files = {"bot.py": TURN.encode(), "helper.py": nested_finally(19).encode(), BU.MANIFEST: manifest}
        with self.assertRaisesRegex(BU.Invalid, "^helper.py: "):
            BU.validate(files)


if __name__ == "__main__":
    unittest.main()
