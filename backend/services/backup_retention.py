# SPDX-License-Identifier: AGPL-3.0-only
"""Expire complete PostgreSQL and service-state backups after 30 days."""
from __future__ import annotations

import argparse
import fcntl
import os
import stat
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from .backup import BACKUP_FILES, MANIFEST, BackupError

RETENTION_NS = 30 * 24 * 60 * 60 * 1_000_000_000
ARTIFACTS = frozenset((*BACKUP_FILES, MANIFEST))
RETIRING = ".retiring-backup"


@contextmanager
def open_directory(path: Path | str, *, parent: int | None = None):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def is_regular_file(directory: int, name: str) -> bool:
    return stat.S_ISREG(os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode)


def completed_at(directory: int) -> int | None:
    if set(os.listdir(directory)) != ARTIFACTS:
        return None
    manifest = os.stat(MANIFEST, dir_fd=directory, follow_symlinks=False)
    if stat.S_ISREG(manifest.st_mode) and all(is_regular_file(directory, name) for name in BACKUP_FILES):
        return manifest.st_mtime_ns
    return None


def remove_retiring_backup(root: int, *, cutoff: int, dry_run: bool) -> None:
    with open_directory(RETIRING, parent=root) as directory:
        remaining = set(os.listdir(directory))
        if remaining - ARTIFACTS or not all(is_regular_file(directory, name) for name in remaining):
            raise BackupError("The interrupted backup expiry directory contains unexpected entries.")
        if remaining and (MANIFEST not in remaining or
                          os.stat(MANIFEST, dir_fd=directory, follow_symlinks=False).st_mtime_ns > cutoff):
            raise BackupError("The interrupted backup expiry directory must contain an expired manifest.")
        if dry_run:
            return
        for name in BACKUP_FILES:
            if name in remaining:
                os.unlink(name, dir_fd=directory)
        if MANIFEST in remaining:
            # Persist artifact removal before discarding the completion time.
            os.fsync(directory)
            os.unlink(MANIFEST, dir_fd=directory)
    os.rmdir(RETIRING, dir_fd=root)
    os.fsync(root)


def expire_backups(root: Path, *, dry_run: bool = False, now_ns: int | None = None) -> int:
    """Retire complete backup directories and finish any interrupted expiry."""
    with open_directory(root) as directory:
        info = os.fstat(directory)
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise BackupError("The backup root must be private and owned by the current user.")
        fcntl.flock(directory, fcntl.LOCK_SH if dry_run else fcntl.LOCK_EX)
        cutoff = (time.time_ns() if now_ns is None else now_ns) - RETENTION_NS
        entries = os.listdir(directory)
        expired = 0
        if RETIRING in entries:
            remove_retiring_backup(directory, cutoff=cutoff, dry_run=dry_run)
            expired += 1

        for name in sorted(entries):
            if name.startswith(".") or not stat.S_ISDIR(
                os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode
            ):
                continue
            with open_directory(name, parent=directory) as candidate:
                timestamp = completed_at(candidate)
            if timestamp is None or timestamp > cutoff:
                continue
            if not dry_run:
                os.rename(name, RETIRING, src_dir_fd=directory, dst_dir_fd=directory)
                os.fsync(directory)
                remove_retiring_backup(directory, cutoff=cutoff, dry_run=False)
            expired += 1
        return expired


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup_root", type=Path, help="Private parent directory of completed backups.")
    parser.add_argument("--dry-run", action="store_true", help="Count backups eligible for expiry.")
    args = parser.parse_args()
    try:
        expired = expire_backups(args.backup_root, dry_run=args.dry_run)
    except BackupError as exc:
        print(exc, file=sys.stderr)
        return 1
    except OSError:
        print("Cannot complete backup expiry. Check the private backup root and retry.", file=sys.stderr)
        return 1
    if args.dry_run:
        print(f"Backups eligible for expiry: {expired}.")
    else:
        print(f"Expired backups: {expired}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
