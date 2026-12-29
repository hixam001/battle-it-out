# SPDX-License-Identifier: AGPL-3.0-only
"""The static check of `validator`, run in a short-lived process with its own memory and CPU limits (SEC-025).

Parsing and compiling a small file can cost far more memory and time than its size suggests. Everything that
checks a participant's source on the platform's side goes through `check_sources`, so the cost ends with the
child process and never reaches the web process or the worker.

A source that needs more than the limits is refused like any other bad source (`E-COMPLEX`). A check that could
not run (no process, a host too busy to finish) says nothing about the source: `Unavailable`, try again.

    python3 -I backend/bot_validator/bounded.py < request.json      # what `check_sources` starts
"""
from __future__ import annotations

import json
import resource
import signal
import subprocess
import sys
import threading
from pathlib import Path

MEMORY_BYTES = 512 << 20     # address space of the child; the densest 256 KiB sources need about 260 MiB
CPU_SECONDS = 10             # the slowest ordinary 256 KiB source needs about one second
WALL_SECONDS = 60            # only a badly overloaded host gets here before the CPU limit
AT_ONCE = 2                  # children per process; others wait their turn
WAIT_SECONDS = 30

_slots = threading.BoundedSemaphore(AT_ONCE)


class Unavailable(RuntimeError):
    """The check could not be run. Not a verdict about the source."""


def _too_complex() -> dict:
    return {"ok": False, "warnings": [], "errors": [{
        "code": "E-COMPLEX", "line": None,
        "message": "the source is too complex to check: use less nesting and fewer or smaller expressions"}]}


def check_sources(items: list[dict]) -> list[dict]:
    """Check each `{"source": str, "policy": dict | None, "require_entry_point": bool}`; one result per item, as
    from `validator.validate_source`. The limits cover the whole call. When they are hit, every item without
    a result is reported as too complex, because the child cannot say which one it was."""
    if not items:
        return []
    if not _slots.acquire(timeout=WAIT_SECONDS):
        raise Unavailable("too many source checks are running; try again later")
    try:
        done = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve())], input=json.dumps(items).encode(),
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=WALL_SECONDS, env={},
                              check=False)
    except subprocess.TimeoutExpired as e:
        raise Unavailable("the source check did not finish in time; try again later") from e
    except OSError as e:
        raise Unavailable(f"the source check could not start ({e.strerror})") from e
    finally:
        _slots.release()
    if done.returncode == -signal.SIGKILL:      # the host ran out of memory, not the child out of its limits
        raise Unavailable("the source check was stopped by the host; try again later")
    lines = done.stdout.split(b"\n")
    if lines[0] != b"ready":        # it never got as far as reading a source
        raise Unavailable("the source check could not start")
    results = [json.loads(line) for line in lines[1:-1]]      # the last piece is empty, or a cut-off line
    return results + [_too_complex()] * (len(items) - len(results))


def validate_source(source: str, policy: dict | None = None, *, require_entry_point: bool = True) -> dict:
    """`validator.validate_source` with the limits."""
    return check_sources([{"source": source, "policy": policy, "require_entry_point": require_entry_point}])[0]


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import validator
    items = json.load(sys.stdin.buffer)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS + 1))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    print("ready", flush=True)
    for item in items:
        try:
            result = validator.validate_source(item["source"], item["policy"],
                                               require_entry_point=item["require_entry_point"])
        except MemoryError:
            result = _too_complex()
        print(json.dumps(result), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
