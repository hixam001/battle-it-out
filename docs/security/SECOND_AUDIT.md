# Second security audit (BIO-809, CN-239, CN-240)

**Date:** 2026-12-09 and 2026-12-10. **Source:** the tree of `origin/dev` at `ca03a8a` (audited commit `2084dd7`).
**Audience:** the owner and the people who fix the findings (BIO-810).

## Disclosure note

This repository is public. The detailed report (traces, reproductions, fixes) stays with the owner, outside the
repository, until each finding is fixed. This page lists only identifiers, severity and the affected area. The
checklist tables and details move into `docs/security/` after BIO-810 closes them.

## Method and limits

- Standard profile, whole repository. The owner set 40 agent calls, then on 2026-12-09 approved 30 more ("use OWASP
  ZAP and all the things not done, complete them"); all 70 were used. The first 40: reconnaissance, 11 hunters
  over 26 coverage units, 3 checklist reviewers, 3 coverage critics, 13 independent verifiers and 5 final-record
  checks. The extension: 8 hunters (the 8 deferred units plus 2 gaps named by the last critic), a checklist agent
  (OWASP API Security Top 10 2023 and Top 10 2025), an injection-test agent, 8 verifiers, 2 final-record checks and
  a final critic. Eight extension agents were stopped by an account usage limit and resumed.
- Target code ran only in a sandbox: no external network, read-only checkout, empty environment, scratch-only
  writes and resource limits, with a throwaway PostgreSQL. The extension added a mode with the real Java engine.
  Nothing deployed was tested; none exists.
- **OWASP ZAP baseline** (passive, container image) against a disposable local stack with its own database and
  made-up data: 0 failures. The warnings are missing security headers on the Vite preview server (the real web
  server must send them; see `MANUAL_ACTIONS.md`) and the development server's `Server` header. To be repeated on
  the deployed site. No active or authenticated scan was run.
- Parent-run scans: secret scan of tracked files and history (no match), OSV query (only the four accepted
  RestrictedPython advisories, SEC-016), `npm audit` (0).
- **Coverage.** All 36 units were hunted. It is still not a clean claim: the last two units had no critic pass
  after them, SEC-043 has no verifier, and SEC-040 to SEC-042 have no separate final-record check.
- Not done: a browser (SPA rendering, the CSP meta tag, the replay decoder against a hostile file); Excel; the
  deployed environment; operator-supplied mail adapters and operator-only scripts (read, not executed).

## Findings

| ID | Severity | Area | Status |
|---|---|---|---|
| SEC-023 | High | Match runner and result handling | FIXED (CN-246): see below |
| SEC-035 | High | Match runner and engine frames (opponent attribution) | FIXED (CN-246): see below |
| SEC-024 | Medium | Bracket draw and upload checks | FIXED (CN-247): see below |
| SEC-025 | Medium | Bot upload check in the web process | FIXED (CN-247): see below |
| SEC-026 | Medium | Registration limits (a design decision is needed) | OPEN: reproduced and verified |
| SEC-027 | Medium | Registration form import | FIXED (CN-248): see below |
| SEC-028 | Medium | Staff second factor and sign-in limits | FIXED (CN-248): see below |
| SEC-029 | Low | Notification capacity | OPEN: reproduced and verified |
| SEC-030 | Low | Roster corrections and invitation codes | OPEN: reproduced and verified |
| SEC-031 | Low | Spreadsheet import memory | OPEN: reproduced and verified |
| SEC-032 | Low | Registration locking | OPEN: reproduced and verified (file store only) |
| SEC-033 | Low | Audit feed after a tournament is deleted | OPEN: reproduced and verified |
| SEC-036 | Low | Registry incidents after a tournament is deleted | OPEN: reproduced and verified |
| SEC-038 | Low | Spreadsheet import XML guard | OPEN: reproduced and verified |
| SEC-039 | Info | Spreadsheet preview input check | OPEN: reproduced and verified |
| SEC-040 | Low | Anonymous registration cost | OPEN: reproduced and verified |
| SEC-041 | Low | Worker image build | OPEN: reproduced and verified |
| SEC-042 | Low | Dispute reply storage | OPEN: reproduced and verified |
| SEC-034 | Lead | Invitation sheet export | NEEDS VALIDATION (not reproduced in LibreOffice; Excel untested) |
| SEC-037 | Lead | Bot upload compile memory | FIXED (CN-247): reproduced, same cause as SEC-025 |
| SEC-043 | Lead | Live-board polling cost | NEEDS VALIDATION (no verifier; deployment facts) |

Also queued for BIO-810 as ordinary defects: an undefined name in the tournament purge error path, and the other
hardening notes of the run (kept in the private report).

### Fixed: SEC-023 and SEC-035 (CN-246)

The private report of this audit is no longer available, so both were worked out again from the area named above and
from the engine's own code. The faults below were found and fixed; that they are the whole of the original two
records cannot be checked.

| ID | Fault | Fix |
|---|---|---|
| SEC-023 | A runner's usage record was used unchecked. A malformed one stopped the result being built, and the match was replayed | Records are reduced to the guard's own fields and sane numbers; anything else is left out |
| SEC-023 | A runner that left during the opponent's turn made the engine report the opponent's robot, and nobody was charged | A runner that leaves before the engine ends the game is charged on the router's evidence |
| SEC-023 | A unit's start-up code was not covered by the router's clock | It is now timed like a turn |
| SEC-035 | A frame sent early waited in the connection and was read as the next robot's, possibly the opponent's | One engine message allows one frame; an early frame is a protocol violation by its sender |
| SEC-035 | The team that had finished its turn was still being timed, and could be charged for the opponent's long turn | A runner is timed only while it owes the engine an answer |
| SEC-035 | When the engine stopped by itself, the runner that closed first could be charged | Nobody is charged |

Tests: `backend/match_runner/tests/test_result_integrity.py`, with real matches in both slots.

### Fixed: SEC-024, SEC-025 and SEC-037 (CN-247)

Worked out again in the same way, with the same limit on what can be claimed.

| ID | Fault | Fix |
|---|---|---|
| SEC-024 | A legal but very slow bot ran every trial game into its time limit. That never gave a verdict, and one team without a verdict held up the draw for everybody | A bot that used most of the time of a stopped trial game is rejected as too slow |
| SEC-024 | Staff had no way to draw when a check had stopped for good | Staff can choose to draw without checks the queue has given up on. A check that can still finish is never skipped |
| SEC-024 | A rejected later upload hid an unfinished earlier one, and the draw went ahead without it | Every undecided version newer than the active one holds the draw |
| SEC-025, SEC-037 | A file of a few hundred bytes could make the check use more than 1.6 GB in the web process | Sources are checked in a separate process with memory and CPU limits, two at a time |
| SEC-025 | The check ran while the tournament and submission stores were locked, and refused uploads could be repeated without being counted | The check runs before either lock. Every upload that is not already stored is counted |

Tests: `test_bounded.py`, and new cases in `test_trial.py`, `test_registry.py`, `test_flow.py`,
`tests_round_actions.py`, `tests_security.py` and `browser.spec.ts`.

### Fixed: SEC-027 and SEC-028 (CN-248)

| ID | Fault | Fix |
|---|---|---|
| SEC-027 | Form responses are not authenticated, but one that used the name of a team on the roster had its people added to that team, with codes that open the team's private data | Only a response whose first email is that team's captain can add people, and staff are told to check it |
| SEC-028 | Every remembered browser had its own limit for authenticator codes, and each sign-in before the set-up made another one | Codes have one limit per account |

What remains for SEC-027: a form answer still proves nothing about who sent it. Somebody who knows a captain's email
can answer in their name, so staff must read the notes and the replaced responses in the preview (`MANUAL_ACTIONS.md`, M-15).

Tests: new cases in `test_spreadsheet.py`, `tests_roster_sheet.py` and `tests_security.py`.

## Checklists

- **ASVS 5.0, level 1 and 2:** 253 requirements, each answered once with evidence: pass 103, fail 51, not
  applicable 76, needs owner observation 23. Most fails are hardening only; the ones with real impact are covered
  by SEC-026, SEC-029 and SEC-031 or are listed for BIO-810: no second factor for participants (V6.3.3), no idle
  session timeout (V7.3.1), data left on screen after logout or expiry (V14.3.1), and missing authentication,
  authorization and rate-limit logging (V16.2.1, V16.3.1 to V16.3.3). The 23 owner items need a deployed system.
  The extension findings were not mapped back into the ASVS list.
- **OWASP API Security Top 10 (2023):** 7 pass (API1, 3, 5, 7, 8, 9, 10), 3 fail (API2, API4, API6). All 72 routes
  were checked and the project's permission matrix passed in the sandbox.
- **OWASP Top 10 (2025):** 2 pass (A01, A02), 8 fail (A03 to A10), each tied to findings above or to the known
  open items (SEC-016 advisories, authenticator secrets stored unencrypted).
- **Injection tests (plan section 5):** 11 tests; 8 pass, 3 fail (XML parsing, expansion bombs, wrong JSON types),
  all tied to SEC-031, SEC-038 and SEC-039. About 40,000 hostile requests on 74 routes found no SQL, command,
  path, header, log or email-header injection and no mass assignment.

## Next

BIO-810 fixes the findings, highest severity first, each with a test that fails without the fix. SEC-023 and
SEC-035 (High) and SEC-024, SEC-025, SEC-027 and SEC-028 are done; SEC-026 needs an owner decision, and the Low findings come next. Their details must be worked out again in the same way.
