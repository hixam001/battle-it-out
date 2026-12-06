# SPDX-License-Identifier: AGPL-3.0-only
"""Backup expiry removes only complete snapshots and resumes interrupted cleanup."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from backend.services import backup, backup_retention as retention


class BackupRetention(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "backups"
        self.root.mkdir(mode=0o700)
        self.cutoff = time.time_ns() - retention.RETENTION_NS

    def capture(self, name, *, completed_at):
        directory = self.root / name
        directory.mkdir()
        for artifact in (*backup.BACKUP_FILES, backup.MANIFEST):
            (directory / artifact).write_bytes(b"backup fixture")
        os.utime(directory / backup.MANIFEST, ns=(completed_at, completed_at))
        return directory

    def expire(self, *, dry_run=False):
        return retention.expire_backups(self.root, dry_run=dry_run, now_ns=self.cutoff + retention.RETENTION_NS)

    def test_exact_cutoff_and_dry_run(self):
        boundary = self.capture("at-cutoff", completed_at=self.cutoff)
        older = self.capture("old", completed_at=self.cutoff - 1)
        fresh = self.capture("fresh", completed_at=self.cutoff + 1)

        self.assertEqual(self.expire(dry_run=True), 2)
        self.assertEqual(set(self.root.iterdir()), {boundary, older, fresh})
        self.assertEqual(self.expire(), 2)
        self.assertEqual(list(self.root.iterdir()), [fresh])
        self.assertEqual(self.expire(), 0)

    def test_skips_incomplete_directories_and_links(self):
        unfinished = self.capture("unfinished", completed_at=self.cutoff)
        (unfinished / backup.MANIFEST).unlink()
        extra = self.capture("has-extra", completed_at=self.cutoff)
        (extra / "notes").touch()
        unrelated = self.root / "unrelated"
        unrelated.write_text("keep")

        outside = self.capture("outside", completed_at=self.cutoff)
        outside = outside.rename(self.root.parent / "outside")
        linked = self.root / "linked"
        linked.symlink_to(outside, target_is_directory=True)
        linked_artifact = self.capture("linked-artifact", completed_at=self.cutoff)
        (linked_artifact / backup.DATABASE_DUMP).unlink()
        (linked_artifact / backup.DATABASE_DUMP).symlink_to(outside / backup.DATABASE_DUMP)
        pending_capture = self.capture(".partial-capture", completed_at=self.cutoff)

        self.assertEqual(self.expire(), 0)
        self.assertEqual(set(self.root.iterdir()), {unfinished, extra, unrelated, linked, linked_artifact, pending_capture})
        self.assertTrue((outside / backup.DATABASE_DUMP).is_file())

    def test_recovers_after_an_interrupted_removal(self):
        backup_path = self.capture("expired", completed_at=self.cutoff)
        unlink = os.unlink

        def interrupted(name, *, dir_fd):
            if name == backup.SERVICE_ARCHIVE:
                raise OSError("fixture interruption")
            unlink(name, dir_fd=dir_fd)

        with mock.patch.object(retention.os, "unlink", side_effect=interrupted):
            with self.assertRaisesRegex(OSError, "fixture interruption"):
                self.expire()
        self.assertFalse(backup_path.exists())
        retiring = self.root / retention.RETIRING
        self.assertTrue((retiring / backup.SERVICE_ARCHIVE).is_file())
        self.assertTrue((retiring / backup.MANIFEST).is_file())
        self.assertFalse((retiring / backup.DATABASE_DUMP).exists())
        self.assertEqual(self.expire(dry_run=True), 1)
        self.assertTrue(retiring.is_dir())

        self.assertEqual(self.expire(), 1)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_refuses_nonprivate_root_and_unexpected_retiring_contents(self):
        self.root.chmod(0o755)
        with self.assertRaisesRegex(backup.BackupError, "must be private"):
            self.expire()
        self.root.chmod(0o700)
        retiring = self.root / retention.RETIRING
        retiring.mkdir()
        (retiring / "unexpected").touch()
        expired = self.capture("expired", completed_at=self.cutoff)
        with self.assertRaisesRegex(backup.BackupError, "unexpected entries"):
            self.expire()
        self.assertTrue(expired.is_dir())
        self.assertTrue((retiring / "unexpected").is_file())

    def test_interrupted_directory_still_requires_an_expired_manifest(self):
        retiring = self.capture(retention.RETIRING, completed_at=self.cutoff + 1)
        with self.assertRaisesRegex(backup.BackupError, "must contain an expired manifest"):
            self.expire()
        (retiring / backup.MANIFEST).unlink()
        with self.assertRaisesRegex(backup.BackupError, "must contain an expired manifest"):
            self.expire()
        self.assertTrue((retiring / backup.DATABASE_DUMP).is_file())

        for name in backup.BACKUP_FILES:
            (retiring / name).unlink()
        self.assertEqual(self.expire(), 1)
        self.assertFalse(retiring.exists())
