# Remediation report

What changed on `BIO-EPIC-08-security-audit-hardening`. Finding detail and evidence are in
[SECURITY_FINDINGS.md](SECURITY_FINDINGS.md).

## Changes by batch

| Batch | Findings | Files | Control added |
|---|---|---|---|
| Critical | SEC-001 | `match_runner/launcher.py`, `sandbox.py`, `services/runner.py` | runners start with `PATH` only |
| Critical | SEC-020 | `sandbox.py`, `launcher.py` | bot text cannot start an engine log line; no charge for leaving a finished game |
| High | SEC-002 | `sandbox.py`, `launcher.py`, `services/battle-it-out@worker.service.d/10-limits.conf` | stricter seccomp and `/dev`; memory measured outside the sandbox; worker ceiling |
| High | SEC-021 | `launcher.py` | a runner's exit status and records cannot move blame off its team |
| Medium | SEC-003, 004 | `sandbox.py`, `launcher.py` | per-team output budget; reject a game that never reached the runners |
| Medium | SEC-005, 006, 007, 008 | `webapp/attempts.py`, `network.py` (new), `views.py`, `accounts.py`, `settings.py`, `work_queue/jobs.py` | limit key, body ceiling, upload and dispute limits, round priority, trusted proxies |
| Low | SEC-009 | `webapp/settings.py`, `frontend/vite.config.ts` | HTTPS defaults, content security policies, key length, database TLS option |
| Hygiene | — | `.gitignore` | `.env` files are ignored |

No dependency was added or upgraded, and no database migration is needed.

## Behaviour changes to tell people about

| Who | Change |
|---|---|
| Participants | Bots cannot start processes, open network sockets or map shared memory. Threads work. |
| Participants | After 8 MiB of bot output in one match, further output is dropped; the bot keeps playing. Tracebacks in match logs now start with `  \| `. |
| Participants | 20 uploads per team and 20 dispute actions per user in 15 minutes. |
| Organizers | A bot that crashes, exits or is killed for memory loses; it can no longer turn that into a replay with an exit status or a printed record. |
| Operators | Outside debug mode the API redirects to HTTPS and needs `BIO_WEB_TRUSTED_PROXIES` behind a TLS proxy; signing keys under 32 characters are refused. |
| Operators | New optional settings: `BIO_WEB_TRUSTED_PROXIES`, `BIO_WEB_SSL_REDIRECT=0`, `BIO_WEB_HSTS_SECONDS`, `BIO_PGSSLMODE`. |
| Operators | Install the worker limits drop-in. |

## Tests changed, and why

No security check was removed. Existing expectations that changed because the intended behaviour
changed:

- the seccomp and hostile-bot tests expected `fork` to work; they now expect it to be refused;
- one structured-log test expected an unmarked first line for a traceback frame; that was SEC-020.

## Independent review

A second automated agent, which had not written the fixes, attacked them. It confirmed SEC-001 and
004 to 009 held against what it tried, bypassed SEC-002 and SEC-003, found a regression introduced
by the first SEC-003 fix, and found SEC-020 and SEC-021 in older code. Each of those was addressed
with a regression test. Its other notes: a forwarded address with a port (fixed), and participant
dispute requests that end in a conflict are not counted against the limit (left; they change
nothing).

The corrections made after that review were verified by tests, including tests shown to fail without
them, but **were not reviewed a second time**.
