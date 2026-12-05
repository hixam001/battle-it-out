# SPDX-License-Identifier: AGPL-3.0-only
"""Optional replay counters must fail closed without affecting the game result."""
import gzip
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.match_runner import replay_totals as R


class ReplayTotals(unittest.TestCase):
    def test_missing_or_damaged_files_have_no_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'game.bc26'
            options = {'engine_version': '1.2.6', 'round_number': 12, 'winner': 'A'}
            self.assertIsNone(R.read_final_team_totals(path, **options))
            for contents in (b'not gzip', gzip.compress(b'not a replay'), gzip.compress(b'partial')[:-2]):
                with self.subTest(contents=contents):
                    path.write_bytes(contents)
                    self.assertIsNone(R.read_final_team_totals(path, **options))

    def test_decoding_stops_at_the_uncompressed_size_cap(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'game.bc26'
            path.write_bytes(gzip.compress(b' ' * 256))
            with patch.object(R, 'MAX_REPLAY_BYTES', 128), patch.object(R, '_read') as parse:
                self.assertIsNone(R.read_final_team_totals(path, engine_version='1.2.6', round_number=12, winner='A'))
                parse.assert_not_called()
