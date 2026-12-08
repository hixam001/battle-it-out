# SPDX-License-Identifier: AGPL-3.0-only
"""The measurement report, with the engine replaced by recorded outcomes."""
import unittest
from pathlib import Path
from unittest import mock

from backend.match_runner import launcher as L
from backend.match_runner import measure_resources as M


def played(outcome, seconds):
    return {"outcome": outcome, "classification": "normal", "python": "3.15.2", "round": 1, "seconds": seconds,
            "usage": {}, "cgroup": False}


class Report(unittest.TestCase):
    def test_throughput_counts_the_time_of_unfinished_games(self):
        results = [played("completed", 10), played("platform_failure", 50),
                   played("completed", 5), played("completed", 5)]
        with mock.patch.object(L, "run_match", side_effect=results):
            report = M.measure(Path("python"), 2, "DefaultSmall")
        self.assertEqual(report["concurrent_matches"], 1)
        self.assertEqual([(case["completed"], case["completed_matches_per_hour"], case["median_completed_seconds"])
                          for case in report["cases"].values()], [(1, 60, 10), (2, 720, 5)])


if __name__ == "__main__":
    unittest.main()
