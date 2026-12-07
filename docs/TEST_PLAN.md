# Battle It Out --- Test Plan

**Version:** 1.3 (BIO-404 HTTP boundary regressions; CN-029)\
**Status:** Baseline test strategy\
**Date:** 2026-11-26

> **Owner change notice (2026-11-24):** the Python runtime target is now the latest stable CPython (3.15.2 tested; 3.13 remains in the matrix) Java bots are removed (the Java engine server stays), the project license is AGPL-3.0 (same as the Battlecode scaffold) and the bot rules are the engine's own (imports `random`, `math`, `enum`, `battlecode26` only; this replaces any "standard library" wording). See [`CHANGE_NOTICES.md`](CHANGE_NOTICES.md) CN-001 to CN-004. The text below is unchanged.

## 1. Test objectives

Prove that the Battlecode scaffold is reproducible, Python 3.13
compatibility is real, participant bots execute safely, bot failures are
separated from platform failures, tournament rules are
deterministic/auditable, and role/privacy/deadline rules cannot be
bypassed.

Testing begins with local engine/runtime tests. Web/API testing follows
only after the execution foundation passes.

## 2. Test environment

### Required environments

-   Clean Linux development environment matching the agreed supported
    OS.
-   Approved Python 3.13 patch release.
-   Pinned Battlecode engine/client/package versions.
-   Isolated worker image matching production.
-   Test database, queue, object storage emulator or staging bucket, and
    email sandbox for later phases.

### Test fixtures

-   Reference/example Python bot.
-   Minimal valid `bot.py`.
-   Syntax-invalid bot.
-   Missing/incorrect entrypoint bot.
-   Import-failing bot.
-   Bot that crashes during execution.
-   Bot that intentionally exceeds time limit.
-   Bot that exceeds memory/instruction limit.
-   Bot that completes normally.
-   Simulated engine/worker failure.
-   Two teams with known bot versions and maps.
-   Fixture tournaments for normal round, final, qualification cutoff
    tie, archive, and deletion.

### Version evidence

Record exact Python, engine, client, package, OS, worker image digest,
and dependency versions in each test report. Never report "Python 3.13
compatible" based only on local interpreter availability.

## 3. Critical test cases (8)

### TC-01 --- Clean scaffold install and Python 3.13 compatibility

**Jira:** BIO-101 / BIO-102\
**Priority:** P0\
**Steps:** 1. Start from a clean checkout and clean environment. 2.
Install using documented setup instructions. 3. Verify pinned
interpreter and package versions. 4. Run scaffold smoke tests and
reference Python bot. 5. Run Java local baseline to ensure existing
engine behavior was not broken. **Expected:** - No reliance on a
developer's global packages. - Setup completes from documented
commands. - Python 3.13 runtime starts the Python bot successfully. -
Engine/client/package versions match approved matrix. - Existing Java
baseline still runs. - Any incompatible dependency is identified and
pinned/replaced with evidence.

### TC-02 --- Single-file bot validation and version activation

**Jira:** BIO-202 / BIO-EPIC-05\
**Priority:** P0\
**Steps:** 1. Upload valid `bot.py`. 2. Upload wrong filename, ZIP,
syntax-invalid file, missing entrypoint, and import-failing file. 3.
Upload a valid replacement. 4. Upload an invalid replacement after a
valid version is active. **Expected:** - Only one file named exactly
`bot.py` is accepted. - Invalid files are rejected with actionable
reason. - Valid submission becomes active. - Latest valid version
supersedes previous valid version. - Invalid replacement never replaces
active version. - Every version and validation outcome remains in
history.

**HTTP checks (BIO-504 / CN-040):** single multipart file, supported filename
or flat ZIP, missing/duplicate fields, size limits (including the expanded ZIP),
actionable static rejection and retained history, foreign tournament scope,
stored-deadline closure and reopening on extension, same-key retry and
conflict for a different body. Rejected static versions never queue a check.

### TC-03 --- Two-bot match and resource enforcement

**Jira:** BIO-203 / BIO-204 / BIO-205\
**Priority:** P0\
**Steps:** 1. Launch two independent valid bot submissions through the
actual engine. 2. Record exact bot versions, map, seed, engine/runtime,
and resource measurements. 3. Run bots that exceed each configured
resource limit. **Expected:** - Valid bots complete a match. - Each bot
is isolated from the other and host services. - Global
time/memory/instruction limits are enforced. - Limit breach is
classified as bot failure and produces automatic loss. - Numeric limits
are documented only after benchmark approval.

