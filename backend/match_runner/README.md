# match_runner

Runs one Battlecode match between two **Python** bots from the command line, on Linux, on Python 3.12 to 3.15. It replaces the scaffold's Gradle path for Python bots, which fails as shipped, and runs the engine's Python runner on newer Pythons than the engine officially supports. Java bots are not supported (`docs/CHANGE_NOTICES.md` CN-002); the Java engine *server* is still what plays the game.

Status: execution foundation (BIO-003/004 launcher; BIO-203/204 limits and sandbox). It is **not** the future match service. By default every match runs as two processes, one per team, each in its own bubblewrap sandbox with a seccomp filter, optional cgroup limits and a resource guard, behind a router in front of the Java server. The numeric limits are an **interim profile, not benchmark-approved** (DEC-04, `docs/CHANGE_NOTICES.md` CN-005) and no independent security review has been done. Read `docs/TECHNICAL_DOCUMENTATION.md` section 3.6 before relying on it.

## Files

| File | Purpose |
|---|---|
| `versions.lock.json` | Pins: primary and tested Python versions, engine 1.2.6, engine package SHA-256, dependency versions, loopback port |
| `setup_env.py` | Creates `backend/.venvs/py<version>` from the lock with `uv`; downloads and hash-checks the engine package into `backend/.cache/` |
| `launcher.py` | `verify` and `run` commands |
| `runner_entry.py` | Starts the engine's Python runner on any tested Python, tunes the socket, installs the guard (see below) |
| `guard.py` | In-process watchdog: turn and start-up wall-clock limits, memory limit, rlimits, usage measurements; writes `BIO-GUARD-*` lines to stdout |
| `sandbox.py` | bubblewrap command builder, seccomp filter, cgroup prefix, and the `Router` that joins the two team processes to the Java server and rebuilds every frame a runner sends (line breaks in text are neutralised) |
| `match_log.py` | Structured match log (JSONL, schema 1): event builder, per-role views, redaction |
| `limits.provisional.json` | The one platform-wide limits profile (**interim, not benchmark-approved**) |
| `tests/` | Unit and integration tests; test bots: `featuretest_py`, `cpuload_py`, and hostile ones `hang_py`, `hang_init_py`, `memhog_py`, `allocbomb_py`, `escape_py`, `forge_py`, `inject_py`, `injectexc_py`, `crash_py` and friends (never put these in a tournament) |

## Use

```bash
python3 backend/match_runner/setup_env.py 3.15                 # once per Python version (3.12, 3.13, 3.14, 3.15 tested)
python3 backend/match_runner/launcher.py verify
python3 backend/match_runner/launcher.py run --team-a examplefuncsplayer_py --team-b examplefuncsplayer_py \
    --out-dir /path/outside/repo
```

