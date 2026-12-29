# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The project has no tagged releases yet, so everything is under **Unreleased**. Entries reference pull requests on `hixam001/battle-it-out`; dates are the merge dates.

## [Unreleased]

### Security

- **Uploads that could block a draw or the website (BIO-810, CN-247, SEC-024,
  SEC-025 and SEC-037):** one team's bot could keep its check from ever
  finishing and so hold up the bracket for everybody, and a tiny file could use
  up the website's memory. Slow bots now fail their check, staff can draw
  without checks that stopped, and sources are checked in a separate process
  with memory and time limits.

- **Form import and staff codes (BIO-810, CN-248, SEC-027 and SEC-028):**
  somebody who used an existing team's name in the registration form could be
  added to that team. Only the team's captain can now add people, and staff
  are asked to check. Guesses at a staff authenticator code share one limit per
  account.

- **Match results a bot could influence (BIO-810, CN-246, SEC-023 and
  SEC-035):** a losing bot could have a match replayed instead of losing it,
  and a hostile bot could have its opponent charged with a forfeit. Both are
  closed: each team is now judged only on what its own bot did.

- **Django 6.1.4 (BIO-815, CN-243):** the website now runs on Django 6.1.4,
  which fixes seven published Django security advisories that affected the
  previously pinned 6.1.3.

### Added

- **Registration form import (BIO-501, CN-231):** staff upload the Google Form
  response sheet and download one invitation code per person. The code now
  proves the email, so participants register in one step.

- **Why each game was decided (BIO-306, CN-176):** the match screen shows
  whether a game ended on more points, more robots alive, more cheese, all
  rat kings destroyed, a resignation or the engine's coin flip.

### Fixed

- **Intermittent tournament approval browser test (BIO-816, CN-244):** the
  test could ask the Admin's queue for the resubmitted tournament before the
  server had stored the resubmission, and then wait until it timed out. It now
  waits for the resubmission to be accepted first.

- **Long tournament, roster, code and bot-version lists (BIO-404, CN-175):**
  these lists took everything in one response. They are now paged, 50 at a time
  by default, and the roster and invitation screens have Previous and Next.

- **Tournament list on a narrow phone (BIO-708, CN-174):** it keeps a readable
  width at 320 pixels.

- **Phone menu with a keyboard (BIO-708, CN-167):** a focused menu link is
  scrolled fully into view.

- **Busy match host (BIO-306, CN-166):** waiting for another match no longer
  counts against an attempt's lease, so a healthy attempt is not played twice.

- **Wider text spacing (BIO-708, CN-165):** Admin Operations no longer scrolls
  sideways on a narrow phone.

- **Server errors from unusual text (BIO-801, CN-164):** a NUL or half of a
  surrogate pair in a request is now refused. It could break sign-in, or, from a
  staff account, the tournament list for everyone.

- **Older disputes (BIO-404, CN-163)** are no longer hidden after the newest
  200; the queue is paged.

- **Narrow screens (BIO-708, CN-162):** error messages on the sign-in,
  registration and verification screens no longer force sideways scrolling.

- **Keyboard and phone access (BIO-708, CN-160):** wide tables can be scrolled
  from the keyboard, the disputes empty message is readable and the roster page
  no longer scrolls sideways on a phone.

- **Unfair forfeit (BIO-205, CN-153):** a bot sending a badly typed move could
  occasionally get its opponent recorded as the loser. Java engine errors also
  no longer appear in a team's own output.

- **Team membership reads (BIO-609)** use one registration snapshot, so a
  concurrent tournament purge can no longer raise a server error.

### Changed

- **House bots (BIO-303, CN-168):** decided that none is placed; every bracket
  gap is a bye for a human team.

### Added

- **Qualification draw (BIO-303, CN-173):** staff record tied teams and free
  places once; the system draws, shows and audits the result and leaves the
  others out of the bracket.

- **Password reset (BIO-508, CN-172):** participants set a new password with a
  single-use emailed link; it also completes a pending verification.

- **Source code link (BIO-701, CN-171):** a configured address is offered to
  every visitor, for the AGPL source obligation.

- **Accounts and roles screen (BIO-707, CN-161)** lets an Admin list accounts
  and change a role with a reason and confirmation.

- **Permanent deletion screen (BIO-609, CN-159)** shows what will be removed
  before an Admin confirms.

- **Permanent tournament deletion API (BIO-609, CN-158)** removes operational
  data and source files while the audit history stays readable.

- **User and role administration (BIO-406, CN-157)** lists accounts and replaces
  roles with revision checks, assignment revocation and last-Admin protection.

- **Replay disclosure notice (BIO-305, CN-156)** tells participants which bot
  text other teams can read, backed by a real-engine check.

- **Captain deletion (BIO-608, CN-155)** no longer waits for a successor; the
  team is left captainless or inactive.

- **Deletion requests on Operations (BIO-604, CN-152)** show Admins what each
  unfinished account deletion is waiting for.

- **Invitation code sender hook (BIO-502, CN-151)** hands new codes to an
  optional operator function and shows staff the outcome.

- **Account operations runbook (BIO-805, CN-149)** with deletion timer
  templates and a command that reapplies deletions after a restore.

- **Accessibility regression checks (BIO-708, CN-148)** scan the account, team
  and assignment screens in the browser suite.

- **Organizer assignment screen (BIO-406, CN-147)** lets Admins assign and
  revoke tournament Organizers in the console.