The BIO-204 control command in the [match runner guide](../backend/match_runner/README.md#tests)
records repeatable fixture timings, CPU and memory usage with the sandbox
and interim limits active. The control sample verifies measurement. DEC-04
requires representative bots, maps and target hardware to approve limits.

### TC-04 --- Bot failure versus platform failure

**Jira:** BIO-205 / BIO-306\
**Priority:** P0\
**Steps:** 1. Inject bot crash, timeout, and instruction-limit
violation. 2. Inject engine crash, worker crash, and infrastructure
error. 3. Observe match state and retry behavior. **Expected:** -
Bot-caused failure produces automatic loss; no rematch/platform retry. -
Platform failure is classified separately. - Platform retry preserves
map and exact bot versions but uses a new random seed. - Retry cap is
enforced and Admin alert is created. - Duplicate job delivery does not
duplicate result or bracket advancement.

### TC-05 --- Match automation, tie-breaks, and bracket progression

**Jira:** BIO-301 / BIO-302 / BIO-303 / BIO-304\
**Priority:** P0\
**Steps:** 1. Generate bracket with an odd and even number of human
teams. 2. Include house-bot filler scenarios. 3. Start round and allow
sequential matches to complete. 4. Force a normal-stage tie and a final
tie. 5. Force qualification cutoff tie. **Expected:** - Pairings and
automatic byes follow approved rules. - Human teams receive bye
priority. - House bots cannot become champions or advance as human
teams. - Normal tie invokes one tie-break map. - Final tie invokes three
tie-break maps sequentially. - Remaining tie invokes automatic 50/50
coin flip, visibly recorded and audited. - Qualification draw occurs
only after scores/slots finalized; displayed and logged. - Winners
advance exactly once.

Scoped HTTP result checks (BIO-603 / CN-034) exercise pending draws, real
stored bracket advancement, byes, a paused match without a result and a recorded
four-game final resolved by coin flip. Repeated reads preserve the result and
stored draw. Current sessions, access revocation, archived history and generic
hidden/missing refusals are tested with disposable PostgreSQL accounts.

The bracket's map projection (BIO-705 / CN-081) returns the recorded main-game
and tie-break names under the same access rules, including after archive. A
mobile keyboard test opens the participant's map section and verifies the
three final tie-break names in order.

Per-round map verification (BIO-304 / CN-080) changes a fixture map after the
draw and checks for `409` with a ready round and no queued job. A missing
catalogue returns `503`. Repair lets the original key queue exactly one job.
The configured worker test changes a map after enqueue, verifies the failed
job starts no game, restores the map and verifies one completed game. A later
duplicate for the completed round plays no games.

CN-104 uses a JAR with a damaged map entry to check the shared catalogue
error. The same fixture verifies that `check-worker` returns a structured
failed engine check and leaves the service directory absent.

### TC-06 --- Registration, invitations, and deadline transitions

**Jira:** BIO-EPIC-05 / BIO-EPIC-06\
**Priority:** P1\
**Steps:** 1. Import official roster. 2. Attempt registration with
unknown email, invalid code, expired code, and valid code. 3. Retry with
correct details after invalid attempt. 4. Complete verification and
registration. 5. Extend registration deadline and test unused code. 6.
Attempt registration after final close. **Expected:** - Only official
email/code pair succeeds. - Invalid attempt does not consume code or
permanently block user. - Successful registration locks
email/team/member number/role. - Unused codes expire at close; extension
preserves them until new deadline. - Incomplete registrations are
excluded at deadline. - Only Admin can revoke/replace compromised code.

CN-111 advances the clock to the cutoff while the roster transaction is
waiting. The library rejects both claim and confirmation, keeps the code
and pending entry intact, then accepts both after a deadline extension.

**Roster HTTP checks (BIO-501 / CN-044)** cover CSV/JSON imports, partial
row rejection, identical-key retry, live Organizer scope and revocation,
CSRF, optimistic corrections, a locked claim, and exclusions after the
stored registration deadline.

**Public registration checks (BIO-405 / BIO-502 / CN-141)** run steps 2–6 over
HTTP against PostgreSQL: unknown email and wrong code share one refusal,
nothing is consumed, closed registration is refused, a retry after an
interrupted request completes, verification requires the token and password,
and an extension revives a late verification. They also cover CSRF, staff and
suspended accounts, the shared password limit and two simultaneous
registrations. CN-183 runs an HTTP scenario from an unknown address and wrong
code through expiry, confirmed Admin extension, reuse of the same unused
code, verification and the final exclusion report. It checks that extending
registration preserves the submission deadline and that the pending account
cannot sign in at the final cutoff. CN-142 covers the registration and
verification screens. Provider delivery is tracked separately.

**Invitation staff HTTP checks (BIO-502 / CN-049)** cover one-time initial
issuance, Admin revoke/replace, same-scope and cross-scope permissions, CSRF,
metadata listing without plaintext, rejection of the replaced code by the
registration library, and expiry and revival under the current deadline.

**Team profile HTTP checks (BIO-503 / CN-045)** cover verified-member order,
no contact data, pending verification, same-tournament team and cross-
tournament refusals, Organizer revocation, archived visibility and the
existing library's size and name-lock rules.

### TC-07 --- Permissions, privacy, audit, and deletion

**Jira:** BIO-EPIC-04 / BIO-EPIC-05 / BIO-EPIC-06\
**Priority:** P0\
**Steps:** 1. Test Admin, assigned Organizer, unassigned Organizer,
participant, and unrelated participant. 2. Attempt cross-tournament
access and source-code downloads. 3. Attempt Organizer source
modification and invitation replacement. 4. Request account deletion
while team active; cancel; request again and execute after team is
inactive. 5. Delete/restore archived team and permanently delete
tournament. **Expected:** - Every operation respects role and tournament
scope. - Other teams' source code is never accessible to participants. -
Organizer may download assigned source but cannot alter/activate it. -
Only Admin revokes/replaces code, restores team, and permanently deletes
tournament. - Queued deletion can be cancelled; deleted participant is
removed from historical roster display. - Results/brackets/standings
remain unchanged by participant/team deletion. - Audit logs are
immutable and retained after tournament deletion.

**Route permission matrix (BIO-410 / CN-143)** sends real session requests to
every API route and method. Anonymous callers reach only public routes; writes
require CSRF; an outsider and a foreign Organizer receive the same answer for a
hidden and a missing resource; participants, other teams and assigned
Organizers are refused wider operations; refusals leave every store and feature
table unchanged; and each readable route answers its intended role.

#### TC-07 access-control contract cases --- BIO-406 / BIO-410

These are the local API acceptance cases for the account and assignment
contract. CN-154 adopted one role per account. The suite exercises current
scope with real PostgreSQL transactions and session-authenticated HTTP.

| Case | Request / setup | Expected result |
|---|---|---|
| AC-01 | Anonymous requests to every user/role/assignment route | `401`; no directory or assignment data |
| AC-02 | Admin lists/reads users and roles; Organizer/participant tries the same with known and unknown user IDs | Admin sees only documented summary fields; non-Admins always get `403` before target lookup; own profile stays on `/me` |
| AC-03 | Client adds role, scope, captain flags or grant-author fields to public registration, profile or assignment bodies | Rejected; no staff grant, membership or caller-controlled `Actor` |
| AC-04 | Admin grants a legal role set, including a same-role no-op and an identical idempotent retry | One effective transition/audit event at most; stable revision on no-op; roster locks and membership unchanged |
| AC-05 | Unknown/duplicate roles, illegal role combination under the chosen policy, unverified/suspended/deleted target, stale revision, missing reason/confirmation, or changed payload under the same key | `400` or `409` per contract, no partial grant or audit; exact status selected by the documented validation category |
| AC-06 | Concurrent Admin removals that would leave no active Admin | One must conflict; last-active-Admin invariant survives concurrency |
| AC-07 | Admin assigns an eligible Organizer; retries; revokes; reassigns | One active pair, no duplicate event on no-op/retry, increasing collection revision on changes, new ID after revocation |
| AC-08 | Unassigned Organizer guesses a tournament; participant lists assignments; assigned Organizer attempts assignment writes | Hidden/missing tournament both `404`; visible but forbidden operation `403`; no email/profile expansion |
| AC-09 | Assignment ID from another tournament; Admin assigns an ineligible account or deleted tournament | Cross-tournament child `404`; ineligible/deleted state `409`; no new assignment |
| AC-10 | Revoke creator assignment, then use old session/token or idempotency key to edit/resubmit or download source | Denied by current scope; `created_by`, cached claims and stored responses cannot restore authority |
| AC-11 | Remove Organizer role while assignment creation races; later restore role | No effective assignment survives removal; relevant revisions advance; no old assignment revives; current authorization checked at mutation commit |
| AC-12 | Build participant Actor from unverified claim, verified member, captain, and unrelated team | Only verified membership supplies scope; only the current captain can upload under the interim default; no unrelated source access |
| AC-13 | Fail audit/outbox persistence during role/assignment mutation, then retry; delete tournament afterward | No unaudited committed change; at most one transition/event; redacted permanent audit survives tournament deletion |
| AC-14 | Assigned Organizer reads source then attempts upload/activation, code replacement or approval | Read is allowed and staff source read audited; forbidden mutation remains forbidden despite assignment |

CN-139 exercises the creator revocation rules in AC-10. The shared library
refuses listing, reading, editing, approval submission, roster import and
creation retries without a current assignment. The session tests confirm
hidden responses after revocation and successful retry after an interrupted
initial assignment write.

CN-157 covers AC-02, AC-04, AC-05, AC-06 (two Admins stepping down at once),
sequential role revocation in AC-11 and rollback in AC-13. The route matrix
covers AC-01. Registration, assignment and role input tests cover AC-03.
Existing verified registration, role matrix and submission reads cover AC-12
and AC-14.

CN-140 executes the assignment parts of AC-07, AC-08, AC-09 and AC-13 over the
Django API: grant, no-op, retry, revoke and reassignment; hidden and forbidden
requests; cross-tournament, ineligible and deleted targets; and rollback when the
audit write fails. A PostgreSQL test holds one writer uncommitted while a second
uses the same revision, and requires a conflict. CN-158 and CN-185 verify
assignment cleanup and retained audit after deletion for AC-13.

CN-186 runs AC-11 with two Admin sessions and confirms PostgreSQL blocks the
second request. A committed grant is revoked by the role change. If the role
change commits first, the grant conflicts. The reinstated Organizer needs a
fresh assignment in both cases. CN-134 proves restore across the eight
PostgreSQL adapters, and CN-135 checks recovery of both leases with a single
official result after a worker exits.

#### Implemented audit read subset (BIO-610 / CN-042)

PostgreSQL HTTP checks cover own-team submissions and disputes, currently
assigned Organizer scope and revocation, Admin-only global access and
retained deletion audit. Pagination, deterministic ordering, shared hidden
responses and redaction are verified across the web and legacy sources.

### TC-08 --- Replay, notifications, archive, and recovery

**Jira:** BIO-305 / BIO-EPIC-06 / BIO-EPIC-08\
**Priority:** P1\
**Steps:** 1. Complete matches and generate replay artifacts. 2. Verify
replay access for authorized tournament users and denial for
unauthorized users. 3. Disable participant email preference and trigger
match result/deadline events. 4. Archive tournament. 5. Verify replay
deletion and historical result visibility. 6. Simulate notification
delivery failure and restore from backup in staging. **Expected:** -
Replay works for authorized users before archive. - Archive deletes
replay binaries; no role can recover them. - Match results, brackets,
standings, and match history remain visible to authorized signed-in
users. - Dashboard notifications are created regardless of email
preference. - Email delivery follows preference and retries failures. -
Backup/restore procedure recovers critical state without corrupting
match references.

CN-110 changes an account preference during address lookup and checks that
the provider receives no call. A second case holds both worker attempts
across a lease expiry and verifies the earlier receipt cannot settle the
replacement attempt.

CN-190 exercises the configured service's email delivery path and a real
PostgreSQL outbox with a fixture provider. Two signed-in participants keep their
dashboard copies through the outage. The opted-in delivery waits for backoff,
keeps its idempotency key on restart and settles once. The opted-out participant
has no queued delivery. A permanent failure also exercises a failing Admin
alert, its retry and its retained receipt.

CN-102 restores a PostgreSQL dump and private service tree to a new root.
Compare the authorized match log, match result, bracket, pinned submission
history and download digest, and account scope before and after restore.
The Django regression also removes the restored file and verifies `503`
while the original remains present.

CN-106 restores a completed match before the vault catalogues its replay.
The service pass collects the restored worker copy, verifies its bytes and
digest, preserves the official match state and skips duplicate collection
on the next pass.

CN-114 verifies a disposable PostgreSQL custom dump and file archive before
restoring and comparing both. Incomplete manifests, changed bytes and
unreadable archives with a matching digest fail preflight.

CN-209 checks the 30-day boundary, dry run, incomplete captures, links,
and expiry retry after an interrupted deletion. A PostgreSQL 18.7
rehearsal expires an old copy, verifies and restores both retained
artifacts, checks all eight storage targets and verifies that the restored
incident audit rejects mutation. The protected newer account deletion
record is reapplied to the restored database.

CN-121 verifies existing email-alert handoffs after import, new receipts
from a separate service process and concurrent import of the same record.
A malformed receipt aborts its batch. A process that exits before commit
leaves the receipt absent so the import can retry. Import and receipt writes
preserve the first recorded handoff time.

CN-122 migrates a legacy inbox with read state, preferences and a pending
email. It uses authenticated HTTP and the retry worker against PostgreSQL,
checks concurrent same-key publication, and exits a subprocess before its
transaction commits. The retry creates exactly one complete notification.

CN-124 directs the PostgreSQL notification store to an unavailable local
socket. The API returns a redacted 503 and correlates it with a request ID.
After restoring the connection, the same preference update succeeds.

CN-125 dumps a disposable database with migrated queue, notification and
email-alert receipt stores. It restores into a new database and state
root. It compares all three stores, the existing brackets, readiness and
the Admin Operations response. The legacy file copies stay outside the
restored fixture's active state to verify the SQL configuration.

#### Implemented replay download subset (BIO-605 / CN-032)

`backend.webapp.tests_replays` checks byte-identical streamed attachments,
current roster and explicit Organizer scope, safe errors, revoked access,
damaged replay incidents and archive refusal. It exercises archive during
file verification, confirms vault file deletion on disk and preserves bracket
and match history. The real-engine `test_replays` suite separately exercises
collection and purge for native engine output in a temporary vault.

The match-log HTTP checks (CN-046) verify both team sides, explicit Organizer
revocation, Admin metadata, attempt selection and archived scope. The endpoint
refuses changed bytes, symlinks and a log linked to the wrong game. The
structured-log suite exercises the same writer with real engine games.

#### Implemented deadline notice subset (BIO-602 / CN-041)

Web tests exercise current Admin authorization and CSRF, independent deadline
ordering, immutable entry pins, locked-setting override, affected roster
counts, private dashboard notice with email switched off, committed-action
retry and an outage of the notification store. Maintenance republishes a
pending notice. A failed acknowledgement after publication does not duplicate
the audit, dashboard item or email outbox. The timer regression extends the
deadline after a tick reads the tournament and verifies no early draw or pins.

#### Implemented archive HTTP subset (BIO-606 / CN-035)

The archive tests exercise exact JSON confirmation, session CSRF, Admin and
explicit Organizer access, audit capacity, repeated requests and generic
hidden/deleted responses. Replays are checked on disk and the fixture bracket
and results survive. An injected failed purge leaves the tournament archived;
scheduled retry can finish the vault purge. The targeted replay, tournament
and services suites also run native engine workflows in temporary directories.

#### Implemented notification HTTP subset (BIO-607 / CN-030)

`backend.webapp.tests_notifications` runs 17 cases with real PostgreSQL accounts
and temporary legacy notification/registration state:

- Recipient-only feeds and read/unread mutation: another team and a same-team
  member's notice have the same `404` as a missing ID. Staff privileges do not
  grant inbox access. Explicit participant links prevent numeric Django/roster
  ID collisions; removing the link takes effect on the next read/write.
- Bounded offset pages, equal-time ordering, tournament/unread filters and
  counts, empty unknown-tournament results, rejection of malformed/duplicate/
  unknown query parameters, and omission of provider/recipient/internal fields.
- Absolute-state read/unread and email-preference retries preserve timestamps
  and avoid duplicate audit; a failed preference audit rolls back the write.
  Dashboard-disable attempts, non-booleans, identity injection, invalid JSON
  and unsupported media are refused without changing state.
- Real login/session CSRF on both PATCH routes, successful token-bearing
  mutations, anonymous/deactivated denial, method errors and no-store/request-ID
  envelopes. Historical personal notices remain readable without tournament
  scope.
- HTTP-disabled email is seen by a fresh service runtime, which skips queued
  deliveries; new roster-derived team notices still appear once in the feed.
  Injected provider failure leaves dashboard notices intact.

#### Implemented browser subset (BIO-703 / CN-031)

The Playwright suite uses real Django sessions and disposable PostgreSQL accounts
with isolated notification data. It verifies direct dashboard/inbox links,
timezone-labeled deadlines, tournament-scoped previews, historical personal
notices, inbox pagination, keyboard filtering, read and email preference
persistence across reload, account isolation on logout, and the unlinked-account
refusal. Desktop and mobile layout checks are covered in the local browser suite.

#### Implemented announcement subset (BIO-607 / CN-052)

The Django suite tests publishing through an assigned Organizer session with
CSRF, current scope on retries, verified-roster audience selection, and
email opt-out. It asserts one audit event, receipt and inbox entry per
recipient, rollback on audit capacity failure, archived-state refusal and
deletion of announcement content with retained audit metadata.

#### Browser lifecycle subset (BIO-611 / CN-074)

The browser disables a linked participant's email preference in account
settings, confirms an Admin override and deadline extension, then verifies
both dashboard notices with `email_status: disabled`. The archive flow
checks the exact downloaded fixture replay, HTTP `410` after confirmed purge,
and equality of the official result payload before and after archive.

Full TC-08 still requires a real provider, production outage and backup/restore
drill. General staff recipients, dispute notices and
notification-store migration remain open. Web tests require explicit module
labels in the webapp README.

The Organizer decision feed (BIO-607 / CN-088) reads recent approvals and
rejections from committed history. HTTP tests verify order, rejection reason,
other-role denial, another assigned Organizer's empty feed and revocation.
The browser exercises rejection, resubmission and approval before verifying
the decision history in the Organizer console.

## 4. Additional test categories

The **Frontend build** check runs `npm ci` from the lockfile and
`npm run build` on Ubuntu 24.04 with Node.js 26.13.1 for frontend and
workflow changes to `main` (BIO-804 / CN-075). Browser and backend checks
have separate entry points. The **Backend unit matrix** check follows the
execution lock's Python families and uses `backend/run_tests.py --matrix`
on Ubuntu 24.04 for backend and workflow changes to `main` (CN-076).
The **Web and browser tests** workflow runs Django and Chromium Playwright
with disposable PostgreSQL 18.7, Django and Vite services (CN-077).
The **Battlecode engine smoke test** uses bubblewrap and JDK 21 on Ubuntu
26.04 (CN-078). It runs private live-board and replay integration sequentially
with each Python family in the execution lock and rejects skips (CN-082/118).
The native fixtures verify the recorded Python family, private board updates,
replay access and archive purge with the completed bracket retained. **Full Battlecode engine integration** (CN-090)
runs `backend/run_tests.py --integration --require-no-skips` on a separate
Ubuntu 26.04 runner per locked Python family. It can be dispatched from
Actions and also runs on PRs modifying its own workflow. Games run in
sequence on each host. The replay tests use the job's interpreter and the
default-runtime fixtures exercise the configured primary launcher. CN-113
pins the exact CPython patch for each family in both backend workflows.
The local matrix still accepts family selectors. CN-133 also starts
a disposable PostgreSQL service for routine smoke. The step migrates and
initializes all eight configured stores, then runs the real worker drain,
restart and isolated archive on the pinned primary Python. Skips or a
failed lifecycle fail the hosted check. The four-family full suite keeps
its standard configuration.

### Unit tests

-   Deadline state transitions.
-   Invitation code validation and consumption.
-   Submission validation and active-version selection.
-   Role/scope policy functions.
-   Bracket advancement idempotency.
-   Tie-break map selection and coin-flip result recording.
-   Notification event generation.
-   Archive and deletion services.

### Integration tests

-   Python runner ↔ Battlecode engine.
-   API ↔ database.
-   API ↔ object storage.
-   Queue ↔ isolated worker.
-   Worker ↔ result/replay persistence.
-   Notification outbox ↔ email provider.

### Security tests

-   Path traversal and malicious filenames.
-   Archive/ZIP upload rejection.
-   Bot filesystem/network escape attempts.
-   CPU/memory exhaustion and process spawning abuse.
-   Secret/environment-variable exposure.
-   Cross-team/cross-tournament IDOR.
-   Unauthorized file download.
-   Rate limiting on login and invitation validation. The PostgreSQL API
    suite checks independent source and account failure limits and twelve
    valid sign-ins on one source (BIO-405 / CN-093).
-   SQL injection/XSS/CSRF as applicable to selected auth model.
-   Audit tampering attempts.

Private source and bundle downloads (BIO-408 / CN-085) verify exact
streamed bytes, ZIP members, length, filename and `private, no-store`.
Requests outside current scope receive JSON refusals. The browser suite
checks the existing staff source download and audit flows.

The own-account profile checks (BIO-405 / CN-096) verify the private
response for each effective role, an unlinked account and an anonymous
request. They cover pending verification, deleted tournaments, revoked
Organizer assignments and the shared participant notice preference.

### Reliability/load tests

-   Repeated matches on one worker.
-   Worker crash during match.
-   Queue redelivery and duplicate completion.
-   Multiple tournament queues and expected concurrent match load.
-   Database/Redis/object storage outage.
-   Notification provider outage.
-   Backup restore and replay purge job recovery.

CN-166 checks that waiting for the host does not shorten an attempt's lease,
that a worker replaced while waiting plays nothing, and that the launcher runner
asks before it plays.

The worker-loss regression (BIO-802 / CN-083) exits a disposable worker
process after the queue job and game attempt are recorded. The replacement
defers until the match lease expires, records `worker_lost`, and retries
using the pinned map and submissions. A second delivery writes no new
results or advancements. Simulated game results keep the case independent
of engine process timing. Target-host engine cleanup and throughput still
need separate evidence. CN-135 runs the same worker-loss case with
real PostgreSQL queue and match tables. The replacement sees the live
match claim when the queue claim expires, defers until both leases
expire, and completes the round once. Another delivery changes no
game or advancement.

CN-123 imports a claimed job, reclaims its expired lease and rejects a
completion from the old owner. Concurrent producers and a database constraint
prevent duplicate live jobs. A worker process exits before committing a claim,
and the replacement gets the original job on its first attempt. The
real-service rehearsal also runs with PostgreSQL queue and notifications.

CN-137 holds the PostgreSQL queue state row lock while a separate
connection takes a snapshot. That snapshot returns the last committed
state. A producer also commits between the reader's metadata and record
queries. The first snapshot remains internally consistent and the next
snapshot includes the new job.

CN-126 imports a tournament with a pending deadline notice and compares
the full restored state. It checks notice publication, an idempotent retry,
concurrent draft creation and an exit before commit. The native worker drain
and archive also run with tournaments, queue, notifications and alert
receipts in PostgreSQL.

CN-127 imports a private roster with an existing import receipt, failed
claim and pending invitation claim. It verifies identical retries, membership
confirmation, concurrent roster imports and claim attempts, and an invitation
that remains usable after a process exits before commit. The same native
service rehearsal passes with PostgreSQL registration storage enabled.

CN-130 imports an active version, validation and tournament pin, then
verifies an identical upload retry and a scoped download from the restored
metadata and private bytes. Concurrent retries keep one version. Exiting
after the file write and before SQL commit leaves the upload path safe to
reuse. The native rehearsal runs with PostgreSQL submission metadata.

CN-132 round-trips a legacy match with an active attempt, a bracket,
a series and a pinned map pool. The original lease blocks an early
replacement. An expired claim is replaced exactly once and the stale
completion is ignored. Concurrent claims and process exit before the
first attempt commits leave one current owner. The native worker drain,
restart and archive test also runs with all eight PostgreSQL stores.

The real-service rehearsal (BIO-802 / CN-092) uploads four bots and queues
two tournaments with distinct pinned map pools on one worker. It verifies
sequential completions, tournament-specific match notices and live/replay
artifacts, an idle redelivery check and an archive that preserves both
official brackets and the other tournament's artifacts. The rehearsal uses
fixture bots and disposable local state. CN-116 sends SIGTERM after an
unfinished native board is visible. The worker finishes that round and
leaves the next round unclaimed. A new worker completes the queued round
exactly once. Target-host supervision and capacity remain open.

CN-211 starts the configured native worker in a transient local systemd
service with the deployment template's mixed kill and restart settings.
It kills the main worker during an unfinished game, waits for Java and
the fixed engine port to clear, and observes one automatic restart. It
advances the queue lease in the disposable PostgreSQL database and
checks that the new worker defers until the match lease expires. The
next attempt retains the map and bot pins and records `worker_lost` as
a platform failure. Round redelivery keeps the official result and
each team's result notice. [Run the rehearsal](../backend/webapp/README.md#native-worker-supervision-rehearsal).

The BIO-409 worker preflight (CN-097) runs under the local service account.
The success and missing-JAR cases verify JSON check results, exit status and
the absence of new service state. The success case starts the pinned Python
inside the same sandbox used by the runner. Service regression coverage checks
that the normal worker and maintenance paths still process tournaments.
CN-136 tests real PostgreSQL worker checks before and after initialization,
when a worker connection is unreachable, and after recovery. The check
emits status only and leaves the configured service directory absent.

CN-134 seeds a disposable browser fixture in file mode and imports
its eight stores into PostgreSQL. Capture the PostgreSQL custom dump and
private state archive and verify both through the preflight. Restore into
a separate database and root. Move the restored copies of the old store
JSON outside the active fixture. Compare complete store state and readiness,
Admin Operations, verified submission and replay downloads, and the official
attempt log. An archived replay copied back into the restored vault
remains inaccessible and housekeeping removes it.

CN-129 synchronizes two real gzip copies just before committing the same
match replay. Identical copies return the same record. Different copies
preserve the first committed digest and bytes, and the rejected copy leaves
no staging file. Native replay download and archive cases still run.

CN-131 imports a private replay index containing available and purged
artifacts, verifies a scoped read, and removes a restored archived file.
Concurrent collectors retain one record. A child exits after the replay
file is replaced and before SQL commit. A replacement collects it
successfully. Native lifecycle tests also use the PostgreSQL index.

The archive maintenance outage case (BIO-606 / CN-105) removes the engine
JAR after an interrupted purge of a completed tournament. The maintenance
pass still clears the archived replay and live board, retains unrelated
files and official match state, and reports the engine catalogue error.

## 5. Pre-demo checklist

### Participant team and submissions (BIO-704 / CN-053)

Playwright uses real Django sessions to check the private roster and
bracket standing, tournament selection across console links, a locked
deadline, and the captain-only upload form. It submits an invalid replacement
and a queued version to the local API, expands the validation finding and
checks that the previous valid version stays active.

### Bracket, results and replay (BIO-705 / CN-054)

The browser fixture opens a scoped bracket, navigates to a recorded final,
checks its four games and displayed 50/50 result, and downloads a disposable
native-format attachment. It archives the fixture and verifies that the
download disappears while the recorded result remains. A participant sees
only their available tournaments and can open a pending bracket.

### Admin approval queue (BIO-707 / CN-055)

Playwright checks a confirmed approval, a reasoned rejection and a stale
review against the actual tournament API. It verifies that decided
tournaments leave the queue, a stale review requires reloading and a
participant cannot open the Admin screen.

### Organizer tournament management (BIO-706 / CN-056)

Separate Organizer and Admin browser sessions exercise the real draft,
submit, reject, edit, resubmit, approve and manual registration-opening
flow. The browser suite also verifies that an unassigned Organizer's
direct tournament link is refused and a participant cannot open draft creation.

### Staff announcement screen (BIO-607 / CN-057)

The browser test drops the HTTP response after the disposable API publishes
an announcement. The unchanged retry keeps the same key and counts. The
verified participant sees one copy and cannot open the staff form.

### Global audit screen (BIO-707 / CN-058)

Playwright pages through real audit results, filters by a deleted
tournament ID, expands its retained action and verifies that the
participant route refuses access and raw audit reasons stay private.

### Admin deadline controls (BIO-707 / CN-059)

The browser checks confirmation for an override, records an extension,
verifies unchanged and updated dates through the API, and opens both
notices in a verified participant inbox. A participant cannot open the
Admin controls.

### Admin invitation controls (BIO-707 / CN-060)

Playwright confirms replacement and revocation through the live local API.
It checks that the new code can be dismissed, list metadata excludes both
its plaintext and the reason, and an Organizer cannot open the Admin
controls.

### Organizer roster screen (BIO-706 / CN-061)

Playwright uploads CSV and JSON against the real roster API, checks a
redacted row rejection, corrects an unlocked entry and sees the
registration report. A claimed entry stays locked and a foreign
Organizer link shows no roster.

### Organizer round controls (BIO-706 / CN-062)

Playwright selects a stored map pool, confirms a draw after the fixture
deadline and confirms the ready round separately. It verifies round
queueing and refusal for an unassigned Organizer. The browser fixture
uses a synthetic map catalogue and leaves the worker stopped.

### Organizer teams and source download (BIO-706 / CN-063)

Playwright switches between assigned teams, checks verified roster and
bracket standing, downloads a bot and verifies the exact fixture bytes
and associated audit event. A foreign tournament shows no download.

### First invitation issuance (BIO-502 / CN-064)

Playwright verifies that a current assigned Organizer and Admin can issue
first codes for selected eligible entries. Previously issued entries stay
out of the selection. Codes can be dismissed and stay out of the metadata
listing.

### Admin tournament management (BIO-707 / CN-065)

Playwright creates an Admin draft, resolves a stale settings conflict,
confirms direct approval, opens registration separately and follows the
deadline controls link. An unsubmitted Organizer draft has no direct
approval control. Organizer sessions cannot open the Admin creation form.

### Staff archive controls (BIO-606 / CN-066)

The browser checks archive confirmation for Admin and assigned Organizer
sessions, refusal of an unassigned Organizer, a pending-purge receipt and
successful verification after reload. The Admin path downloads a disposable
replay before archive, verifies its link disappears after archive, and opens
the retained match result. The Django archive suite tests on-disk purge
failure and maintenance recovery.

### Admin roster and teams (BIO-707 / CN-067)

The browser opens Admin roster and team views from tournament settings,
imports a disposable roster entry and checks a verified team profile, source
bytes and the Admin download audit event. An Organizer opening the Admin
URLs receives an access error before the page requests scoped data.

### Admin Operations triage (BIO-604 / CN-068)

The browser checks incident attempts and pending alerts for a disposable
paused match, a dead job's type and failure count, and a fresh response after
refresh. A participant is refused before operations data is requested at
either console address.

CN-099 compares each worker and email status row to the refreshed Admin
operations response and checks navigation and layout at a mobile viewport.

CN-138 confirms both recovery actions from Operations, including keyboard
focus and cancellation. HTTP regression cases check Admin scope, CSRF,
confirmation, a stale incident, a live round job and rollback after the queue
write. A worker completes the resumed game with the original map and pins and
advances the bracket once. Dead job revival preserves the job ID and key.

### Participant account settings (BIO-702 / CN-069)

The browser opens `/account/settings` as a linked participant, changes the
email preference by keyboard, confirms persisted state in the inbox and
verifies that a dashboard notice is still present. An unlinked account sees an access
message. Staff sessions reach the guard before a preferences request.

### Dedicated sign-in (BIO-702 / CN-070)

The browser opens sign-in from the public guide, uses a provisioned account
and reaches the dashboard. Revisiting `/login` with an active session also
opens the dashboard. Invalid credentials keep the sign-in form and display
the matching API request ID. The suite continues to exercise protected
deep links through sign-in.

### Registration screens (BIO-702 / CN-142)

At a mobile width the browser opens registration from the landing page, sees a
password mismatch and the roster mismatch message, then claims a place with a
code issued over the Admin API. With no email sender it reads the link from the
`verification_link` command, sees a wrong password refused, verifies, signs in
with the email and opens the tournament dashboard. The sign-in error colour is
checked. A formal accessibility pass over these screens remains open.

### Whole-tournament web acceptance (BIO-708 / BIO-802 / CN-144)

```bash
BIO_INTEGRATION=1 backend/.venvs/web/bin/python backend/webapp/manage.py test backend.webapp.tests_acceptance
```

Needs PostgreSQL, the pinned engine JAR, JDK 21, the primary Python worker
environment and the sandbox. The fixture points the API and service subprocesses
at the same eight adapters in Django's disposable test database. Private files
go to a temporary directory. It follows FLOW-02 to FLOW-06 and tournament
archive and deletion from FLOW-08 over HTTP, with a real deadline extension,
notice preferences, automatic scoped results and destructive-action refusals.
Engine smoke runs it on backend changes and fails if it is skipped (CN-170/185).
The deterministic results suite also repeats a tied round, archives it and
permanently deletes it. The coin flip runs once and its audit entry survives.

CN-188 uses both standalone Python and a flat bundle with its approved
biohelpers 1.0.0 dependency. It checks the real worker's validation and
activation, the rejected version in history, exact official game pins and
the authorized bundle download digest. An opposing captain cannot read the
history or direct download, and an assigned Organizer cannot upload.

### Archived team deletion (BIO-609 / CN-145)

Library, HTTP and browser checks cover the archive requirement, confirmation and
reason, current Organizer scope, loss and return of member access, retained
roster and bracket, staff reads, Admin-only restore, audit entries, no restore
after tournament deletion, and keyboard focus after the change.

### Account deletion (BIO-608 / CN-146)

Library, HTTP, command and browser checks cover queuing while a team competes,
elimination, cancellation, captain transfer, the held captain case, removal of
roster entries, codes and inbox without changing results, anonymised sign-in,
an interrupted execution that cannot be cancelled and completes on retry, and
staff refusal. A deployed schedule and concurrent load are not covered.

### Organizer assignment screen (BIO-406 / CN-147)

HTTP checks cover the Admin-only Organizer list, paging, refused queries and the
absence of contact data. The browser assigns a second Organizer, confirms their
access, revokes it and confirms the tournament is hidden again, at mobile width.

CN-212 supplies an additional API page of eligible Organizers and current
assignments over a disposable authenticated session. Chromium verifies
that a mixed access revision requires refresh, then grants and revokes
an actual Organizer from beyond the first API page. The current access
table locates the new grant on its fifth page.

### Automated accessibility checks (BIO-708 / CN-148)

`npm test --prefix frontend` includes axe-core checks of the account, team and
assignment states at two widths. A pass covers only the automated rules.

### Deletion reapplication (BIO-805 / CN-149)

The command refuses staff, unknown accounts and a blank reason, queues once,
records the reason and the normal processor completes it. The unit templates
were verified with `systemd-analyze`. No restore or timer ran on a target host.

### Invitation code sender (BIO-502 / CN-151)

HTTP checks cover the sender arguments for issuance and replacement, none for
revocation, a failing sender that leaves a usable code and logs neither code nor
address. The browser shows a failed handoff by rewriting the real response. No
real provider ran.

### Deletion requests on Operations (BIO-604 / CN-152)

HTTP checks cover each waiting state, the held team list without contact data
and the truncation flag. The browser reads the queued count as Admin.

### Engine exceptions and blame (BIO-205 / CN-153)

Decision-table tests cover agreement, conflict, shared team names, unknown
threads and unaffected router verdicts. Real matches with a hostile bot assert
that the opponent is never charged, on both sides. Repeat stress runs after a
change to this logic: at least 20 per side on two Python versions.

### New features on PostgreSQL stores (BIO-403, 2026-12-01)

On `main` at `889c9da` with all eight service stores in a disposable PostgreSQL
18.7 database: the 41 browser cases passed; the real-engine web acceptance run
passed; and 59 web tests (account deletion, team lifecycle, accounts,
permissions, roster, team profile and audit modules) passed, each test on freshly
initialised stores. Hosted checks do not repeat the web tests in this mode.
Execution-library suites were added subsequently in CN-178.

### Service library suites on PostgreSQL (BIO-403 / CN-178)

Run `backend.webapp.postgres_library_suite` using Django's test command and a
disposable PostgreSQL connection. It creates a migrated test database and
resets all eight stores for each library case. The usual backend suite still
checks intentionally damaged JSON and restoration of legacy file snapshots.
The hosted web workflow runs the PostgreSQL suite in unit mode. Set
`BIO_INTEGRATION=1` with the installed launcher to include real engine cases.
Retain the separate interrupted-write and concurrency tests for each store.

### Captain deletion without a successor (BIO-608 / CN-155)

Library and HTTP checks cover captainless and inactive teams, staff-only views,
reserved team keys, rejoining, audit entries and unchanged results. They replace
the held-request cases of CN-146 and CN-152.

### Replay disclosure (BIO-305 / CN-156)

A real match with a probe bot checks that indicator and timeline text appear in
the replay and that source, log, exception and path markers do not. Repeat it
when the engine version changes.

### Permanent tournament deletion (BIO-609 / CN-158)

HTTP and command checks cover the preview, state and role refusals, a worker
holding a job, removal from every store and file location, another
tournament's data, identical audit entries before and after, no duplicates,
append-only copies, interrupted completion and pending deadline notices. The
engine acceptance run ends with a deletion of real worker output. The tests also
passed on PostgreSQL stores. Concurrent maintenance during a deletion and
backups are not covered.

### Permanent deletion screen (BIO-609 / CN-159)

At mobile width the browser reviews counts, checks that the button needs both a
reason and confirmation, deletes a disposable tournament, finds it gone from the
list and its audit entries present. The review state is in the automated
accessibility checks.

### Structured match log view (BIO-705 / CN-071)

The browser opens a selected game's log, checks the latest recorded attempt,
requests a missing attempt and returns to the latest log. Disposable data
shows own-team output to a participant, both sides to an assigned Organizer,
and allowlisted diagnostics to an Admin.

### Every console screen (BIO-708 / CN-160)

One browser case opens 32 console routes as an allowed participant, Organizer or
Admin on the seeded fixture and checks each at two widths. A new route belongs
in its list. It checks the state each screen loads in, with the automated rules
only.

### Unstorable text (BIO-801 / CN-164)

Every JSON write route is sent a NUL and both lone surrogate halves in each text
field as Admin, Organizer, participant and anonymous caller. No request may
fail with a server error or change stored data. Unstorable keys, deep nesting,
a form-encoded NUL, ordinary emoji and the parser of every API view are also
checked. A new route is covered once it is in the route matrix.

### Dispute pages (BIO-404 / CN-163)

HTTP checks cover order, both page ends, refused parameters and team scope. The
browser moves between pages using a rewritten first response; no test creates
more than one page of real disputes.

### Tournament picker at 320 pixels (BIO-708 / CN-174)

The browser checks that the list is wider than 150 pixels (it was about 40) and the page does not
scroll sideways. A screenshot review found it; no automated rule would.

### Qualification draw (BIO-303 / CN-173)

Library checks cover one draw per tournament, a repeated identical request, a
refused different one, who may draw and see it, the open-registration and
pinned-versions rules, invalid input, audit and every team being selectable. A
scheduler case checks that unselected tied teams are left out of the pins and the
bracket. HTTP checks cover roles, the member view and invalid requests. The
browser runs a draw at phone width and reads it as a member; both states are in
the accessibility and keyboard checks. TC-05's draw step is covered here. The
method gives no way to prove the choice was not repeated before it was stored;
the record and audit entry are what make it reviewable.

CN-191 checks that the verified members of selected and excluded teams see
their own draw notice. It interrupts delivery after publishing to one group,
retries from maintenance with the engine catalogue unavailable, and verifies
one notice per recipient. It also checks email opt-out, the absence of a
notice for untied teams, and settling a pending draw after permanent deletion.
The Chromium draw scenario opens the resulting notice in the participant inbox.

### Password reset (BIO-508 / CN-172)

HTTP checks cover single use, expiry, forged and foreign tokens, ineligible
accounts, identical answers, both limits, session ending, verification of a
pending claim, closed registration, delivery failure and the operator command.
The browser resets a password with an operator link and signs in. The screens are
in the accessibility and keyboard checks. No real email was sent.

### Verification link resend (BIO-508 / CN-184)

HTTP cases cover an expired link, resend and verification with the original
password, equivalent public receipts for eligible and other addresses, CSRF,
both request limits, a missing roster link and a failed sender. The browser
requests a new link from the pending registration screen and completes the
original claim with the operator fallback. The request and receipt are in the
accessibility suite.

### Source code link (BIO-701 / CN-171)

HTTP checks cover accepted and refused addresses and the session field. The
browser confirms there is no link when unset, then rewrites the session answer
and checks the public and phone console links.

### No house bots (BIO-303 / CN-168)

The bracket suite checks for every size up to the limit that gaps are fewer
than teams and at most one per pair, draws sample sizes, and refuses a
non-human entry. The TC-05 filler scenarios do not apply.

### Keyboard walk (BIO-708 / CN-167)

One browser case presses Tab through every listed route and the public screens
at 390 and 1280 pixels. It requires an outline or shadow on each stop, a visible
part of the stop that nothing covers, and progress past each stop. A new console
route is walked once it is in the route list.

### Inbox keyboard transitions (BIO-708 / CN-204)

The participant browser walk saves the email preference with Space, moves
between pages with Enter and checks focus on both boundary buttons. It
refreshes with Enter and checks the loaded range in a status region. The
Organizer walk pages the staff inbox to an empty page and back after an
actual approval. Both walks check that the invoked paging control retains
focus and remains in the viewport as the list changes height.

### Scripted role acceptance (BIO-708 / CN-205)

Use disposable state. Start the PostgreSQL, Django and Vite fixtures from
the [web test workflow](../.github/workflows/web-tests.yml), then run
`npm test --prefix frontend`. The browser suite covers the web steps below.
Run the native scaffold smoke and the web tournament through the
[engine workflow](../.github/workflows/engine-smoke.yml) to connect the
same flow to the pinned worker and PostgreSQL stores.

| Flow | Role and actions | Expected result |
| --- | --- | --- |
| FLOW-01 | Developer creates the locked environment, verifies the worker and plays a reference game | The native engine runs the approved Python patch, with a classified result and readable replay |
| FLOW-02 | Organizer submits a draft, Admin rejects with a reason, Organizer revises, and Admin approves | The Organizer can open registration after approval. An unassigned account is refused |
| FLOW-03 | Organizer imports and corrects a roster, issues an eligible first code, and the participant registers and verifies | The verified participant reaches the dashboard. Admin can replace a code, and account recovery can complete pending signup |
| FLOW-04 | Captain reads the deadline and active version, tries an invalid upload and submits a replacement | Validation feedback explains the rejection. The last valid version stays active until a replacement passes |
| FLOW-05 | Assigned Organizer selects maps, draws the bracket and starts the ready round | The waiting and queued states are distinct. The worker advances each result once and another role cannot start the round |
| FLOW-06 | Participant reads the result, tie-breaks, permitted logs and replay before archive | The player seeks to a round, and current access governs the other tournament data |
| FLOW-07 | Active participant requests deletion and cancels it with the keyboard | The screen explains the queued state and allows cancellation while the request is pending |
| FLOW-08 | Assigned Organizer archives, Admin restores an archived team and permanently deletes a disposable tournament with confirmation and a reason | Replay access ends at archive. Official results stay available until permanent deletion, and retained audit remains readable by Admin |

For a screen-reader pass, navigate using headings, landmarks and Tab.
Check the sign-in labels and error, the tournament picker, notice status
updates, the replay's round control and text board, staff approval and the
destructive action confirmation. Record the browser, assistive technology,
viewport, announced labels, focus destination and any blocked action.
Include the successful path and one recoverable error in each role.

On the disposable site, Orca 50.3 with Chromium 159.0.8154.6 spoke the
skip link, sign-in error, tournament picker, notification page controls,
replay round updates, the Organizer's scoped refusal, and the Admin
approval and deletion controls. This is local evidence for one browser
and screen reader pairing. Full WCAG acceptance remains open.

### Text spacing (BIO-708 / CN-165)

Each automated screen check repeats with line height 1.5, letter spacing 0.12em,
word spacing 0.16em and 2em paragraph spacing. Text extending past a box that
hides overflow, or a sideways page scroll, fails it.

### Narrow reflow (BIO-708 / CN-162)

The automated screen checks run at 320, 390 and 1280 pixels. The 320-pixel pass
covers WCAG 1.4.10 for the states the suite reaches, not for every state.

### Account and role screen (BIO-707 / CN-161)

At mobile width the browser changes an account's role and back, sees the
refusal for the last Admin and clears it by refreshing, lets a second Admin
give up their own role and lose the screen, and checks that an Organizer is
refused. The list and the change form are in the automated accessibility checks.

### Console navigation accessibility (BIO-708 / CN-072/119)

CN-187 uses long actor and tournament identifiers in the audit feed. At
1280 and 390 pixels, a Chromium regression tabs from the audit table to each
event's details, verifies the focused control remains visible and opens the
last event with Enter. Another test resizes the current console section link
and confirms the keyboard-focused link remains visible in the scrollable menu.

The browser opens a nested Admin screen on a narrow viewport and verifies
that its current navigation section is fully visible without scrolling the
page. Keyboard activation moves focus to the main content. A short desktop
viewport keeps the current section and Sign out visible after resizing.

CN-119 uses axe-core 4.14.1 with WCAG 2.0–2.2 A/AA tags on 19 screens at
390 and 1280 pixels. All 38 states have zero automated violations after
the fixes. Axe flags contrast checks on 36 states for manual review. The
browser tests check horizontal keyboard scrolling in Operations and the
24-pixel minimum mobile sign-out target.

### Live board text snapshot (BIO-708 / CN-101)

The mobile Chromium test opens the disclosure by keyboard and reads the
round, dimensions and table headers, team, robot type, coordinates, health
and carried cheese from a numeric board fixture. A later live frame leaves
the snapshot stable until a keyboard refresh. The play test for access
denial also checks that the previous text snapshot clears with the canvas.

CN-112 opens a tile by keyboard at a narrow viewport. It reads a robot
from the held snapshot, refreshes and finds the tile empty, then inspects
a wall tile. CN-115 checks a tile containing both cheese and a mine. The
native game also checks all four mine coordinates from the pinned map.
CN-117 exercises invalid frame metadata and non-integer rows and checks that
the scoped match response remains readable.

CN-207 checks the facing column and tile text for a north-facing robot and
the neutral facing value. Chromium reads two canvas pixels on opposite sides
of the robot to verify the tick points north. The replay scenario exercises the
shared board and keyboard inspector with the native recording.

### Motion between live engine rounds (BIO-710 / CN-208)

Chromium checks canvas positions between consecutive rounds when a robot
moves by one tile. Reduced motion and skipped rounds both show the newly
received position immediately. The text inspector keeps its captured round
until explicitly updated, and replay controls show the selected engine round.

### Live access after returning to the tab (BIO-710 / CN-206)

The browser loads a private board and opens its text snapshot. With the
next poll held open, it hides the document and verifies that the poll was
cancelled and both views cleared. On return, a denied request leaves
the match list and board hidden. A later authorized poll shows the new
frame.

### Local deadline entry (BIO-708 / CN-103)

Chromium uses `America/New_York` to submit a skipped spring clock time on
the Admin draft and extension forms. Both report the invalid field and
send no write. Selecting the next valid time sends the exact UTC instant
to the existing API and completes each workflow.

### Staff tournament audit view (BIO-610 / CN-073)

The browser opens the scoped audit from both staff consoles, expands a
recorded series completion and returns to tournament settings. An unassigned
Organizer sees the unavailable state. The global Admin filter remains covered
by its existing browser test.

### Scaffold / execution demo

-   [ ] Clean checkout and setup instructions work.
-   [ ] Python 3.13 patch version and package matrix recorded.
-   [ ] Reference Python bot starts.
-   [ ] Two independent Python bots complete a match.
-   [ ] Java baseline still runs.
-   [ ] Valid/invalid bot validation demonstrated.
-   [ ] Crash/timeout/limit failure classified correctly.
-   [ ] Platform failure retry uses same map/submissions and new seed.
-   [ ] Replay generated and readable.
-   [ ] No secret keys or personal data in repository/logs.

### Tournament demo

-   [ ] Bracket generated and matches run sequentially.
-   [ ] Bye and house-bot scenarios tested.
-   [ ] Normal tie uses one tie-break map.
-   [ ] Final tie uses three tie-break maps.
-   [ ] Coin flip and qualification draw are visible and logged.
-   [ ] Result advances winner exactly once.

### Web platform demo

-   [ ] Admin/Organizer/Participant accounts prepared.
-   [ ] Organizer approval flow works.
-   [ ] Roster and invitation registration works.
-   [ ] Submission history and privacy work.
-   [ ] Deadline extension notification works.
-   [ ] Dashboard notifications work with email disabled.
-   [ ] Archive removes replay files but preserves results.
-   [ ] Destructive actions require reason and confirmation.
-   [ ] Audit log is available only within role scope.

### Interim operations rehearsal (BIO-805 / CN-033)

The [operations runbook](OPERATIONS_RUNBOOK.md) records status triage,
incident escalation and staging restore steps for the current reference setup.
A disposable PostgreSQL and file-state restore verified fixture scope, source
digest, match/dispute references, notification preferences and archived vault
files. A local signing-key change invalidated an old session and accepted a
fresh CSRF login. The service lifecycle suite exercises real engine games,
purge recovery and injected send/alert failures. Target-host, provider and
production restore acceptance remain open.

### Archived replay restore reconciliation (BIO-803 / CN-079)

Restored synthetic PostgreSQL and service state into an isolated target,
then reintroduced a pre-archive replay file under a completed purge receipt.
Requests authenticated as the restored Admin received `410` before and after
housekeeping.
The sweep removed the file, preserved the bracket and official game payloads,
and left a repeat pass with no work. Replay regression tests cover the
restored file, untouched replays in another tournament and a dangling folder
link that is reported as a failed purge.

The concurrent maintenance case (BIO-606 / CN-084) archives a tournament
while its replay source is being verified. The pass records the bracket as
skipped, visits the next tournament, finishes the pending purge and preserves
both brackets and all match records.

## 6. Known limitations / unresolved test inputs

-   Python 3.13 compatibility is a target until TC-01 passes.
-   Exact engine runner API must be verified against repository source.
-   Numeric time, memory, and instruction limits are not yet approved;
    benchmark first.
-   Retry cap interpretation (10 total attempts vs 10 retries) is
    unresolved.
-   House-bot bracket algorithm needs exact acceptance examples.
-   Invitation code granularity and captain-only upload are unresolved.
-   Replay format and browser player support are unresolved.
-   Live match viewing is not confirmed.
-   Load/concurrency targets and upload-size cap are unresolved.
-   Account deletion anonymization must be reviewed against applicable
    privacy/legal requirements.

## 7. Defect severity and release gates

-   **Blocker:** bot isolation escape, cross-team source leak, wrong
    match winner, corrupt bracket advancement, audit tampering, or
    unbounded execution.
-   **Critical:** incorrect bot/platform failure classification,
    incorrect tie-break/coin-flip, unauthorized Admin-only action, data
    loss.
-   **Major:** deadline/invitation/submission behavior wrong,
    notifications missing, replay lifecycle wrong.
-   **Minor:** non-blocking UI/layout defects or wording.

**Release gate:** No production launch with open Blocker/Critical
defects. All P0 acceptance tests pass. Security and recovery tests pass.
Pilot tournament is completed and reviewed.

## 8. Reusable test prompt

Create tests for the current Jira issue using this plan. Include happy
path, invalid input, permission denial, retry/idempotency, and relevant
lifecycle transitions. For bot execution, use the actual Battlecode
engine and approved runtime image. Never mock the engine for the only
proof of Python 3.13 compatibility. Record versions, seed, bot
submission IDs, expected result, observed result, logs, and pass/fail
evidence. Do not claim a test passed unless it was run.


## 9. Activated feature verification — CN-028

BIO-REQ-19–23 are now active. The following evidence complements the original
TC-02/05/07/08 plan; it does not close the execution/production acceptance gates.

| Surface | Required verification / implemented checks |
|---|---|
| Python bundles | ZIP traversal/duplicates/symlinks/expansion limits; every module checked; unique exact-version declarations; reviewed catalogue digests; same-version source drift refusal; older snapshots and exports across a new release; complete-digest verdict and pin binding; authorized export with stable ZIP metadata and round trip at 32 files; real two-sided native-module engine trial |
| Private live board | Real board changes observed before completion; native schema only; no raw WebSocket listener; numeric allowlist/private file mode; baseline engine round/reason comparison; scope revoked on next poll; archived access denied and frame files purged |
| PostgreSQL API | Anonymous/foreign scope denial; current roster/assignment authority; staff source read audit; stored deadline/captain upload gate; CSRF/session and independent durable source/account login limits |
| Disputes | Team-private actual match reference; idempotent create; payload mismatch; optimistic conflict; staff-only transitions/reason; comments/closed-state behavior; result records unchanged; state/audit/receipt rollback; database rejection of audit-history changes |
| React | Production build/type check; desktop/mobile overflow and keyboard navigation; labeled illustration; real login, analytics/version/timing view, dispute/comment, submission catalogue, logout and Admin operations |

CN-213 (BIO-711) pins the analytics CSV across a confirmed archive. Django
checks the exact header and rows, response headers, byte-identical output for
the assigned Organizer, team member and Admin, loss of access after assignment
revocation or deletion, and escaping of every formula prefix. Chromium compares
the tied fixture's CSV and analytics JSON, including its coin flip, before and
after archive.

The Chromium live polling case (BIO-710 / CN-095) holds a valid board
response while the browser clock advances through several poll intervals.
It verifies one request in flight, board/selector clearing on access denial,
timeout and retry for a stalled request, and recovery with a fresh response.
CN-108 checks fresh, delayed and finished frames on the server and verifies
that advancing the browser clock by one minute does not mark a fresh board
as delayed.

The BIO-710 adapter build (CN-098) checks the compiled class file against
the Java 21 target, then runs the real live-view and service regressions
with a newer compiler on PATH and JDK 21 selected as the engine runtime.

CN-107 checks an actual engine frame for the combined team counter,
compares the decoded king count with the recorded robots, checks the
scoped HTTP projection, and verifies both labels in Chromium.

The BIO-804 engine workflows (CN-100) run the operator `check-worker`
command for each locked Python family before the first game. They use
the pinned engine JAR from Gradle's runtime classpath and verify that the
checks leave the configured temporary service data directory absent.

CN-180 checks the engine resolution step with immediate success, recovery from
one HTTP 429, three consecutive rate limits and an unrelated nonzero exit.
The workflow retries the resolver after 15 and 30 seconds for explicit 429s and
preserves the failure exit code after the last attempt.

CN-109 checks the installed artifact against the published Java engine JAR.
Gradle receives a wrong digest in a disposable test and verifies refusal
before creating a replay. The preflight regression includes a readable JAR
whose bytes differ from the recorded release, and the configured worker
refuses it before starting jobs.

Use the documented package/backend runner plus the PostgreSQL-specific command:

```bash
backend/.venvs/py3.15/bin/python backend/run_tests.py
backend/.venvs/py3.15/bin/python backend/run_tests.py --integration
backend/.venvs/web/bin/python backend/webapp/manage.py test backend.webapp.tests backend.webapp.tests_http
npm run build --prefix frontend
npm test --prefix frontend
```

Browser tests require labeled disposable local fixture accounts and both local
servers. Database tests require PostgreSQL; SQLite is not equivalent evidence
for the history triggers. Real matches run sequentially and all output stays in
temporary directories. Other language runtimes, production deployment/load,
full browser replay playback, formal accessibility and independent security
review remain separate acceptance work.

## 10. HTTP boundary verification — BIO-404 / CN-029

The standalone `backend.webapp.tests_http.HTTPContract` class verifies the same JSON envelope
for Django and DRF errors, direct refusals and unknown routes; stable status/code
pairs; field errors/actionable validation; malformed JSON/media types; both CSRF
paths; `Allow`/`Retry-After`; fresh header/body IDs with incoming IDs ignored;
safe `404` and redacted server failures in debug and normal mode. Unexpected
exceptions must still reach Django logging. ID/status completion logs must not
copy private paths. Successful liveness must run without database access or
legacy-store initialization; HEAD returns no body. Non-API responses are outside
this middleware's scope.

The PostgreSQL feature suite adds real login/session-CSRF checks, identical
hidden/missing tournament errors, and idempotent `409` replay with a fresh ID
while the stored receipt and dispute state remain unchanged. Use the explicit
module labels above; directory discovery loses package context in this
repository's namespace layout. These web suites are separate from the execution
library runner. CN-051 adds a real PostgreSQL query through the readiness path,
an unreachable socket returning a redacted `503` while liveness stays `200`,
HEAD parity, and recovery when the connection is restored. Load, production
monitoring and remaining BIO-404 pagination/global idempotency/concurrency
are separate checks.

CN-086 also verifies a reachable PostgreSQL connection whose schema search
path hides the application's migrated tables. GET and HEAD return a redacted
`503`, liveness remains `200`, and restoring the search path returns readiness
to `200`.

CN-094 also checks readiness against visible audit and dispute event tables
with no append-only triggers. The test uses empty tables in a disposable
schema. GET and HEAD report unavailability, liveness remains `200` and
the configured schema restores readiness without changing the real history.

CN-128 exercises each configured PostgreSQL service store under a
connection with the wrong schema search path and a notification connection
with an unreachable socket. It also checks an uninitialized queue, an
empty receipt table and a healthy queue whose state row is already locked
by a writer. The public probe returns a redacted 503 on GET/HEAD while
liveness remains available, then recovers when the dependency recovers.

### Dispute dashboard notices (BIO-607 / CN-089)

PostgreSQL tests verify current access for both staff roles, the filing team
and the opponent. They check revocation, private caching, response fields,
the three-event limit and ordering, stale and repeated decisions, and rollback
after a failed audit. The browser flow opens a dispute, finds the filing on
the assigned Organizer's dashboard and records a review. The participant sees
the update at a mobile viewport and opens the selected tournament's dispute
queue to read the review reason.

CN-210 tests inbox and email delivery after an authorized staff status
change. The team receives one generic notice even when staff repeat the
request or the publication acknowledgement fails. The opponent and a
participant who loses scope before publication receive nothing. An
opted-out participant keeps the inbox notice and a rolled-back status
creates no delivery. The real PostgreSQL and Battlecode tournament reads
the notice through the participant inbox after the Organizer's review.

### Match result notice links (BIO-705 / CN-091)

The Django fixture generates a normal match-result event through the round
notice source. It checks resolution to the last official game, unchanged
read-state behavior, archive access and removal of the link after membership
ends. A second event without a matching official series stays readable in
the feed. Chromium checks that the dashboard and inbox use the same link,
read-state changes preserve it and the participant can open the game by keyboard.
