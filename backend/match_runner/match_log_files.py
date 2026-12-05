# SPDX-License-Identifier: AGPL-3.0-only
"""Private paths and the approved retention window for worker match and trial logs."""
import os
import re
import stat
from contextlib import ExitStack, contextmanager
from datetime import datetime

from backend.match_runner.match_log import REF_RE


LOG_RETENTION_SECONDS = 90 * 24 * 60 * 60
LOG_NAME = re.compile(r'match-\d{8}-\d{6}\.events\.jsonl\Z')
RAW_LOG_NAME = re.compile(r'(?:server|runner-[AB])-\d{8}-\d{6}\.log\Z')
TRIAL_NAME = re.compile(r'\d{8}-\d{6}-[1-9]\d{0,9}\Z')


def log_expired(finished_at, now: float) -> bool:
    if not isinstance(finished_at, str):
        return False
    try:
        finished = datetime.fromisoformat(finished_at)
        return finished.tzinfo is not None and now >= finished.timestamp() + LOG_RETENTION_SECONDS
    except (OverflowError, ValueError):
        return False


def attempt_log_parts(match_id: str, number: int) -> tuple[str, ...]:
    if match_id in ('.', '..') or not REF_RE.fullmatch(match_id) or type(number) is not int or number < 1:
        raise ValueError('Invalid match attempt')
    return 'out', 'matches', match_id, f'attempt-{number}'


@contextmanager
def open_attempt_directory(root, parts):
    """Anchor each component to the private worker root and refuse directory links."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        directory = os.open(root, flags)
        stack.callback(os.close, directory)
        for part in parts:
            directory = os.open(part, flags, dir_fd=directory)
            stack.callback(os.close, directory)
        yield directory


def _remove_log_files(directory, *, cutoff=None):
    """Yield after removing each regular launcher log reachable from this directory."""
    for name in os.listdir(directory):
        if not (LOG_NAME.fullmatch(name) or RAW_LOG_NAME.fullmatch(name)):
            continue
        try:
            info = os.stat(name, dir_fd=directory, follow_symlinks=False)
            if stat.S_ISREG(info.st_mode) and (cutoff is None or info.st_mtime <= cutoff):
                os.unlink(name, dir_fd=directory)
                yield name
        except FileNotFoundError:
            continue  # Tournament deletion can remove the file during a pass.


def purge_expired_match_logs(root, matches, *, now: float) -> tuple[int, int]:
    """Remove only named log files of finished attempts. Return removed files and failed attempts."""
    removed = failures = 0
    for match_id, match in matches.items():
        for attempt in match.get('attempts', ()):
            if not log_expired(attempt.get('finished_at'), now):
                continue
            try:
                parts = attempt_log_parts(match_id, attempt['number'])
                with open_attempt_directory(root, parts) as directory:
                    for _ in _remove_log_files(directory):
                        removed += 1
            except (FileNotFoundError, NotADirectoryError):
                continue
            except (KeyError, OSError, ValueError):
                failures += 1
    return removed, failures


def purge_expired_trial_logs(root, *, now: float) -> tuple[int, int]:
    """Remove logs at the retention cutoff from the configured worker's trial output."""
    removed = failures = 0
    base = ('out', 'checks')
    cutoff = now - LOG_RETENTION_SECONDS
    try:
        with open_attempt_directory(root, base) as checks:
            submissions = os.listdir(checks)
    except (FileNotFoundError, NotADirectoryError):
        return removed, failures
    except OSError:
        return removed, failures + 1
    for submission in submissions:
        if submission in ('.', '..') or not REF_RE.fullmatch(submission):
            continue
        parts = (*base, submission)
        try:
            with open_attempt_directory(root, parts) as directory:
                trials = os.listdir(directory)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            failures += 1
            continue
        for trial in trials:
            if not TRIAL_NAME.fullmatch(trial):
                continue
            try:
                with open_attempt_directory(root, (*parts, trial)) as directory:
                    for _ in _remove_log_files(directory, cutoff=cutoff):
                        removed += 1
            except (FileNotFoundError, NotADirectoryError):
                continue
            except OSError:
                failures += 1
    return removed, failures
