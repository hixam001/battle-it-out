# SPDX-License-Identifier: AGPL-3.0-only
"""The restore preflight requires both intact and readable backup files."""
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.services import backup


class VerifyBackup(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.files = [self.directory / name for name in backup.BACKUP_FILES]
        for path in self.files:
            path.write_bytes(b"fixture contents")
        self.manifest = self.directory / "SHA256SUMS"
        self.lines = [f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in self.files]
        self.manifest.write_text("".join(self.lines), encoding="ascii")

    def test_verifies_both_artifacts_without_opening_a_database(self):
        with mock.patch.object(backup.subprocess, "run") as run:
            backup.verify_backup(self.directory)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[0].args[0], ["pg_restore", "--exit-on-error", "--file=-", str(self.files[0])])
        self.assertEqual(run.call_args_list[1].args[0], ["tar", "--list", "--file", str(self.files[1])])

    def test_manifest_requires_one_digest_per_expected_file(self):
        for manifest in (self.lines[0], self.lines[0] * 2, "".join(self.lines).replace("web.pgdump", "other.pgdump")):
            with self.subTest(manifest=manifest), mock.patch.object(backup.subprocess, "run") as run:
                self.manifest.write_text(manifest, encoding="ascii")
                with self.assertRaisesRegex(backup.BackupError, "list both backup files exactly once"):
                    backup.verify_backup(self.directory)
                run.assert_not_called()

    def test_missing_or_changed_artifact_prevents_archive_readers(self):
        path = self.files[1]
        with mock.patch.object(backup.subprocess, "run") as run:
            path.unlink()
            with self.assertRaisesRegex(backup.BackupError, "Cannot read service-state.tar"):
                backup.verify_backup(self.directory)
            path.write_bytes(b"changed fixture")
            with self.assertRaisesRegex(backup.BackupError, "Checksum mismatch for service-state.tar"):
                backup.verify_backup(self.directory)
            run.assert_not_called()

    def test_valid_digest_does_not_override_a_failed_archive_read(self):
        with mock.patch.object(backup.subprocess, "run", side_effect=[None, subprocess.CalledProcessError(2, "tar")]):
            with self.assertRaisesRegex(backup.BackupError, "Cannot read service-state.tar with tar"):
                backup.verify_backup(self.directory)
