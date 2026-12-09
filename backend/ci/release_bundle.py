# SPDX-License-Identifier: AGPL-3.0-only
"""Package one commit and its built website for delivery.

    npm run build --prefix frontend
    python3 -m backend.ci.release_bundle --channel candidate --out DIR

The archive holds the tracked files of the commit (without the dev-only ones) and `frontend/dist`.
`DIR` also gets a manifest with the commit and the archive's SHA-256. Building the same commit and
website twice gives the same bytes. Nothing is deployed: no target host exists yet.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

from backend.ci.promotion_check import DEV_ONLY
from backend.ci.repository import ROOT, git, tracked_files

CHANNELS = ("candidate", "release")
SKIPPED = frozenset(DEV_ONLY) | {".gitattributes"}
SITE = "frontend/dist"


def bundle_files(root: Path) -> list[str]:
    site = root / SITE
    if not (site / "index.html").is_file():
        raise ValueError(f"{SITE} is not built")
    built = [path.relative_to(root).as_posix() for path in site.rglob("*") if path.is_file()]
    maps = [name for name in built if name.endswith(".map")]
    if maps:
        raise ValueError(f"the production build must not ship source maps: {', '.join(sorted(maps))}")
    return sorted({name for name in tracked_files(root) if name not in SKIPPED} | set(built))


def build(root: Path, out: Path, channel: str) -> dict:
    if channel not in CHANNELS:
        raise ValueError(f"unknown channel {channel!r}")
    if git(root, "status", "--porcelain", "--untracked-files=no").strip():
        raise ValueError("tracked files differ from the commit; the bundle would not match its revision")
    commit = git(root, "rev-parse", "HEAD").strip()
    committed_at = int(git(root, "show", "-s", "--format=%ct", "HEAD").strip())
    name = f"battle-it-out-{channel}-{commit[:12]}"
    out.mkdir(parents=True, exist_ok=True)
    archive = out / f"{name}.tar.gz"
    with open(archive, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=committed_at) as packed:
        with tarfile.open(fileobj=packed, mode="w", format=tarfile.PAX_FORMAT) as tar:
            for file in bundle_files(root):
                path = root / file
                info = tarfile.TarInfo(f"{name}/{file}")
                info.mtime = committed_at
                if path.is_symlink():
                    info.type, info.linkname = tarfile.SYMTYPE, str(path.readlink())
                    tar.addfile(info)
                    continue
                data = path.read_bytes()
                info.size = len(data)
                info.mode = 0o755 if path.stat().st_mode & 0o111 else 0o644
                tar.addfile(info, io.BytesIO(data))
    manifest = {
        "channel": channel,
        "commit": commit,
        "committed_at": committed_at,
        "archive": archive.name,
        "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
    }
    (out / f"{name}.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--channel", required=True, choices=CHANNELS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        manifest = build(ROOT, args.out, args.channel)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