- **Account deletion (BIO-608, CN-146)** queues a participant's request while
  their team competes, transfers captaincy and removes personal records while
  keeping results.

- **Archived team deletion (BIO-609, CN-145)** lets staff delete a team after
  archive and an Admin restore it, keeping results and audit.

- **Whole-tournament acceptance run (BIO-708, CN-144)** registers teams, checks
  bots, plays a bracket with the real engine and archives it, all over the web
  API. It is an on-demand test.

- **Route permission matrix (BIO-410, CN-143)** checks every API route against
  each role and fails when a new route is not classified.

- **Registration screens (BIO-702, CN-142)** let rostered participants claim a
  place and verify their email, and fix unreadable sign-in error text.

- **Participant registration API (BIO-405 / BIO-502, CN-141)** claims a roster
  entry with an official email and invitation code, then activates the account
  after email verification.

- **Organizer assignment API (BIO-406, CN-140)** lets Admins list, grant and
  revoke tournament assignments with revision checks, history and audit.

- **Admin incident recovery (BIO-604, CN-138)** resumes paused matches and
  revives dead jobs from Operations with a confirmed reason and audit history.

- **PostgreSQL worker preflight (BIO-409, CN-136)** checks the enabled
  worker stores and their required initialization before service startup.

- **Native PostgreSQL worker smoke (BIO-804, CN-133)** exercises all eight
  configured stores through a real worker drain, restart and archive.

- **PostgreSQL match orchestration (BIO-403, CN-132)** preserves match
  attempts, leases, brackets, tie-break series and engine map pools.

- **PostgreSQL replay index (BIO-403, CN-131)** preserves artifact metadata,
  archive state and purge and incident history.

- **PostgreSQL submission registry (BIO-403, CN-130)** preserves versions,
  validation history, upload receipts, check claims and tournament pins.

- **PostgreSQL readiness (BIO-404, CN-128)** checks each configured service
  database and reports unavailable or uninitialized stores.

- **PostgreSQL registration storage (BIO-403, CN-127)** preserves rosters,
  invitation status, verified membership and retry history.

- **PostgreSQL tournament storage (BIO-403, CN-126)** preserves settings,
  deadlines, idempotency keys, pending notices and audit history.

- **PostgreSQL work queue (BIO-403, CN-123)** imports existing jobs,
  leases and incidents with database-backed live-job deduplication.

- **PostgreSQL notification storage (BIO-403, CN-122)** imports existing
  inboxes, preferences and email deliveries and keeps their transactions
  shared by the web and service processes.

- **PostgreSQL email-alert receipts (BIO-403, CN-121)** preserve alert
  handoff records across service restarts with a repeatable legacy import.

- **Live cheese mine overlay (BIO-710, CN-115)** marks pinned-map mine
  locations on the private live board and in the keyboard tile inspector.

- **Staging backup preflight (BIO-803, CN-114)** verifies both captured files
  before restoring the database or private service directory.

- **Live tile inspection (BIO-708, CN-112)** exposes terrain and robot
  occupants by coordinate in the keyboard-accessible text snapshot.

- **Live board text snapshot (BIO-708, CN-101)** provides a keyboard-accessible
  view of current robot positions, health and carried cheese.

- **Hosted worker preflight (BIO-804, CN-100)** runs the operator command
  with the resolved engine and every locked Python family before games.

- **Admin Operations service counts (BIO-604, CN-099)** shows worker queue
  and email delivery states from the refreshed service snapshot.

- **Worker preflight (BIO-409, CN-097)** checks pinned Python, the trial map
  catalogue and sandbox startup before processing jobs.

- **Own account profile (BIO-405, CN-096)** returns current session identity,
  verified membership and applicable notice preferences at `/api/v1/me/`.

- **Match result notice links (BIO-705, CN-091)** open the recorded result
  from the dashboard and inbox while the recipient has team access.

- **Full engine integration (BIO-804, CN-090)** adds an on-demand hosted
  backend suite with one job per locked Python family.

- **Dispute notices (BIO-607, CN-089)** show new filings to tournament staff
  and team review updates to participants on the dashboard.

- **Organizer approval notices (BIO-607, CN-088)** show recent approvals
  and rejection reasons to the creating Organizer while assigned.

- **Sandbox resource measurement (BIO-204, CN-087)** reports repeated
  reference and CPU-load control results with runtime and input identity.

- **Bracket map order (BIO-705, CN-081)** shows main-game maps, the normal
  tie-break map and the ordered final tie-break maps on the bracket page.

- **Staff tournament audit view (BIO-610, CN-073)** opens the paginated
  tournament feed from Admin and assigned Organizer settings.

- **Console navigation accessibility (BIO-708, CN-072)** keeps the current
  section visible on narrow or short viewports and preserves keyboard focus.

- **Structured match log view (BIO-705, CN-071)** displays verified attempt
  events and team output according to the current viewer's scope.

- **Dedicated sign-in (BIO-702, CN-070)** provides `/login` for provisioned
  accounts and opens the dashboard after authentication.

- **Participant account settings (BIO-702, CN-069)** provides the shared
  email preference directly at `/account/settings`.

- **Admin Operations triage (BIO-604, CN-068)** shows incident attempts,
  alert state and dead-job details at `/admin`.

- **Admin roster and teams (BIO-707, CN-067)** connects tournament settings
  to roster import and correction, verified team profiles and audited source
  downloads.

