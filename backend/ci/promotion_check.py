# SPDX-License-Identifier: AGPL-3.0-only
"""Fail a change to `main` that carries files meant for `dev` only.

    python3 -m backend.ci.promotion_check
"""
from __future__ import annotations

import sys
from pathlib import Path

from backend.ci.repository import ROOT, tracked_files

# The owner keeps these local run tools off the released branch.
DEV_ONLY = ("run-dev.sh", "run-dev.ps1")


def dev_only_files(root: Path) -> list[str]:
    return [name for name in tracked_files(root) if name in DEV_ONLY]


def main() -> int:
    found = dev_only_files(ROOT)
    if found:
        print(f"not for main: {', '.join(found)} (see docs/CI_CD.md, Promotion)", file=sys.stderr)
        return 1
    print("no dev-only file")
    return 0


if __name__ == "__main__":
    sys.exit(main())