Options: `--python-version X.Y` or `--python PATH` (default: the lock's primary version, 3.15), `--bots-dir DIR` (default: scaffold `src`), `--maps`, `--timeout SECONDS` (default 1800), `--no-offline`, `--no-socket-tuning`, `--limits FILE` (default `limits.provisional.json`), `--no-sandbox` (development only, **not safe for untrusted bots**), `--no-limits` (measure only; implies `--no-sandbox`), `--no-cgroup`, `--require-cgroup`, `--trace-id`, `--match-id`, `--attempt`, `--submission-a`, `--submission-b` (echoed into the result and the log). Needs `bwrap` (bubblewrap) and unprivileged user namespaces for the default mode; kernel cgroup limits are used automatically when `systemd-run --user` works. The launcher itself uses only the standard library. Exit codes: 0 match finished cleanly, 1 verify or match failed, 2 could not start (version check, missing bot, busy port).

## What `run` does

1. Checks the pins: interpreter version is in the tested list, installed `battlecode26` 1.2.2 (the content of the official 1.2.6 release), `RestrictedPython` 8.1, `flatbuffers` 24.3.25, `engine_version.txt` 1.2.6, cached artifact SHA-256.
2. Refuses to start if loopback port 27185 is in use (fixed by the engine: one match per host at a time).
3. Starts the `Router` (one unix socket per team, one TCP connection to the Java server) and one `runner_entry.py` per team inside its own sandbox, each logging to its own file, in its own session.
4. Starts only `./gradlew runJavaLocal` (the Java server), passing an empty class directory (the server treats a missing one as a team error), and watches all processes. If a runner dies, the server is stopped about 3 s later; the overall `--timeout` still applies.
5. Stops what it started and prints a JSON summary: `classification` (`normal`, `bot_violation` or `bot_crash` with `loser` and `winner_by_forfeit`, or `platform_failure` with a `kind`), `outcome` (`completed`, `bot_failure` or `platform_failure`, the worker contract's values), `evidence` (for a crash: which side closed the engine connection first, exit status, signal), `violation` (team, kind, measured value, limit, round, robot id; the team comes from the process that wrote the record, not from its text), `usage` (measured time and memory per team and per process), winner, round, reason, seconds, Python version, replay path and SHA-256, exit codes, log paths, `trace_id`/`match_id`/`attempt`, and `structured_log` (path of the `.events.jsonl` file). `ok` is true only for a `normal` match with a clean exit.

Print what a role may read from a structured log:

```bash
python3 backend/match_runner/launcher.py logs match-XXXX.events.jsonl --role participant --team A   # or organizer, admin
```

## What a bot cannot do in the sandbox (CN-229)

Start another process, open a network socket, map shared memory, write under `/dev` (writing to `/dev/null` works), or resize socket buffers. Threads and `/tmp` work. After 8 MiB of output in one match (interim) further output is dropped and the bot keeps playing. Each runner's memory is also measured from outside its sandbox. See `docs/security/SECURITY_FINDINGS.md` SEC-002, 003, 020 and 021.

## What `runner_entry.py` changes (the engine package is not modified)

- Imports the engine on Python 3.13+, where its unused opcode table raises `KeyError`, and calls `play()` directly because the engine's `main()` rejects every Python except 3.12.
- Sets `TCP_NODELAY`, sends each message with one write, and asks for immediate ACKs (`TCP_QUICKACK`). Without this a match took 12 to 23 minutes instead of about 3 seconds; replays were byte-identical. Linux only.

## Tests

To collect a repeatable control measurement on a dedicated Linux worker, use
the existing launcher environment and a warmed Gradle cache:

```bash
backend/.venvs/py3.15/bin/python -m backend.match_runner.measure_resources \
  --runs 5 --map DefaultSmall > /tmp/bio-resource-measurement.json
```

This plays reference versus reference and reference versus the bundled
CPU-load fixture, alternating sides between repetitions. It keeps the
sandbox and a snapshot of the interim profile active. The report includes
runtime versions, the profile and fixture hashes, match times, outcomes,
per-team and per-process resource usage, and whether cgroups were active.
Match logs and replays use disposable directories. Run while the engine port
is available. DEC-04 still requires a representative workload on the target
worker before approving limits.

### Single-host capacity (BIO-NFR-11)

The engine port is fixed, so a host plays one match at a time. Each case in the
report has `completed_matches_per_hour`, from match times only: queue,
publication and failed-attempt backoff are not counted. Local sample on
2026-12-08 (i5-13420H, 12 threads, 16 GB, CPython 3.15.2, cgroups active):

| Map | Pairing | Completed | Median s | Matches/hour |
|---|---|---|---|---|
| DefaultSmall | reference v reference | 10/10 | 4.5 | 796 |
| DefaultSmall | reference v CPU load | 10/10 | 5.6 | 651 |
| DefaultLarge | reference v reference | 5/5 | 9.2 | 390 |
| DefaultLarge | reference v CPU load | 5/5 | 10.5 | 347 |

These control bots are light. Participant bots near the limits and longer games
will be slower, so do not plan a tournament from these numbers: repeat the
measurement on the target worker with representative bots and maps.

```bash
backend/.venvs/py3.15/bin/python -m unittest backend.match_runner.tests.test_launcher backend.match_runner.tests.test_limits_sandbox backend.match_runner.tests.test_failure_classification backend.match_runner.tests.test_structured_log   # unit tests (also run on 3.12-3.14)
BIO_INTEGRATION=1 backend/.venvs/py3.15/bin/python -m unittest backend.match_runner.tests.test_launcher backend.match_runner.tests.test_limits_sandbox backend.match_runner.tests.test_failure_classification backend.match_runner.tests.test_structured_log   # real matches: forfeits, sandbox escape probe, crashes, log injection
```

## Not covered

Windows or macOS; free-threaded or alpha Pythons; other maps and bot pairings; independent security review; benchmark-approved numeric limits; engine tie-break seed; two matches at once; any claim about reliability beyond the recorded runs (`docs/TECHNICAL_DOCUMENTATION.md` sections 3.5 and 3.6).