- **Staff archive controls (BIO-606, CN-066)** confirm tournament archive,
  report replay purge status, and link to retained results.

- **Admin tournament management (BIO-707, CN-065)** lists tournaments,
  creates and edits drafts, and supports confirmed approval of Admin drafts
  and a separate action to open registration.

- **First invitation issuance (BIO-502; CN-064)** lets current Admins and
  assigned Organizers issue codes for selected eligible roster entries
  and read the one-time receipt.

- **Organizer team directory (BIO-706; CN-063)** shows verified team slots,
  bracket standing, validation history and audited source downloads.

- **Organizer round controls (BIO-706; CN-062)** select a map pool, confirm
  a separate bracket draw and queue each ready round on request.

- **Organizer roster screen (BIO-706; CN-061)** imports CSV or JSON,
  reports rejected rows, corrects unlocked entries and shows registration
  progress and exclusions.

- **Admin invitation controls (BIO-707; CN-060)** list invitation metadata,
  confirm revocation or replacement, and show the new code only after a
  successful replacement.

- **Admin deadline controls (BIO-707; CN-059)** support confirmed deadline
  extensions and locked-setting overrides, with affected-account counts
  and dashboard notice status.

- **Global audit screen (BIO-707; CN-058)** lets Admins page through
  scoped audit events and find retained records by tournament ID.

- **Staff announcement screen (BIO-607; CN-057)** lets Admins and assigned
  Organizers publish to the selected tournament's verified roster and see
  the dashboard and email-queue counts.

- **Organizer tournament management (BIO-706; CN-056)** shows assigned
  tournaments and supports draft creation, version-checked edits, approval
  submission and resubmission, and opening registration after approval.

- **Admin approval queue (BIO-707; CN-055)** shows pending Organizer
  tournaments, requires confirmation or a rejection reason, and reloads
  stale settings before a review can be submitted again.

- **Bracket and match results (BIO-705; CN-054)** show private rounds, game
  wins, tie-break maps and recorded coin flips. The replay screen offers
  retained native downloads and reports unavailable or archived state.

- **Participant team and submission screens (BIO-704; CN-053)** open through
  direct console links. Members can see their verified roster and bracket
  standing, find their active bot and expand validation findings. The upload
  form follows captaincy and the current submission deadline.

- **Tournament announcements (BIO-607; CN-052)** let assigned Organizers
  and Admins publish to verified participants' inboxes. Email queues respect
  recipient preferences. Retries reuse the original counts and audit record.

- **Console foundation (BIO-701; CN-037):** keyboard skip navigation, access screens for restricted direct links, and server request IDs on API errors.
- **Exact dependency release pins (BIO-510; CN-039)** verify published source
  against a recorded SHA-256. Adding a new version preserves older snapshots
  and exports. The existing `biohelpers` 1.0.0 pin and bundle hashes are unchanged.
- **Submission upload contract (BIO-504; CN-040)** requires exactly one
  multipart file and reports unsupported request types, size limits and
  static failures. The current tournament deadline governs uploads and
  static failures retain their findings without replacing an active bot.
- **Admin deadline actions (BIO-602; CN-041)** extend a registration or
  submission deadline and override a locked setting with an audited reason.
  The response reports the affected count and participant notice status.
  Maintenance retries pending notices after an interruption.
- **Scoped audit feeds (BIO-610; CN-042)** provide current-role tournament audit
  and Admin global audit, with paginated redacted metadata and retained
  deleted-tournament records for Admins.
- **Reproducible Python bundle downloads (BIO-509; CN-043)** use stable ZIP
  metadata. A bundle at the 32-file limit with no dependencies can be
  uploaded again with the same content hash.
- **Official roster API (BIO-501; CN-044)** lets Admins and assigned
  Organizers import CSV or JSON, correct unclaimed entries with a version
  check, and read the private roster and exclusion report.
- **Private team profiles (BIO-503; CN-045)** show the official team name,
  verified member slots and captain to current team members and tournament
  staff.
- **Private match logs (BIO-605; CN-046)** serve verified, role-filtered
  structured logs for official game attempts. Teams see their own output
  and shared events, and staff see their authorized fields.

- **Private replay download (BIO-605; CN-032):** authenticated `.bc26` attachment from the existing vault after current tournament authorization and digest verification. Archive denies new downloads for every role, and hidden replays share the missing response. The live match list now exposes the game ID for downloads.

- **Participant dashboard and inbox (BIO-703; CN-031):** direct `/dashboard` and `/notifications` routes, tournament deadlines with timezone and recent notices, and a private inbox with read/unread actions, paging and optional email. Dashboard notices stay active when email is off. Local Playwright tests cover real sessions and preference persistence.

- **Recipient notification API (BIO-607; CN-030):** bounded/filterable personal feed, read/unread setter and email-preference GET/PATCH using the shared worker store. Explicit participant roster links prevent numeric account-ID collisions; recipients alone can update notices, including within a team. JSON/CSRF, safe errors and no-store responses; 17 new PostgreSQL/session/privacy/outbox tests. Staff recipient provisioning, notification screens, announcements, real providers and store migration remain open.

- **API HTTP foundation (BIO-404; CN-029):** consistent JSON error envelopes across Django/DRF, fresh server-generated request IDs on every API response, private/no-store failures, safe hidden-resource and server-error wording, and public GET/HEAD process liveness. Preserves method/retry headers and gives idempotent conflict replays fresh correlation IDs. Login rejects unsupported media types. Adds framework-boundary and PostgreSQL regressions; pagination, global idempotency/concurrency and production readiness remain open.

