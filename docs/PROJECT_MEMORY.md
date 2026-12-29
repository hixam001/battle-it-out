---
id: battle-it-out-project-memory
type: project
status: active
created: 2026-11-26
updated: 2026-12-17
confidence: high
source: Claude project memory and sessions, repository sources, and GitHub PR status
tags:
  - battle-it-out
  - innofest
  - project-memory
---

# Battle It Out: project memory

Read this and the latest [handoff task log](../handoff.md#8-task-log-append-newest-at-the-bottom)
before starting work. This is a curated continuation note for Codex and other
contributors. Requirements remain in the specifications; implementation status
comes from code, tests, and merged commits. Update this note and the complete
remaining backlog after every task.

## Verified checkpoint and where Claude stopped

- **Current workflow (owner, 2026-12-08, CN-233):** cut task branches from
  `origin/dev`, open pull requests into `dev` and merge them once checks pass.
  `main` changes only when the owner asks. See `CI_CD.md`, including how to
  promote without the dev-only run scripts. This replaces older notes about
  starting from and targeting `main`.
- BIO-810 / CN-246 fixes SEC-023 and SEC-035 (match results and opponent
  attribution). The router now allows one runner frame per engine message and
  times a runner only while it owes an answer. The private audit report is gone:
  work out each remaining finding from its area.
- BIO-810 / CN-247 fixes SEC-024, SEC-025 and SEC-037. A participant's source is
  checked only through `bot_validator/bounded.py`, never in the web or worker
  process, and never under a store lock. A slow bot fails its trial (`T-SLOW`);
  staff can draw without checks that stopped.
- BIO-810 / CN-248 fixes SEC-027 and SEC-028. A form response adds people to a
  team on the roster only when its first email is that team's captain.
  Authenticator codes have one limit per account. Next: SEC-026 (owner
  decision), then the Low findings.
- BIO-817 / CN-245 removes the agent harness of BIO-814 / CN-242 at the owner's
  request. Work is done directly; the project rules are in `CLAUDE.md`.
- BIO-815 / CN-243
  moved the web pin to Django 6.1.4 after seven 6.1.3 advisories failed the
  advisory scan. BIO-816 / CN-244 removed a race in the tournament approval
  browser test. Open: the keyboard-walk browser test failed once on `dev` CI.
- BIO-813 / CN-233 adds the pipeline (checks on `dev`, secret and advisory
  scans, packaged delivery). Open: branch protection, deployment (no host
  chosen).
- BIO-811 / CN-237 adds the `.env` loader; a new `BIO_` setting must be listed
  in `.env.example`. BIO-813's CI scans complete BIO-811 once pushed.
- BIO-812 / CN-236 tests the URL and response exposure rules; a new route,
  path parameter or query parameter must pass `tests_exposure.py`.
- BIO-713 / CN-235 pre-renders the landing page and sets titles and `noindex`.
  Lighthouse SEO 100 (CN-238). Open: preview image, event data, domain, the
  `app.html` server rule.
- BIO-712 / CN-234 gives every route its landmarks and one top heading.
- CN-232 plans the next phase in `SECURITY_AND_SEO_PLAN.md`: BIO-809 to BIO-812
  (second audit, fixes, `.env`, URL and API exposure) and BIO-712 to BIO-713
  (semantic pages, SEO). BIO-809 ran (CN-239, CN-240): SEC-023 and SEC-035 High, SEC-024 to SEC-028
  Medium, ten Low, one informational, leads SEC-034, SEC-037 and SEC-043; ZAP
  baseline 0 failures; details are held by the owner until fixed (public repository). BIO-810 fixes them next. Owner decided against sending every request as POST.
- BIO-501 / CN-231 imports the registration form's response sheet (one response
  per team) and returns an invitation sheet with one code per person. The code
  now proves the email, so registration is one step;
  `BIO_WEB_EMAIL_VERIFICATION=1` restores the link (owner decision). Open: no
  email sender (the organizer mails the sheet), no tool to remove people who
  withdrew from the form, and the owner has not yet tried it with a real form.
- The `dev` branch holds the owner's local run scripts (`run-dev.sh`,
  `run-dev.ps1` through WSL2). Owner rule: never merge `dev` into `main`. The
  PowerShell script has not been run.
- BIO-406 / CN-230 adds staff authenticator codes and closes most audit
  findings. PR #242 (the audit) is merged.
- BIO-EPIC-08 / CN-229 is a repository security audit with fixes. Read
  `docs/security/` first. Production verdict: NO-GO. SEC-022 is open, the
  corrections made after the automated review were not reviewed again, and the
  behaviour changes in CN-229 await owner review.
- BIO-703 / CN-228 adds the tournament overview address. Watch the keyboard
  walk: it failed once on Admin account settings at 390px and did not recur.
- BIO-805 / CN-227 removes settled decisions from the open backlog.
- BIO-802 / CN-226 records local single-host match throughput. Coverage is 57
  DONE, 34 PARTIAL and 0 TODO.
- BIO-306 / CN-225 keeps the engine version in each match attempt, beyond the
  90-day log retention.
- BIO-409 / CN-224 alerts, counts, lists and closes damaged submission file
  incidents, which were previously only audit records.
- BIO-607 / CN-223 adds an Admin close action for replay incidents and for dead
  jobs that can no longer be revived.
- BIO-607 / CN-222 resolves cleared tournament-block incidents, so a later or
  different block alerts again.
- BIO-406 / CN-221 lets an Admin suspend and reactivate accounts. Sessions are
  deleted; role, assignments and roster stay.
- BIO-708 / CN-220 fixes the public headline clipping at narrow widths when
  web fonts do not load, and makes the accessibility checks deterministic.
- BIO-405 / CN-219 lets every signed-in account change its password. Other
  sessions end; the current one stays.
- BIO-710 / CN-218 lists, on demand, what changed between two board
  snapshots on the live and replay text views.
- BIO-410 / CN-217 sweeps all GET responses per account for private data. No
  leak was found.
- BIO-206 / CN-216 keeps only exception types for alert failures and rewrites
  older alert and email error text on the next pass.
- BIO-405 / CN-215 adds `expire_pending_accounts` for sign-ups nothing can
  verify any more. It is operator-run; the rule awaits owner review.
- BIO-306 / CN-214 renews the 120 s match lease while a game runs (ceiling
  2400 s), so a replacement worker takes over about two minutes after a
  crash. The native rehearsal recovered in 146 s with no edited deadline.
- BIO-711 / CN-213 pins the team analytics CSV before and after a confirmed
  archive. Django and Chromium checks cover exact content, headers,
  identical bytes for Organizer, member and Admin, lost access after
  revocation or deletion, formula escaping and the recorded coin flip. No
  product code changed. BIO-711 is implemented locally.
- BIO-404 / CN-212 follows all Organizer directory and assignment pages
  in the Admin console. The table pages current access and the form
  requires a consistent access revision across the assignment pages.
- BIO-802 / CN-211 adds a reproducible local systemd rehearsal for abrupt
  loss during a native game. The worker restarts, honors both PostgreSQL
  leases, records worker loss as a platform failure and preserves one
  official result on redelivery.
- BIO-612 / CN-210 publishes committed staff status changes through the
  existing inbox and optional email for verified members of the filing
  team. The event is recorded durably and retries preserve the notification
  ID. BIO-612 is implemented locally.
- BIO-803 / CN-209 applies the approved 30-day expiry to complete local
  backups and resumes interrupted purges. The disposable restore retained
  eight PostgreSQL stores and the incident audit guard and reapplied an
  account deletion. BIO-803 is implemented locally.
- BIO-710 / CN-208 animates single-tile robot moves between consecutive
  live engine rounds. Reduced motion, missing rounds and delayed boards
  show exact positions immediately. BIO-710 is implemented locally.
- BIO-710 / CN-207 uses the pinned Battlecode facing values to draw a tick
  inside each directed robot and name its direction in the keyboard-readable
  board and tile inspector. Both private live and replay views use it.
- BIO-710 / CN-206 clears the current private board, text snapshot and
  match list when the tab is hidden. It cancels the active poll, pauses
  polling and rechecks scope immediately on return.
- BIO-708 / CN-205 records the scripted developer, Participant, Organizer
  and Admin walkthrough, aligns product guidance with current behavior,
  and improves four notification templates. The native HTTP tournament
  and a local Orca/Chromium role walkthrough passed. BIO-708 is locally
  implemented. Formal accessibility acceptance remains open.
- BIO-708 / CN-204 keeps keyboard focus on participant and staff inbox
  controls when changing pages, refreshing the participant inbox or saving
  the email preference. The participant inbox announces the loaded range.
- BIO-804 / CN-203 builds a standalone local Ubuntu worker VM with pinned
  OS packages, CPython, psycopg and Gradle. The verified Java engine is
  provisioned separately in the guest cache. Target deployment remains open.
- BIO-804 / CN-202 regenerates the Gradle wrapper with the official 8.10
  JAR and verifies the 8.10 distribution on a fresh cache. The worker
  image and target deployment remain open.
- BIO-805 / CN-201 adds the persistent 90-day journal for the reviewable
  systemd units and documents the operator checks. The local systemd
  verification and disposable journal vacuum exercise passed. BIO-805 is
  implemented locally. Target-host adoption and proxy log policy remain open.
- BIO-705 / CN-200 plays private native replays in the browser and supports
  play, pause, exact round seeking and the text snapshot. The view closes
  when replay status reports archive or lost scope.
- BIO-702 / CN-199 reports verified email when password recovery completes
  a pending registration. The browser flow verifies an invalidated
  earlier verification link and dashboard access with the replacement password.
- BIO-407 / CN-198 protects submission-file damage incidents, retaining
  original scope when known and keeping private diagnostics in operational
  storage. BIO-407 is implemented locally and SRD-062 is DONE.
- BIO-407 / CN-197 records match, queue and replay incident openings and
  resolutions in append-only PostgreSQL rows. Admin audit reads the retained
  events with current scope and existing IDs.
- BIO-407 / CN-196 moves series history into protected PostgreSQL rows
  that survive a tournament purge. Original event sequence and scoped
  projections are preserved. Reverse migration refuses to remove history
  that outlived its series.
- BIO-407 / CN-195 moves PostgreSQL registration, submission and
  notification audit into protected rows with the original order. Upgrade
  and rollback preserve escaped legacy JSON data as well as new events.
- BIO-407 / CN-194 moves tournament audit history out of the PostgreSQL
  state row into a dedicated append-only journal. Existing sequence
  IDs, rollback behavior and deletion history survive migration and restore.
- BIO-710 / CN-193 adds trap positions and owning teams to private live
  snapshots and the keyboard tile inspector. The transport follows pinned
  engine placement, removal and trigger events.
- BIO-607 / CN-192 adds a paged read-only staff inbox for scoped dispute
  filings and creating Organizer review decisions. The participant inbox
  continues to use linked recipient identities.
- BIO-607 / CN-191 publishes the saved qualification draw outcome to every
  verified member of its tied teams. A durable flag and stable event keys let
  maintenance recover partial delivery. Coverage is 56 DONE, 34 PARTIAL and
  1 TODO.
- BIO-607 / CN-190 rehearses provider failure and recovery with the real
  participant inbox, PostgreSQL outbox and Admin alert receipts. Dashboard
  notices stay visible with email disabled or unavailable. Coverage is
  55 DONE, 35 PARTIAL and 1 TODO.
- BIO-805 / CN-189 applies the approved 90-day window to raw and structured
  worker trial logs, with separate removal and retry counts in maintenance.
  Target-host service and proxy log retention remain open.
- BIO-506 / CN-188 validates a mix of standalone and curated-bundle bots
  through the real HTTP, PostgreSQL and worker tournament. It verifies exact
  active snapshots and result pins, private authorized downloads, denied peer
  reads and Organizer write refusal. Coverage is 53 DONE, 37 PARTIAL and 1 TODO.
- BIO-708 / CN-187 wraps long identifiers in the Admin and tournament audit
  tables and keeps keyboard-focused controls visible. The console navigation
  keeps the focused link in view when the current section link changes size.
  Chromium tests cover both cases. Manual accessibility acceptance remains open.
- BIO-410 / CN-186 verifies both orders of simultaneous Organizer role removal
  and tournament assignment in PostgreSQL. The blocked request sees the
  committed role or assignment, and reinstating the role leaves prior grants
  revoked. Coverage is 48 DONE, 42 PARTIAL and 1 TODO.
- BIO-611 / CN-185 runs a full HTTP tournament with the native worker and
  all eight PostgreSQL service adapters. Results publish before maintenance,
  deadline and result notices reach the dashboard with email off, and archive
  and confirmed deletion preserve audit. Coverage is 46 DONE, 44 PARTIAL
  and 1 TODO.
- BIO-508 / CN-184 adds an email-only verification-link request for pending
  roster-linked accounts. Password reset and resend have independent request
  limits and keep their existing operator fallbacks. Email provider delivery
  remains open. Coverage is 40 DONE, 50 PARTIAL and 1 TODO.
- BIO-507 / CN-183 completes local registration deadline acceptance. The
  HTTP scenario exercises expiry, Admin extension, reuse of an unused
  invitation code and exclusion of a pending registration at the final cutoff.
  Coverage is 40 DONE, 50 PARTIAL and 1 TODO.
- BIO-606 / CN-182 completes SRD-070. Archive deletes copies in the shared
  vault and configured worker match-attempt directories. Maintenance catches
  worker-only restored copies. PR #195 merged into `main` at `d59d0fb` after
  the hosted Python, web/browser and engine checks passed.
- **Checkpoint 2026-12-05:** Verified Claude's last PR #188 was merged, then
  merged PRs #189–#193 to `main`. The application checkpoint is `3186fb9`.
  The retention PR passed the four-version unit matrix, 279 Django tests
  (one opt-in skip), 629 PostgreSQL library cases (26 skips in hosted unit
  mode), all 52 Playwright cases and native engine smoke. A local PostgreSQL
  run on the retention tree passed 604 of 629 library cases, with the real
  engine tests left opt-in. Coverage stays at 35 DONE, 55 PARTIAL, 1 TODO.
- BIO-805 / CN-181 enforces the approved 90-day retention window for recorded
  match-attempt logs. The API returns `410` at expiry, and maintenance removes
  the private structured and raw logs from completed attempts. Target-host
  service and proxy logs still need their own retention configuration. PR #193
  merged into `main` at `3186fb9` after all hosted checks passed.
- BIO-804 / CN-180 retries hosted engine dependency resolution after an explicit
  HTTP 429, at most three attempts. The same pinned Gradle inputs and engine
  verification are used on each attempt. PR #192 merged into `main` at
  `87ff676` after hosted engine smoke passed. The first push run exhausted
  all three attempts during an ongoing Maven Central rate limit. The next
  hosted attempt succeeded.
- BIO-306 / CN-179 reads the two final robot and cheese reserve counts from
  new, completed Battlecode 1.2.6 replays and keeps them with the official
  results after archive. The pinned replay has no engine-computed point total.
  PR #191 merged into `main` at `5857ca0` after the hosted build, unit matrix,
  web/browser and engine checks. The local native web acceptance also passed.
- BIO-403 / CN-178 adds a repeatable PostgreSQL run of the service libraries,
  with all eight adapters and fresh migrated state for each case. The ordinary
  file-backed suite still runs the legacy corruption and file-restore cases.
  On PostgreSQL 18.7 and Python 3.15.2, 603 library cases and 28 separate
  storage and recovery cases passed. PR #190 merged into `main` at `599f096`
  after the hosted Python matrix, web/browser and engine smoke checks passed.
  Its post-merge engine check passed on attempt two after Maven Central rate
  limited dependency resolution in the first run. An opt-in PostgreSQL run
  on the subsequent results tree passed all 619 applicable library cases,
  including real engine cases, with nine legacy-file scenarios skipped.
- BIO-206 / CN-177 limits Django request, CSRF and development server output
  to service metadata and records new email delivery exceptions by type. Raw
  worker artifacts, historical delivery records and deployed log configuration
  still need restricted access and retention verification. PR #189 merged into
  `main` at `b4e5cb4` after the Python matrix, web/browser and engine smoke checks.
- BIO-306 / CN-176 adds `decided_by` to each game of a series read: a fixed
  code mapped from the engine's six exact reason lines, `null` for anything
  else. The engine console has no numeric counters. CN-179 reads robot and
  cheese reserve counts from the final round of the replay.
- BIO-404 / CN-175 pages the tournament, roster, invitation code and submission
  history lists with `limit`/`offset`. Screens that need a whole list read every
  page (`listAll`); the roster and invitation screens have Previous and Next.
  New list routes should use `paging.window` and `paging.page`.
- BIO-708 / CN-174 gives the tournament list its own line below 420 pixels.
- BIO-303 / CN-173 adds the qualification draw (SRD-027).
- BIO-508 / CN-172 adds participant password reset by single-use link.
- BIO-804 / CN-170 runs the web acceptance tournament in engine smoke.
- BIO-701 / CN-171 shows a source code link when `BIO_SOURCE_URL` is set.
- BIO-303 / CN-168 closes house bots; CN-169 records the remaining decisions.
- BIO-708 / CN-167 walks every screen with the keyboard.
- BIO-306 / CN-166 restarts the match lease when the game begins.
- BIO-708 / CN-165 checks the screens with widened text spacing.
- BIO-801 / CN-164 refuses NUL and lone surrogates on every write route. New
  routes must use `SafeJSONParser` and appear in the route matrix.
- BIO-404 / CN-163 pages the dispute queue with the `limit`/`offset` standard.
- BIO-708 / CN-162 adds 320-pixel reflow checks and wraps long error messages.
- BIO-707 / CN-161 adds the Admin accounts and roles screen over the CN-157 API.
- BIO-708 / CN-160 extends the automated accessibility checks to 32 console
  screens at two widths and fixes the faults found. Manual review and formal
  acceptance remain.
- BIO-609 / CN-159 adds the Admin permanent deletion screen. SRD-069 is DONE.
- BIO-609 / CN-158 adds permanent tournament deletion with retained audit. A
  restore from backup brings deleted data back; reapply deletions.
- BIO-406 / CN-157 adds Admin user listing and single-role replacement.
- BIO-305 / CN-156: replays disclose indicator strings and timeline markers to
  tournament participants and nothing else probed. Participants are now told.
- BIO-608 / CN-155 implements DEC-07: captains without a successor are deleted
  and the team is left captainless or inactive.
- BIO-EPIC-00 / CN-154 records the owner's approval of the recommended
  decisions. SRD-010 is DONE under the seed waiver.
- BIO-403 verification on `889c9da`: registration, deletion, team lifecycle and
  the other features of this run also pass with all eight PostgreSQL stores (41
  browser cases, the acceptance tournament and 59 per-test web cases). No defect
  was found. The subsequent library-suite run is tracked in CN-178.
- **Checkpoint 2026-12-02 (third):** PRs #180–#185 (CN-168 to CN-174) merged
  into `main` at `fa0b33d`, with no open PRs. On that tree, with integration on:
  274 Django tests and 842 backend unit cases on Python 3.15.2 with no skips,
  the frontend build and 51 Chromium cases passed. Hosted engine smoke now runs
  the whole-tournament web acceptance test. One hosted run failed on a Maven
  Central download and passed on rerun.
- **Checkpoint 2026-12-01 (second):** PRs #163–#178 (CN-154 to CN-167) merged
  into `main` at `2a0e4ab`, with no open PRs. On that tree, with integration on:
  260 Django tests and 834 backend unit cases on Python 3.15.2 with no skips,
  the frontend build and 47 Chromium cases passed.
- BIO-403 probe (2026-12-01): the library tests also passed with file-store
  records returned in reversed and seven shuffled orders, as PostgreSQL may
  return them. This is not a library-suite run on PostgreSQL.
