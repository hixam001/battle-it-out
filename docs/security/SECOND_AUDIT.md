# Second security audit (BIO-809, CN-239)

**Date:** 2026-12-09. **Source:** `origin/dev` at `ca03a8a` (same tree as the audited commit `2084dd7`).
**Audience:** the owner and the people who fix the findings (BIO-810).

## Disclosure note

This repository is public. The detailed report (traces, reproductions, fixes) stays with the owner, outside the
repository, until each finding is fixed. This page lists only identifiers, severity and the affected area. The
checklist table and details move into `docs/security/` after BIO-810 closes them.

## Method and limits

- Standard profile, whole repository, 40 agent calls set by the owner and all used: reconnaissance, 11 hunters
  over 26 coverage units, 3 checklist reviewers, 3 coverage critics, 13 independent verifiers of candidates and
  5 final-record checks. The final checks were batched, with several records per agent, to stay in budget.
- Target code ran only in a sandbox: no external network, read-only checkout, empty environment, scratch-only
  writes and resource limits, with a throwaway PostgreSQL. Nothing deployed was tested; none exists.
- Parent-run scans: secret scan of tracked files and history (no match), OSV query (only the four accepted
  RestrictedPython advisories, SEC-016), `npm audit` (0).
- Not done: OWASP ZAP baseline (not installed, not downloaded); real Java engine matches, the browser and a
  spreadsheet application were not available in the sandbox.
- **Partial coverage.** Eight units were not hunted for lack of budget or because they need the real engine
  (listed below). A clean result here does not cover them.

## Findings

| ID | Severity | Area | Status |
|---|---|---|---|
| SEC-023 | High | Match runner and result handling | OPEN: reproduced and independently verified |
| SEC-024 | Medium | Bracket draw and upload checks | OPEN: reproduced and verified |
| SEC-025 | Medium | Bot upload check in the web process | OPEN: reproduced and verified |
| SEC-026 | Medium | Registration limits (a design decision is needed) | OPEN: reproduced and verified |
| SEC-027 | Medium | Registration form import | OPEN: reproduced and verified |
| SEC-028 | Medium | Staff second factor and sign-in limits | OPEN: reproduced and verified |
| SEC-029 | Low | Notification capacity | OPEN: reproduced and verified |
| SEC-030 | Low | Roster corrections and invitation codes | OPEN: reproduced and verified |
| SEC-031 | Low | Spreadsheet import memory | OPEN: reproduced and verified |
| SEC-032 | Low | Registration locking | OPEN: reproduced and verified (file store only) |
| SEC-033 | Low | Audit feed after a tournament is deleted | OPEN: reproduced and verified |
| SEC-034 | Lead | Invitation sheet export | NEEDS VALIDATION (no spreadsheet application) |
| SEC-035 | Lead | Match runner and engine frames | NEEDS VALIDATION (needs the real engine) |

Also found by the hunters and queued for BIO-810 as ordinary defects: the worker-image build fails at the
`psycopg` step because of the hash lines in the lock file; an undefined name in the tournament purge error path;
an unchecked field in the spreadsheet request; and the other hardening notes of the run.

## Deferred coverage

Roster mutators and the invitation-code lifecycle; the sibling attempt budgets (reset, resend, sign-in);
reused team keys after deletion (state outside the audit feed); the worker-side compile of a stored upload;
identifier-to-path derivation; email adapters and the outbox; store query construction and migrations; and the
Java engine's handling of runner frames.

## ASVS 5.0, level 1 and 2

253 requirements, each answered once with evidence: pass 103, fail 51, not applicable 76, needs owner
observation 23. Most fails are hardening only; the ones with real impact are covered by SEC-026, SEC-029 and
SEC-031 or are listed for BIO-810: no second factor for participants (V6.3.3), no idle session timeout
(V7.3.1), data left on screen after logout or expiry (V14.3.1), and missing authentication, authorization and
rate-limit logging (V16.2.1, V16.3.1 to V16.3.3). The 23 owner items need a deployed system.