- **Activated feature suite (BIO-EPIC-06; CN-028):** owner-selected Django/DRF/PostgreSQL and React/TypeScript; public landing page, private native-engine live boards, multi-file Python/curated dependencies, results/version/map/latency analytics, transactional match disputes and a read-only Admin operations console. Existing single-file bots and engine simulation remain. Added PostgreSQL HTTP/permission/audit checks, real bundle/live/archive tests and desktop/mobile browser flows. All five former deferred requirements are now active PARTIAL work; coverage is 17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED. Production hosting, full core API/store migration and later languages remain open.

- **Interim service runner (BIO-409; CN-027):** configured worker, roster-aware maintenance with replay housekeeping, email and alert processes, per-role locks, graceful shutdown, status and a reviewable systemd template. Optional trusted adapters leave unconfigured delivery pending. Added service tests including a real-engine subprocess upload-to-archive lifecycle. No production provider/channel, deployment or worker image is supplied.

- **Access-control API proposal (BIO-406; CN-026):** user-directory and role routes, explicit Organizer assignment/revocation routes, trusted Actor construction, safe error/scope rules, access revisions, idempotency and durable audit behavior. Aligned the logical model and added 14 planned TC-07 cases. Documents only: role-cardinality/composition and staff provisioning remain open; no endpoint is implemented and requirement status counts are unchanged.
- **Project memory handoff (BIO-EPIC-00):** `docs/PROJECT_MEMORY.md` reconciles Claude's project memory and final session with merged PR #32 / CN-025, maps the working libraries and specifications, preserves owner workflow and unresolved decisions, and consolidates the full remaining backlog. README and handoff point to it; Codex entrypoint/state files stay local and git-ignored.
- **Test runner and the version matrix (BIO-102; CN-025):** `backend/run_tests.py` finds every backend test module by name, runs them on one Python or on all of `versions.lock.json` (`--matrix`), with `--integration` for real games. The whole backend (751 tests) passes on Python 3.12, 3.13, 3.14 and 3.15 as unit tests and with real engine games on each; this closes the "3.13 and 3.15 not run" gap listed since CN-018. 21 new tests.
- **Jira breakdown of BIO-EPIC-04 to BIO-EPIC-08 (CN-024):** `docs/JIRA_BREAKDOWN.md` proposes 46 tasks (`BIO-401..410`, `501..508`, `601..611`, `701..709`, `801..808`) with the requirements and test cases each covers, what exists today (a library with a JSON store, or nothing), what must come first, a list of open parts of earlier epics that keep their keys, and a dependency order. PRD §10, PROJECT_PLAN §6 and the README point to it. PROJECT_PLAN §6.1 and §6.2 (still saying that Phase 0 was in progress) now describe the actual position. Documents only; nothing was created in a tracker.
- **Notification sources (BIO-EPIC-06; CN-023):** `backend/notifications/sources.py` calls `notify` for the events nobody called it for: the end of an upload check (accepted, rejected with the recorded reasons), every decided match of a round (result, qualified, eliminated, byes), and the draw (a registered team without a bot, an unfinished registration). Hooks `on_decided` (check handler), `on_round` (round handler), `tick(notifications=...)` and `--notify` on the worker program; all idempotent, the check and round hooks heal a crash between result and notice, and a failing notification store leaves the draw open for the next tick. `tick` now also reports `excluded`. 30 new tests, whole backend 730 passing on Python 3.12 and 3.14; announcements still need the API.
- **Dashboard notifications, email preference and email outbox (BIO-EPIC-06; CN-022):** `backend/notifications/`: the dashboard copy is always created per recipient (idempotent by event key), fixed templates for ten event types, the recipient's feed with read state, the email preference (the dashboard cannot be switched off), and an outbox with lease, retry and backoff, give-up and an Admin delivery record; the provider is passed in. `notify_notice` delivers the extension and override notices of `tournaments`. `registration` gains `account_ids` and `official_email`. 71 tests; not wired to validation, match, qualification, elimination or exclusion events, no API, no real provider.
- **The deadline timer draws the registered teams (BIO-EPIC-06/05; CN-021):** `scheduler.tick(registration=...)` starts the draw from the roster: a registered team with no bot is named as excluded, a team off the roster is never drawn, nobody registered blocks with one staff incident, and giving both `teams_of` and `registration` (or a registration of another tournament record) is refused. The old default (teams that uploaded) stays when neither is given. 9 new tests including the whole way from roster import to a completed tournament; 5 deliberate breakages (all caught); 629 backend unit tests pass on Python 3.12 and 3.14. No status change in the coverage counts.
- **Official roster, invitation codes and registration (BIO-EPIC-05; CN-020):** `backend/registration/`: roster import (JSON rows or CSV, per-row rejection, idempotent), correction of unregistered entries, one single-use code per participant (plaintext returned once, hash stored; Admin-only revoke and replace), `claim` with email and code (a wrong pair consumes nothing and always looks the same; failed attempts are limited per email and source and only wait), a right pair locks the entry, `confirm_email` completes it, `actor_for` hands the participant `Actor` (teams, captain-of) to the submission registry, `registered_teams` for the draw, staff `report` with the excluded, `purge_tournament`. 69 tests, 44 deliberate breakages (all caught). Also `tournaments.manages` (public form of the managing rule). Requirements: SRD-041/042/043 DONE; SRD-038/039/040/044 and BIO-REQ-13 PARTIAL (counts now DONE 17, PARTIAL 46, TODO 23, DEFERRED 5).
- **Tournament lifecycle, approval, deadlines and the deadline timer (BIO-EPIC-06; CN-019):** `backend/tournaments/`: tournaments as records with the state machine of the data model (draft, approval by an Admin, rejection with a reason and resubmission, registration open, running, completed, archived, deleted), two independent deadlines with a full history, ordinary edits frozen by the field's own deadline with `expected_version`, Admin-only extension (reopens uploads, refused once the bracket is drawn) and emergency override (reason, audit entry and the notice participants must get), archive that purges replays first, delete that keeps the audit, role-based visibility with the same answer for hidden and missing. `scheduler.tick` draws the bracket at the submission deadline, marks the tournament running and completed, runs the housekeeping and delivers incidents; a tournament that cannot be drawn gets one staff incident and never stops the others; it never starts a round. 71 new tests, 31 deliberate breakages (30 caught, the survivor became a test). No API, notifications or registration yet.
- **Flow between upload, queue, pins, bracket and round (BIO-EPIC-03; CN-018):** `backend/tournament_flow/`: `upload` stores a version and queues its check (safe to retry at every point), `sweep_checks` queues unchecked versions that have no job (dead jobs are left for an operator), `open_bracket` pins the versions after the deadline and draws the bracket from a map pool with exactly those (a team without an active version is excluded and listed), `start_round` re-hashes every pinned bot file and compares it with the bracket before the Organizer's start and the queueing, `housekeeping` stores replays and finishes interrupted archive purges. 29 tests (one real: upload to champion with a separate worker process, 46 s), 19 deliberate breakages (18 caught, one equivalent). No API, scheduler or tournament storage yet.
- **Worker and job queue outside the web process (BIO-EPIC-03, SRD-007; CN-017):** `backend/work_queue/`: a durable queue (one live job per key, claim token and renewed lease, takeover of a dead worker's job, retry with growing waits, `dead` plus incident and alert at the cap, `revive`), a worker loop and a command-line worker (`python3 -m backend.work_queue.service`). Two job kinds carrying ids only: the upload check of a stored version and a started round. An inconclusive check is retried, never blamed on the participant; a paused round finishes its job; trial and tournament games share one host lock. 53 tests (52 unit on Python 3.12 to 3.15; one real run with the worker as a separate process: two uploads checked, then a final played with real sandboxed games), 29 deliberate breakages all caught. No API or scheduler yet, one host only, no container.
- **Submission registry (BIO-EPIC-05, follows BIO-202; CN-016):** `backend/submission_registry/`: every upload is an immutable numbered version (read-only folder, SHA-256, usable as the match runner's `bots_dir`); the static check runs at upload; a worker claims a version, the trial verdict is recorded only for the live claim and the exact stored bytes; the highest valid version is active and a rejected, inconclusive or invalid one never displaces it; nothing is stored at or after the deadline (a later deadline reopens); captain-only upload, history and download for the team, the assigned Organizer and Admin (staff reads audited), `NotFound` for everyone else; write-once pins and `verify_pins`. 57 tests (55 unit, 2 real), 24 deliberate breakages. Library only: no endpoint, authentication, deadline storage or retention. Coverage matrix: SRD-051/052/053 DONE, SRD-054/056/057 PARTIAL.
- **Whole-tournament simulation (TC-05 partial; CN-015):** `backend/match_orchestrator/tests/test_tournament_e2e.py` plays a five-team tournament (odd, one crashing bot) on a pool from the real engine jar: byes, forfeit, tie-break maps, final on three maps, platform coin flip, winners advanced once, a repeat run changing nothing, replays stored, served by the access rule and purged at archive (checked on disk). Passed first time in about 48 s (needs `BIO_INTEGRATION=1`); four deliberate breakages caught. No product code changed. House bots, the qualification draw, the API and a service are still missing.
- **Map pools for tie-breaks (BIO-303/304; CN-014):** `backend/match_orchestrator/maps.py`: the engine's map catalogue (names and SHA-256 read from the pinned jar), pools with the played maps, 1 normal and 3 final tie-break maps pinned by hash and engine version, never edited, a tie-break map never also a played map; `create_bracket_from_pool` refuses a pool that no longer matches the engine and records the pool id. 34 tests (one on the real jar, one real final series on pool maps). Custom maps and tournament storage are not built.
- **Upload check: static check plus a trial match (BIO-202; CN-013):** `backend/submission_check/`: after `bot_validator`, the exact validated bytes play two games in the sandbox against a pinned reference bot (candidate on side A, then B); verdict `valid` / `rejected` (actionable reasons, fixed wording) / `inconclusive` (platform fault, nobody blamed); `may_activate` is true only for a valid verdict and the same SHA-256. 21 tests (2 real games). Library only: no upload endpoint or activation state yet.
- **Replay lifecycle (BIO-305; CN-012):** `backend/match_orchestrator/replays.py`: a vault for the engine's `.bc26` replays (hash and complete-gzip check on the way in, private files, ids that cannot leave the folder), the access rule (Admin all, Organizer assigned, participant registered tournaments; safe 404 without access, 410 after archive for everyone including Admin, `Unavailable` plus a staff incident for a missing or damaged file), `collect_bracket` to store every finished game's replay once, and archive = mark, delete, verify with `purge_pending` finishing a crashed or failed purge and every purge sweeping the folder again. Results, brackets and match records are untouched by a purge. 39 tests (1 real engine replay stored, served and purged); 8 deliberate breakages all fail the suite. Not done: endpoints, authentication, object storage, a player (DEC-10), notifications, backups.
- **Bracket, byes and the Organizer-started round runner (BIO-302/303; CN-011):** `backend/match_orchestrator/bracket.py`: one recorded random draw into a single-elimination tree, automatic byes for human teams (each in its own pair), rounds started by the Organizer only after the previous one is complete, matches played one after another as CN-010 series (last round = final with 3 tie-break maps), winners advanced exactly once and idempotently (closes CN-009's advancement gap), a paused game pauses its round. House bots are refused until DEC-06 is decided. 23 tests (22 unit, 1 real 3-team tournament). Not done: house bots, API and authorization, queue/service, tournament and map storage, qualification draw.
- **Requirements coverage matrix (`docs/REQUIREMENTS_COVERAGE.md`):** all 91 requirements (SRD-001 to SRD-070, BIO-REQ-01 to 23, BIO-NFR-01 to 12) with what Battlecode provides, status from code and tests (9 done, 28 partial, 49 not built, 5 deferred) and the development backlog that follows. Only 2 requirements are wholly provided by Battlecode; the rest are ours to develop.
- **Tie-break maps and the 50/50 coin flip (BIO-304; CN-010):** `backend/match_orchestrator/tiebreak.py` plays a match as a series of games. A game the engine decided by its own unseeded coin flip counts as tied (the engine's pick is ignored); a tied normal-stage match plays 1 predefined tie-break map, a tied final plays 3 (all three, in order); more map wins decides; still equal gives one `secrets` coin flip, stored once and never redrawn; a bot failure in any game forfeits the series; the series result advances once; `public_view` hides host details. Each game keeps the retry, incident and exactly-once rules of CN-009. 31 tests (28 unit, 3 real series); real example-bot final series ties on all four games and ends in a coin flip. Small orchestrator changes: a game of a series is not advanced alone, and a series game needs the engine's reason line. Not done: where tie-break maps come from, the qualification-cutoff draw (DEC-14), the audit log and the screen that shows the flip.
- **Match jobs with platform retry (BIO-306, core of BIO-301/302; CN-009):** `backend/match_orchestrator/` (library, standard library only): bot failure = forfeit with no retry; platform failure retried with the same map and submissions up to 10 attempts in total; at the cap the match is `paused`, an incident is stored and an alert function is called; duplicate jobs, second workers and late answers change nothing; a lost worker is replaced after its lease; advancement can be taken once. 34 tests (4 with real matches). **Not met:** a new random seed per retry (the engine's seed is not controllable). `launcher.PortBusyError` added.
- **Security review of the match runner (CN-008; `docs/SECURITY_REVIEW.md`):** self-review with real hostile-bot matches; `tests/test_security_review.py` (26 tests, 3 real matches) and hostile bots `oot_py`, `stop_py`, `badmethod_py`. Six findings, five fixed (see Changed); SR-06 and a human review stay open.
- **Structured match logs (BIO-206; CN-007):** every `run` writes `match-<stamp>.events.jsonl` (schema 1) with `trace_id`, `match_id`, `attempt` and per-event visibility (`all`, `team:A`, `team:B`, `staff`), plus `launcher.py logs --role participant|organizer|admin` to print what a role may read; a best-effort redactor removes host paths, e-mail and IP addresses and secret-looking text (`backend/match_runner/match_log.py`, 36 new tests, 4 of them real matches). Who may read what is an engineer's default, not an approved rule.
- **Failure classification (BIO-205; CN-006):** a bot whose process dies mid-game (`os._exit`, segfault, SIGKILL, leaving early) now loses (`bot_crash`) instead of being reported as a platform failure; the engine server hanging up first, a runner that never started, and the match timeout stay `platform_failure`. The decision uses what the host-side router sees (which side closed the connection first), not the runner's log. Results carry `outcome` (`completed`, `bot_failure`, `platform_failure`) and crash `evidence`. New: `tests/test_failure_classification.py` (24 tests, 8 with real matches including a killed engine server) and four crashing test bots.
- **Bot execution limits and sandbox (BIO-203/204; CN-005):** one runner process per team, each in its own bubblewrap sandbox (no network, read-only root, only its own bot folder, seccomp denylist, optional cgroup limits), joined to the engine server by a host-side `Router` (`sandbox.py`); `guard.py` (wall-clock watchdog for turns and start-up, memory check, rlimits, usage measurements, uncaught-exception counts); `limits.provisional.json` (**interim profile, not benchmark-approved**, DEC-04); automatic `normal` / `bot_violation` / `platform_failure` classification in the launcher that never trusts the team named inside a record; hostile test bots (`hang_py`, `hang_init_py`, `memhog_py`, `allocbomb_py`, `escape_py`, `forge_py`) and 36 unit plus integration tests (51 with the launcher tests); `docs/CHANGE_NOTICES.md` CN-005 (decisions taken by the engineer under owner delegation).
- **License and notices (CN-003):** root `LICENSE` (AGPL-3.0-only, same text as the Battlecode scaffold), SPDX identifiers on our source files, `THIRD_PARTY_NOTICES.md`, `docs/LICENSING.md` (what each Battlecode component declares, AGPL obligations, open items), and a dated modification notice in the one edited scaffold file.
- **Bot policy and validator (CN-004):** `docs/BOT_POLICY.md` and `backend/bot_validator/` (policy generated from the engine, validator with error and warning codes, 13 tests including an agreement test against the real engine runner and a drift check).
- `backend/match_runner/`: command-line match launcher for Python bots on Python 3.12, 3.13, 3.14 and 3.15 (Linux), with pinned versions and engine-package SHA-256 in `versions.lock.json`, `setup_env.py` (reproducible environments via `uv`), `runner_entry.py` (runs the engine's runner on newer Pythons and removes socket latency), test bots, 14 unit tests and opt-in real-match integration tests. A full match of the example bot takes about 3 seconds on every tested version, down from 12 to 23 minutes, with an identical replay.
- `docs/CHANGE_NOTICES.md`: CN-001 (latest stable Python, 3.15.2, replaces the 3.13 target) and CN-002 (Java bots removed); notices added to the PRD, SRD, TEST_PLAN and APP_FLOW headers.
- **Documentation set** (this change): `docs/PROJECT_PLAN.md`, `docs/ARCHITECTURE.md`, `docs/TECHNICAL_DOCUMENTATION.md`, `docs/USER_GUIDE.md`, `docs/ADMIN_GUIDE.md`, a full `README.md`, and this changelog.
- `PRODUCT.md`: product context for design tooling, derived from the requirement documents (#4, 2026-11-24).
- Root `.gitignore` ignoring `.claude/settings.local.json`, `.claude/skills/`, `.claude/agents/`, `.agents/`, and `skills-lock.json` (#4, 2026-11-24).
- Agent skills `security-audit` (#2) and `impeccable` (#3) were installed and merged on 2026-11-24, then untracked again in #4 (see Removed).
- Requirement and design documents: `docs/PRD.md`, `docs/SRD.md`, `docs/API_CONTRACT.md`, `docs/DATA_MODEL.md`, `docs/TEST_PLAN.md`, `docs/APP_FLOW.md` (#1, 2026-11-05).
- `handoff.md`: project state, working rules, document digest, and task log (#1, 2026-11-05).
- Battlecode 2026 scaffold vendored at `backend/battlecode26-scaffold/` from upstream `battlecode/battlecode26-scaffold` commit `f69e2ab`, with two local changes: `engine_version.txt` set to 1.2.6 and a rewritten example `RobotPlayer.java`. `backend/README.md` records provenance (#1, 2026-11-05).

### Fixed

- **PostgreSQL snapshot reads (BIO-403, CN-137)** return a consistent
  committed view during a concurrent service write.

- **Concurrent replay collection (BIO-606, CN-129)** preserves the first
  committed replay when two collectors copy a game at the same time.

- **PostgreSQL outages (BIO-404, CN-124)** return a redacted, retryable
  503 response from the feature API.

- **Console accessibility (BIO-708, CN-119)** improves text contrast,
  enlarges the mobile sign-out target and makes incidents scrollable by keyboard.

- **Damaged live snapshots (BIO-710, CN-117)** leave the scoped match feed
  readable while invalid frames or rows are omitted.

- **Registration cutoff during a write (BIO-507, CN-111)** checks the current
  deadline after the tournament and roster locks are held.

- **Email delivery claims (BIO-607, CN-110)** recheck the current recipient
  preference before handoff and apply receipts to the delivery that sent them.

- **Java engine artifact pin (BIO-804, CN-109)** verifies the exact
  release JAR before a game or worker starts.

- **Live delay status (BIO-710, CN-108)** uses the server time to decide
  whether a board is still updating.

- **Live team counters (BIO-710, CN-107)** display the current number of
  rat kings and the team cheese reserve as separate values.

- **Restored replay collection (BIO-803, CN-106)** reads completed games
  from the configured worker directory after a restore moves it.

- **Archive cleanup during an engine outage (BIO-606, CN-105)** removes
  archived replay and live-board files even if map loading fails.

- **Damaged engine map data (BIO-304, CN-104)** produces a catalogue
  error and a structured failed worker preflight check.

- **Local deadline input (BIO-708, CN-103)** rejects times skipped by a
  local clock change before staff save them.

- **Restored match logs (BIO-803, CN-102)** resolve under the restored
  service directory and keep their existing integrity and scope checks.

- **Java 21 live adapter target (BIO-710, CN-098)** keeps compiled live-view
  classes compatible when a newer compiler is installed.

- **Private live polling (BIO-710, CN-095)** waits for each response,
  retries stalled requests and clears stale match data after an error.

- **Append-only history readiness (BIO-407, CN-094)** reports unavailable
  when visible PostgreSQL audit or dispute history lacks its active trigger.

- **Sign-in failure limits (BIO-405, CN-093)** count failed authentication
  while allowing successful sign-ins to share a connection source.

- **PostgreSQL readiness (BIO-404, CN-086)** reports `503` when the web
  connection can reach PostgreSQL but cannot see its required model tables.

- **Archive during replay maintenance (BIO-606, CN-084)** lets maintenance
  skip a tournament archived during replay collection and finish the rest of
  the pass.

- **Replay registration during archive (BIO-606, CN-082)** refuses a late
  replay as archived even if the purge removes its temporary copy during
  verification. An archived folder stays removed after the write attempt.

- **Round map verification (BIO-304, CN-080)** checks pinned map bytes at
  round start and before the configured worker plays. Staff can retry the
  same request after restoring the expected engine catalogue.

- **Archived replay recovery (BIO-803, CN-079)** sweeps replay files that
  reappear after a restore. Archived downloads stay blocked and official
  match and bracket history stays intact.

- **A team could win by breaking the engine protocol (SR-01 residual, CN-025):** when the router refused an out-of-turn frame but the engine had already logged the game as finished, the match was classified `normal` and the sender won. Found as an intermittent failure of a real-game test on 3.13, 3.14 and 3.15; a protocol violation seen by the router is now always charged to the sender (forfeit to the other team). 5 new rule tests; 120 real matches since without a failure.
- **`open_bracket` could make a tournament undrawable (CN-018 D3, fixed in CN-019):** the write-once pins were written before the check that two teams can play, so a tournament with fewer than two active bots could not be drawn again even after an Admin extension and a new upload. The check now runs first (`registry.preview_pins`, read only); regression tests added.

### Changed

- **Hosted engine smoke (BIO-804, CN-118)** verifies private native live
  boards and replay handling on each exact Python patch and rejects skips.

- **Hosted Python patches (BIO-804, CN-113)** are pinned in the runtime lock
  and used by the backend unit and real-engine workflows.

- **Private submission downloads (BIO-408, CN-085)** stream the verified
  source or ZIP through the scoped download route with its exact length.

- **Security fixes (CN-008):** (1) a bot could send engine calls during the other team's turn and so change who won a match or make the victim forfeit; the router now accepts a call only from the runner whose turn it is. (2) A bot could freeze its own process and its guard and turn a loss into a retryable `platform_failure`; the router now has its own response deadline and charges the silent team (`runner_unresponsive`). (3) An engine method number that does not exist crashed the server and was a `platform_failure`; it is now refused and charged (`protocol_violation`). (4) The bot validator no longer follows symlinks, blocks on FIFOs, reads more than 2 MiB or crashes on deeply nested source. (5) Team folder names must be plain names.
- **Security fix (CN-007):** a bot could forge the engine's own log lines through `log(...)` and so change its match's winner or reason, or force a `platform_failure` (and a replay) on a match it was losing. The router now rebuilds every runner frame and marks continuation lines in all text, a malformed frame ends that team's connection, and the launcher's parsers are anchored and take the last match. Frames reach the engine as canonical JSON (same content).
- `launcher.py run` now runs each team in its own sandboxed process with the limits profile **by default** and stops the Java server shortly after a runner dies. The JSON summary gains `classification`, `loser`, `winner_by_forfeit`, `violation`, `usage` (per team and per process), `router`, `sandbox`, `cgroup` and `limits_profile`; `runner_exit` is now per team and the runner log is split (`runner-A-*.log`, `runner-B-*.log`). `--no-sandbox`, `--no-limits`, `--no-cgroup` and `--require-cgroup` exist.
- **Behaviour change (CN-005 D4):** bots of the two teams no longer share Python module state or the global `random` stream. The seeded example bot played against itself now ends in round 1310 with the engine's coin flip (winner varies between runs) instead of round 1290 with an A win.
- Jira/requirement ID scheme: PRD scope items renumbered from the duplicate `BIO-101..110`, `BIO-201..208`, `BIO-301..305` to `BIO-REQ-01..23`; PRD and test plan bumped to v1.1, and test-plan Jira references now point only at defined task keys or epic IDs (#1, 2026-11-05).

### Removed

- Java bot support (CN-002): the Java example bot `src/examplefuncsplayer/RobotPlayer.java`, the Java placeholder test, the Java defaults in `gradle.properties`, and the Java options of the launcher. The Java engine server is the game engine and stays.
- Agent and skill files (`.claude/skills/`, `.claude/agents/`, `.agents/`, `skills-lock.json`) are no longer tracked by git; the files stay on each developer's machine. Reinstall locally with the install commands recorded in `handoff.md` (#4, 2026-11-24).

### Known issues

- The engine package officially supports only Python 3.12 (`Requires-Python <3.13`). Python 3.12 to 3.15 pass our tests through `runner_entry.py`; this is unsupported by the engine's authors and was tested on Linux x86_64 only.
- The engine's bot sandbox allows `open`, attribute-walk escapes and infinite loops; it offers no wall-clock or CPU limit for pure Python code. The validator only warns about them (same policy as Battlecode). The launcher's per-team sandbox, guard, seccomp filter and cgroup limits contain these on the host, but the numeric limits are an interim profile and no independent security review has been done (`docs/TECHNICAL_DOCUMENTATION.md` section 3.6).
- The engine's tie-break ("coin flip") is not seeded from anything the project controls, so identical runs can have different winners; TC-04's "retry with a new random seed" needs an engine-side seed.
- The Battlecode Java engine declares no license; written confirmation is needed from the Battlecode team (`docs/LICENSING.md`).
- The scaffold's Gradle task for Python bots fails on Linux as shipped (wrong `python3` from `PATH`; `--new-process` start-up deadlock; missing class directory now that Java bots are gone). Use the launcher.
- The only automated test is a placeholder (`1 + 1`); the scaffold's Python `verify` checks only for the text `def turn():`.