- **Checkpoint 2026-12-01:** PRs #149–#162 (CN-141 to CN-153) merged into
  `main` at `028555f`, with no open PRs. On that code: 238 Django tests
  including the real-engine web acceptance run with no skips, 827 backend unit
  cases on Python 3.15.2 (49 integration skips), the frontend build and 41
  Chromium cases passed. Per-entry notes below that omit a merge line are
  covered by this one. One earlier `main` engine run (merge of #152) failed on
  an HTTP 429 from Maven Central while resolving dependencies.
- BIO-205 / CN-153 fixes a fairness defect (SR-07): a badly typed move could get
  the sender's opponent forfeited. Engine exceptions are now staff evidence.
- BIO-604 / CN-152 lists unfinished and held deletion requests on Operations.
- BIO-609 reads memberships and deleted teams from one registration snapshot,
  fixing a race introduced with CN-145.
- BIO-502 / CN-151 adds the optional `BIO_INVITATION_SENDER` hook.
- BIO-609 / CN-150 proposes permanent tournament deletion; not implemented.
  The audit feed depends on operational records. Owner decisions D1–D5 gate it.
- BIO-805 / CN-149 adds account operations to the runbook, deletion timer
  templates and `reapply_account_deletion`. DEC-07 now blocks deletion for any
  captain without a successor once a roster is locked.
- BIO-708 / CN-148 adds axe-core checks for the new screens to the browser
  suite (`frontend/tests/z-accessibility.spec.ts`).
- BIO-406 / CN-147 adds the Admin Organizer assignment screen and
  `/admin/organizers/`. PR #154 (CN-146) merged into `main`.
- BIO-608 / CN-146 adds participant account deletion with the screen and the
  `process_account_deletions` command. DEC-07 cases are held.
  PR #153 (CN-145) merged into `main` after its hosted checks passed.
- BIO-609 / CN-145 adds archived team deletion and Admin-only restore with the
  staff screen. SRD-068 is DONE and BIO-REQ-18 is PARTIAL.
  PR #152 (CN-144) merged into `main` after its hosted checks passed.
- BIO-708 / BIO-802 / CN-144 runs a whole tournament over HTTP with the real
  worker and engine. Engine smoke runs it since CN-170; the `gh` login now has
  the `workflow` scope.
- BIO-410 / CN-143 adds a role-by-route permission matrix. New API routes must
  be added to its table in `backend/webapp/tests_permissions.py`.
  PR #150 (CN-142) merged into `main` at `41d109e` after its hosted checks passed.
- BIO-702 / CN-142 adds the `/register` and `/verify-email` screens.
  PR #149 (CN-141) merged into `main` at `a23c431` after its hosted checks passed.
- BIO-405 / BIO-502 / CN-141 adds public registration and email verification
  endpoints. PR #148 (CN-140) merged into `main` at `16b3cfa`.
- BIO-406 / CN-140 adds Admin Organizer assignment routes with revisions and audit.
- BIO-406 / CN-139 enforces current Organizer assignments in tournament and roster operations.
  PR #147 merged into `main` at `a695f40` after its hosted checks passed.
- BIO-604 / CN-138 adds confirmed Admin match and dead-job recovery to Operations.
  PR #146 merged into `main` at `749f9a5` after all hosted checks passed.
- BIO-403 / CN-137 keeps PostgreSQL record snapshots consistent during concurrent writes.
  PR #145 merged into `main` at `b7a3f2d`.
- BIO-409 / CN-136 checks the configured worker PostgreSQL stores during preflight.
  PR #144 merged into `main` at `0fcf421` after its hosted checks passed.
- BIO-802 / CN-135 verifies worker-loss recovery across PostgreSQL queue and match leases.
  PR #143 merged into `main` at `640c280` after its hosted checks passed.
- BIO-803 / CN-134 restores all eight PostgreSQL stores and the private file archive.
  PR #142 merged into `main` at `4542580` after its docs-only verification.
- BIO-804 / CN-133 verifies the native service lifecycle using all eight PostgreSQL stores in routine CI.
  PR #141 merged into `main` at `71b995d` after its hosted checks passed.
- BIO-403 / CN-132 stores matches, brackets, series and map pools in optional PostgreSQL storage.
  PR #140 merged into `main` at `4b7f8f2` after its hosted checks passed.
- BIO-403 / CN-131 stores replay indexing and purge history in optional PostgreSQL storage.
  PR #139 merged into `main` at `582d195` after its hosted checks passed.
- BIO-403 / CN-130 stores submission versions, validation and pins in optional PostgreSQL storage.
  PR #138 merged into `main` at `03bfa80` after its hosted checks passed.
- BIO-606 / CN-129 preserves the first replay committed during concurrent collection.
  PR #137 merged into `main` at `5a8deac` after its hosted checks passed.
- BIO-404 / CN-128 includes configured PostgreSQL service stores in web readiness.
  PR #136 merged into `main` at `0ad947e` after its hosted checks passed.
- BIO-403 / CN-127 migrates official roster and registration state to optional PostgreSQL storage.
  PR #135 merged into `main` at `efe157a` after its hosted checks passed.
- BIO-403 / CN-126 migrates tournament lifecycle and deadline state to optional PostgreSQL storage.
  PR #134 merged into `main` at `ad189e0` after its hosted checks passed.
- BIO-803 / CN-125 rehearses recovery of the PostgreSQL queue, inbox and receipts.
  PR #133 merged into `main` at `8800ea9` after its docs-only verification.
- BIO-404 / CN-124 returns redacted 503s when an API store is unavailable.
  PR #132 merged into `main` at `25cf914` after its hosted checks passed.
- BIO-403 / CN-123 migrates work queue jobs, leases and incidents to optional PostgreSQL storage.
  PR #131 merged into `main` at `09239f3` after its hosted checks passed.
- BIO-403 / CN-122 migrates private notification transactions to optional PostgreSQL storage.
  PR #130 merged into `main` at `8877805` after its hosted checks passed.
- BIO-403 / CN-121 adds PostgreSQL email-alert receipt storage and a repeatable import.
  PR #129 merged into `main` at `124ec84` after its hosted checks passed.
- BIO-EPIC-00 / CN-120 reconciles the verified development and remaining Jira scopes.
  PR #128 merged into `main` at `363713e` after the docs-only verification.
- BIO-708 / CN-119 fixes automated contrast, mobile target and keyboard-scroll findings.
  PR #127 merged into `main` at `067118b` after its hosted checks passed.
- BIO-804 / CN-118 adds no-skip native live verification to routine engine smoke.
  PR #126 merged into `main` at `4671d85` after its hosted checks passed.
- BIO-710 / CN-117 keeps scoped match metadata readable when live snapshots are damaged.
  PR #125 merged into `main` at `dd15ac7` after its hosted checks passed.
- BIO-802 / CN-116 rehearses a real worker drain and replacement across two queued rounds.
  PR #124 merged into `main` at `a483731` after its hosted checks passed.
- BIO-710 / CN-115 shows engine-map cheese mines on the private live board.
  PR #123 merged into `main` at `893b861` after its hosted checks passed.
- BIO-803 / CN-114 verifies both captured backup artifacts before staging restore.
  PR #122 merged into `main` at `133137f` after its hosted checks passed.
- BIO-804 / CN-113 pins exact Python patches in the hosted backend checks.
  PR #121 merged into `main` at `f27f3a8` after its hosted checks passed.
- BIO-708 / CN-112 inspects live board tiles from the text snapshot.
  PR #120 merged into `main` at `dfd033d` after its hosted checks passed.
- BIO-507 / CN-111 checks current registration closure under the write locks.
  PR #119 merged into `main` at `6f1ffe3` after its hosted checks passed.
- BIO-607 / CN-110 checks email consent and outbound attempt identity at handoff.
  PR #118 merged into `main` at `fc38830` after its hosted checks passed.
- BIO-804 / CN-109 records and verifies the published Java engine JAR digest.
  PR #117 merged into `main` at `8cad91b` after hosted checks passed.
- BIO-710 / CN-108 computes live board delay on the server.
  PR #116 merged into `main` at `e2471d7` after all four hosted checks passed.
- BIO-710 / CN-107 decodes live king and cheese reserve counters.
  PR #115 merged into `main` at `3955821` after all four hosted checks passed.
- BIO-803 / CN-106 collects pending replays from a restored worker directory.
  PR #114 merged into `main` at `f1f7d6a` after all three hosted checks passed.
- BIO-606 / CN-105 continues archive cleanup during an engine map outage.
  PR #113 merged into `main` at `b108256` after all three hosted checks passed.
- BIO-304 / CN-104 reports damaged engine map entries as catalogue errors.
  PR #112 merged into `main` at `5aaba39` after all three hosted checks passed.
- BIO-708 / CN-103 validates local deadline times before staff save.
  PR #111 merged into `main` at `3c7e534` after both hosted checks passed.
- BIO-803 / CN-102 serves retained match logs from the restored service
  directory with the original digest and access checks. PR #110 merged
  into `main` at `d8172a9` after all three hosted checks passed.
- BIO-708 / CN-101 adds a keyboard-accessible live board text snapshot.
  PR #109 merged into `main` at `84afa17` after both hosted checks passed.
- BIO-804 / CN-100 runs the operator worker preflight for each pinned
  Python family in the hosted engine workflows before playing games.
  PR #108 merged into `main` at `b241fcb` after all three hosted checks passed.
- BIO-604 / CN-099 shows the existing worker and email counts on the Admin
  Operations page, alongside incident and dead-job evidence. PR #107
  merged into `main` at `e806b0d` after both hosted checks passed.
- BIO-710 / CN-098 compiles the optional live adapter for Java 21 and
  includes that target in its cache identity. PR #106 merged into `main`
  at `1e1b92e` after all three hosted checks passed.
- BIO-409 / CN-097 adds a worker preflight for Python, the engine trial map
  catalogue and a minimal sandboxed Python start. PR #105 merged into `main`
  at `8936cac` after all three hosted checks passed.
- BIO-405 / CN-096 adds `/api/v1/me/` for session identity, current verified
  memberships or Organizer assignments, and applicable notice preferences.
  PR #104 merged into `main` at `df3f0f1` after all three hosted checks passed.
- BIO-710 / CN-095 serializes live board polling, clears previous match
  data on errors and retries stalled requests. PR #103 merged into `main`
  at `27c9829` after the frontend build and web/browser checks passed.
- BIO-407 / CN-094 checks the enabled PostgreSQL audit and dispute history
  triggers as part of schema readiness. PR #102 merged into `main` at
  `760605b` after all three hosted checks passed.

- BIO-405 / CN-093 counts failed authentication toward the interim
  PostgreSQL login limit for each source and account. PR #101 merged into
  `main` at `5717a60` after all three hosted checks passed.

- BIO-802 / CN-092 runs two tournaments sequentially through the real
  configured service worker and verifies that archive affects its own artifacts.
  PR #100 merged into `main` at `1e50004` after all three hosted checks passed.

- BIO-705 / CN-091 links existing result notices to the recorded game from
  the participant dashboard and inbox after a current-scope check.
  PR #99 merged into `main` at `53d947e` after all four hosted checks passed.
- BIO-804 / CN-090 adds an on-demand full backend engine-integration workflow
  with a separate hosted job per locked Python family. PR #98 merged into
  `main` at `ac5236d` after all four full-suite jobs passed.
- BIO-607 / CN-089 shows scoped dispute filings and review updates on the
  dashboard. PR #97 merged into `main` at `bec3e2b` after all four hosted
  checks passed.
- BIO-607 / CN-088 shows recent approval and rejection decisions in the
  current creating Organizer's console. PR #96 merged into `main` at `3b159e2`
  after all four hosted checks passed.
- BIO-204 / CN-087 adds a sandboxed reference and CPU-load measurement
  command. The local control sample completed six matches.
  PR #95 merged into `main` at `fdb8203` after all three hosted checks passed.
- BIO-404 / CN-086 includes model table visibility in PostgreSQL readiness.
  PR #94 merged into `main` at `fdd473c` after all three hosted checks passed.
- BIO-408 / CN-085 streams verified private source and bundle attachments.
  PR #93 merged into `main` at `6eb8ca5` after all three hosted checks passed.
- BIO-606 / CN-084 continues replay maintenance when a tournament is archived
  during collection. The same pass completes pending purges.
  PR #92 merged into `main` at `590fbd2` after all three hosted checks passed.
- BIO-802 / CN-083 verifies queue and match lease recovery after an abrupt
  worker exit and one result and advancement per game after redelivery.
  PR #91 merged into `main` at `8237351` after all three hosted checks passed.
- BIO-804 / CN-082 extends real-engine replay smoke to all four pinned
  Python families, checks the interpreter recorded by the match and fixes
  the replay registration race exposed by its first hosted run (BIO-606).
  PR #90 merged into `main` at `26d61af` after all three hosted checks passed.
- BIO-705 / CN-081 shows the recorded game and tie-break map order on the
  scoped bracket page.
  PR #89 merged into `main` at `1cfdc10` after all four hosted checks passed.
- BIO-304 / CN-080 rechecks pinned map pools at round start and configured
  worker execution. Map drift blocks games until the catalogue is repaired.
  PR #88 merged into `main` at `5547f08` after all three hosted checks passed.
- BIO-803 / CN-079 reconciles restored replay files under completed archive
  purge receipts. A disposable PostgreSQL and service-state restore passed.
  PR #87 merged into `main` at `43a178f` after all three hosted checks passed.
- BIO-804 / CN-078 adds the primary-Python Battlecode engine smoke workflow.
  PR #86 merged into `main` at `3c89849` after all three hosted checks passed.
- BIO-804 / CN-077 adds hosted Django and Chromium Playwright checks.
  PR #85 merged into `main` at `874e567` after all three hosted checks passed.
- BIO-804 / CN-076 adds the Python backend unit matrix on GitHub Actions.
  PR #84 merged into `main` at `0ba1ce6` after all four hosted unit runs passed.
- BIO-804 / CN-075 adds a clean frontend build check on GitHub Actions.
  PR #83 merged into `main` at `f18d7c1` after its hosted build passed.
- BIO-611 / CN-074 expands local lifecycle acceptance for email-off notices,
  verified replay archive and unchanged result payloads.
  PR #82 merged into `main` at `a299868`.
- BIO-610 / CN-073 adds scoped tournament audit views to both staff consoles.
  The production build and all 31 browser tests passed.
  PR #81 merged into `main` at `e75d797`.
- BIO-708 / CN-072 improves visibility and keyboard focus in the shared
  console navigation. The production build and 30 browser tests passed.
  PR #80 merged into `main` at `879a04e`.
- BIO-705 / CN-071 adds the structured match log view for recorded attempts.
  The production build and all 29 browser tests passed.
  PR #79 merged into `main` at `0a1e028`.
- BIO-702 / CN-070 adds `/login` for provisioned accounts and opens the
  dashboard after authentication. The build and 28 browser tests passed.
  PR #78 merged into `main` at `7e9cea2`.
- BIO-702 / CN-069 adds the linked participant account settings page
  with the shared inbox email preference. The build and all 28 browser tests passed.
  PR #77 merged into `main` at `dcd6278`.
- BIO-604 / CN-068 adds Admin Operations triage at `/admin`, with attempt
  and alert state, dead jobs and refresh. The build and 27 browser tests passed.
  PR #76 merged into `main` at `449fa64`.
- BIO-707 / CN-067 adds Admin roster and team management links, including
  audited source downloads. The production build and 27 browser tests passed.
  PR #75 merged into `main` at `28dd7c5`.
- BIO-606 / CN-066 adds the shared staff archive panel and replay purge
  receipts. The production build and all 26 Playwright tests passed.
  PR #74 merged into `main` at `c3971ec`.
- BIO-707 / CN-065 adds Admin tournament listing, draft creation, versioned
  settings, direct approval of Admin drafts and manual registration opening.
  PR #73 merged into `main` at `9f83f3c`.
- BIO-502 / CN-064 adds first invitation issuance to the Admin and
  Organizer consoles. The production build and all 24 Playwright tests
  passed. PR #72 merged into main at `8765fbd`.
- BIO-706 / CN-063 adds the Organizer team directory and audited source
  download, completing the local BIO-706 screens. The production build
  and all 23 Playwright tests passed. PR #70 merged at `77ee8da`.
- BIO-706 / CN-062 adds Organizer map and round controls. The production
  build and all 22 Playwright tests passed. PR #69 merged into main at
  `377940d`.
- BIO-706 / CN-061 adds the Organizer roster screen. The production build
  and all 21 Playwright tests passed. PR #68 merged into main at `8271400`.
- BIO-707 / CN-060 adds Admin invitation controls. The production build
  and all 20 Playwright tests passed. PR #67 merged into main at
  `711c289`.
- BIO-707 / CN-059 adds Admin deadline controls. The production build,
  all 19 Playwright tests and all 147 Django tests passed. Backend unit
  mode had 738 passes and 48 expected skips. PR #66 merged into main at
  `8077df2`.
- BIO-707 / CN-058 adds the global audit screen. The production build
  and all 18 Playwright tests passed. PR #65 merged into main at
  `4c19c20`.
- BIO-607 / CN-057 adds the staff announcement screen. The production
  build and all 17 Playwright tests passed. PR #64 merged into main at
  `300b9d7`.
- BIO-706 / CN-056 adds the assigned Organizer tournament lifecycle screens.
  The production build and all 16 Playwright cases passed. PR #63 merged
  into main at `88594e1`.
- BIO-707 / CN-055 adds the Admin approval queue. All 14 Playwright
  tests and the production build passed. PR #62 merged into main at
  `84c6e13`.
- BIO-705 / CN-054 adds scoped bracket, game results and a native replay
  page. The production build, all 12 Playwright and all 147 Django cases
  passed. PR #61 merged into main at `3158801`.
- BIO-704 / CN-053 delivers the participant team and submissions screens.
  The production build, 10 Playwright tests and 145 Django tests passed.
  The announcement API in PR #60 merged into main at `9255e2a`.
- BIO-607 / CN-052 adds staff announcement publishing to the verified roster.
  The dashboard entries, optional email queue, author audit and retry receipt
   commit together. The staff screen followed in CN-057. Other notice
   sources and production delivery remain open. All 145 Django tests and
   101 notification tests passed for CN-052.
- The owner approved PRs #58 and #59. The reconciled branch preserves
  CN-050 and CN-051 and the full 91-row coverage matrix. Queue and replay
  incidents join the Admin audit feed, and `/api/v1/ready/` probes PostgreSQL.
  All 140 Django tests passed on the reconciled branch.
- BIO-601 / CN-047 implements local HTTP tournament lifecycle with current
  staff scope, explicit Organizer creator assignment, version-checked edits
  and approval transitions, and manual registration opening. Approval notices
  and staff UI remain open. The branch keeps 44 of the previously tracked 45
  Jira items open.
- PRs #55–57 merged to main at `4413b90`. Their combined Python changes passed
  all 137 Django tests. The merge preserved CN-047–049, all 91 coverage rows
  and the three task logs.
- On 2026-11-27, PRs #44–54 landed individually on main. The latest
  handoff records the combined verification and 45 remaining Jira items.
- On 2026-11-26, PRs #39–43 integrate the participant
  dashboard and inbox, scoped replay downloads, operator runbook, bracket and
  game reads, and confirmed tournament archive. The owner approved merging all
  five to `main`. See CN-031–035 and the handoff for implementation and checks.
  The owner
  activated all five deferred groups, selected Django/DRF + PostgreSQL and
  React/TypeScript, chose private tournament live viewing, and chose Python
  bundles/curated dependencies before other language compatibility work.
- Implemented locally: React landing/feature console; Django session/CSRF and
  current roster/explicit Organizer scope; real upload/history/download;
  native Python multi-file bundles and pinned helper dependency; private numeric
  live boards through a transport-only engine adapter; version/map/round/failure/
  timing analytics and CSV; PostgreSQL transactional disputes and append-only
  audit/history; read-only Admin operations. No production hosting or complete
  core API/JSON-store migration is claimed. Other languages remain follow-up.
- CN-029 adds shared Django/DRF JSON errors, server-generated request IDs,
  no-store API responses and public GET/HEAD process liveness. Framework and
  application refusals share codes/envelopes; hidden-resource and server-error
  wording is redacted. This is a BIO-404 slice, not complete core API acceptance.
- CN-030 adds the linked participant's notification feed, read/unread and
  email-preference API using the existing service notification store. Explicit
  roster links avoid numeric Django/legacy-recipient ID collisions; staff and
  unlinked recipient provisioning remain open. Offset pagination is interim,
  setters are idempotent, and dashboard notices survive email-off/outage tests.
  Notifications remain JSON-backed. Providers and full BIO-607 stay open.
- CN-031 adds the React `/dashboard` (tournament status, both deadlines and
  recent notices) and `/notifications` (linked participant feed, offset pages,
  read/unread and email preference). Browser coverage uses real sessions and a
  reproducible disposable database/data fixture.
- CN-032–035 add native replay downloads, the interim operations runbook,
  bracket/game history reads and confirmed archive with retryable vault purge.
  Browser replay playback, full results screens and production recovery remain open.
- CN-039 completes BIO-510 for the approved catalogue. Each exact release has
  a recorded SHA-256. Publishing and uploading verify the source, and stored
  bundles keep their original hashes and release pins. The only published
  release is biohelpers 1.0.0.
- CN-040 completes the local BIO-504 upload contract. It verifies the scoped
  captain, accepts exactly one multipart file and passes the current official
  deadline to the shared store/queue flow. Static rejections return actionable
  findings and never change the active bot.
- CN-041 completes BIO-602 for the local Admin API. Deadline extension and
  locked-setting override commit an audit and a notice for the affected roster
  accounts. Maintenance retries pending notices. The scheduler uses the
  current deadline under the tournament store lock before pinning.
- CN-042 completes the BIO-610 read APIs for scoped tournament audit and
  Admin global audit over existing event stores. Verified participants see
  their teams' audit and public tournament events. Admins can filter
  retained deletion audit by tournament ID.
- CN-043 completes the local BIO-509 bundle export. Stable ZIP metadata and
  optional dependency declarations allow a 32-file bundle to be uploaded
  again with its original hash when it has no dependencies.
- CN-044 completes the BIO-501 roster API. Admins and assigned Organizers
  can import bounded CSV/JSON, correct unclaimed entries with a version
  check, and retrieve the roster and exclusion report.
- CN-045 completes BIO-503 team reads. The private roster profile exposes
  verified member slots and captain with current tournament and team scope.
  CN-020 still governs the interim team size and registered-name lock.
- CN-046 completes the BIO-605 match-log API alongside native replay
  downloads. The HTTP view verifies the recorded attempt's structured log
  and returns the CN-007 role projection with allowlisted diagnostic fields.
- On 2026-11-26 the checkout initially had clean `main` at `839cda7` (PR #31),
  while Claude's last session and newest memory described CN-025 / PR #32.
  GitHub confirmed [PR #32](https://github.com/hixam001/battle-it-out/pull/32)
  merged on 2026-11-25 at 09:40:40 Asia/Karachi. Fetched `origin/main` is
  `7322441`, containing Claude's last implementation commit `8c32719`.
  GitHub had no open PRs at the intake check; this memory task has its own branch.
- Claude's last task was **BIO-102**, branch `BIO-102-python-313-315-runs`:
  whole-backend Python verification, `backend/run_tests.py`, and a real
  protocol-violation classification race fix (CN-025).
- The race: a hostile bot sent an out-of-turn frame; the router rejected it,
  but the engine had already logged a result, so classification could accept
  the hostile bot's win. `_router_protocol_violation` / `_runner_fault` now
  charge the sender even after a logged result. Guard limit and match timeout
  retain precedence; an ordinary runner disconnect does not override a result.
- Historical evidence in CN-025: **751 tests** on each of Python 3.12.15,
  3.13.18, 3.14.10, 3.15.2, in unit and real-game modes. The race regression
  ran 20 times each on 3.13 and 3.15, totaling 120 real matches. Unit mode
  skips integration cases; three engine-dependent tests need the project venv.
  These are Claude's recorded results, not a new four-version run by Codex.
- Coverage currently records **57 DONE / 34 PARTIAL / 0 TODO / 0 DEFERRED**
  across **91** requirements. DONE denotes the documented library/tool scope,
  not owner acceptance or an independent security review. Counts and row-level
  gaps live in [REQUIREMENTS_COVERAGE.md](REQUIREMENTS_COVERAGE.md).
- The platform now has a tested **Django/DRF/PostgreSQL feature API and
  React website**, plus the existing execution libraries/JSON stores and service
  commands. No production service/website is deployed. Full core registration,
  account recovery, tournament-management screens and legacy-store migration
  remain open. The local tournament lifecycle API is in CN-047.

## Product and owner agreements

INNOFEST Battle It Out runs participant bots in the **existing Battlecode 2026
engine**. Each submission has UTF-8 entry `bot.py` with top-level `turn()` and
no arguments. The owner now also permits bounded flat Python ZIP bundles with
curated exact-version source dependencies (CN-028); legacy one-file uploads keep
their semantics. No participant package installation, arbitrary custom runtime
or Java bot language is enabled. Additional languages follow compatibility work.
Java remains the existing engine server and its optional private event transport;
no replacement simulation is built.

- Delivery order: execution foundation and automation (epics 00–03), backend
  (04), registration/submissions (05), operations (06), website (07), QA/pilot
  and launch (08). CN-028's explicit owner activation authorizes the new local
  website/feature work while unresolved execution gates remain open; it does not
  count those gates as passed or authorize a production launch.
- Owner/contributor: Hisham Ahmed. A new task gets a Jira-named branch, commit,
  push, and PR to **main**. No co-author/generated-by lines. Do not merge unless
  instructed. Verify the base: PRs #11–#13 once merged into parent branches;
  PR #14 repaired their absence from main.
- HTTPS pushes here need the existing GitHub CLI credential helper; plain
  `git push` cannot prompt for credentials. Use per-command configuration:
  `git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push ...`.
  The configured GitHub SSH identity also pushed a workflow change after the
  HTTPS credential lacked `workflow` scope (PR #192).
  Preserve global Git configuration and never copy credential values into memory.
- Before work, read handoff and memory; after work, update both and retain the
  **whole unimplemented backlog**, not only the latest task's caveats. Report
  Jira ID, changed files, actual tests/results, risks, and decisions.
- Epics are `BIO-EPIC-00..08`; task keys are `BIO-NNN` with epic-based hundreds;
  requirements are `BIO-REQ-01..23`, `SRD-nnn`, and `BIO-NFR-01..12`. Do not reuse
  a key. [JIRA_BREAKDOWN.md](JIRA_BREAKDOWN.md) proposes 52 later tasks
  `BIO-401..410`, `501..510`, `601..613`, `701..711`, `801..808` (CN-028
  adds bundle/dependency/dispute/operations/live/analytics work). No real tracker
  issues were created; reconcile real keys if assigned later.
- Keep confirmed rules, proposed stack choices, delegated interim defaults,
  and unresolved `[DECIDE]` items distinct. Earlier delegation authorized
  reversible engineering choices recorded as change notices, not treating
  every open product decision as approved.
- Agent/skill files are local and ignored. `PRODUCT.md` is shared product
  context; visual direction belongs in a future `DESIGN.md`. Installed
  security-audit guidance is relevant to security work; impeccable is for
  later UI work. Intake did not run a new security audit or design workflow.
- Anything the requirements need that Battlecode does not provide is ours to
  develop. Never equate engine capabilities with a complete competition platform.

## Architecture and working code

The scaffold was vendored from upstream commit `f69e2ab872a0061c9d4a684aa1dd798a0829da85`
into `backend/battlecode26-scaffold/`; there is no nested Git repository. Upstream
updates are manual. Our sibling Python packages use standard-library local
stores with `flock`, atomic replacement, file/directory fsync, and failure on
corruption. An exception in `JsonFileStore.transaction()` discards the write;
raise a refusal after the transaction when its audit/limiter write must survive.

| Component | What exists | Main references |
|---|---|---|
| `match_runner` | Launcher, pinned venvs, engine compatibility entrypoint, per-team guard, bubblewrap sandboxes, host router, seccomp, optional cgroups, failure classification and structured role-filtered logs | `launcher.py`, `runner_entry.py`, `guard.py`, `sandbox.py`, `match_log.py`; CN-001/002/005–008/025 |
| `bot_validator` | Engine-derived import/builtin policy, bounded hostile-file handling, actionable static errors/warnings, policy drift check | `validator.py`, `policy.json`, `generate_policy.py`; CN-004 |
| `submission_check` | Exact checked bytes play both sides against a pinned reference bot; valid/rejected/inconclusive verdict, hash-bound activation | `trial.py`; CN-013 |
| `submission_registry` | Immutable numbered versions, claimed checks, latest-valid activation, history/download with role checks, deadline lock, write-once tournament pins and re-hashing | `registry.py`; CN-016 |
| `match_orchestrator` | Retry/incident/exactly-once results, series, bracket/byes/sequential rounds, immutable engine-map pools, replay vault/access/archive purge | `orchestrator.py`, `tiebreak.py`, `bracket.py`, `maps.py`, `replays.py`; CN-009–012/014/015 |
| `work_queue` | Durable idempotent jobs, leases/heartbeat/takeover, backoff/dead/revive, check/round handlers and separate worker CLI | `jobs.py`, `worker.py`, `handlers.py`, `service.py`; CN-017/023 |
| `tournament_flow` | Upload→queue check, recover missed check jobs, pin→draw, verify pinned files→start/queue round, replay/check housekeeping | `flow.py`; CN-018 |
| `tournaments` | Tournament state/approval, independent deadlines, extensions/overrides, archive/delete record, deadline tick | `tournaments.py`, `scheduler.py`; CN-019/021/023 |
| `registration` | Official CSV/JSON roster, invitation issue/revoke/replace, claim/confirm, limiter, membership-derived participant Actor and registered teams | `registration.py`; CN-020/021 |
| `notifications` | Mandatory dashboard feed, recipient-only reads, email preference/outbox/leases/retry, event adapters and worker/timer hooks | `notifications.py`, `sources.py`; CN-022/023 |
| `services` | Configured notification-enabled worker, roster-aware maintenance with vault/live cleanup, separate email/alert processes through optional adapters; locks, signals, status and systemd template | `runner.py`; CN-027/028 |
| `submission_bundle` | Bounded flat Python ZIPs, native local-module checks, aggregate digests and reviewed exact-release biohelpers source; exact trials/activation/pins/export | `bundle.py`; CN-028/039 |
| `live_view` | Transport-only NetServer adapter, unchanged engine/schema, numeric board snapshots with no raw listener; private HTTP polling and archive cleanup | `transport.py`, `transport/battlecode/server/NetServer.java`; CN-028 |
| `webapp` / `frontend` | Django/DRF/PostgreSQL feature sessions/scope/API, transactional disputes/audit, analytics and Admin reader; React public landing/feature console | Package READMEs, `DESIGN.md`; CN-028 |

The safe application path is: roster claim and verification → membership-derived
Actor → `tournament_flow.upload` → queued two-sided trial → latest-valid version
→ `scheduler.tick(registration=..., notifications=...)` after the submission
deadline → preview playable teams, pin and draw from a verified map pool →
Organizer calls `tournament_flow.start_round` → re-hash pins and queue → worker
plays sequential matches → results/notifications/replays → archive and purge.
Pass the stored deadline from `tournaments.deadline`; never take it from a client.
`tick` never starts rounds. Omitting `registration=` falls back to teams that
uploaded, so production wiring must supply registration. The legacy worker needs
`--notify`; the service worker always enables hooks, and service maintenance
always supplies registration, notifications and the vault. No production
services are deployed.

Service entry point: `backend/.venvs/py3.15/bin/python -m backend.services.runner
--config /absolute/path/services.json ROLE [--once]`, where ROLE is `worker`,
`maintenance`, `emails`, `alerts` or `status`. See [service operations](../backend/services/README.md)
for the exact command, configuration and systemd template. Each role has a
separate process lock; long matches/provider waits do not delay the timer.
`adapter_factory: null` leaves email/alerts pending, without consuming attempts
or acknowledging incidents. Optional trusted adapters supply send/address lookup
and Admin alert handoff. Delivery is at least once; adapters must deduplicate by
notification/incident ID. No provider credentials belong in repository config.
The shared vault paths are `replays/` and `replays.json`; use the same vault for
archive. `email-alerts.json` records successful failed-email alert handoffs.

## Rules and non-obvious lessons to preserve

- Bot crash/time/limit/protocol failure means forfeit, with no rematch. Platform
  failure retries the same map and exact bot versions. Current default is
  **10 total attempts**, then paused + incident + alert callback (interim).
  A controllable new engine seed is absent: match seeds are null and TC-04's
  new-seed condition is **not met**.
- A game decided by the engine's unseeded coin flip counts as tied for our
  series. Normal tie: one map; final tie: all three predefined maps, majority
  of map wins; still tied: one stored `secrets` coin flip, never redrawn.
  Winners advance once. No house bot is placed (CN-168).
- Only the highest valid version becomes active. An invalid or inconclusive
  replacement, or a late older verdict, cannot displace a newer valid one.
  At/after deadline, upload stores nothing. Pending trials delay drawing.
  A team without an active bot is excluded and listed (CN-018 D4, interim).
  Check two playable teams **before** making write-once pins (CN-019 repair).
- Participant source is private; team members, assigned Organizer, and Admin
  may read, with staff reads recorded. Only the captain uploads under the
  current default; staff cannot modify/activate through the registry.
  Library Actor parameters are trusted inputs, not authentication.
- Invitation failures consume nothing. Successful claims lock roster identity;
  only verified memberships count. Codes expire against the live deadline,
  so extension preserves unused codes. Only Admin revokes/replaces codes.
- Archive deletes replay binaries for every role while keeping match/bracket
  history. Unauthorized replay access is 404; an authorized archived replay is
  410. Verify deletion on disk; an API-like Gone result alone proves nothing.
  Preserve the user's existing `scaffold/matches/*.bc26` files during testing.
- Dashboard notifications persist when email is off. Event creation/delivery
  must be repeatable. A failed draw notification leaves the tournament open
  for the next tick; a failed result notification must not replay a game.
- The engine's reduced Python builtins/imports are not host isolation. Bots
  can use `open` and attribute walks; pure Python loops evade engine game-call
  accounting. Guard plus host router deadlines and OS isolation are essential.
  Never trust bot-writable text for winners, team blame, or platform faults.
  CN-007 canonicalizes frames and neutralizes multiline log forgery; CN-008
  enforces turns and host response timeouts; CN-025 closes the result race.
- For changes to timing-sensitive router/classification code, repeat real-game
  regressions 20+ times on at least two Pythons. Equal-length same-second
  mutation edits can reuse stale `.pyc`; invalidate the affected cache before
  judging a surviving mutation. A passing sample is not an independent audit.

## Runtime and verification

`backend/match_runner/versions.lock.json` pins primary Python **3.15**, tested
minors **3.12–3.15**, engine **1.2.6**, RestrictedPython **8.1**, flatbuffers
**24.3.25**, artifact SHA-256, and engine port **27185**. The official engine
1.2.6 Python artifact contains package metadata **1.2.2**; this is not drift.
The engine supports Python 3.12 officially; newer versions use our opcode-table
import workaround and direct runner entrypoint. Observed support is Linux
x86_64 only. Installed venvs were confirmed at the four patch versions above
on 2026-11-26; this does not assert that they are today's upstream releases.

JDK 21+, `uv`, bubblewrap, and unprivileged user namespaces are needed for the
documented match path; cgroups are used when available. TCP_NODELAY/QUICKACK
removed the historical 12–23 minute socket stalls; reference matches were
recorded around three seconds. The engine still uses one fixed port, so trial
and tournament matches share a host lock. Stock `run.py` insists on 3.12 and
the Gradle Python launch can deadlock; use the project launcher.
Current provisional limits live in `backend/match_runner/limits.provisional.json`;
do not replace them or describe them as benchmark-approved without evidence.

```bash
python3 backend/match_runner/launcher.py verify
backend/.venvs/py3.15/bin/python backend/run_tests.py
python3 backend/run_tests.py --matrix
python3 backend/run_tests.py --matrix --integration
backend/.venvs/py3.15/bin/python backend/run_tests.py backend.work_queue
```

`run_tests.py` discovers `backend/*/tests/test_*.py`; plain discovery from the
non-package `backend/` is unsuitable. Matrix mode finds interpreters through
`uv`; engine-dependent tests need matching project venvs to avoid skips.
Real matches must run sequentially. Keep test artifacts in temporary paths.

Codex intake verification on 2026-11-26: launcher `verify` passed; on project
Python 3.15.2, **751 tests discovered, 706 passed, 45 skipped**, in 10.853 seconds.
The initial restricted run hit denied socket creation and bubblewrap networking;
the successful rerun used the same command outside Codex's restricted sandbox.
Those environment failures were not product regressions. The real-game
four-version matrix was not repeated for this documentation/memory task.

BIO-409 verification on 2026-11-26: 18 new service tests, 17 unit cases passing
on Python 3.12.15, 3.13.18, 3.14.10 and 3.15.2; all 18 pass with the real-engine
subprocess lifecycle on project Python 3.15.2 (37.336 seconds). Full backend
unit mode: **769 discovered, 723 passed, 46 skipped**. A temporary local-path
copy of the systemd template passes `systemd-analyze verify`; no unit was
installed or started. Restricted uv discovery and systemd verification needed
an unrestricted rerun. Real games/full backend checks ran outside the restricted
sandbox. No real email/Admin provider, production restart drill or new
four-version whole-backend integration matrix was run. Test state/replays stayed
in temporary directories; existing user replays were preserved.

## Complete remaining backlog

This list reconciles Claude's `project-unimplemented-backlog.md` after CN-025
with current code and the coverage matrix. The local Jira table has 59 keys,
including 37 implemented scopes and 22 open items. CN-185, CN-186, CN-188,
CN-198, CN-199, CN-200, CN-201, CN-205, CN-208, CN-209 and CN-210 complete local
BIO-611, BIO-410, BIO-506, BIO-407, BIO-702, BIO-705, BIO-805, BIO-708,
BIO-710, BIO-803 and BIO-612 acceptance. The approved runtime is CPython 3.15.2 on
Linux x86_64 (CN-154). CN-203 supplies a local VM build and engine
provisioning. Target runtime deployment remains BIO-804 work.

1. **Backend foundation (epic 04):** full schema/migrations and replacement
   of legacy JSON stores; global idempotency/concurrency, remaining core routes and dependency readiness/production health monitoring;
   verification and reset email delivery and the remaining account lifecycle
   (registration CN-141, deletion CN-146, the role screen CN-161, password
   reset CN-172, signed-in password change CN-219 and suspension CN-221 exist); unified permanent audit
   and production private file delivery. Django/DRF, PostgreSQL and React/TS are
   approved; hosting/email/object storage and other production choices are not.
   The feature session/scope adapter, operator roster linking, explicit Organizer
   assignments and feature audit tables now exist. CN-096 adds the read-only
   own-account profile. CN-029 supplies shared HTTP
   errors/request IDs and process liveness. CN-124 uses the shared redacted
   503 envelope for PostgreSQL operational failures in API views. CN-126
   migrates tournament state, idempotency and deadline notice receipts.
   CN-127 migrates roster, invitations, memberships and claim-attempt state.
   CN-130 migrates submission metadata and retains private source files.
   CN-132 brings the eight migrated stores together with PostgreSQL match,
   bracket and series state. CN-137 uses repeatable-read transactions
   for snapshots of the configured PostgreSQL record stores. Production
   cutover and full relational normalization remain open. CN-178 exercises the
   existing library contracts with all eight PostgreSQL adapters in web CI.
   CN-026's local role and assignment acceptance is verified (CN-186).
   Independent review remains. CN-141 adds public roster registration and token
   verification with an optional sender hook, CN-172 password reset and
   CN-184 verification-link resend;
   provider delivery remains. CN-215 adds an operator command for abandoned
   sign-ups; its schedule and the owner's review of its rule remain. CN-051 adds a PostgreSQL readiness probe with
   verified unavailable/recovery behavior. Worker and deployment monitoring
   remain open. CN-086 verifies model table visibility on the configured
   connection. CN-094 verifies the active append-only history guards on
   the same connection. CN-128 checks enabled PostgreSQL service stores and
   required initialization without taking a writer lock. CN-139 requires
   current Organizer assignments across the shared tournament and roster
   libraries and checks current scope before draft creation retries.
   CN-212 reads all Organizer directory and assignment pages before
   an Admin changes a grant, and it refuses mixed assignment revisions.
   CN-042 reads current-role scoped audit across the existing stores.
   CN-194 migrates PostgreSQL tournament audit entries to append-only rows.
   CN-195 applies the same protection to registration, submission and
   notification history. CN-196 keeps committed series history in protected
   rows after operational purge. CN-197 protects match, queue and replay
   incident actions and keeps their private diagnostics in operational state.
   CN-198 protects submission-file incidents as well. Target-host recovery
   and production rollout remain open.
   CN-048 and CN-050 add official series history and
   Admin-only match, queue and replay incidents to the existing feeds.
   Local purge retention is verified and target-host recovery evidence remains open.
   CN-085 streams scope-checked source and ZIP attachments. Private object
   storage URLs and retention remain pending.
2. **Service operation:** deploy/supervise the CN-027/028 worker, maintenance,
   email, alert and web processes; approve/implement real email/Admin adapters;
   target-host restart/outage drills and production database/configuration/TLS.
   CN-203 packages the worker VM with its source revision and image digest.
   A target image and its deployed runtime configuration remain open. The
   systemd template is syntax-checked and its settings are exercised by
   the local restart rehearsal. One match at a time per host is the launch
   position (CN-169); the retry cap is approved (DEC-05). CN-214 renews the match
   lease during a game, so a lost worker is replaced in about two minutes. CN-138 uses Admin-only manual recovery.
   Live adapter compilation needs the pinned JAR/JDK;
   operational failed-email alert receipt retention still needs policy. CN-121
   adds optional PostgreSQL receipt storage and an idempotent import.
   CN-083 exercises replacement across both expired leases with fixture games.
   CN-135 verifies the same worker-loss case with PostgreSQL queue and match
   records, including stale delivery and preserved pinned inputs.
   CN-123 adds PostgreSQL queue persistence, legacy import and lease recovery.
   CN-092 verifies two queued tournaments on one real worker and isolated archive.
   CN-116 stops that worker during a real game and drains before replacement.
   CN-211 kills a worker during a native game under local systemd, verifies
   engine cleanup, automatic restart and both PostgreSQL leases, and checks
   one official result and notice per team after redelivery.
   CN-097 adds local preflight for the configured runtime, trial map and sandbox.
   CN-136 reuses the web's read-only PostgreSQL probes for configured
   worker dependencies.
   CN-098 builds compatible live transport classes when the local compiler
   is newer than JDK 21.
   CN-100 uses the same preflight on the locked hosted engine test matrix.
   CN-109 verifies the published Java engine artifact digest in the launcher,
   transport compilation and configured worker startup. CN-113 pins exact
   CPython patches for the hosted backend checks. CN-133 rehearses the
   native worker drain, restart and archive with all PostgreSQL adapters
   enabled in routine CI.
3. **Execution gates:** realistic target-hardware limits benchmark (DEC-04),
   independent sandbox/security review and target-host acceptance of TC-05.
   The SR-07 default stands and the TC-04 seed retry is waived (CN-154). The local native worker path, scoped
   result publication and durable coin-flip audit pass (CN-185). The round-start route and
   configured worker re-verify pinned map pools (CN-080). The shared catalogue reader
   reports damage as a failed preflight check (CN-104). Custom-map safety,
   suitability and production persistence remain.
   Other OSes, 3.16 and free-threaded builds remain open. CN-090 adds
   on-demand full hosted integration on the locked Ubuntu/Python matrix.
   CN-087 supplies a local control command and verified usage report.
   Representative bots, maps and an approved target worker remain needed.
4. **Registration/submissions:** invitation and verification-link delivery
   (endpoints added in CN-141, screens in CN-142) and remaining registration API
   contracts. CN-231 imports the form response sheet for manual mail merge and
   makes email verification optional. Still open there: a real run with the
   event's own form, removing withdrawn people, and automatic invitation email. Locked entries, team size and names, file retention, upload caps
   and automatic activation are settled (CN-154/169). HTTP
   upload/history/source/bundle delivery and queued checks now exist and use the
   official stored deadline/current roster Actor. CN-044 adds scoped staff
   roster reads, import, correction and exclusions. CN-061 adds the Organizer
   roster screen. CN-045 adds team profiles.
   CN-049 adds staff invitation code metadata and issue/revoke/replace endpoints.
   CN-060 adds Admin console listing, revocation and replacement. CN-064
   adds first issuance for selected eligible roster entries.
   Plaintext codes appear only in successful issuance or replacement responses.
   BIO-504 defines multipart,
   size and actionable static-error responses. Interim caps are 256 KiB and
   500 versions/team; the 32-file bundle ceiling is verified on export and
   re-upload (BIO-509). Native flat modules and
   curated biohelpers 1.0.0 are supported with exact release/digest verification
   (BIO-510). The full HTTP tournament uses both upload formats and checks
   worker activation, pins and current-scope bundle reads (CN-188). More
   packages require source and module collision review and pins,
   additional languages follow compatibility work, and arbitrary participant
   installs/custom runtimes remain unapproved.
5. **Tournament operations and deletion:** remaining management screens;
   raw engine point display depends on engine support; a deployed account deletion schedule; staff
   account deletion; and target-host backup rotation after permanent
   tournament deletion (built in CN-158/159). CN-209 supplies local backup
   rotation and reapplication of account deletions. Archived team
   delete/restore (CN-145), participant
   account deletion including captains without a successor (CN-146/155)
   exist. Feature match disputes now support private comments/staff
   review/version/idempotency and immutable history. Appeals and result
   correction are post-launch work (CN-169). CN-089 adds current-scope
   dashboard notices for new filings and team review updates. CN-210
   forwards staff status changes to the participant outbox. The Admin operations reader
   includes attempt and alert details and dead jobs (CN-068), plus queue and
   delivery counts (CN-099). CN-138 adds confirmed recovery for official
   paused matches and eligible dead jobs, with the reason in Admin audit.
   CN-185 verifies the full local lifecycle with all eight PostgreSQL
   service adapters, including a deadline extension with email off, publication
   before maintenance, archive and confirmed deletion. Target-host operation
   remains open. CN-034 delivers
   current-scope bracket and game result reads, including archived history. CN-035 adds confirmed archive for current
   Admins and assigned Organizers. CN-054 adds bracket, game details and
   recorded tie resolution in the console. CN-081 shows the stored main and
   tie-break map lists on the scoped bracket page. CN-038 delivers staff map-pool selection,
   bracket draw and sequential round-start actions. CN-047 adds draft creation,
   detail, edit, submit, approve, reject and open registration over HTTP.
   CN-055 adds the Admin approval queue. CN-056 adds the Organizer list,
   draft creation/edit, approval workflow and manual registration opening.
   CN-058 adds the paginated global audit screen for Admins. CN-073 adds
   the tournament audit screen for Admins and assigned Organizers. CN-059 adds
   the Admin extension and emergency override forms with notice receipts.
   CN-062 adds the Organizer map selection, draw and round-start console.
   CN-065 adds Admin tournament listing, draft creation, settings and
   registration opening. CN-066 adds confirmed staff archive, vault purge
   receipts and a link to retained results. CN-067 adds Admin roster import
   and team review with audited source downloads. CN-074 verifies that
   archived replay URLs return `410` and official results stay identical.
   CN-088 adds Organizer dashboard approval and rejection notices.
6. **Notifications:** production PostgreSQL rollout, providers and deployment,
   owner wording review, expiry alerts and the target-host outage drill. Verification
   and recovery are mandatory account emails with independent sender hooks
   (CN-154/172/184).
   Check/round/draw adapters and failed-email alert retry hooks already exist.
   CN-030 supplies linked-participant feed/read/preferences HTTP endpoints with
   current explicit links and the shared service store. CN-031 implements the
   linked-participant inbox and deadline/notice dashboard. CN-041 delivers
   extension and override notices with affected accounts counted. CN-052 adds
   scoped announcement publishing to the verified roster. CN-057 adds
   staff authoring and receipt counts in the console. CN-069 adds the linked participant
   account settings route for the same email preference. CN-088 adds a
   read-only dashboard feed for the current creating Organizer. CN-089 adds
   current tournament and team dispute notices from committed events.
   CN-122 stores inbox, preference, delivery, audit and announcement records
   in PostgreSQL with a repeatable legacy import. CN-110
   checks email preference at handoff and settles only the active attempt.
   CN-190 rehearses local provider backoff and recovery, durable Admin alerts
   and both participant dashboard receipts through the outage.
   CN-191 delivers a durable notice for each qualification draw outcome,
   following each verified participant's email preference.
   CN-192 collects scoped dispute filings and the creating Organizer's
   review decisions in one read-only staff inbox. It reads committed entries
   and omits deleted tournaments and revoked assignments.
   CN-210 uses the same participant preference and provider outbox for
   generic dispute status updates. Its retry command rechecks team scope.
7. **Replays/logs/privacy:** object storage,
   short-lived URLs, deployed purge schedule,
   backups/restore, the indicator-text disclosure option (reviewed, CN-156), durable log retention and
   complete end-to-end privacy verification (CN-217 sweeps every GET
   route per account; production storage and logs remain). CN-177 hardens Django service logs
   and new email delivery error records; CN-216 does the same for alert
   failures and reduces older email error text. CN-201 adds 90-day retention to the
   reviewable systemd units in a dedicated journal. Target-host adoption,
   proxy and separately hosted web process logs, and standalone worker
   artifacts remain open.
   CN-181 expires recorded match-attempt logs after 90 days in the API and
   scheduled maintenance. CN-189 applies 90 days to worker trial logs,
   measured from their last modification. Private live numeric boards now
   omit arbitrary text, check current scope per poll and are denied/purged after
   archive. Production deployment, reconnect and load evidence remain.
   CN-193 shows rat and cat traps on the
   board and in the text inspector. CN-207 adds robot facing to both live
   and recorded boards. CN-208 animates adjacent live moves and respects
   reduced motion. CN-107 reports live king and cheese reserve values separately.
   CN-108 uses the server clock for stale frame detection. CN-115 shows
   engine-map cheese mines on the canvas and in the text snapshot. CN-117
   drops damaged frames or rows while preserving the scoped match feed.
   CN-095 serializes browser polls and clears the board on
   failure, with timeout and retry for a stalled read. CN-206 suspends
   hidden-tab polling, clears private views and checks access on return.
   CN-032 adds current-scope native replay downloads from the
   private vault. CN-046 exposes verified role-scoped structured attempt logs,
   and CN-071 adds the match log screen with attempt selection.
   CN-054 adds the replay availability and download screen. CN-091 adds
   scoped navigation from existing result notices to the recorded game.
   CN-131 migrates replay metadata and archive/purge markers.
   CN-129 verifies two staged copies cannot replace the first committed
   replay. CN-079 covers stale archived files in a disposable restore.
   CN-209 expires backups at 30 days and rehearses post-restore deletion
   using an append-only audit record. Scheduling on the target host and
   measuring the approved recovery objectives remain open.
   CN-102 verifies log access and pinned source parity at a restored root.
   CN-106 verifies restored replay collection from saved worker output.
   CN-114 verifies both staging backup artifacts before restoration. CN-125
   verifies a restored queue, notification state and alert receipts against
   the original Operations response and file-backed brackets. CN-134 repeats
   the rehearsal with all eight PostgreSQL stores and verifies private
   source, replay and attempt log access after restoring.
   CN-084 covers continued maintenance through a concurrent archive. CN-105
   verifies archive purge while the map catalogue is unavailable.
   CN-182 includes official worker replay copies in archive and restoration
   sweeps. CN-200 plays numeric boards from the native replay, with scope
   rechecks while open and the native download available to authorized
   users. Production retention of other worker-side artifacts remains open.
8. **Website and launch:** remaining account screens,
   remaining Admin mutation screens. Public landing and the private
   live/analytics/submission/dispute/operations console now exist. CN-053 adds
   direct team and submission routes, bracket standing and validation details.
   CN-063 adds the equivalent assigned Organizer team and source view.
   CN-070 adds the public sign-in address for provisioned accounts.
   CN-072 adds current-section visibility and keyboard focus coverage.
   CN-101 adds an on-demand live board text snapshot with stable robot rows.
   CN-112 adds keyboard inspection of terrain and occupants at a coordinate.
   CN-103 adds browser checks for staff deadline entry across a clock change.
   CN-119 fixes automated contrast, target size and incident table focus.
   CN-148 adds automated checks of the account, team and assignment screens.
   CN-187 verifies keyboard access to audit event details with long identifiers.
   CN-204 keeps inbox paging, refresh and preference controls in the keyboard
   sequence while updating. CN-205 verifies the scripted role walkthrough
   and captures a local Orca run. Full accessibility acceptance remains open.
   Branding,
   formal accessibility remains. CN-218 lists board changes between two
   snapshots; a round-by-round event account is not built. CN-205 documents
   the local FLOW-01–08 walkthrough. Production capacity, outages,
   concurrency and multiple-host tests,
   target-host backups/recovery, deployment/TLS, supported OS matrix,
   runbook adoption/sign-off, pilot and go-live approval remain open. CN-033
   supplies an interim runbook and console guide with disposable restore and
   web signing-key rehearsal. CN-075–077 add CI for the frontend build,
   backend unit matrix, Django and browser tests. CN-078/082 add real-engine
   replay smoke on all locked Python families. CN-118 includes private live
   boards in the routine engine checks and rejects skips. CN-090 adds on-demand full
   engine integration for those families. No release dates before the
   benchmark.
9. **Owner/legal and follow-up scope:** written Battlecode Java-engine license
   clarification, copyright holder, participant terms and network source offer;
   reconcile proposed Jira numbering/create real issues; decide client pin
   update separately. All five former deferred requirement groups are active
   PARTIAL work. Additional languages explicitly follow engine compatibility;
   further dependencies, custom runtime policy, richer analytics (the CSV holds
   only the team table; CN-213) and dispute
   outcome/appeal policies need separate work/decisions. Hosting is not approved.

10. **Security (`docs/security/`, CN-229/230):** SEC-016 and SEC-019 open; the
    engine-crash part of SEC-022 kept by CN-154; SEC-004 needs a firewall;
    blocking manual actions M-01 to M-06 and M-13; M-07, M-09 to M-12; every
    staff account needs an authenticator before the event; owner decisions
    D-01, D-03, D-04, D-06 and confirming the 600-second thinking budget; a
    human sandbox test; dependency and secret scanning in CI.
11. **Seen during the audit, not security:** the engine's `set_indicator_dot`
    and `set_indicator_line` bindings send parameters the engine rejects; one
    keyboard-walk browser test fails on participant submissions at 390px
    (`A. Download v1` covered or off screen) on the development machine, also on
    untouched `main`; CI passes.

**Security and SEO phase (CN-232):** open is BIO-810 (fixes for SEC-023 to SEC-035,
SEC-016, SEC-019, the rest of SEC-022; the audit left eight units unhunted, see
`docs/security/SECOND_AUDIT.md`). Waiting on the owner: a domain name, event facts and artwork, and a
server.

## Decision register and next work

On 2026-12-01 the owner approved every recommended decision (CN-154). What it
asked to build is built: captainless deletion (DEC-07), permanent tournament
deletion (CN-150 D1–D4), CN-026 role administration with one role per account,
a replay text review and automated WCAG 2.2 AA checks. Manual accessibility
review remains. CN-176 exposes the engine's decision reason and CN-179 retains
its final robot and cheese reserve counts. Raw engine point totals depend on
upstream support. CN-177 completed the focused source review of service logging.
CN-178 adds library suites on PostgreSQL stores (BIO-403). CN-181 implements
the application side of the approved 90-day retention for match-attempt logs.
CN-175 completes paging in the main list APIs. CN-212 applies it throughout
the Admin Organizer assignment screen. CN-168 closes house bots. CN-169 takes the
remaining decisions on the assistant's recommendation, now built: the
qualification draw (CN-173), the source code link (CN-171), password reset
with verification of pending claims (CN-172), verification resend (CN-184)
and local backup retention (CN-209). Still waiting on the owner: hosting,
email and storage providers, the benchmark, an
outside reviewer, the legal items, branding and launch approvals.

The owner will handle the Supabase migration and email integration later.
Prioritize finishing local backlog items that can use the current stack.
The owner selected **React/TypeScript + Django/DRF + PostgreSQL** for the
activated features (CN-028). DEC-11 / BIO-401 is **partially decided**: hosting,
email, object storage, replacement of legacy persistence and remaining production
choices are open; Celery/Redis/S3 were not silently approved. Native Django
sessions and scoped operator provisioning are reversible initial implementation
choices, not final global role/recovery policy.

BIO-REQ-19–23 are all active PARTIAL requirements. The first language expansion
is native flat Python bundles and pinned curated source; other languages come
after compatibility work. DEC-09 is resolved for **private** tournament viewing,
not public spectators. The owner request authorizes this local web work while
execution gates remain open. Next work is the retained execution gates, complete
core backend/database/account flows, remaining screens and production decisions.
DEC-07 and the role policy are settled and built (CN-155/157). BIO-409
production deployment, real providers/channels and target image adoption remain open.

CN-026 proposes Admin-only global user/role/access administration, a scoped
assignment list for Organizers, current authorization on requests/idempotent
responses and mutation commit, separate user/tournament access revisions,
atomic access/audit writes, and concurrent last-active-Admin protection.
Organizer creation would record an explicit assignment; revocation would
remove creator access and role restoration would not revive old assignments.
CN-139 implements current creator scope in the shared libraries. CN-140
implements Admin assignment administration and tournament access revisions.
The assignment console screen was added in CN-147. CN-157 adds role
administration, the removal cascade and last-Admin protection; CN-158 revokes
assignments on permanent deletion and CN-161 adds the account screen.

BIO-406 documentation verification on 2026-11-26: JSON examples, local links,
unique method/path pairs (seven new routes), 14 unique planned TC-07 cases,
all 91 unchanged requirement statuses, preserved nine-category backlog,
whitespace and added-line credential scan. Backend tests and real games were
not rerun for this docs-only change. No HTTP permission result is claimed.

| Decision | Current position |
|---|---|
| DEC-01, DEC-02 | Approved (CN-154): per-participant codes and captain-only uploads |
| DEC-03 | Approved (CN-154): Python 3.15.2 on Linux x86_64 |
| DEC-04 | Global limits provisional, not benchmark-approved; the trial map, trial count and upload cap are approved (CN-154) |
| DEC-05 | Approved (CN-154): 10 total attempts; Admin-only resume (CN-138) |
| DEC-06, DEC-14 | No house bot is placed (CN-168). Qualification draw decided (CN-169) and built (CN-173) |
| DEC-07 | Approved (CN-154): no successor leaves the team captainless or inactive |
| DEC-08 | Approved (CN-154): no separate configuration-freeze deadline |
| DEC-09 | Owner approved private viewing for signed-in tournament members, assigned Organizers and Admins (CN-028); public spectators not approved |
| DEC-10, DEC-11 | Engine-native replays first (CN-154). App stack and object-storage direction approved; providers and hosting open |
| DEC-12, DEC-13 | CN-169: current team policy kept; participant password reset and verification resend built (CN-172/184); retention values recorded; no appeals or result correction at launch |

Recorded defaults awaiting owner review include CN-005 D1/D2, CN-013 D1/D2,
CN-018 D4, CN-019 D1–D7, CN-020 D1/D2/D4/D5/D6, CN-021 D1/D3,
CN-022 D2/D3/D5, CN-023 D2/D3/D4/D6, CN-024 D1/D4. CN-008's
protocol/deadline rules were explicitly retained by the owner; numeric slack
still needs benchmarking. The project license and engine-derived bot policy
were decided in CN-003/004; they are not fresh open decisions. Separately,
CN-026 D1–D3 are proposed access-control policies awaiting review, and D4
records unresolved role/provisioning decisions; none is an implemented default.

## Source map and stale-context corrections

| Source | Use |
|---|---|
| [PRD.md](PRD.md), [SRD.md](SRD.md) | Product rules and numbered requirements; read their change-notice headers |
| [CHANGE_NOTICES.md](CHANGE_NOTICES.md) | CN-001–036 decisions, corrections, defaults, proposals and test evidence |
| [CHANGE_NOTICES.md](CHANGE_NOTICES.md) | Numbered decisions, corrections, defaults, proposals and test evidence |
| [API_CONTRACT.md](API_CONTRACT.md), [DATA_MODEL.md](DATA_MODEL.md) | Proposed API, entities, constraints, state/access/retention matrices |
| [APP_FLOW.md](APP_FLOW.md), [../PRODUCT.md](../PRODUCT.md) | User journeys, route inventory, product context; planned screens |
| [ARCHITECTURE.md](ARCHITECTURE.md), [TECHNICAL_DOCUMENTATION.md](TECHNICAL_DOCUMENTATION.md) | Design boundaries, runner/worker mechanics, commands and troubleshooting |
| [PROJECT_PLAN.md](PROJECT_PLAN.md), [JIRA_BREAKDOWN.md](JIRA_BREAKDOWN.md), [REQUIREMENTS_COVERAGE.md](REQUIREMENTS_COVERAGE.md) | Roadmap, dependencies and evidence-based completion |
| [TEST_PLAN.md](TEST_PLAN.md), [SECURITY_REVIEW.md](SECURITY_REVIEW.md), [BOT_POLICY.md](BOT_POLICY.md) | Acceptance gates, self-review residuals, actual bot contract |
| [USER_GUIDE.md](USER_GUIDE.md), [ADMIN_GUIDE.md](ADMIN_GUIDE.md), [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) | Current feature console, planned Admin flows and interim service runbook (CN-033) |
| [LICENSING.md](LICENSING.md), [../THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md), [../LICENSE](../LICENSE) | AGPL-3.0-only project and open component/launch obligations |
| [../handoff.md](../handoff.md), [../CHANGELOG.md](../CHANGELOG.md), package READMEs and source | Task history and actual implementation; older narrative can be stale |

Intake sources also included Claude's project-specific
`~/.claude/projects/-home-hixam-Downloads-Innofest-battle-it-out/memory/`
index and workflow/document/component/backlog notes, plus project session
history, especially final session `ac7da701-ce0d-48ab-aad4-a3e4098ce007.jsonl`.
Only curated project facts are retained here; raw transcripts and credential
material were not imported. Claude's original files were left unchanged.

Do not repeat these stale statements from older sections/notes: Python 3.13
and 3.15 were never tested; no queue/registration/notification code exists;
Jira breakdown is undone; only a placeholder test exists; PR #32 is still
open; project license/import policy is undecided. The 2026-11-05 snapshot in
handoff §3 is historical. Several coverage gap descriptions lag later wiring;
retain their current status counts while consulting code and CN-018–025 for
the exact remaining gap. CN-027 adds interim service commands without closing any
requirement status. No implementation requirement changed during intake
or the BIO-406 documentation slice. The user/role/Organizer-assignment contract
is no longer absent; it is proposed in API_CONTRACT §2.1–2.3, not implemented.


## CN-028 continuation evidence

On project Python 3.15.2, full backend unit mode discovered 779 tests: 731 passed,
48 integration cases skipped. The complete real-engine suite then passed **all
779** in 332.531 seconds. Targeted native bundle/live/service integration passed
28 tests; the service archive assertion was separately checked with all 18
service tests, including deletion of retained live-board JSON. Additive bundle/
validator unit checks passed on 3.12.15/3.13.18/3.14.10 (22 discovered, 19 passed,
3 expected skips per interpreter). This is current evidence, not Claude's CN-025
four-version whole-backend integration result.

The PostgreSQL feature suite covers 20 HTTP/CSRF/privacy/transaction/history/
provisioning cases on Django 6.1.3/DRF 3.18.3/psycopg 3.3.9. React/TypeScript
production build passes and three desktop/mobile Playwright flows pass using
labeled disposable local fixtures. A stalled browser installer was repaired by
extracting its already-downloaded archive under /tmp; no production browser,
account or competition was touched. Source/runtime state remains separated.
No external Site/provider/channel was created/published/contacted. Temporary
PostgreSQL, previews and output are task-owned; existing user replays remain.

Two bounded read-only research agents inspected engine streaming/native modules
under the Sites skill's research-delegation guidance. They made no code changes
or independent security audit. No public skill/index/graph update was needed.

## CN-029 continuation evidence

BIO-404 implements one JSON error envelope across Django/DRF exceptions,
direct responses, CSRF, method refusals and unknown routes; fresh server-owned
request IDs on all API responses; private/no-store responses; and public
GET/HEAD `/api/v1/health/` process liveness without PostgreSQL/legacy-store/engine
access. Status/retry/method headers survive normalization. Hidden resources use
generic `404` wording; server failures are redacted even in debug mode and still
reach Django exception logging. Ordinary unexpected `ValueError` is now a `500`,
rather than a client-validation error. Login explicitly requires JSON (`415`).

Current verification on project Python 3.15.2: 23 PostgreSQL feature tests plus
17 HTTP-boundary tests pass, including real session CSRF and stored conflict
replays with fresh request IDs. Django system checks and migration drift checks
pass; no schema migration is needed. The standalone boundary suite also passes
with database access forbidden. Full backend unit mode: 779 discovered,
731 passed / 48 integration cases skipped, 11.470 seconds. No new real-engine,
browser or four-version run is claimed; CN-025/028 remain historical evidence.
Disposable private PostgreSQL clusters use Unix sockets under `/tmp` and are
stopped after checks. Existing data/replays are preserved.

Use explicit Django test labels `backend.webapp.tests backend.webapp.tests_http
backend.webapp.tests_notifications` (the last module was added in CN-030):
directory discovery loses package context in this namespace layout. The separate
`backend/run_tests.py` runner covers execution-library suites, not web modules.
An initial broad-label test attempt failed discovery; explicit labels pass.
An initial module filename shadowed Python's `http` package under manage.py;
the corrected `api_errors.py` avoids the collision.

BIO-404 still needs pagination, global idempotency/concurrency, missing core
routes and dependency/production readiness. Liveness is not database or worker
readiness. Existing Django exception-log access/retention needs operational
review. Requirement counts remain 17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED;
all nine complete backlog categories above remain. No new product/provider/
hosting approval or public skill/derived graph/index change is made.

## CN-030 continuation evidence

BIO-607 exposes GET `/api/v1/notifications/`, PATCH
`/api/v1/notifications/{id}/` and GET/PATCH
`/api/v1/me/notification-preferences/`. Only the explicit operator-linked
participant roster recipient is used; Django numeric IDs, client fields and
staff scope never select an inbox. Anonymous requests are `401`; unlinked/staff
accounts are `403`; another recipient's notice and a missing one are identical
`404`, including within the same team. Links are read on each request. Personal
historical notices remain readable independently of current tournament scope.

The shared notification library supplies bounded offset pages, counts and
filters; equal-time ordering uses ID. Unknown/repeated/invalid query fields are
refused. The offset choice is interim; new notices may shift pages. JSON-only
PATCH with session CSRF sets absolute read/preference state, preserving read
timestamps and avoiding duplicate preference audit on retries. Preference
conflicts roll back state. Workers use the same `notifications.json`; disabling
email skips queued deliveries without dropping dashboard notices. Provider
errors, recipient IDs and internal event/delivery metadata stay out of HTTP.

Current project Python 3.15.2 verification: **57 web tests pass** (23 existing
PostgreSQL feature, 17 HTTP boundary and 17 notification cases), 5.228 seconds.
System and migration-drift checks pass with no new migration. Full backend unit
mode: **779 discovered, 731 passed / 48 skipped**, 11.576 seconds. Real sessions,
CSRF, deactivation, same-team privacy, numeric-ID collision, pagination,
idempotent setters, rollback and fresh worker runtime/email-off/injected-outage
are covered. Disposable private PostgreSQL clusters under `/tmp` are stopped
after checks; no real provider, browser, engine game or four-version matrix was
run for this adapter slice. Existing data/replays are preserved.

Next independent candidates are the recipient notification UI (BIO-703) or a
bounded core schema/store-migration slice. Staff recipient/account lifecycle,
announcements/automatic event calls, real providers/hosting, global pagination,
full PostgreSQL migration and every retained execution gate remain open. All
91 statuses stay **17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED**; all nine complete
backlog categories above remain. No public skill or generated graph/index update
is needed; repository Markdown is the durable memory destination.

## CN-031 continuation evidence

BIO-703 adds direct dashboard/inbox links and addressable existing console
sections. The dashboard shows the selected tournament's status, registration and
submission deadlines with local timezone and three scoped personal notices.
The inbox is independent of current tournament membership, uses 20-item offset
pages with an unread filter and refresh, and updates read state and email through
the existing CSRF/session client. Email remains optional and dashboard notices
stay enabled. Servers serving the built React app need a fallback for the two
new paths and same-origin forwarding for the API. No hosted deployment occurred.

TypeScript and Vite production build passed. All five Playwright tests passed
in 10 seconds with real Django sessions and disposable PostgreSQL and legacy
state. The seed script reuses the existing fixture and requires a new local
`bio_qa_*` database and state path. No new engine/backend matrix, production
provider or formal accessibility test ran. All nine backlog categories and the
91 requirement statuses remain. An independent candidate is private replay
download against the existing vault (BIO-605), with browser playback still
dependent on DEC-10.

## CN-032 continuation evidence

BIO-605 private native replay delivery was started from merged `origin/main` at
`22ec3dc` on `BIO-605-private-replay-download` while BIO-703 was open to main.
It uses server-derived membership/Organizer scope for a vault lookup, current
tournament lifecycle checks and a verified file descriptor. Existing callers of
`fetch_replay` still get a verified handle. The live list adds the latest game
match ID alongside the series ID. Binary responses are private attachments;
hidden/deleted/missing replays share `404`, visible archived replays return
`410`, and a missing or damaged indexed file returns `503` and records an
incident. The vault rechecks archive status after verifying the file.

All 66 Django tests passed in 6.314 s with disposable PostgreSQL, including
nine new replay cases. System and migration-drift checks passed. Backend unit
mode found 779 tests, 731 passed and 48 skipped. All 39 targeted replay
integration cases passed in 18.735 s, including collection, verified fetch,
on-disk purge and retained history for an engine-native replay. Temporary test
outputs preserved existing user replays.

Post-archive requests receive no replay. An already-admitted stream may finish,
and production cleanup of worker output copies remains open. Native file
contents include whatever the engine records; indicator-text policy, the
browser player, log delivery, object storage and recovery remain open. All 91
requirement statuses and nine backlog categories remain. Independent follow-up:
BIO-805 operator runbooks for the interim services.

## CN-033 continuation evidence

BIO-805 starts at merged `origin/main` `22ec3dc` on
`BIO-805-interim-operator-runbooks`. [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md)
covers current health and status commands, incident triage, deadline/purge
escalation and isolated backup, recovery and key rotation. The current
Admin/participant/Organizer guides reflect the merged feature console from
that base. Resume, revive and deadline mutation are still trusted library
operations with role/HTTP workflow follow-up. No new operations policy is set.

A disposable PostgreSQL/file fixture verified backup checksums and restore,
current account scope, byte-identical source and digest, match/dispute
references, preferences and retained/archived replay state. An old web session
failed after a disposable signing-key change and fresh CSRF login passed.
Service integration all 18 passed in 33.445 s (real games and archive);
34 work-queue and 53 tournament tests passed. Production time/capacity claims,
provider/target-host outage drills, recovery objectives and runbook sign-off
remain pending. All 91 requirement statuses and all nine backlog categories
remain. Independent next work can expose the existing bracket state to scoped
HTTP reads (BIO-603).

## CN-034 continuation evidence

BIO-603 started from `22ec3dc` on `BIO-603-bracket-result-api` while three
other task PRs were open to main. Current session scope gates
`GET /api/v1/tournaments/{id}/bracket/` and `GET /api/v1/matches/{match_id}/`.
The bracket uses the scheduler's tournament ID or a linked legacy bracket.
Match detail resolves a game ID through the stored bracket/series relationship.
It exposes allowlisted result, map, version and coin-flip fields. Archive
retains history; deleted and out-of-scope records share the missing response.
The API performs no draw, retry, advancement or replay lookup during reads.

All 64 Django tests passed (seven new, 5.786 s). System and migration-drift
checks passed. Selected bracket/series unit mode found 55 cases, with 51
passes and four real-game skips. SRD-028 advances to PARTIAL. Coverage remains
91 rows and nine backlog categories. Bracket/round mutations, map-pool
selection, score fields and complete results UI remain open.

## CN-035 continuation evidence

BIO-606 `BIO-606-tournament-archive-api` starts from `22ec3dc` while earlier
task PRs are open against main. The session-CSRF archive endpoint admits Admin
and current explicit Organizer assignments, validates exact confirmation and
only archives completed/already archived tournaments. It uses the shared
vault. The transition is recorded once and failing deletion returns
`replays_deleted: false` while access stays blocked. Maintenance retries the
purge. Per-tournament purge locking protects the shared filesystem. The
legacy tournament store is locked through purge to preserve the audit slot;
archive is a low-frequency blocking operation on that store.

63 Django tests passed (six new, 6.143 s) with disposable PostgreSQL, plus
system and migration-drift checks. All 111 selected replay, tournament and
service integration cases passed in 48.461 s with real engine runs. Current
verification used temporary paths. Full production purge of worker outputs,
backup/restore after live archive, permanent-delete workflow and other
remaining backlog categories still apply. All 91 requirement rows remain.

The code from PRs #39–43 was first exercised together in a disposable checkout.
The production frontend build and all 79 Django tests passed, including
replay downloads, result visibility and archive/retention together. The merge
resolutions preserve all five change notices and task-log entries, the updated
coverage and the nine-category backlog.

## Merge-batch verification

PR #39 was already on main. Reconciled #40–43 in order, retaining the
individual task histories, shared API/test evidence and current user guide.
The combined branch passed 79 Django tests (8.847 s) plus system and migration
checks, 111 targeted real-engine integration tests (50.654 s), the production
frontend build and five Playwright cases (10.7 s). Test state and replays were
temporary. Results publication SRD-028 is PARTIAL. All 91 rows and nine
backlog categories remain.

## CN-036 continuation evidence

BIO-505 closes submission reads on `BIO-505-submission-read-api` from
`d66b95d`. History lists exact game IDs from stored brackets. The per-version
validation route returns current state and ordered findings. Both reads use
current tournament and team/Organizer scope. Visible roster teams without
uploads return an empty list. Successful staff metadata reads use the
PostgreSQL feature audit. Source and bundle reads keep their integrity checks
and existing registry audit. Current activation remains automatic.

All 85 Django tests and Django system/migration checks passed. Registry and
bundle unit mode ran 70 cases with 67 passes and three integration skips.
SRD-057 is DONE; 18 DONE / 61 PARTIAL / 12 TODO / 0 DEFERRED across 91 rows.
The full backlog remains above. BIO-506 extends the HTTP privacy checks across the submission routes. Production retention remains open.

## CN-037 continuation evidence

BIO-701 completes the existing web foundation from `d66b95d` on
`BIO-701-frontend-foundation`. The shared frontend client retains status,
error code, details and the server request ID. Keyboard skip navigation moves
focus without changing the route. Direct Operations and inbox links show
scope-aware refusals and preserve the requested path through sign-in.

The production frontend build and all eight browser cases passed against
local fixture Django/PostgreSQL in 12.1 s. The three new cases verify the
participant Operations guard, the Organizer inbox guard and a real failed
login with its matching server request ID. The mock competition and sessions
were disposable. Coverage statuses and all nine backlog categories remain.
Complete usability/accessible-flow acceptance remains BIO-708.

## CN-038 continuation evidence

BIO-603 closes the bracket and round API from `d66b95d` on
`BIO-603-bracket-round-actions`. Staff can select a stored pool, confirm a draw
once the submission deadline passes and confirm a sequential round start.
The draw uses the existing scheduler logic, verified roster, map pins and
idempotent exclusion notices. Web uses configured `BIO_ENGINE_JAR` to verify
its map catalogue; the worker owns execution. Round start cannot requeue a
paused round. Results expose recorded game win counts by side.

85 Django tests passed in 9.221 s. Django system and migration-drift checks
passed. 164 selected library/service cases passed in 79.846 s with real engine
games. SRD-023 advances to DONE on this branch. All nine backlog categories and
91 requirement rows remain. Full results UI, raw engine point totals, recovery
authority, house bots, and cutoff draws remain separately tracked.

## Merge reconciliation evidence for PRs #44–54

The locally reconciled PRs complete submission reads and uploads, frontend
foundation, bracket and round actions, exact dependency pins and reproducible
bundles, deadline notices, audit feeds, roster and team reads, and structured
match-log delivery. The owner authorized the eleven PRs to merge into main individually, in
number order. Their tested conflict resolutions are retained in the merges.

All 127 Django cases and 412 targeted integration cases passed together.
Backend unit mode passed 738 of 786 cases with 48 expected skips. The frontend
production build and eight Playwright checks passed. See the latest handoff for
test context. All nine backlog categories remain and track the remaining
45 Jira items after the open implementation PRs.

## CN-052 continuation evidence

BIO-607 adds `POST /api/v1/tournaments/{id}/announcements/` on
`BIO-607-tournament-announcements` from `eda8358`. Admins and assigned
Organizers publish bounded text to verified roster accounts in a published,
unarchived tournament. The existing dashboard feed and email preference
apply. The notification store commits the audience, delivery queue,
author-attributed audit and retry receipt together. Keys are scoped to the
author and tournament and the retry returns the original counts. Temporary
test data exercised both authorization and deletion retention.

All 145 Django tests passed on disposable PostgreSQL, with system and
migration checks, and all 101 notification library tests passed on project
Python 3.15.2. All 91 statuses and nine backlog categories remain. Staff
authoring UI, account provisioning for staff recipients, real provider and
PostgreSQL notification migration remain open.

## CN-053 continuation evidence

BIO-704 starts from merged main at `9255e2a` on
`BIO-704-participant-team-submissions`. My team combines the private verified
roster with recorded bracket standings. Bot submissions uses current team
scope and captaincy from the console tournament list. It shows the deadline
lock, the active bot, expandable check findings and private file downloads.
Refreshing reloads the current tournament and history. The existing
`/#submissions` link still works and staff have a read-only team lookup.

The production build, all 10 Playwright cases (15.8 s), all 145 Django
cases (16.980 s), system and migration-drift checks passed on disposable
state. The invalid and queued uploads in the browser kept the previous
active version. All 91 requirement statuses and nine backlog categories
remain. BIO-704 is implemented locally; 43 tracked Jira items remain.

## CN-054 continuation evidence

BIO-705 starts from merged main at `3158801` on
`BIO-705-bracket-match-results`. Bracket and game links use recorded round,
pairing, game win, bot version, tie-break and coin-flip fields. The replay
page checks current game scope and vault index status and streams the
retained native attachment through the existing download endpoint.
Browser playback still depends on DEC-10, and raw engine points remain open.

All 147 Django tests passed in 17.727 s with system and migration checks.
The production build and all 12 Playwright tests passed (18.4 s) on
disposable services. The tests exercised a recorded four-game final, a
native-extension fixture attachment and archive with preserved history.
Worker-scoped fixture sessions reduced repeated loopback sign-ins after the
first browser run reached the existing login limiter. The orchestrator
selection ran 164 cases, with 153 passes and 11 expected integration skips.
All 91 statuses, nine backlog categories and 43 open Jira items remain.

## CN-055 continuation evidence

BIO-707 starts from merged main at `84c6e13` on `BIO-707-admin-approval-queue`.
The Admin route shows pending Organizer submissions and loads the current
version and settings before each review. The approval confirmation or rejection
reason goes to the existing lifecycle API. A competing review requires
reloading details, and opening registration stays separate.

The production build and all 14 Playwright tests passed in 22.2 seconds
against disposable state. The two new cases exercise approval, rejection,
a stale decision and participant route refusal. All 91 requirement
statuses, nine backlog categories and 43 open Jira items remain. Deadline,
invitation and incident controls, dedicated audit and formal acceptance
remain open.

## CN-056 continuation evidence

BIO-706 starts from merged main at `88594e1` on
`BIO-706-organizer-tournament-management`. The Organizer console lists
assigned tournaments and supports draft creation, edits, review submission
and resubmission, with rejection reasons and manual registration opening.
The form converts browser-local deadlines to UTC and sends only edited
fields. Lifecycle actions reuse current assignment and version checks.

The production build and all 16 Playwright tests passed (23.5 s) on
disposable state. The browser exercises both sides of the approval flow
and participant and unassigned-Organizer refusals. The initial edit test
selector stopped on the populated textarea and was corrected to use its
accessible textbox name. All 91 statuses, nine backlog categories and 43
open Jira items remain. Roster, round and dedicated team screens remain
under BIO-706.

## CN-057 continuation evidence

BIO-607 starts from merged main at `300b9d7` on
`BIO-607-announcement-composer`. Admins and assigned Organizers use the
staff console to select a tournament, publish plain text and see inbox/email
counts. Eligibility follows the API. Retries of the same form payload use
the original key.

The production build and all 17 Playwright tests passed (55.3 s) against
disposable state. The browser dropped a successful response, retried and
verified one copy in the recipient's inbox. All 91 statuses, nine backlog
categories and 43 open Jira items remain. Staff recipients, automatic
approval and dispute notices, production delivery and SQL migration remain.

## CN-058 continuation evidence

BIO-707 starts from merged main at `4c19c20` on
`BIO-707-global-audit-screen`. Admins page the existing global feed and
filter by exact tournament ID, including retired records. The screen
uses the server's projected metadata and admits no participant access.
Offset pages follow the live feed and can shift as events are appended.

The production build and all 18 Playwright tests passed (32.5 s) against
disposable services. The browser check exercises forward/back pagination,
retained deletion history, metadata disclosure and role refusal. All 91
statuses, nine backlog categories and 43 open Jira items remain. Admin
deadline, invitation and incident actions and permanent audit migration
remain open.

## CN-059 continuation evidence

BIO-707 starts from merged main at `8077df2` on
`BIO-707-admin-deadline-controls`. The Admin tournament console reuses
the existing deadline API to extend dates or override locked settings.
The forms require a reason and confirmation, reuse the key on the same
payload retry, and display the affected count and notice state.

The production build and 19 Playwright cases passed on disposable state.
The browser checked a locked override, a deadline extension and both
participant notices. All 147 Django tests passed with system and migration
checks. Python 3.15 unit mode found 786 tests, with 738 passes and 48
expected integration skips. All 91 statuses, nine backlog categories and
43 open Jira items remain. Admin invitation and incident controls and
formal acceptance remain.

## CN-060 continuation evidence

BIO-707 starts from merged main at `711c289` on
`BIO-707-admin-invitation-controls`. The console lists invitation metadata
and submits confirmed revocation or replacement with a reason through the
existing Admin-only API. A new value is only held in the current browser
view after a successful replacement.

The production build and 20 Playwright tests passed (31.5 s), including both
actions, dismissal and retention of safe list metadata, and Organizer
refusal. All 91 statuses, nine backlog categories and 43 open Jira items
remain. Staff initial issuance UI, public claim/verification, delivery,
and Admin incident actions remain open.

## CN-061 continuation evidence

BIO-706 starts from merged main at `8271400` on
`BIO-706-organizer-roster-screen`. The scoped Organizer roster page
shows registration and captain status, imports CSV or JSON, reports
rejected rows and submits version-checked corrections. Locked entries and
foreign tournament data stay protected by the existing API.

The production build and all 21 Playwright cases passed (29.8 s), including
both imports, correction, report and scope. All 91 statuses, nine backlog
categories and 43 open Jira items remain. Initial invitation issuance in
the console and dedicated round and team management remain open.

## CN-062 continuation evidence

BIO-706 starts from merged main at `377940d` on
`BIO-706-organizer-round-controls`. The assigned Organizer screen shows
map pools and bracket readiness and invokes existing confirmed draw and
idempotent round-start APIs. The draw and queueing are separate actions.

The production build and all 22 Playwright tests passed (32.2 s),
including map selection, scoped draw, separate start and a foreign-link
refusal. The browser fixture uses a synthetic catalogue and queues
without running matches. All 91 statuses, nine backlog categories and
43 open Jira items remain. Dedicated team management, staff invitation
issuance and full acceptance remain open.

## CN-063 continuation evidence

BIO-706 starts from merged main at `77ee8da` on
`BIO-706-organizer-team-source`. The assigned Organizer team directory
uses the official roster for team selection, current team scope for
verified profiles and bracket standings, and the existing submission
check and download views. It completes the local BIO-706 screen scope.

The production build and all 23 Playwright tests passed (35.2 s). The
browser checks two team profiles, exact source bytes, the staff audit
entry and foreign scope. All 91 requirement statuses and nine backlog
categories remain, with 42 tracked Jira items open. Initial invitation
issuance is BIO-502, team deletion is BIO-609 and formal acceptance is
BIO-708.

## CN-064 continuation evidence

BIO-502 starts from merged main at `5e4247f` on
`BIO-502-staff-initial-invitation-issuance`. The Admin invitation page
and Organizer roster page use current eligibility and the existing
first-issue API. Success shows each new code alongside its official
email until dismissed or leaving the view.

The production build and all 24 Playwright tests passed (39.1 s),
including both staff roles and no plaintext in the subsequent list.
All 91 statuses, nine backlog categories and 42 open Jira items remain.
Public claims, verification and automated delivery remain open.

## CN-065 continuation evidence

BIO-707 starts from merged main at `8765fbd` on
`BIO-707-admin-tournament-management`. The Admin console shares the
tournament form and version checks with Organizer management, uses direct
confirmed approval for Admin-created drafts, and opens registration in a
separate action. Staff detail exposes the persisted creator role for this
control. Existing deadline addresses are linked from settings.

The production build, 147 Django tests, migration and system checks, and
the Python 3.15 backend unit run passed. The unit run had 738 passes and
48 expected integration skips. The 25-case browser suite covers stale edits,
direct approval, registration, role refusal and desktop/mobile rendering.
All 91 requirement statuses, nine backlog categories and 42 tracked Jira
items remain. Staff archive controls are the next ready lifecycle slice.

## CN-066 continuation evidence

BIO-606 starts from merged main at `9f83f3c` on
`BIO-606-staff-archive-controls`. The Admin and assigned Organizer consoles
share a confirmation form for completed tournaments. Archive reports vault
purge completion or pending retry. Archived tournaments link to results
and allow purge verification through the same scoped API.

The production build and all 26 Playwright tests passed (52.8 s). The
Admin test downloads a disposable replay and verifies the archived result
and download state. The Organizer test verifies scope, simulates the
pending receipt and checks purge after reload. The on-disk failure and
maintenance retry are covered by existing Django archive tests. Production
scheduling, retention, backups and deletion remain. All 91 statuses, nine
backlog categories and 42 tracked Jira items remain.

## CN-067 continuation evidence

BIO-707 starts from merged main at `c3971ec` on
`BIO-707-admin-roster-and-teams`. Admin settings link to the shared roster
and verified team directory. They use the existing role checks, versioned
roster correction and audited source delivery. Return links follow the
current staff console.

The production build and all 27 Playwright tests passed (45.0 s). The
browser verified CSV import, private team display, exact source bytes,
the Admin download audit and route refusal before scoped requests. All
91 statuses, nine backlog categories and 42 open Jira items remain.
The Admin Operations reader can surface existing stuck-job details;
recovery mutations still need their policy decisions.

## CN-068 continuation evidence

BIO-604 starts from merged main at `28dd7c5` on
`BIO-604-admin-operations-triage`. The Admin Operations console uses
the existing read-only API to display incident attempts and alert state,
dead job IDs and failures, and recent audit events. It supports refresh
and has a direct `/admin` address alongside the earlier hash address.

The production build and all 27 Playwright tests passed (44.1 s).
The local fixture uses the existing libraries to record a paused match
and dead job without running an engine or worker. Browser coverage
checks both records, refresh, and participant refusal on both addresses.
All 91 statuses, nine backlog categories and 42 Jira items remain.
Recovery authority remains open. The linked participant settings page
can reuse the inbox email preference next.

## CN-069 continuation evidence

BIO-702 starts from merged main at `449fa64` on
`BIO-702-participant-account-settings`. Linked participants can manage the
same email preference in account settings and the inbox. The existing API
enforces current recipient scope and keeps dashboard delivery enabled.

The production build and all 28 Playwright tests passed (46.3 s). The
browser verified keyboard changes, persisted state across both views,
retained dashboard notices and access checks. Earlier runs exposed the
asynchronous checkbox assertion and the existing ten-attempt source limit.
Fixture sessions were reused for the successful run. All 91 statuses,
nine backlog categories and 42 tracked Jira items remain. Public signup,
verification and account deletion remain open.

## CN-070 continuation evidence

BIO-702 starts from merged main at `dcd6278` on
`BIO-702-dedicated-sign-in`. The landing guide links to the dedicated
session form at `/login`. Successful direct sign-in and existing sessions
at that address open the dashboard. Protected addresses keep their own
post-login destination. The existing username/password and CSRF contract
still applies.

The production build and all 28 Playwright tests passed (48.5 s). The
browser checks the public link, existing sessions, bad credentials and
the matching HTTP request ID, plus protected deep links. All 91 statuses,
nine backlog categories and 42 Jira items remain. The next ready results
slice can show existing scoped match logs in the console.

## CN-071 continuation evidence

BIO-705 starts from merged main at `7e9cea2` on
`BIO-705-structured-match-log-view`. The selected game's log opens the
latest verified attempt and accepts a numbered attempt. The page displays
the API's current-role event projection with expandable details and output
as text. It distinguishes missing logs from API errors.

The production build and all 29 Playwright tests passed (45.7 s). The
browser uses a real, disposable log fixture and verifies a participant's
own side, both sides for the assigned Organizer, and diagnostics for the
Admin. All 91 statuses, nine backlog categories and 42 tracked Jira items
remain. Browser replay playback, numeric engine totals (replay only), formal accessibility
and log retention remain open.

## CN-072 continuation evidence

BIO-708 starts from merged main at `0a1e028` on
`BIO-708-console-navigation-accessibility`. The console identifies the
current section on nested routes and scrolls its navigation area to keep
the active link within view. Keyboard activation moves focus to the main
region. The link focus outline stays visible inside the scrolling area.

The production build and all 30 Playwright tests passed (45.5 s). The
browser checks a nested Admin page on mobile, keyboard activation and
a short desktop viewport after resizing. All 91 statuses, nine backlog
categories and 42 tracked Jira items remain. Formal accessibility and
full workflow acceptance remain open. The existing scoped tournament
audit endpoint can supply the missing Organizer audit screen.

## CN-073 continuation evidence

BIO-610 starts from merged main at `879a04e` on
`BIO-610-staff-tournament-audit-view`. Staff management links to the
existing scoped tournament feed. Both audit screens share event rows
and paging. Admin global filtering remains available for retained records.

The production build and all 31 Playwright tests passed (44.8 s). The
browser verifies event details and return navigation for both staff roles
and refusal before requesting an unassigned Organizer's feed. An earlier
run exposed an intermittent navigation visibility assertion. The scroll
offset now rounds to whole pixels and observes the active link size.
All 91 statuses, nine backlog categories and 42 tracked Jira items remain.
The lifecycle browser suite can next exercise deadline notices with email off.

## CN-074 continuation evidence

BIO-611 starts from merged main at `e75d797` on
`BIO-611-web-lifecycle-acceptance`. The browser disables participant email
in settings and verifies both new Admin deadline notices with disabled email
status. The archive flow checks exact fixture replay contents, `410` after
purge and equality of the official result payload across archive.

The production build, 31 Playwright tests (45.0 s), 147 Django tests
(15.7 s), and Django system and migration checks passed. The backend unit
matrix passed on CPython 3.12.15, 3.13.18, 3.14.10 and 3.15.2, with 735 of
786 cases passing and 51 skips on each interpreter. All 91 statuses and
nine backlog categories remain, with 42 Jira items open. Deletion and
production provider outage and restore still gate full acceptance.
All 235 targeted orchestrator, work-queue and service cases also passed
in integration mode on Python 3.15.2 (278.3 s), using the pinned engine
and temporary outputs. GitHub Actions is enabled for the next CI slice.

## CN-075 continuation evidence

BIO-804 starts from merged main at `a299868` on
`BIO-804-frontend-build-ci`. GitHub Actions installs the frontend lockfile
and type-checks and builds on Ubuntu 24.04 with Node.js 26.13.1. The workflow
runs for frontend and workflow changes on pull requests to `main` and
pushes to `main`. It uses pinned checkout and Node actions.

A clean local export passed `npm ci` and `npm run build` with Node.js
26.13.1 and npm 12.2.3. Hosted evidence is recorded in the PR build check.
All 91 statuses, nine backlog categories and 42 open Jira items remain.
Backend matrix, real-engine and browser CI and deployment remain open.

## CN-076 continuation evidence

BIO-804 starts from merged main at `f18d7c1` on
`BIO-804-backend-unit-matrix-ci`. GitHub Actions reads the Python families
from the existing test runner, installs managed Python with uv 0.13.10,
and uses the pinned primary launcher environment to dispatch the unit
matrix on Ubuntu 24.04. The run reports the exact Python patch versions.

The hosted matrix passed on CPython 3.12.16, 3.13.18, 3.14.10 and 3.15.2.
Each interpreter ran 786 cases with 729 passes and 57 skips. See the
[hosted matrix](https://github.com/hixam001/battle-it-out/actions/runs/46114109966).
All 91 statuses, nine backlog categories and 42 open Jira items remain.
Web, browser and real-engine CI remain separate verification work.

## CN-077 continuation evidence

BIO-804 starts from merged main at `0ba1ce6` on
`BIO-804-web-and-browser-ci`. The workflow runs Django system, migration
and HTTP checks with disposable PostgreSQL 18.7. It then seeds the
browser fixture and starts Django and Vite on loopback to run the
Chromium Playwright suite. Python 3.15.2, Node.js 26.13.1 and the existing
dependency locks govern the application runtime. The job uses the Ubuntu
runner's installed Chromium and reports the browser version.

Shell blocks passed syntax checks. The PR's Web and browser tests check
records hosted verification. The current local evidence is in CN-074.
All 91 statuses, nine backlog categories and 42 Jira items remain.
Hosted real-engine checks and deployment are open.

## CN-078 continuation evidence

BIO-804 starts from merged main at `874e567` on
`BIO-804-hosted-engine-smoke`. It carries forward the earlier local draft
workflow, selecting JDK 21, installing the primary Python launcher
environment, starting the sandbox and resolving the Gradle runtime. It
runs the replay integration module with sample bots and temporary output.
The first hosted run on Ubuntu 24.04 hit `RTM_NEWADDR` at bubblewrap
startup. The job uses Ubuntu 26.04 for its packaged AppArmor support for
bubblewrap's namespace setup.
All 40 replay cases passed locally on Python 3.15.2 in 20.362 seconds.
All five workflow shell steps passed `bash -n`.
The [hosted smoke run](https://github.com/hixam001/battle-it-out/actions/runs/46115982843)
passed all 40 cases with Python 3.15.2, JDK 21.0.13.1, bubblewrap 0.11.1
and engine 1.2.6 on Ubuntu 26.04. PR #86 merged to `main` at `3c89849`
after the hosted unit matrix and web/browser checks also passed.
Wider hosted integration coverage and deployment remain open. All 91
requirement statuses, nine backlog categories and 42 Jira items remain.

## CN-079 continuation evidence

BIO-803 starts from merged `main` at `3c89849` on
`BIO-803-reconcile-restored-replays`. Maintenance resumes incomplete vault
purges and rechecks archived tournament folders whose purge already finished.
It sweeps restored files through the existing serialized purge and records
failures, including a restored dangling link. An absent archived folder
adds no purge attempt. Official results and other tournaments stay intact.

The two new replay regressions failed before the fix. Python 3.15.2 passed
740 of 788 backend unit cases with 48 expected skips, then all 42 replay
integration cases in 21.836 seconds. A PostgreSQL 18.7 and private-state restore
verified backup checksums, current Admin scope, replay `410` before and after
housekeeping, byte-identical match state, equal bracket and game responses,
and a no-op repeat cleanup. All fixture files were disposable.

BIO-NFR-09 moves to PARTIAL. All 91 requirements, nine backlog categories
and 42 open Jira items remain. Production restore, retention and worker output
cleanup still need their existing decisions and evidence.

PR #87 merged into `main` at `43a178f` after the hosted engine smoke test,
backend unit matrix and web/browser checks passed.

## CN-080 continuation evidence

BIO-304 starts from merged `main` at `43a178f` on
`BIO-304-verify-maps-before-rounds`. The API rechecks the pinned map pool
against the configured catalogue before starting a round, and the configured
worker verifies it again when the round job runs. A refused request leaves
the round ready and the original key reusable. A worker mismatch uses the
normal queue retry path before a game attempt exists.

Python 3.15.2 ran 789 backend cases with 741 passes and 48 expected skips.
All 148 Django cases and the system and migration checks passed with disposable
PostgreSQL. All 52 service and map cases passed with real-engine integration
in 65.656 seconds. The regressions verify changed maps on both paths, same-key
repair, one completion and no replay of a completed round. All 91 requirement statuses,
nine backlog categories and 42 Jira items remain. The configured JAR must be
the launcher's engine JAR. Custom-map approval and production persistence
remain open.

PR #88 merged into `main` at `5547f08` after the unit matrix, real-engine
smoke test and web/browser checks passed.

## CN-081 continuation evidence

BIO-705 starts from merged `main` at `5547f08` on
`BIO-705-bracket-map-order`. The scoped API projects the bracket's saved
main-game and tie-break names. The console adds a native disclosure with
the final tie-breaks in an ordered list. Archive retains the map lists with
the official bracket. Full replay playback and raw engine points remain open.
The production build, all 148 Django cases and all 32 Playwright cases
passed with disposable services. The new browser case checks keyboard
access and the final map order at a 390-pixel viewport. All 91 requirement
statuses, nine backlog categories and 42 Jira items remain.

PR #89 merged into `main` at `1cfdc10` after the frontend build, unit matrix,
real-engine smoke and web/browser checks passed.

## CN-082 continuation evidence

BIO-804 starts from merged `main` at `1cfdc10` on
`BIO-804-real-engine-python-matrix`. The Ubuntu 26.04 job builds each
launcher environment listed in `versions.lock.json` and runs the replay
integration module for each family in sequence. The real game checks the
recorded match interpreter. The job fails if any family fails. Locally all
42 cases passed on each of Python 3.12.15, 3.13.18, 3.14.10 and 3.15.2, and
all five workflow shell steps passed syntax checks. The first hosted run
passed all four real match cases and exposed an intermittent registration
failure in two jobs. File creation now shares the archive state lock and
purged temporary copies return an archive refusal. Two deterministic
interleavings reproduced the failure before the fix. Both archive race
tests passed 20 repetitions each on Python 3.13.18 and 3.15.2 after the fix.
The patched local and hosted runs each passed all 43 cases per Python family.
The [hosted smoke run](https://github.com/hixam001/battle-it-out/actions/runs/46118073197)
passed on Python 3.12.16, 3.13.18, 3.14.10 and 3.15.2. PR #90 merged to
`main` at `26d61af` after the unit matrix and web/browser checks also passed.
Full hosted integration and target-host deployment remain open. All 91
requirement statuses, nine backlog categories and 42 Jira items remain.

## CN-083 continuation evidence

BIO-802 starts `BIO-802-worker-loss-redelivery` from the verified `main`
at `1cfdc10`. It fast-forwards onto the PR #90 merge at `26d61af` before
publication. The fixture launches a disposable worker process and exits it
from the game adapter after a queue claim and game attempt. The clock advances
through the two lease expiries. Recovery records the first attempt as a
platform failure and keeps the pinned map and submissions. A duplicate queued
round leaves the completed match and bracket records unchanged. The game
adapter uses fixture results.

The queue suite passed 54 of 55 cases with one integration skip on Python
3.12.15, 3.13.18, 3.14.10 and 3.15.2. All 55 passed with real-engine
integration enabled on Python 3.15.2. The full backend run on that version
passed 743 of 791 cases with 48 expected skips. All 91 statuses, nine backlog categories
and 42 open Jira items remain. Target-host engine-process cleanup, provider
outages, capacity and multi-host validation remain open.

PR #91 merged into `main` at `8237351` after the engine smoke, backend unit
matrix and web/browser checks passed.

## CN-084 continuation evidence

BIO-606 starts `BIO-606-archive-during-maintenance` from `26d61af` and
fast-forwards to merged `main` at `8237351` before publication. An archive
that begins after the initial replay check can stop collection for its own
bracket. Maintenance lists that bracket as skipped and continues the next
tournament and scheduled purges. The deterministic source-verification
regression reproduced the aborted pass before the fix and verifies
continuation and unchanged official records after it.

All 51 tournament-flow and service tests passed with real-engine integration
on Python 3.15.2 in 81.662 seconds. On the updated branch 744 of 792 backend
unit tests passed with 48 expected skips. All 91 requirement statuses, nine backlog
categories and 42 Jira items remain. Production scheduling and retention
still need their documented decisions and evidence.

PR #92 merged into `main` at `590fbd2` after the backend unit matrix, engine
smoke and web/browser checks passed.

## CN-085 continuation evidence

BIO-408 starts `BIO-408-stream-private-submissions` from `8237351` and
fast-forwards to merged `main` at `590fbd2` before publication. Django
streams the verified source or exported ZIP as a private attachment with
its exact length. The existing upload cap bounds the source buffered for
digest verification, and bundle export still assembles its bytes before
streaming. Current access checks and staff audit continue to apply.

All 148 Django cases and the system and migration checks passed. All 32
browser cases also passed in 46.6 seconds with disposable services. Both
response formats preserve their exact contents and normal browser downloads.
BIO-NFR-08 advances to PARTIAL. All 91 requirements, nine backlog
categories and 42 Jira items remain. Production storage, short-lived
storage links, agreed caps and retention are open.

PR #93 merged into `main` at `6eb8ca5` after the backend unit matrix, engine
smoke and web/browser checks passed.

## CN-086 continuation evidence

BIO-404 starts `BIO-404-postgres-schema-readiness` from `590fbd2` and
fast-forwards to merged `main` at `6eb8ca5`. The existing PostgreSQL
readiness connection now looks up the managed Django model tables in one
bounded catalogue query. The regression reproduces false readiness before
the fix with a reachable PostgreSQL server and a search path without the
tables. After the fix, GET and HEAD return a redacted `503`, liveness stays
`200` and restoring the path recovers readiness. All 149 Django tests and
the system and migration checks passed on disposable PostgreSQL.

All 91 requirement statuses, nine backlog categories and 42 Jira items
remain. The probe checks table visibility. Migration consistency, worker
and engine checks and production monitoring remain open.

PR #94 merged to `main` at `fdd473c` after the backend unit matrix, engine
smoke and web/browser checks passed.

## CN-087 continuation evidence

BIO-204 starts `BIO-204-resource-measurement-harness` from `6eb8ca5` while
PR #94 runs CI and fast-forwards to `fdd473c` before publication. The command
snapshots the interim profile and fixture inputs, runs the existing
sandboxed launcher sequentially, and records runtime and usage in JSON.

Three `DefaultSmall` samples per pairing completed on Python 3.15.2 and
engine 1.2.6 with cgroups active. Reference match times were 4.6, 4.3 and
4.3 seconds, with 20.8 MiB peak runner RSS across the samples. The CPU-load
pairing took 5.2, 5.3 and 5.3 seconds, with 20.9 MiB peak runner RSS.
The report check verified per-side usage, reversed sides and both case
counts. The CLI help and invalid repetition check passed. DEC-04 still
needs representative bots, maps and target hardware. All 91 requirement
statuses, nine backlog categories and 42 Jira items remain.

PR #95 merged into `main` at `fdb8203` after the hosted unit, engine smoke
and web/browser checks passed. All 792 cases in the local Python 3.15.2
whole-backend integration suite passed in 457.594 seconds on the PR head.

## CN-088 continuation evidence

BIO-607 starts `BIO-607-organizer-approval-notices` from verified `main` at
`fdb8203`. The Organizer console shows up to 20 saved decisions while the
creator still holds the tournament assignment. The private feed projects
approval and rejection history directly from the committed tournament record.
Historic rejection reasons survive resubmission and subsequent approval.
Current role and assignment govern each read.

The production build, 150 Django cases plus system and migration checks,
and 32 browser cases (46.6 seconds) passed on disposable services. The nine
backlog categories, 42 Jira items and all 91 requirement statuses remain.

PR #96 merged into `main` at `3b159e2` after the frontend build, unit matrix,
real-engine smoke and web/browser checks passed.

## CN-089 continuation evidence

BIO-607 and BIO-612 start `BIO-607-dispute-dashboard-notices` from verified
`main` at `fdb8203` and fast-forward to `3b159e2` before implementation.
The scoped dashboard reads up to three committed events. Assigned staff see
new filings and participants see staff activity on disputes by their team.
The notice links to the queue for the same tournament. Reasons and comments
stay in the scoped review. The feature uses the existing event store.

The production build, all 151 PostgreSQL Django tests, system and migration
checks and all 32 browser cases passed with disposable fixtures. All 91
requirement statuses, nine backlog categories and 42 Jira items remain.
Inbox state, email, comment notices and dispute outcome policies are open.

PR #97 merged into `main` at `bec3e2b` after the build, backend unit matrix,
engine smoke and web/browser checks passed.

## CN-090 continuation evidence

BIO-804 starts `BIO-804-full-engine-integration` from verified `main` at
`3b159e2` and fast-forwards to `bec3e2b` before publication. Every locked
Python family gets an isolated hosted runner using the existing smoke
setup. A full suite fails when any case skips. The replay fixture records
the job's interpreter and default-runtime fixtures exercise the primary
launcher. Routine PRs keep the short smoke path.

All 18 runner tests passed locally on Python 3.15.2, including optional
skip refusal and propagation through the matrix. The seven workflow shell
blocks passed syntax checks. All 91 requirement statuses, nine backlog
categories and 42 Jira items remain. Target deployment, pinned worker image
and approved supported OSes remain open.

The initial local Python 3.15.2 full run passed all 794 cases with zero
skips in 500.570 seconds. The first hosted run failed live transport and
service lifecycle. Ubuntu 26.04 ships Java 25 as its PATH default while
the workflow selected `JAVA_HOME` 21 for Gradle. A local mixed-JDK
fixture confirmed that incompatible compiler output cannot load on JDK
21. The job now selects the same JDK for both Gradle and `javac`.

The [hosted rerun](https://github.com/hixam001/battle-it-out/actions/runs/46144839920)
passed all 794 cases with zero skips on each of Python 3.12.16, 3.13.18,
3.14.10 and 3.15.2 using JDK 21.0.13.1. PR #98 merged into `main` at
`ac5236d` after the regular smoke, unit and web/browser checks also passed.

## CN-091 continuation evidence

BIO-705 starts `BIO-705-match-result-notice-links` from verified `main` at
`bec3e2b` while PR #98 runs CI and incorporates `ac5236d` after that merge.
The HTTP projection resolves stable result
notice IDs to the last game of the official series with current team and
tournament scope. Existing notice records work with their saved IDs.
Archive retains navigation and roster revocation removes the link.

The production build, 152 Django cases with PostgreSQL and system/migration
checks, 101 notification library cases and all 32 Playwright cases passed.
All 91 requirement statuses, nine backlog categories and 42 Jira items
remain. Raw engine points, browser replay playback and formal acceptance
remain open.

PR #99 merged into `main` at `53d947e` after the build, backend unit matrix,
engine smoke and web/browser checks passed.

## CN-092 continuation evidence

BIO-802 starts `BIO-802-two-tournament-worker-rehearsal` from verified `main`
at `bec3e2b` while PRs #98 and #99 run CI and incorporates `53d947e` after
their verified merges. The extended real-service test runs
four upload checks and two queued rounds through one configured worker. It
verifies distinct map pins, results, notices, replays and live boards. A
repeat worker pass is idle. Archiving the first tournament keeps the second
tournament's artifacts and both official brackets intact.

All 47 service, scheduler and live-view cases passed with real-engine
integration on Python 3.15.2 and JDK 21 in 101.069 seconds. All nine backlog
categories, 91 requirement statuses and 42 Jira items remain. Target-host
capacity, provider outages and multi-host execution remain open.

PR #100 merged into `main` at `1e50004` after the hosted unit matrix,
engine smoke and web/browser checks passed.

## CN-093 continuation evidence

BIO-405 starts `BIO-405-count-login-failures` from verified `main` at
`bec3e2b` and incorporates `1e50004` after the earlier PRs merge.
Login checks and records failures under the existing PostgreSQL
advisory locks in stable order. Successful sign-ins leave the counts intact.
The interim cap and window remain. Existing stored attempts expire on the
same window.

All 152 Django tests plus system and migration checks passed on disposable
PostgreSQL. The regression signs in two provisioned fixture accounts twelve
times from one source and preserves the independent failure-limit tests.
All 91 requirement statuses, nine backlog categories and 42 Jira items remain.
Public account registration, verification email and recovery are open.

PR #101 merged into `main` at `5717a60` after the hosted unit matrix,
engine smoke and web/browser checks passed.

## CN-094 continuation evidence

BIO-407 and BIO-404 start `BIO-407-audit-trigger-readiness` from verified
`main` at `ac5236d` and incorporate `5717a60` before publication. The existing
PostgreSQL catalogue probe checks the visible audit and dispute history
guards. Empty fixture tables without their triggers return redacted `503`
on GET and HEAD. Liveness remains available and the configured schema
shows readiness again.

All 154 Django tests and system and migration checks passed on the
reconciled branch with isolated disposable PostgreSQL. All 91 requirement
statuses, nine backlog categories and 42 Jira items remain. Permanent
legacy audit migration, deletion, recovery and production monitoring
remain open.

PR #102 merged into `main` at `760605b` after the hosted unit matrix,
engine smoke and web/browser checks passed.

## CN-095 continuation evidence

BIO-710 starts `BIO-710-serialize-live-polling` from verified `main` at
`53d947e` and incorporates `760605b` before publication. The live view
schedules requests successively, cancels an in-flight read on unmount and
times out a stalled read before retrying. On failure, the board and match
metadata clear until a fresh authorized response arrives.

The production build and all 33 Chromium cases passed. The browser case
holds one read for multiple simulated poll intervals, checks cleared data
on refusal, and checks timeout and recovery. The test uses a numeric fixture
and the real scoped endpoint. All 91 statuses, nine backlog categories and
42 Jira items remain, including production reconnect and load evidence.

PR #103 merged into `main` at `27c9829` after the hosted frontend build and
web/browser checks passed.

## CN-096 continuation evidence

BIO-405 starts `BIO-405-current-account-profile` from verified `main` at
`760605b` and incorporates `27c9829` before publication. The read-only
route returns the current session identity and effective role. Verified
team memberships and active Organizer assignments include only visible
tournament IDs. The shared preference applies to explicitly linked
participants.

All 156 Django tests and system and migration checks passed on isolated
disposable PostgreSQL. The two new cases cover role projections, pending
verification, revocation, deleted tournaments, and preference scope. The
nine backlog categories, 42 Jira items and 91 requirement statuses remain.
Public registration, recovery, verification email and the global role
revision policy remain open.

PR #104 merged into `main` at `df3f0f1` after the hosted unit matrix,
engine smoke and web/browser checks passed.

## CN-097 continuation evidence

BIO-409 starts `BIO-409-worker-preflight` from verified `main` at `27c9829`
and incorporates `df3f0f1` before publication. The new command checks pinned
Python packages and family, the configured JAR's trial map and an actual
sandbox launch. It reports local results without service state or providers.

The installed engine passed and the missing-JAR fixture returned exit 2.
Both used the same pinned Python and active sandbox and left the data
directory absent. All 19 service cases passed with real-engine integration
and zero skips on Python 3.15.2 and JDK 21 in 103.569 seconds. All 91
requirements, nine backlog categories and 42 Jira items remain. Engine
game startup stays covered by smoke tests. Target deployment remains open.

PR #105 merged into `main` at `8936cac` after the hosted unit matrix,
engine smoke and web/browser checks passed.

## CN-098 continuation evidence

BIO-710 starts `BIO-710-pin-live-adapter-bytecode` from verified `main` at
`df3f0f1` and incorporates `8936cac` before publication. The optional
transport uses `javac --release 21`. The cache distinguishes the target
release as well as both build inputs.

Local `javac` 27.0.1.1 generated major version 65 and repeated preparation
used the same cache. The Java runtime selected by Gradle was 21.0.13.1.
All 19 live-view and service cases passed with real-engine integration
and zero skips on Python 3.15.2 in 108.188 seconds. All 91 statuses, nine
backlog categories and 42 Jira items remain. Production availability and
capacity evidence remain open.

PR #106 merged into `main` at `1e1b92e` after the hosted unit matrix,
engine smoke and web/browser checks passed.

## CN-099 continuation evidence

BIO-604 starts `BIO-604-operations-service-counts` from verified `main` at
`8936cac` and incorporates `1e1b92e` before publication. The existing Admin
Operations response supplies worker queue and email delivery counts. The
page displays both using the same refresh as incident and audit reads.

The production build and all 33 Chromium cases passed in disposable services.
The Operations case compares every count against the actual refreshed
response and checks the mobile layout. All 91 requirement statuses, nine
backlog categories and 42 Jira items remain. Recovery actions and production
monitoring remain open.

PR #107 merged into `main` at `e806b0d` after the hosted build and
web/browser checks passed.

## CN-100 continuation evidence

BIO-804 starts `BIO-804-hosted-worker-preflight` from verified `main` at
`1e1b92e` and fast-forwards to `e806b0d` after PR #107 merges. The shared
workflow resolves the pinned engine JAR through Gradle and invokes the
operator preflight for each locked family with disposable configuration.
A failure stops the job before games, and the service data directory must
stay absent.

All six workflow shell blocks passed syntax checks. The Gradle resolver
and four real preflights passed locally on the locked Python runtimes.
All 91 requirement statuses, nine backlog categories and 42 Jira items
remain. Target deployment, supported OS decisions and a worker image
remain open.

The [hosted engine smoke](https://github.com/hixam001/battle-it-out/actions/runs/46172128165)
passed the preflight and all 43 replay tests on each of the locked families.
PR #108 merged into `main` at `b241fcb` after all three hosted checks passed.

## CN-101 continuation evidence

BIO-708 starts `BIO-708-live-board-text-view` from verified `main` at
`e806b0d` and fast-forwards to `b241fcb` before publication. The live
view offers a keyboard-accessible snapshot of the authorized board's
engine round, dimensions, terrain counts and robot positions. Regular
polls leave the snapshot stable until requested. The snapshot clears when
a game or board is lost.

The production build and all 34 Chromium cases passed with disposable
services (50.3 seconds). Fixture cases verify the table and keyboard
refresh at 390 pixels, and removal of the text view after a denied poll.
All 91 requirement statuses, nine backlog categories and 42 Jira items
remain. Full nonvisual play-by-play and formal acceptance remain open.

PR #109 merged into `main` at `84afa17` after the hosted frontend build
and web/browser tests passed.

## CN-102 continuation evidence

BIO-803 starts `BIO-803-restore-match-logs` from verified `main` at
`b241fcb` and incorporates `84afa17` before publication. The log reader
opens the recorded name under the current game's attempt directory in
the configured service root. Size, SHA-256, event identity and current
scope checks apply as before. Restores keep the original match records.

The relocation regression returned `503` before the fix. All 157 Django
cases and system and migration checks passed afterwards. A disposable
PostgreSQL and service-state restore verified backup checksums and
identical scoped log, game, bracket, submission/history pin, download
digest and account responses. All 91 requirements, nine backlog categories
and 42 Jira items remain. Production retention and recovery remain open.

PR #110 merged into `main` at `d8172a9` after the hosted unit matrix,
engine smoke and web/browser tests passed.

## CN-103 continuation evidence

BIO-708 starts `BIO-708-validate-local-deadline-time` at `84afa17` and
incorporates `d8172a9` before publication. Staff draft, edit and extension
forms check that a local time survives conversion before saving. The error
names the field and a valid local time converts to the correct UTC instant.

The production build and all 35 Chromium cases passed (51.7 seconds).
The new fixture uses `America/New_York` to check a skipped time and a
valid time on either side of the spring transition in real staff forms.
All 91 statuses, nine backlog categories and 42 Jira items remain. Formal
accessibility and full flow acceptance remain open.

PR #111 merged into `main` at `3c7e534` after the hosted build and
web/browser checks passed.

## CN-104 continuation evidence

BIO-304 starts `BIO-304-handle-unreadable-engine-maps` from `d8172a9` and
fast-forwards to `3c7e534` after PR #111 merges. The shared catalogue
loader reports I/O, checksum and decompression failures while reading map
entries. `check-worker` surfaces an unavailable catalogue in its existing
JSON report and exits 2 without initializing the service state.

The damaged-map and preflight tests reproduced the original raw archive
error and missing report. All 75 map, service and queue cases then passed
with real-engine integration on JDK 21 and Python 3.15.2 in 145.450 seconds,
with zero skips. All 91 requirement statuses, nine backlog categories and
42 Jira items remain. Target hosting and custom map acceptance remain open.

PR #112 merged into `main` at `5aaba39` after the hosted unit matrix,
engine smoke and web/browser tests passed.

## CN-105 continuation evidence

BIO-606 starts `BIO-606-purge-during-map-outage` at `d8172a9` and incorporates
`5aaba39` before publication. Maintenance continues replay vault purge and
archived live-board cleanup when the engine map catalogue cannot load.
The command still reports the catalogue failure to the service supervisor.

The new regression failed against the old maintenance pass. All 63 service
and replay cases passed with actual engine integration and zero skips on
Python 3.15.2 and JDK 21 in 100.312 seconds. After updating to `5aaba39`, 53 of 55
map and service cases passed with two expected integration skips in unit
mode. All 91 requirement statuses, nine backlog categories and 42 Jira
items remain. Deployed supervision and worker-output retention remain open.

PR #113 merged into `main` at `b108256` after the hosted unit matrix,
engine smoke and web/browser tests passed.

## CN-106 continuation evidence

BIO-803 starts `BIO-803-restore-uncollected-replays` from `3c7e534` and
incorporates `b108256` before publication. The configured service vault
opens the recorded replay filename in the current worker's game and
attempt directory, preserving the recorded digest and archive rules.
The existing fixture backed up a completed result and its worker output
before collection, removed the original file, then verified that
maintenance collected the restored replay exactly once.

The regression failed with `Unavailable` on the old service. All 63 local
service and replay cases passed with real-engine integration and no skips
on Python 3.15.2 and JDK 21 in 99.367 seconds. The reconciled branch passed
62 unit cases with two expected integration skips. All 91 requirement
statuses, nine backlog categories and 42 Jira items remain. Target-host
backups, cutover and retention remain open.

PR #114 merged into `main` at `f1f7d6a` after the hosted unit matrix,
engine smoke and web/browser tests passed.

## CN-107 continuation evidence

BIO-710 starts `BIO-710-decode-live-team-counters` from `5aaba39` and
fast-forwards to `f1f7d6a` after PRs #113 and #114 merge. The scoped API
unpacks the king count and cheese reserve from the existing Battlecode
1.2.6 numeric team field. The React team card displays both counts.

A real JDK 21/Python 3.15.2 game matched decoded kings to the numeric
robot positions. The production build, all 157 Django tests and system
and migration checks, and all 35 Chromium cases (53.2 seconds) passed.
All 91 statuses, nine backlog categories and 42 Jira items remain. Raw
engine point totals and production load/reconnect evidence stay open.

PR #115 merged into `main` at `3955821` after the hosted frontend build,
unit matrix, engine smoke and web/browser tests passed.

## CN-108 continuation evidence

BIO-710 starts `BIO-710-use-server-clock-for-live-delay` from `b108256`
and incorporates `3955821` before publication. The live endpoint marks
unfinished frames delayed after five seconds on the server clock. The
match room displays that state from the scoped response.

The production build, 158 Django cases with system and migration checks,
and all 35 Chromium cases (48.6 seconds) passed on the reconciled branch.
The browser's clock-skew case still covers denied reads, polling timeout
and recovery. All 91 statuses, nine backlog categories and 42 Jira items
remain. Production load, worker clock synchronization across hosts and
formal live acceptance remain open.

PR #116 merged into `main` at `e2471d7` after all four hosted checks passed.

## CN-109 continuation evidence

BIO-804 starts `BIO-804-verify-java-engine-artifact` from `f1f7d6a` and
incorporates `e2471d7` before publication. The published 1.2.6 Java JAR
matches the cached JAR byte for byte. The engine lock records its size
and SHA-256. Launcher games validate the resolved Gradle artifact, live
transport compilation selects the verified JAR, and `check-worker` reports
the configured artifact separately from the trial map and sandbox.

Gradle refused a mismatched digest before a replay was created. Worker
preflight passed on each locked Python family. All 37 launcher, service
and live integration tests passed with no skips on Python 3.15.2 and JDK 21
in 100.230 seconds. All 91 requirement statuses, nine backlog categories
and 42 Jira items remain. A worker image and production deployment remain open.

The [full hosted integration](https://github.com/hixam001/battle-it-out/actions/runs/46233171010)
passed all 798 tests with zero skips on Python 3.12.16, 3.13.18, 3.14.10
and 3.15.2. PR #117 merged into `main` at `8cad91b` after the full
workflow and all three routine checks passed.

## CN-110 continuation evidence

BIO-607 starts `BIO-607-recheck-email-delivery-claim` at `3955821` and
incorporates `8cad91b` before publication. The sender verifies the
preference and active lease after looking up the recipient address.
An older provider receipt cannot settle a replacement attempt. Provider
I/O stays outside the notification lock and uses the original event key.

The opt-out and late receipt regressions both failed before the fix. The
notification, service and scheduler matrix passed 151 tests with one expected
engine skip on each of the four local Python families. All 158 Django cases
and two focused Chromium flows passed.
All 91 requirement statuses, nine backlog categories and 42 Jira items
remain. Real provider and target outage acceptance remain open.

PR #118 merged into `main` at `fc38830` after hosted verification.

## CN-111 continuation evidence

BIO-507 starts `BIO-507-recheck-registration-deadline-at-write` at
`e2471d7` and incorporates `fc38830` before publication. Claims and
verification read the registration state and clock after taking both
locks. The regression reproduced early acceptance after waiting until
cutoff. A deadline extension lets the same code and account retry.

318 of 319 cases passed with one expected engine skip per Python family
in the local registration, tournament, notification, flow and queue matrix.
All 158 Django and three targeted roster, invitation and deadline browser
cases passed. All 91 requirements, nine backlog categories and 42 Jira
items remain. Public registration and verification delivery remain open.

PR #119 merged into `main` at `6f1ffe3` after hosted verification.

## CN-112 continuation evidence

BIO-708 starts `BIO-708-inspect-live-board-tiles` at `e2471d7` and
incorporates `6f1ffe3` before publication. The existing text
snapshot offers a bounded coordinate form and announces each selected
tile's terrain and robot occupants. Refreshing the snapshot can update a
selected tile's contents. It uses the same current-scope numeric board.

The production build, 158 Django cases and all 35 Chromium cases passed.
The narrow viewport regression inspects a robot tile in an older frame,
refreshes and observes the empty tile, and then reads a wall. All 91
requirement statuses, nine backlog categories and 42 Jira items remain.
Formal accessibility and full nonvisual play-by-play remain open.

PR #120 merged into `main` at `dfd033d` after hosted verification.
The refreshed snapshot case also passed locally with all 158 Django cases.

## CN-113 continuation evidence

BIO-804 starts `BIO-804-pin-hosted-python-patches` at `8cad91b` and
incorporates `dfd033d` before merge. Hosted backend and engine
checks install exactly 3.12.16, 3.13.18, 3.14.10 and 3.15.2 from the
execution lock. The launcher retains existing family-based venv paths.

All four isolated launcher installations reported the expected versions.
The 20 runner tests passed on each exact patch and the eight CI shell
blocks parsed. These versions also ran the preceding 798-case hosted
full integration matrix. All 91 requirement statuses, nine backlog
categories and 42 Jira items remain. Production runtime and OS approval
and the worker image stay open.

PR #121 merged into `main` at `f27f3a8` after hosted verification.

## CN-114 continuation evidence

BIO-803 starts `BIO-803-verify-restore-inputs` at `6f1ffe3` and incorporates
`f27f3a8`. The staging verifier requires the two expected digests,
recomputes them by streaming, and reads the PostgreSQL dump and archive.
It opens no database connection and suppresses contents in diagnostics.

All four verifier tests passed on each exact hosted runtime. A real
disposable PostgreSQL 18.7 dump and tar archive passed before restore,
and the restored data and private file matched the captured originals.
A missing manifest row, changed bytes and a rehashed unreadable archive
were refused. All 91 requirements, nine backlog categories and 42 Jira
items remain. Target-host recovery and operational retention stay open.

PR #122 merged into `main` at `133137f` after hosted verification.

## CN-115 continuation evidence

BIO-710 starts `BIO-710-show-cheese-mine-locations` at `dfd033d` and
incorporates `133137f`. The transport reads mine positions from the
pinned match header. The API exposes two numeric coordinates per mine and an
empty list for older snapshots. The canvas and keyboard inspector distinguish
a mine from cheese on the same tile.

The native game observed the four mine coordinates from the pinned
DefaultSmall map and matched the baseline result. The production build,
158 Django cases and all 35 Chromium cases (53.6 seconds) passed.
All 91 requirement statuses, nine backlog categories and 42 tracked Jira
items remain. Other overlays and production live acceptance stay open.

PR #123 merged into `main` at `893b861` after hosted verification.

## CN-116 continuation evidence

BIO-802 starts `BIO-802-rehearse-graceful-worker-restart` at `f27f3a8` and
incorporates `893b861`. The local worker receives SIGTERM after
publishing an unfinished native board. The active job finishes on its
first delivery and the second round stays queued with zero claims. The
replacement worker drains exactly one round, and subsequent archive
preserves the other tournament's official results and artifacts.

All 21 service cases passed with real engine integration and zero skips
on Python 3.15.2 and JDK 21 in 68.992 seconds before reconciliation.
All 91 statuses, nine backlog categories and 42 Jira items remain.
Forced interruption, target-host supervision and capacity stay open.

PR #124 merged into `main` at `a483731` after hosted verification.

## CN-117 continuation evidence

BIO-710 starts `BIO-710-reject-corrupt-live-snapshots` at `133137f` and
incorporates `a483731`. The private live view returns match metadata
with no board when completion flags, integer dimensions/rounds or time
metadata are invalid. Integer row fields keep their existing output shape.

All 160 Django cases passed against disposable PostgreSQL. The fixtures
exercise nonfinite and overflowing time values, malformed frame fields and
several damaged rows alongside a valid one. All 91 requirement statuses,
nine backlog categories and 42 Jira items remain. Production live acceptance
and additional overlays stay open.

PR #125 merged into `main` at `dd15ac7` after hosted verification.

## CN-118 continuation evidence

BIO-804 starts `BIO-804-verify-live-board-in-smoke` at `893b861` and
incorporates `dd15ac7`. Routine smoke verifies native live boards
and replays with zero skips per locked Python patch. The native check uses
the selected family for sandboxed bots and verifies the recorded runtime.

All 44 live and replay cases passed locally on each exact patch with JDK
21. The six Bash workflow blocks parsed. The preceding full exact-patch
run [46248556152](https://github.com/hixam001/battle-it-out/actions/runs/46248556152)
passed 803 cases without skips on each of 3.12.16, 3.13.18, 3.14.10 and 3.15.2
at `f27f3a8`. All 91 requirement statuses, nine backlog categories and 42
Jira items remain. Target deployment and the supported OS matrix stay open.

PR #126 merged into `main` at `4671d85` after hosted verification.

## CN-119 continuation evidence

BIO-708 starts `BIO-708-address-accessibility-findings` at `893b861` and
incorporates `4671d85`. The fixes raise the contrast of visible labels,
deadlines, match information and headers. The mobile Sign out target is at
least 24 CSS pixels tall, and the incidents region has keyboard scrolling.

Axe-core 4.14.1 scanned 19 public, participant, Organizer and Admin routes at
390 and 1280 pixels. Automated violations declined from 36 affected states
to zero. A further 36 screen states have contrast checks for manual review.
Two targeted Chromium cases, the 38 scans, 158 Django cases and the
production build passed before reconciliation. All 91 requirement statuses,
nine backlog categories and 42 Jira items remain. Manual accessibility,
screen-reader review and full flow acceptance stay open.

PR #127 merged into `main` at `067118b` after hosted verification.

## CN-120 continuation evidence

BIO-EPIC-00 starts `BIO-EPIC-00-reconcile-verified-backlog` at `dd15ac7`
and incorporates `067118b`. Reconciled all 59 proposed Jira rows and
confirmed 17 implemented scopes and 42 open items across nine backlog
categories. The updated tracker records BIO-102 and BIO-304 as verified
development work, with production runtime and deployment tracked in BIO-804.

All 36 pinned-map and real tournament integration cases passed on Python
3.15.2 and JDK 21 with no skips. The exact hosted matrix recorded 803 cases
without skips per runtime before this docs task. The requirement matrix
retains 26 DONE, 56 PARTIAL and 9 TODO. The external Jira keys, production
runtime approval, target host and independent review remain open.

PR #128 merged into `main` at `363713e` after docs-only verification.

## CN-121 continuation evidence

BIO-403 starts `BIO-403-migrate-email-alert-receipts` at `4671d85` and
incorporates `363713e`. Django migration 0003 adds the receipt table.
Alerts and Operations status can share it through the same protected
PostgreSQL configuration. The existing receipt file can be imported
repeatedly without changing already recorded times.

All 163 Django tests passed on disposable PostgreSQL, including new
handoffs across a service restart, legacy parity, concurrent import and
rollback after a process exits before committing. All 25 service tests
passed with real-engine integration and zero skips in 68.445 seconds.
The file-backed service matrix passed 24 of 25 per exact Python patch
with one expected real-engine integration skip. All 91 requirement rows,
nine backlog categories and 42 open Jira items remain. PostgreSQL migration
of the notification outbox and other legacy stores is open.

PR #129 merged into `main` at `124ec84` after hosted verification.

## CN-122 continuation evidence

BIO-403 starts `BIO-403-migrate-notification-outbox` at `363713e` and
incorporates `124ec84`. The opt-in PostgreSQL backend preserves the
existing notification transaction interface and all legacy sections.
The importer refuses to overwrite changed target state. The legacy
file remains available for the staging snapshot.

All 166 Django tests passed on disposable PostgreSQL, including scoped
HTTP and provider fixture parity, concurrent publication and rollback
after an uncommitted process exit. The real two-tournament worker and
maintenance rehearsal passed with the PostgreSQL store enabled in 67.784
seconds. The default service, notification and
queue matrix ran 183 tests on each exact Python patch with two expected
real-engine skips. All 91 requirement rows, nine backlog categories and
42 open Jira items remain. Other legacy stores, further relational schema,
production provider and rollout remain open.

PR #130 merged into `main` at `8877805` after hosted verification.
The first hosted run exposed browser fixture state created by a new HTTP
test. The test was isolated and the final local 166 Django and all 35
Chromium cases passed before the successful hosted rerun.

## CN-123 continuation evidence

BIO-403 starts `BIO-403-migrate-work-queue` at `124ec84` and incorporates
`8877805`. A repeatable import preserves job identities, queues, claims and
incidents. A row lock serializes domain transactions and a partial unique
index rejects a second live job for a work key. The notifications backend
uses the same transaction implementation.

All 169 Django cases and the system and migration checks passed.
The real worker, maintenance, restart and archive rehearsal passed in
69.445 seconds with queue, notifications and alert receipt storage in
PostgreSQL. The default backend suite ran 183 cases on each exact patch
with two expected engine skips. All 91 requirement rows, nine backlog
categories and 42 open Jira items remain. The remaining legacy stores and
production database and capacity evidence remain open.

PR #131 merged into `main` at `09239f3` after hosted verification.

## CN-124 continuation evidence

BIO-404 starts `BIO-404-report-postgres-store-outages` at `8877805` and
incorporates `09239f3`. The shared API boundary returns the redacted
503 envelope for PostgreSQL operational failures. The scoped inbox and
Operations tests use unavailable local connections and verify recovery.

All 171 Django tests passed, with system and model migration
checks. The tests verify that a failed preference update can retry against
the restored connection and preserve the existing generic 500 behavior
for unexpected errors. All 91 requirement rows, nine backlog categories
and 42 open Jira items remain. Target-host outage testing remains open.

The PostgreSQL adapters also normalize operational failures before service
callers can record driver diagnostics. The hosted full integration run
[46252722039](https://github.com/hixam001/battle-it-out/actions/runs/46252722039)
passed all 807 cases without skips on each exact Python patch at `09239f3`.

PR #132 merged into `main` at `25cf914` after hosted verification.

## CN-125 continuation evidence

BIO-803 starts `BIO-803-rehearse-postgres-service-restore` at `8877805`
and incorporates `25cf914`. The disposable capture at the queue PR
head used the existing PostgreSQL custom dump, private file archive and
CN-114 preflight. Recovery into a different database and root matched queue
and notification state, 25 email-alert receipts, file-backed brackets,
readiness and the Admin Operations response. Only the disposable restored
fixture's legacy file copies were moved outside its active directory.

All 91 requirement rows, nine backlog categories and 42 open Jira items
remain. Target-host backup, retention and recovery objectives stay open.

PR #133 merged into `main` at `8800ea9` after its docs-only verification.

## CN-126 continuation evidence

BIO-403 starts `BIO-403-migrate-tournament-state` at `09239f3` and includes
`8800ea9`. Explicit initialization preserves deadlines, idempotency,
optional notice receipts and legacy audit. The shared SQL transaction
distinguishes an older snapshot without notice receipts from a snapshot
with an empty receipt collection.

All 174 Django cases, the system check and the migration drift check
passed. The disposable native two-tournament round, graceful worker
restart and isolated archive passed with all four optional stores in
PostgreSQL (64.510 seconds). The 42 open Jira items, all nine backlog
categories and all 91 requirement rows remain. Registration, submissions,
match and bracket state and the replay index still use the legacy stores.

PR #134 merged into `main` at `ad189e0` after its hosted checks passed.

## CN-127 continuation evidence

BIO-403 starts `BIO-403-migrate-registration-rosters` at `8800ea9` and
rebases onto `ad189e0`. Existing roster import receipts contain an escaped
separator that PostgreSQL jsonb rejects. The registration adapter uses
PostgreSQL json columns so actual legacy receipts and their retries are
preserved. Registration keeps its existing lock order and domain checks.

All 177 Django cases and system and migration checks passed. The native
two-tournament worker drain, restart and archive passed with all five
optional stores in PostgreSQL in 57.341 seconds. All 91 requirement rows,
nine backlog categories and 42 Jira items remain. Submissions, orchestration,
brackets and the replay index still use the legacy stores. Production
rollout, relational normalization and the public registration flow stay open.

PR #135 merged into `main` at `efe157a` after its hosted checks passed.

## CN-128 continuation evidence

BIO-404 starts `BIO-404-probe-postgres-service-stores` at `ad189e0` and
includes `efe157a`. The web readiness route uses the same configured
PostgreSQL service connections, groups identical DSNs and checks schema
access and initialization with read-only queries. Readiness responses
redact dependency diagnostics and preserve liveness.

All 179 Django cases, the system check and migration drift
check passed. The 42 open Jira items, 91 coverage rows and all nine
backlog categories remain. Worker and deployment monitoring, filesystem
availability and production transport and capacity acceptance stay open.

PR #136 merged into `main` at `0ad947e` after its hosted checks passed.

## CN-129 continuation evidence

BIO-606 starts `BIO-606-serialize-replay-registration` at `ad189e0` and
includes `0ad947e`. Both replay writers verify their staged file before
one wins the commit lock. A competing collector with the same content
returns that record. Conflicting content is refused while the saved
digest, bytes and timestamp survive.

The focused replay suite passed 43 unit cases per local Python family.
All 44 cases passed with the native integration enabled on Python 3.15
(11.908 seconds, zero skips). The 42 open Jira items, nine backlog
categories and all 91 requirement rows remain. Replay indexing,
target-host recovery and production retention stay open.

PR #137 merged into `main` at `5a8deac` after its hosted checks passed.

## CN-130 continuation evidence

BIO-403 starts `BIO-403-migrate-submission-registry` at `ad189e0`
and rebases onto `5a8deac`. PostgreSQL stores version
metadata, leases, validation, team state, pins and audit. Existing
upload receipt keys round-trip through PostgreSQL json. Source bytes
continue to use private, hash-checked files.

All 182 Django cases plus system and migration checks
passed. A disposable native worker drain, restart and archive passed
with all six configured stores in PostgreSQL in 56.934 seconds.
All 91 coverage rows, nine backlog categories and 42 Jira items remain.
The replay vault index, match and bracket adapters and production private
storage and rollout remain open.

PR #138 merged into `main` at `03bfa80` after its hosted checks passed.

## CN-131 continuation evidence

BIO-403 starts `BIO-403-migrate-replay-vault-index` at `efe157a` and
incorporates `03bfa80`. The optional index preserves replay metadata,
archive markers, purge receipts and incident history. Private bytes
continue to be verified from the vault, and the existing filesystem
purge locks coordinate housekeeping.

All 185 Django cases, system and migration checks passed. The native
two-tournament worker drain, restart and archive passed with all seven
configured stores in PostgreSQL (57.340 seconds). The 42 open
Jira items, nine backlog categories and all 91 requirement rows remain.
Match/bracket storage, production private storage and rollout remain open.

PR #139 merged into `main` at `582d195` after its hosted checks passed.

## CN-132 continuation evidence

BIO-403 starts `BIO-403-migrate-match-orchestration` at `0ad947e` and
incorporates `582d195`. Persist matches, attempt leases, map pools,
brackets, series and incident history under the existing shared transaction
contract. The main worker, standalone worker and web runtime use the same
configured adapter. Readiness verifies the enabled connection and import.

All 188 Django cases, system and migration checks passed. The two
tournament native worker drain, replacement and archive passed using all
eight PostgreSQL stores (58.064 seconds). All 42 open Jira items,
nine categories and 91 requirement rows remain. Full relational normalization,
database-wide library parity and production cutover still require work.

PR #140 merged into `main` at `4b7f8f2` after its hosted checks passed.

## CN-133 continuation evidence

BIO-804 starts `BIO-804-verify-postgres-native-service` at `5a8deac` and
incorporates `4b7f8f2`. The routine engine workflow adds a disposable
PostgreSQL job service and runs the existing real worker drain, restart and
archive fixture with all eight PostgreSQL store adapters enabled.
The test runs on the exact primary interpreter and rejects skips.

The workflow parsed and its shell steps passed syntax checks. The same
new step body ran locally with disposable PostgreSQL, JDK 21 and
CPython 3.15.2 (56.907 seconds, zero skips). All nine backlog categories,
42 Jira items and 91 requirement rows remain. Production supervision,
deployment and target capacity still need evidence.

Hosted run [46284617629](https://github.com/hixam001/battle-it-out/actions/runs/46284617629)
passed the PostgreSQL native worker lifecycle on Python 3.15.2 in 95.023
seconds with zero skips.

PR #141 merged into `main` at `71b995d` after its hosted checks passed.

## CN-134 continuation evidence

BIO-803 starts `BIO-803-rehearse-all-postgres-stores` at `03bfa80`
and incorporates `71b995d`. The disposable rehearsals on the
combined candidate and merged commit `4b7f8f2` seeded legacy state
and imported all eight stores into one PostgreSQL database. All eight
stores matched the original state. The custom dump
and private archive passed the backup preflight. Restoration into a
different database and root matched all eight stores, including 24
failed-email receipts, with the old store copies outside the active
fixture. Readiness, Admin Operations, verified download hashes and
official attempt-log responses matched. Maintenance deleted a stale
archived replay copied into that restored fixture.

On `4b7f8f2`, all 35 browser cases passed against all eight enabled stores
with the default JSON store copies outside the running fixture. The 42 open
Jira items, nine backlog categories and 91 requirement rows remain.
Target-host scheduling, retention, recovery objectives and production
rollback approval stay open.

PR #142 merged into `main` at `4542580` after its docs-only verification.

## CN-135 continuation evidence

BIO-802 starts `BIO-802-verify-sql-worker-redelivery` at `582d195` and
incorporates `4542580`. The existing simulated game crash
runs against migrated queue and match stores in a test database.
The replacement defers until the original match lease expires, then
records worker loss, preserves pinned inputs and advances each winner
once. A second queue delivery leaves the PostgreSQL match and bracket
state identical.

All 189 Django cases and system and migration checks passed. The 42 open
Jira items, nine categories and all 91 requirement rows remain. Hard
interruption with a native process on the target host and throughput
acceptance require separate verification.

PR #143 merged into `main` at `640c280` after its hosted checks passed.

## CN-136 continuation evidence

BIO-409 starts `BIO-409-check-worker-postgres-dependencies` at `4b7f8f2`
and incorporates `640c280`. When worker PostgreSQL storage is
configured, the operator command checks the actual table targets and
required initial row using the same Boolean probe as web readiness.
The worker excludes the alerts-only receipt store, and the web checks it.

The real CLI returned exit 2 before initialization, 0 after import, 2
on a missing worker socket, and 0 after restoring the connection in a
disposable cluster. JDK 21 and the pinned Python sandbox checks passed.
At merged baseline `4b7f8f2`, the file-backed full engine run
[46284718341](https://github.com/hixam001/battle-it-out/actions/runs/46284718341)
passed 808 cases with zero skips on each locked Python patch.

All 190 Django cases and system and migration checks passed. Each local
Python family also passed 20 service units with the native case tested
separately. All 42 open Jira items, 91 requirement rows and nine backlog
categories remain. Target deployment, supervision and alert delivery
still require their production decisions and acceptance.

PR #144 merged into `main` at `0fcf421` after its hosted checks passed.

## CN-137 continuation evidence

BIO-403 starts `BIO-403-read-postgres-snapshots-without-writer-lock` at
`71b995d` and incorporates `0fcf421`. The PostgreSQL record
adapter uses a read-only repeatable-read transaction for snapshots.
A second database connection verifies that a held state row lock
does not block a snapshot, and a write between its metadata and
record queries becomes visible on the next snapshot.

All 191 Django cases plus system and migration checks passed. The
native worker drain, restart and archive passed with all eight
PostgreSQL stores (60.905 seconds). All 42 open Jira items,
nine categories and 91 requirement rows remain. Capacity benchmarks,
relational normalization and production rollout stay open.

PR #145 merged into `main` at `b7a3f2d`.

## CN-138 continuation evidence

BIO-604 starts `BIO-604-admin-incident-recovery` from merged `b7a3f2d`.
Current Admins can resume an official paused match, or return an eligible
dead job to the queue, after confirming the current incident and giving a
reason. Match recovery grants a fresh 10-attempt budget and queues the
already-started round. The audit feed records the actor, time and reason.
The existing worker preserves the pinned map, bot versions, attempts and
winner advancement. A queued recovery job observes the original pause
if the match write fails before commit.

All 192 Django tests and schema checks passed. All 35 Chromium cases passed
with PostgreSQL match and queue stores enabled. The frontend production
build passed. The backend unit command ran 808 cases on Python 3.15.2,
with 760 passing and 48 expected integration skips. The selected bracket
and queue suites passed all 44 cases with native integration enabled on
Python 3.15.2 and JDK 21. The local Jira tally
is 20 implemented scopes and 39 open items across the nine backlog
categories. All 91 requirement statuses are retained. Target-host recovery
remains open. The owner will handle Supabase migration and email later.

## CN-139 continuation evidence

BIO-406 starts `BIO-406-enforce-current-organizer-assignments` at `b7a3f2d`
and incorporates `749f9a5`. Tournament and roster authorization uses the
current Organizer assignment for creators, including for creation retries.
The existing draft assignment and its interrupted-write retry still work.
The normal approval submission remains with the currently assigned creator.

The three regression cases failed before the library change. The backend
ran 810 cases on Python 3.15.2 with 762 passes and 48 expected integration
skips. All 21 service cases passed with native engine integration, and all
192 Django tests, system and migration checks passed. The 39 open items,
nine backlog categories and 91 requirement statuses remain. Access revision
and administration routes remain BIO-406 work. The owner authorized merging
verified PRs targeting `main` for the backlog run.

## CN-140 continuation evidence

BIO-406 starts `BIO-406-manage-organizer-assignments` from `a695f40`. Codex
wrote the first draft and stopped at its usage limit before running it; Claude
finished it on 2026-12-01. The first run failed two tests because the list
route called the number parser without its maximum. The operator command's new
deleted-tournament check also blocked revocation, which is allowed again.

All 197 Django tests plus system and migration checks passed on a disposable
PostgreSQL cluster. The concurrency test failed three of three runs with the
revision row lock removed and passed five of five with it. The backend ran 810
cases on Python 3.15.2 with 762 passes and 48 expected integration skips. The
39 open items, nine backlog categories and 91 requirement statuses remain.
Chromium and native engine checks were left to the hosted PR run.

## CN-141 continuation evidence

BIO-405 starts `BIO-405-public-registration` from merged `16b3cfa`. The roster
`claim` accepts an account check that runs only for a right email and code pair.
Registration derives a stable roster user id from the email, so an interrupted
request completes on retry. Accounts stay inactive until the signed token and
the registration password arrive.

All 213 Django tests and system and migration checks passed on a disposable
PostgreSQL 18.7 cluster. The registration race test passed five of five runs
and failed five of five with the advisory lock removed. The backend library
result is in the handoff. Registration screens, a provider and recovery remain.
The 39 open items, nine backlog categories and 91 requirement statuses remain.

## CN-142 continuation evidence

BIO-702 adds the registration and verification screens in
`frontend/src/account.tsx`. All 36 Chromium cases passed locally against a
disposable PostgreSQL database, and the production build passed. Screenshots at
390 and 1280 pixels were reviewed; they exposed low-contrast sign-in error
text, now fixed and asserted. The 39 open items, nine categories and 91
requirement statuses remain.

## CN-143 continuation evidence

BIO-410 adds nine permission matrix tests. All 222 Django tests and system and
migration checks passed. Removing the analytics scope check or the Operations
Admin check made the matrix fail. Removing the web staff flag on rosters did
not, because the registration library enforces staff scope itself. No
permission defect was found. The 39 open items, nine categories and 91
requirement statuses remain.

## CN-144 continuation evidence

The acceptance run passed locally on Python 3.15.2, JDK 21 and a disposable
PostgreSQL 18.7 cluster in 82 seconds: registration through two real rounds,
archive and audit with no open incidents or dead jobs. The permission matrix PR
is #151, merged into `main` after its hosted checks passed. The 39 open items, nine categories and 91 requirement statuses remain.

## CN-145 continuation evidence

All 226 Django tests (the web acceptance case skipped), 815 backend unit cases
on Python 3.15.2 with 48 expected integration skips, the production build and 37
Chromium cases passed. SRD-068 moved to DONE and BIO-REQ-18 to PARTIAL: 27
DONE, 57 PARTIAL, 7 TODO. The 39 open items and nine categories remain.

## CN-146 continuation evidence

All 233 Django tests (web acceptance skipped), 820 backend unit cases on Python
3.15.2 with 48 expected integration skips, the production build and 38 Chromium
cases passed. SRD-065 and SRD-066 are DONE and SRD-067 PARTIAL. The 39 open
items and nine categories remain.

## CN-147 continuation evidence

All Django tests, the production build and 39 Chromium cases passed with the
assignment screen. The 39 open items and nine categories remain.

## CN-148 continuation evidence

The production build and all 41 Chromium cases passed, including two new
accessibility cases covering 17 states at two widths. They failed on three
states when the sign-in error colour fix was reverted. Manual accessibility
work and the 39 open items remain.

## CN-149 continuation evidence

All Django tests passed. The deletion unit templates passed
`systemd-analyze verify` with local paths, and the processor ran against a
fresh disposable database. No unit was installed. The 39 open items remain.
