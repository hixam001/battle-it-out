# SPDX-License-Identifier: AGPL-3.0-only
"""Read local settings from `.env` at the repository root (BIO-811). See `.env.example`.

For development and single-machine runs. A server should keep using the protected environment file of
its service manager. The loader fills only variables that are not already set, takes only `BIO_` names,
so a file cannot change `PATH` or similar, and refuses a file that other users of the machine can read.
`BIO_ENV_FILE` names another file; set it to an empty value to read none.
"""
from __future__ import annotations

import os
import re
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = re.compile(r"BIO_[A-Z0-9_]+\Z")


class EnvFileError(Exception):
    """The file exists but cannot be used. Messages never repeat a value."""


def parse(text: str) -> dict[str, str]:
    """`NAME=value` lines, `#` comments and optional matching quotes. An empty value sets nothing."""
    values = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, equals, value = line.removeprefix("export ").partition("=")
        name, value = name.strip(), value.strip()
        if not equals or not NAME.match(name):
            raise EnvFileError(f"line {number}: expected a BIO_ name, '=' and a value")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if "\0" in value:
            raise EnvFileError(f"line {number}: the value of {name} holds a zero byte")
        if value:
            values[name] = value
    return values


def load(path: Path | None = None, environ=os.environ) -> list[str]:
    """Add the file's settings to `environ` and return the names added. No file means nothing to add."""
    if path is None:
        chosen = environ.get("BIO_ENV_FILE")
        if chosen == "":
            return []
        path = Path(chosen) if chosen else ROOT / ".env"
    try:
        handle = open(path, "r", encoding="utf-8")
    except FileNotFoundError:
        return []
    with handle:
        # Checked on the opened file, so it cannot be swapped between the check and the read.
        found = os.fstat(handle.fileno())
        if not stat.S_ISREG(found.st_mode):
            raise EnvFileError(f"{path} is not a regular file")
        if found.st_mode & 0o077:
            raise EnvFileError(f"{path} can be read or changed by other users: run chmod 600 on it")
        if found.st_uid not in (os.getuid(), 0):
            raise EnvFileError(f"{path} belongs to another user")
        # The bot sandbox mounts all of /usr, so a file there would be readable by participants' bots.
        if Path(path).resolve().is_relative_to("/usr"):
            raise EnvFileError(f"{path} is under /usr, which the bot sandbox can read")
        values = parse(handle.read())
    added = [name for name in values if name not in environ]
    environ.update({name: values[name] for name in added})
    return added
