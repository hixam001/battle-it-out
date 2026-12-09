# SPDX-License-Identifier: AGPL-3.0-only
"""Read the Git repository the pipeline checks."""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def git(root: Path, *args: str) -> str:
    """Standard output of a Git command. Bytes that are not UTF-8 are replaced, never fatal."""
    proc = subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)
    return proc.stdout.decode("utf-8", errors="replace")


def tracked_files(root: Path) -> list[str]:
    return [name for name in git(root, "ls-files", "-z").split("\0") if name]
