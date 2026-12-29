# Security test plan

All tests run locally with dummy accounts and fixtures. Nothing here probes a deployed system.

## Automated regression tests

| Area | Test | Needs |
|---|---|---|
| SEC-001 | `test_limits_sandbox.MatchesUnderLimits`: the hostile bot reads `/proc/1/environ` in a real match, with and without a cgroup scope | engine, bubblewrap |
| SEC-001 | `test_security_audit.RunnerEnvironment` | — |
| SEC-002 | `test_security_audit.HostileMatches`: a bot that stops its own memory watchdog is still stopped from outside (real match, no cgroup) | engine, bubblewrap |
| SEC-002 | `test_limits_sandbox.Seccomp`: fork, spawn, `posix_spawn`, memfd, SysV IPC, shared anonymous mappings, network sockets, socket buffer resizing, writes under `/dev` refused; threads, `/dev/null`, `/tmp` work | bubblewrap |
| SEC-003 | `test_security_audit.OutputLimits` (includes the no-effect cheese pick-up), `FloodingBot`, `HostileMatches` (an honest chatty bot over budget plays the same game) | engine for the matches |
| SEC-004 | `test_security_audit.EngineClient` | — |
| SEC-005 | `tests_security.LoginLimit` | PostgreSQL |
| SEC-006 | `tests_security.RequestSize` | PostgreSQL |
| SEC-007 | `tests_security.CostlyActions` | PostgreSQL |
| SEC-008 | `tests_security.ForwardedAddress` | — |
| SEC-009 | `tests_security.ProductionSettings` | — |
| SEC-010, 013 | `tests_security.Timing` | — |
| SEC-011 | `tests_security.KnownBrowser`; `test_registration` flood test | PostgreSQL for the first |
| SEC-012 | `tests_security.AuthenticatorCodes`; browser test "an Organizer sets up an authenticator" | PostgreSQL, browser |
| SEC-014 | `tests_account_deletion` refused-request test | PostgreSQL |
| SEC-022 | `test_security_audit.HostileMatches`: a slow bot loses on thinking time | engine, bubblewrap |
| SEC-020 | `test_security_audit.EngineLines`, `AfterTheGame`; `HostileMatches`: a losing bot prints a forged engine error in a real match | engine for the match |
| SEC-027 | `test_spreadsheet`, `tests_roster_sheet`: strangers using a team's name | web tests need PostgreSQL |
| SEC-028 | `tests_security`: one limit for codes across remembered browsers | PostgreSQL |
| SEC-024 | `test_trial`, `test_registry`, `test_flow`, `tests_round_actions`: slow bots, stopped checks and the staff choice | engine for the slow bot |
| SEC-025, SEC-037 | `test_bounded`, `tests_security`: costly sources, limits, locks and upload counting | web tests need PostgreSQL |
| SEC-023, SEC-035 | `test_result_integrity`: broken guard records, early frames, leaving mid-turn, long turns and frozen start-up code, in both slots | engine and bubblewrap for the matches |
| SEC-021 | `test_security_audit.HostileMatches`: a losing bot exits with the guard status, or prints a record blaming nobody | engine, bubblewrap |
| Authentication on every route | `tests_security.AnonymousAccess`: every route not on an explicit public list refuses all methods | PostgreSQL |
| Object-level authorization, CSRF, privacy | existing `backend/webapp/tests*.py` | PostgreSQL |
| Router protocol, log forgery | existing `test_security_review.py`, `test_structured_log.py` | engine for the matches |

## Commands

```bash
# Library and engine tests (real games with --integration; one at a time, the engine port is fixed)
backend/.venvs/py3.15/bin/python backend/run_tests.py --integration
backend/.venvs/py3.15/bin/python backend/run_tests.py --matrix

# Web tests, against a disposable PostgreSQL (see backend/webapp/README.md for the variables)
backend/.venvs/web/bin/python backend/webapp/manage.py test backend.webapp.tests_security --noinput

# Production settings
BIO_WEB_HOSTS=bio.example.test backend/.venvs/web/bin/python backend/webapp/manage.py check --deploy

# Frontend and dependencies
npm run build --prefix frontend && npm audit --prefix frontend
```

## Manual checks on the target host (not run)

1. From another machine, connect to port 27185 during a match: it must fail (M-02).
2. As a participant, upload a bot that reads `/proc/1/environ`, writes `/dev/shm` and calls
   `os.fork`; all three must show only `PATH` or an error.
3. Through the real proxy, make eleven failed sign-ins from one machine and confirm a second machine
   can still sign in (M-05).
4. Send a 3 MiB request through the proxy and expect 413.
5. Confirm HTTP redirects to HTTPS and the headers in M-05 are present on the SPA and the API.
6. Restore a backup into an empty database (M-06).
