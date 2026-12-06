# SPDX-License-Identifier: AGPL-3.0-only
"""Verify both artifacts in a private staging backup before restoring it."""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

DATABASE_DUMP = "web.pgdump"
SERVICE_ARCHIVE = "service-state.tar"
MANIFEST = "SHA256SUMS"
BACKUP_FILES = (DATABASE_DUMP, SERVICE_ARCHIVE)


class BackupError(Exception):
    """The supplied backup could not pass preflight."""


def expected_digests(directory: Path) -> dict[str, str]:
    try:
        with (directory / MANIFEST).open("rb") as manifest:
            content = manifest.read(1024)
        lines = content.decode("ascii").splitlines()
    except (OSError, UnicodeError) as exc:
        raise BackupError("Cannot read SHA256SUMS.") from exc

    digests = {}
    for line in lines:
        match = re.fullmatch(r"([a-f0-9]{64}) [ *](.+)", line)
        if match is None or match[2] not in BACKUP_FILES or match[2] in digests:
            raise BackupError("SHA256SUMS must list both backup files exactly once.")
        digests[match[2]] = match[1]
    if len(digests) != len(BACKUP_FILES):
        raise BackupError("SHA256SUMS must list both backup files exactly once.")
    return digests


def verify_backup(directory: Path) -> None:
    digests = expected_digests(directory)
    for name in BACKUP_FILES:
        try:
            with (directory / name).open("rb") as artifact:
                digest = hashlib.file_digest(artifact, "sha256").hexdigest()
        except OSError as exc:
            raise BackupError(f"Cannot read {name}.") from exc
        if digest != digests[name]:
            raise BackupError(f"Checksum mismatch for {name}.")

    # Decode the dump to stdout without opening any database connection.
    readers = (
        (DATABASE_DUMP, ["pg_restore", "--exit-on-error", "--file=-"]),
        (SERVICE_ARCHIVE, ["tar", "--list", "--file"]),
    )
    for name, command in readers:
        try:
            subprocess.run(
                [*command, str((directory / name).absolute())],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except FileNotFoundError as exc:
            raise BackupError(f"Backup verification requires {command[0]}.") from exc
        except (OSError, subprocess.CalledProcessError) as exc:
            raise BackupError(f"Cannot read {name} with {command[0]}.") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup_directory", type=Path)
    args = parser.parse_args()
    try:
        verify_backup(args.backup_directory)
    except BackupError as exc:
        print(exc, file=sys.stderr)
        return 1
    print("Verified PostgreSQL dump and service-state archive.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
