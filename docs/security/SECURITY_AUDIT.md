# Security audit

Audit of Battle It Out, 2026-12-08, of `origin/main` `dc5e81f`; fixes on
`BIO-EPIC-08-security-audit-hardening`.

| Document | Holds |
|---|---|
| [THREAT_MODEL.md](THREAT_MODEL.md) | components, actors, trust boundaries |
| [SECURITY_FINDINGS.md](SECURITY_FINDINGS.md) | every finding, SEC-001 onwards |
| [REMEDIATION_REPORT.md](REMEDIATION_REPORT.md) | what changed |
| [SECURITY_TEST_PLAN.md](SECURITY_TEST_PLAN.md) / [SECURITY_TEST_RESULTS.md](SECURITY_TEST_RESULTS.md) | tests, and what actually ran |
| [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md) | release verdict |
| [MANUAL_ACTIONS.md](MANUAL_ACTIONS.md) | work only an operator or owner can do |
| [SECOND_AUDIT.md](SECOND_AUDIT.md) | second audit (BIO-809): findings SEC-023 onwards, summary only until fixed |

## Method and limits

Source review of the backend, frontend, service units and CI; safe local reproduction against dummy
data; regression tests; an OSV and `npm audit` dependency check; a pattern search of the tree and all
Git history for secrets (no dedicated secret scanner was installed); and a review of the fixes by a
second automated agent. No deployed system was tested, because none exists. This is not a human
penetration test.

## Coverage matrix

`NOT REVIEWED`, `IN PROGRESS`, `PASS — VERIFIED`, `FAIL — OPEN`, `FIXED — VERIFIED`,
`FIXED — UNVERIFIED`, `BLOCKED`, `NOT APPLICABLE`.

### Priority controls

| Control | Status | Evidence or reason |
|---|---|---|
| 1. Secrets stay server-side | FIXED — VERIFIED | SEC-001. Frontend holds no key; no committed secret found in 578 commits |
| 2. No privileged database credentials in clients | PASS — VERIFIED | browser calls only `/api`; no database client in `frontend/package.json` |
| 3. Row-level security or equivalent | PASS — VERIFIED | server-side authorization; existing permission tests and the anonymous route sweep pass. No database RLS (see threat model) |
| 4. Object-level authorization | PASS — VERIFIED | source review of tournament, team, submission, replay, log, notification and dispute access; permission tests pass |
| 5. Server-side rate limiting | FIXED — VERIFIED | SEC-005, 007, 008. Paid services: none exist |
| 6. Billing limits, quotas, alerts | NOT APPLICABLE | no paid service, API or cloud account in the repository. Revisit when hosting or email is chosen |
| 7. No unsafe queries or injection | PASS — VERIFIED | ORM and `psycopg.sql` identifiers with parameters; no `shell=True`, `eval`, `pickle`, raw SQL or `extractall` in platform code |

### Categories

| Area | Status | Evidence or reason |
|---|---|---|
| Secrets in tree and history | PASS — VERIFIED | filename and token-pattern search; matches are test fixtures, a documented example and a salt |
| Database security | BLOCKED | queries reviewed. Role privileges, network exposure and TLS need a target database (M-06) |
| Authentication and sessions | FIXED — VERIFIED | registration, verification, reset, change and cookie flags pass tests; SEC-010, 011, 012, 014 fixed (CN-230) |
| Authorization | PASS — VERIFIED | as controls 3 and 4 |
| Rate limiting and abuse | FIXED — VERIFIED | SEC-005, 007, 008, 011, 013 |
| Input validation | PASS — VERIFIED | strict JSON, field allow-lists and NUL rejection; existing text-input tests pass |
| File uploads | FIXED — VERIFIED | name, size, ZIP member and expansion limits reviewed; SEC-006 |
| Untrusted code execution | FIXED — VERIFIED | SEC-001, 002, 003; target-host behaviour unverified (M-03, M-04) |
| Match result integrity | FIXED — VERIFIED | SEC-020, 021 and the slow-bot part of 022; the engine-crash default stays (CN-154) |
| API exposure and errors | PASS — VERIFIED | fixed error bodies, request IDs, `private, no-store`; route sweep |
| CSRF, CORS, XSS, redirects | PASS — VERIFIED | CSRF enforced, no CORS headers, no HTML sinks or open redirect found |
| SSRF | NOT APPLICABLE | no server request to a user-supplied address |
| Business logic and races | PASS — VERIFIED | transactions and advisory locks on activation, deadlines, rounds and queue claims; existing concurrency tests pass |
| Payments | NOT APPLICABLE | no payment code or dependency |
| AI / LLM | NOT APPLICABLE | the application calls no model |
| Mobile | NOT APPLICABLE | no mobile application |
| Deployment and headers | BLOCKED | settings fixed (SEC-009); no host, proxy or certificate exists (M-05) |
| CI/CD | PASS — VERIFIED | actions pinned to commits, `contents: read`, disposable fixtures. Branch protection not visible (M-12) |
| Dependencies | FAIL — OPEN | SEC-015 fixed; SEC-016 open |
| Logging and monitoring | BLOCKED | redaction and role views tested; alerting needs a target (M-10) |
| Backups and recovery | BLOCKED | verification and expiry scripts reviewed; destination, encryption and restore drill open (M-06) |
| Privacy | FIXED — VERIFIED | deletion and retention exist; SEC-017, SEC-018 fixed |

## Resuming this audit

Findings and their status live in `SECURITY_FINDINGS.md`; open work in `MANUAL_ACTIONS.md`. Re-run
the commands in the test plan against the new commit before trusting any "verified" above.
