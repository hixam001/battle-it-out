# Battle It Out --- Jira breakdown of BIO-EPIC-04 to BIO-EPIC-08

**Version:** 1.2 (proposed numbering; CN-028 activated feature scope)\
**Date:** 2026-11-26\
**Change notices:** CN-024, CN-026–030 in `CHANGE_NOTICES.md`\
**Audience:** the project owner and contributors who must order the remaining work and open the matching Jira issues.

PRD §10 and PROJECT_PLAN §6 define the tasks of BIO-EPIC-00 to BIO-EPIC-03 and leave the later epics "to be broken down". This file does that. It follows the ID scheme of PRD §10: a Jira key is `BIO-NNN` and the hundreds digit is the epic number. **These numbers are proposed.** If the tracker assigns other numbers, change them here and in the references (never give one number two meanings).

## How to read this

- **Covers** lists requirement IDs (`SRD-nnn`, `BIO-REQ-nn`, `BIO-NFR-nn`) of `REQUIREMENTS_COVERAGE.md`, and the test cases of `TEST_PLAN.md`. A requirement is closed only when its row in the coverage matrix says so.
- **State today** records repository evidence. The table has 59 proposed keys, with 17 locally implemented scopes and 42 open items:
  - **Library done**: the rules exist as a tested library with JSON-file stores (`backend/...`, named by its change notice). What remains is the layer around it. It is not accepted by the owner or reviewed independently.
  - **Not started**: no code exists.
  - **Owner first**: an open decision (`DEC-nn`) must be answered before the task can be finished. Nothing is invented here; the default in force is named where one exists.
- **Needs** names the tasks (and decisions) that must come first. A task with no entry can start as soon as the epic starts.
- Every task needs: tests that were run (unit, plus the integration or security tests named in `TEST_PLAN.md`), the coverage rows updated in the same pull request, and no claim without evidence (PRD §12).
- What each existing library still lacks is listed in `REQUIREMENTS_COVERAGE.md` and the backlog in `handoff.md`; this file only orders it.

## Earlier epic work and verification

These keep their original keys. They are listed because later epics wait for them; no new key is created.

| Key | Open part | State today | Needs |
|---|---|---|---|
| BIO-204 | Benchmark the limits on target hardware and publish the fixed numbers | Interim profile and repeatable local control command with runtime and usage evidence (CN-005/087) | Approved target hardware, representative bots and maps, and DEC-04 sign-off |
| BIO-203 | Independent review of the sandbox (SR-06) | Self-review only | A reviewer outside the project |
| BIO-303 | House bots and their bracket algorithm; the qualification cutoff draw (SRD-027) | Refused on purpose; no draw | Owner first: DEC-06, DEC-14 |
| BIO-304 | Re-verify the pinned map pool before each round | **Implemented (CN-080/104/109):** round start and the configured worker check stored map pins. Damaged catalogues give structured failures, and the worker verifies the configured Java JAR digest. The real tournament and map cases passed with no skips | Production JAR configuration is tracked in BIO-804 |
| BIO-306 | New random seed on a retry (TC-04); a real Admin alert channel | Seed is not controllable in the engine; alert is a function | Engine change or an accepted waiver; BIO-409 for the channel |
| BIO-305 | Replay endpoint, object storage, player | Vault (CN-012) and private download (BIO-605 / CN-032); object storage and player open | BIO-408, DEC-10 |
| BIO-102 | Verify clean development setup on Python 3.13 and 3.15 | **Implemented (CN-025/113/118):** reproducible local launchers and exact hosted Python 3.12–3.15 checks. All 803 full integration cases passed without skips on each exact hosted patch | Production patch approval and supported OSes are tracked in BIO-804 and DEC-03 |

---

## BIO-EPIC-04 --- Backend foundation (P1)

**Exit gate (PRD):** API permission and persistence tests pass (TC-07, part). CN-028 resolves the application stack part of DEC-11; production providers/deployment and the complete core backend exit gate remain open.

| Key | Task | Covers | State today | Needs |
|---|---|---|---|---|
| BIO-401 | Decide and record the stack: language/framework, database, email provider and domain, object storage, hosting, session model, pagination style. Approve the proposed stack in the technical documentation | DEC-11; API_CONTRACT §1, §9 | **Partially decided (CN-028):** Django/DRF + PostgreSQL and React/TypeScript approved; hosting/email/object storage and remaining production choices open | Owner |
| BIO-402 | Database schema and migrations from `DATA_MODEL.md` (entities, states, constraints, matrices); constraints that the libraries enforce in code become database constraints | BIO-NFR-04, BIO-NFR-06; TC-07 | Feature auth/identity/assignment/dispute/audit/receipt/limiter schema migrated (CN-028). The email-alert receipt table enforces unique delivery identifiers (CN-121). Full legacy-library schema remains open | BIO-401 |
| BIO-403 | Replace the JSON-file stores of the libraries behind their existing interfaces (submission registry, work queue, tournaments, registration, notifications, orchestrator and bracket, replay vault index). Keep every library test passing on the new store; add a crash and concurrency test per store | SRD-012, SRD-053; BIO-NFR-04 | Optional PostgreSQL storage and repeatable import for the work queue, notifications and email-alert receipts (CN-121–123). Other libraries still use the JSON stores | BIO-402 |
| BIO-404 | API skeleton: `/api/v1`, error envelope with `request_id`, status mapping (`400` to `503`), idempotency keys, pagination, optimistic concurrency (`expected_version`), health | API_CONTRACT §1 | Feature REST routes/scoped idempotency (CN-028); common errors, request IDs and liveness (CN-029); PostgreSQL connection and schema readiness (CN-051/086). API operational failures use a redacted 503 (CN-124). Pagination, global idempotency/concurrency, remaining core routes and production readiness remain open | BIO-401 |
| BIO-405 | Accounts and sessions: create an account from a verified registration claim, password hashing, email verification, login, logout, `GET /me`, rate limiting on login and code claims, CSRF as the chosen model requires | SRD-039, SRD-040; BIO-REQ-11; API_CONTRACT §2 | Native Django sessions, CSRF, provisioned accounts, failure-only login limits and a current-scope `/me/` read (CN-028/093/096). Public registration, verification and recovery remain open | BIO-401, BIO-404 |
| BIO-406 | Roles and tournament scope: user and role records, **Organizer assignment records**, policy functions, one place that builds the `Actor` each library takes, server-side check on every operation, safe `404` for hidden resources. Close the contract gap: add the user, role and Organizer-assignment endpoints to `API_CONTRACT.md` (open question: may one user hold several roles) | BIO-REQ-11, BIO-NFR-05, SRD-063; TC-07 | CN-026 contract proposal remains; feature-scoped identity/explicit assignment/current Actor adapter and operator provisioning implemented (CN-028), not the complete global role API/policy | BIO-404, BIO-405; owner reviews CN-026 and role policy before implementation |
| BIO-407 | Append-only audit log: permanent, written in the same transaction or a durable outbox, read by role and tournament scope, kept after a tournament is deleted. Feed it from the audit entries, series history and incidents the libraries already keep | SRD-062, SRD-063, BIO-NFR-06; TC-07 | PostgreSQL feature history is append-only, with a readiness check for its triggers (CN-028/094). Scoped audit includes series history and the three incident stores used by Admin operations (CN-042/048/050). Permanent legacy migration and full purge/recovery remain | BIO-402 |
| BIO-408 | Private file storage: submissions and replays outside the web root, streamed after authorization, short-lived private URLs, no long-lived public link; the 256 KiB upload cap (interim) confirmed | BIO-NFR-08, SRD-056, SRD-058, BIO-REQ-08 | Scoped, verified streaming for replay and source/bundle downloads (CN-032/085). Full object storage, short-lived private storage URLs, retention and production caps remain open | BIO-401 |
| BIO-409 | Run the services: the queue worker (`--notify`), the deadline timer (`scheduler.tick`), `deliver_emails` and `housekeeping` as supervised processes with configuration; a real Admin alert channel for dead jobs, given-up emails and retry caps; a worker image with pinned runtime | SRD-002, SRD-006, SRD-007, BIO-NFR-03; PROJECT_PLAN D5 | Configured worker/maintenance/email/alert processes, systemd template and real subprocess lifecycle (CN-027). The local worker preflight checks runtime, map catalogue and sandbox startup (CN-097). Production deployment, provider/channel and pinned image remain open | BIO-403 for production; interim wiring is stack-neutral |
| BIO-410 | Permission and persistence test suite for the exit gate: role by scope matrix, cross-tournament IDOR, restart and recovery of every store, duplicate delivery of a job | TC-07; security tests of TEST_PLAN §4 | Feature PostgreSQL HTTP/permission/CSRF/rollback tests implemented (CN-028); full epic exit suite remains open | BIO-406, BIO-407 |

## BIO-EPIC-05 --- Registration and submissions (P1)

**Exit gate (PRD):** the participant flow passes with privacy and deadline rules (TC-06, TC-02 over the API).

| Key | Task | Covers | State today | Needs |
|---|---|---|---|---|
| BIO-501 | Roster endpoints: import, correct an unregistered entry, staff report with exclusions | SRD-038, BIO-REQ-13; API_CONTRACT §4 | **Implemented (CN-044):** current scoped staff, audited idempotent CSV/JSON import, optimistic correction and private report [PR #52](https://github.com/hixam001/battle-it-out/pull/52) | CN-020 format and size limits remain the interim defaults |
| BIO-502 | Invitation codes over the API: issue (Admin or assigned Organizer), revoke and replace (Admin only), list; **delivery of a code to its participant**; claim and confirm endpoints that use the failed-attempt limiter with the real source address | SRD-039, SRD-040, SRD-041, SRD-043; TC-06 | Staff HTTP list, issue, revoke and replace (CN-049). Console revoke/replace (CN-060) and staff initial issuance (CN-064). Public claims, confirmation and automated delivery remain open | BIO-405, BIO-406, BIO-607 for the email |
| BIO-503 | Team endpoints: team view (no emails), roster display, captain and members; team size and name-edit policy applied | SRD-042; DEC-12; API_CONTRACT §4 | **Implemented (CN-045):** current scoped, contact-free team profile from the verified roster. Existing size, captain and claim-lock rules apply [PR #53](https://github.com/hixam001/battle-it-out/pull/53) | Final DEC-12 policy and account deletion are tracked separately |
| BIO-504 | Upload endpoint: multipart with one `bot.py` or flat Python ZIP, size cap (`413`), media type (`415`), actionable static failures (`422`), stored deadline, check queued by `tournament_flow.upload` | SRD-004, SRD-050, SRD-054, BIO-REQ-14; TC-02 | **Implemented (CN-040):** current scoped captain, validated multipart shape, explicit error mapping, persisted static findings, idempotent upload and queue. Final cap approval and production acceptance remain [PR #48](https://github.com/hixam001/battle-it-out/pull/48) | BIO-404, BIO-406, BIO-408 |
| BIO-505 | Submission read endpoints: history, validation result, download (team and assigned Organizer, staff reads audited), manual activation only if the owner wants it (default: latest valid is active) | SRD-051 to SRD-053, SRD-056, SRD-057; API_CONTRACT §5 | Complete (CN-036): scoped history with match IDs, validation details and source/bundle downloads; staff reads audited. Latest valid activation applies automatically [PR #44](https://github.com/hixam001/battle-it-out/pull/44) | Verified against the existing BIO-504 upload path (CN-028) |
| BIO-506 | Privacy tests over HTTP: another team's source, another tournament, guessed ids, path traversal and odd filenames, ZIP rejection, Organizer cannot change or activate | SRD-058, BIO-NFR-08; TC-07 | HTTP team/foreign-scope/staff-write privacy and bundle path tests implemented (CN-028); full production/security matrix still open | BIO-504, BIO-505 |
| BIO-507 | Registration and deadline transitions end to end (TC-06): unknown email, bad and expired code, retry after a failure, verification, extension keeps unused codes, close, exclusion at the deadline, with notices | SRD-041, SRD-044, SRD-054; TC-06 | Library tests cover the deadline under the write locks, plus successful retry after an extension (CN-020/021/111). Public flow acceptance remains open | BIO-502, BIO-504 |
| BIO-508 | Account recovery and resend of the verification email, at the smallest scope the owner approves | DEC-13 | Owner first | Owner |

## BIO-EPIC-06 --- Tournament operations (P1)

**Exit gate (PRD):** Admin and Organizer lifecycle tests pass (TC-07, TC-08).

| Key | Task | Covers | State today | Needs |
|---|---|---|---|---|
| BIO-601 | Tournament endpoints: create, list and get by role, edit with `expected_version`, submit for approval, approve, reject with a reason, resubmit | SRD-030 to SRD-033, BIO-REQ-12, BIO-REQ-15; API_CONTRACT §3 | **Implemented (CN-047):** scoped HTTP lifecycle with explicit creator assignment, version checks and manual registration opening | Approval notices are BIO-607 and staff screens are BIO-707 |
| BIO-602 | Deadline endpoints: extend (reopens uploads, count of affected participants in the answer) and emergency override; call `notify_notice` after each | SRD-034 to SRD-037; DEC-08 | **Implemented (CN-041/059):** confirmed Admin actions and console, durable audit and publication, affected account count, maintenance retries. Provider deployment remains open [PR #49](https://github.com/hixam001/battle-it-out/pull/49) | BIO-601, BIO-607 |
| BIO-603 | Bracket and round endpoints: generate (the timer does it at the deadline), start a round (Organizer, one at a time), bracket and match views, map pool chosen and stored per tournament, tie-break and coin-flip data for display | SRD-020 to SRD-028, BIO-REQ-07; API_CONTRACT §6 | Complete (CN-034/038): scoped reads and staff map selection, confirmed draw and sequential round start. UI and house-bot/qualification policies remain separately tracked [PR #46](https://github.com/hixam001/battle-it-out/pull/46) | Existing explicit staff scope and worker queue |
| BIO-604 | Admin operations on trouble: list and resume a paused match (who may resume is open), revive a dead job, read incidents; an Admin console of what is stuck | SRD-011, BIO-REQ-09, BIO-REQ-15 | Read-only operations API and `/admin` console with incidents, dead jobs and current worker and email counts (CN-028/068/099). Resume and revival controls depend on recovery authority policy | BIO-409, BIO-406 |
| BIO-605 | Replay and log endpoints: authorized replay before archive, `404`/`410` rules, and role-scoped logs | BIO-REQ-08, SRD-063; API_CONTRACT §6 | **Implemented (CN-032/046):** verified private replay downloads and scoped structured attempt logs [PR #54](https://github.com/hixam001/battle-it-out/pull/54) | Browser playback remains BIO-705/DEC-10; production retention and storage are follow-up work |
| BIO-606 | Archive and retention jobs: archive endpoint (Admin or assigned Organizer by rule), scheduled `purge_pending`, vault backups | SRD-070; TC-08 | Scoped archive, staff receipts and shared purge recovery (CN-035/066/079), including archive during replay collection (CN-082/084) and cleanup during a map catalogue outage (CN-105). Production scheduling, worker-output retention and target-host vault recovery remain | BIO-409, BIO-803 |
| BIO-607 | Notification endpoints and delivery: feed, read, preferences; announcements written by an Organizer; a real email provider adapter; mandatory security emails (owner decides which); the TC-08 provider-outage drill | SRD-060, SRD-061, BIO-REQ-16, BIO-NFR-07; TC-08; API_CONTRACT §7 | Recipient inbox, deadline notices, staff announcements, Organizer approval decisions and scoped dashboard dispute notices (CN-030/031/041/052/057/088/089). The sender checks preferences immediately before handoff and matches receipts to delivery attempts (CN-110). PostgreSQL notifications and email-alert receipts are available for staging (CN-121/122). General staff inboxes, provider deployment, retention and outage drills remain | BIO-401, BIO-409; owner: CN-022 D2/D3/D5 |
| BIO-608 | Account deletion lifecycle: request queued while the team competes, cancel, execute when inactive, remove from rosters with results unchanged, captain transfer (DEC-07 for no successor) | SRD-065 to SRD-067, BIO-REQ-18; TC-07; FLOW-07 | Not started | BIO-406; owner: DEC-07 |
| BIO-609 | Team deletion after archive and Admin-only restore; permanent tournament deletion (Admin only, audit kept) **including the data other libraries hold** (`purge_tournament` of registration, notifications, registry, flow, bracket) | SRD-068, SRD-069, BIO-REQ-18; TC-07; FLOW-08 | Library done for tournaments and replays; the rest not started | BIO-407, BIO-608 |
| BIO-610 | Audit log read endpoint for a tournament and for the Admin | SRD-062, SRD-063; API_CONTRACT §7 | **Implemented (CN-042/058/073):** paginated scoped and global audit APIs and staff console views, including retained deleted-tournament entries in the global Admin feed [PR #50](https://github.com/hixam001/battle-it-out/pull/50) | BIO-407 owns permanent storage and remaining history sources |
| BIO-611 | Lifecycle test suite for the exit gate: approval flow, extension notices with email off, archive removes replays and keeps results, destructive actions need reason and confirmation | TC-07, TC-08 | Local browser and HTTP coverage includes staff approval, confirmed deadline actions with email off, replay purge and stable results (CN-055/056/066/074). Deletion and production recovery still gate acceptance | BIO-601 to BIO-610 |

## BIO-EPIC-07 --- Website and participant UI (P1)

**Exit gate (PRD):** usability and end-to-end acceptance complete. CN-028 activates local feature/landing work while the execution gate remains open; the tasks below are ordered so that each screen needs only endpoints of the earlier epics. Design work follows `PRODUCT.md` and the `impeccable` skill (a `DESIGN.md` is recorded from the first finished screens).

| Key | Task | Covers | State today | Needs |
|---|---|---|---|---|
| BIO-701 | Frontend foundation: stack (BIO-401), design tokens and `DESIGN.md`, routing and guards by role, API client with the error envelope and `request_id`, accessible components, mobile and keyboard baseline | BIO-NFR-12; APP_FLOW §7 | Complete (CN-028/031/037): React/TypeScript/Vite foundation, shared API client, direct route guards and desktop/mobile keyboard tests. Product-wide acceptance remains BIO-708 [PR #45](https://github.com/hixam001/battle-it-out/pull/45) | Approved stack and BIO-404 error envelope |
| BIO-702 | Account screens: `/login`, `/register` (email, code, password, verification), `/account/settings` (email toggle, deletion request and cancel) | SRD-039, SRD-060, SRD-065; FLOW-03, FLOW-07 | Dedicated session sign-in and linked-participant email settings (CN-028/069/070). Public registration, verification and deletion actions remain open | BIO-405, BIO-502, BIO-608 |
| BIO-703 | `/dashboard`, `/notifications`, tournament overview with deadlines and notices | SRD-060, BIO-REQ-17, BIO-NFR-12 | Delivered locally (CN-031): dashboard status/deadlines/notices, recipient inbox, read/unread paging and email preference. Staff notices and deployment are tracked separately | BIO-607 recipient API (CN-030) |
| BIO-704 | `/participant/team` and `/participant/submissions`: upload, validating, valid, invalid with reasons, locked after the deadline, history | SRD-050 to SRD-054, BIO-NFR-12; FLOW-04 | **Implemented (CN-053):** private verified roster and bracket standing, captain-only upload form, explicit deadline lock, active version and expandable validation findings | Formal accessibility and full flow acceptance remain BIO-708 |
| BIO-705 | Bracket, results and match detail: pending, running, retrying, completed; tie-break maps and the coin flip shown and explained; match logs, replay page and player | SRD-026, SRD-028, SRD-063, BIO-REQ-17; FLOW-06 | Scoped bracket and recorded map order, series details, coin flip, native replay download, structured logs and result notice links (CN-054/071/081/091). Browser player, raw engine scores and full acceptance remain open | BIO-603, BIO-605, DEC-10 |
| BIO-706 | Organizer screens: new tournament, manage and resubmit, roster import and correction, rounds, teams and source download | BIO-REQ-15; FLOW-02, FLOW-03, FLOW-05 | **Implemented locally (CN-056/061–064):** assigned tournament lifecycle, roster and first code issuance, rounds, team directory and audited source downloads | Public invitation claims are BIO-502, deletion is BIO-609 and formal acceptance is BIO-708 |
| BIO-707 | Admin screens: approvals, tournament management, deadlines and overrides, invitations, incidents and stuck jobs, global audit | BIO-REQ-15, SRD-062; FLOW-02, FLOW-03, FLOW-08 | Read-only incident triage, approvals, audit, deadline controls, invitations, tournament settings, archive, roster and teams (CN-028/055/058–060/064–068). Incident recovery remains open | BIO-502, BIO-602, BIO-604, BIO-606, BIO-610 |
| BIO-708 | Usability and end-to-end acceptance: scripted walk of FLOW-01 to FLOW-08 for each role, accessibility check, copy review (English wording of notices is unreviewed) | BIO-NFR-12; TEST_PLAN §5 | Local desktop/mobile browser and keyboard checks, including current console navigation and focus (CN-028/037/072), a live board text snapshot with tile inspection (CN-101/112), and staff deadline input checked across timezone transitions (CN-103). Axe-core flagged zero automated violations across 38 scanned screen states after contrast, focus and mobile target fixes (CN-119). Complete FLOW-01–08 and formal accessibility acceptance remain | BIO-702 to BIO-707 |
| BIO-709 | Public landing page | BIO-REQ-19 | **Active, local implementation (CN-028):** React page with responsive/keyboard checks; public deployment/branding acceptance remain open | Owner activated; hosting remains open |

## BIO-EPIC-08 --- QA, pilot and production (P0 launch gate)

**Exit gate (PRD):** the go-live checklist is signed off; no open Blocker or Critical defect (TEST_PLAN §7).

| Key | Task | Covers | State today | Needs |
|---|---|---|---|---|
| BIO-801 | Security test pass: IDOR, authorization matrix, upload abuse, rate limiting, SQL injection, XSS, CSRF, audit tampering, bot escape and exhaustion; **an independent review** of the sandbox and the web layer; every Blocker and Critical closed | BIO-NFR-01, BIO-NFR-05, BIO-NFR-06; TEST_PLAN §4 | Sandbox self-review only (CN-008) | BIO-410, BIO-708; a reviewer |
| BIO-802 | Reliability and load tests: repeated matches on one worker, a worker crash during a match, queue redelivery and duplicate completion, several tournaments, database, object-storage and email-provider outages; capacity numbers and more than one host (engine port is fixed today) | BIO-NFR-11, BIO-NFR-02; TEST_PLAN §4 | Worker-loss and redelivery regression across both leases (CN-083). Real-service rehearsal queues two tournaments, verifies a graceful worker drain during a live game, then uses a replacement worker and verifies isolated archive (CN-092/116). Scoped API reads and writes recover from a local PostgreSQL outage (CN-124). Target-host interruption, outages and capacity remain | BIO-409, BIO-403 |
| BIO-803 | Backups and a tested recovery: database, submissions, replay vault; restore in staging without breaking match references; replay purge recovery | BIO-NFR-09; TC-08; DEC-13 | Disposable PostgreSQL and state restore rehearsals (CN-033/079), including stale archived replay cleanup and unchanged official results. CN-102 verifies retained match logs and pinned submissions at a new state root. CN-106 covers replays still awaiting collection when the worker directory is restored. Preflight verifies both artifacts before restoration (CN-114). Staging recovery preserves PostgreSQL queue, notifications and alert receipts, and the file-backed bracket (CN-125). Target-host backups, retention and recovery objectives remain open | BIO-403, BIO-408 |
| BIO-804 | Deployment: environments (development, staging, production), worker image with pinned runtime and engine, secrets, TLS and email domain, CI that runs the Python 3.12 to 3.15 matrix and the real-engine tests, supported OS matrix | BIO-NFR-03, SRD-002, SRD-003; DEC-03 | Frontend build, backend unit matrix, Django/browser CI and Ubuntu 26.04 real-engine replay smoke. On-demand full backend integration runs one job per locked Python family (CN-075–078/082/090). Both engine workflows run the worker preflight for every locked family (CN-100). The Java release JAR is verified by digest during startup and CI (CN-109). Hosted unit and engine tests install exact CPython patches from the lock (CN-113). Routine engine smoke exercises real live boards and replays without skips (CN-118). Deployment, worker image and other supported OSes remain open | BIO-401, BIO-409 |
| BIO-805 | Runbooks: incident handling (paused match, dead job, given-up email), deadline extension, restore, replay purge, key rotation; update `ADMIN_GUIDE.md` and `USER_GUIDE.md` to the real screens | TEST_PLAN §5; ADMIN_GUIDE | Interim runbook and console guides (CN-033); local recovery and signing-key rehearsal. Target-host adoption, provider drills and runbook sign-off remain | BIO-707, BIO-803 for production |
| BIO-806 | Licensing and terms before anything is published or served: written word from the Battlecode team on the unlicensed Java engine, the copyright holder, participant terms, the AGPL section 13 source offer | PROJECT_PLAN R5; `LICENSING.md` | Open items listed | Owner |
| BIO-807 | Pilot tournament: plan (size, dates, rollback), run with real participants or volunteers, review; at least 99% of valid matches without platform failure (sample size is open) | PRD §3; TC-05; BIO-G03 | Not started | BIO-801 to BIO-805 |
| BIO-808 | Go-live checklist and sign-off: all P0 acceptance tests, security and recovery tests, pilot reviewed, runbooks tested | TEST_PLAN §5, §7 | Not started | all of the above |

---

## Order that the dependencies allow

1. **Owner answers that unlock work:** DEC-11 (BIO-401), then DEC-06, DEC-14, DEC-04, DEC-07, DEC-10, DEC-12, DEC-13 in the order the tasks above need them. Confirming the change-notice defaults listed in `handoff.md` removes the rest of the open questions.
2. **Stack-neutral work that does not wait:** review the drafted BIO-406 access-control contract (CN-026), review/deploy the interim BIO-409 service wiring (CN-027) with approved provider/channel adapters, and the written parts of BIO-805 and BIO-806. The BIO-406 documentation slice is drafted; the implementation still needs its dependencies and owner decisions.
3. **Critical path:** BIO-401 → BIO-402/404 → BIO-403/405/406/407/408 → BIO-409 → BIO-410 (epic 04 exit) → epic 05 and 06 endpoints in parallel → BIO-701 and the screens → BIO-801 to BIO-808.

## Activated feature tasks — CN-028

The owner activated BIO-REQ-19–23, selected the application stack and narrowed
initial language expansion to Python multi-file/curated dependencies. These keys
extend the proposed numbering without reusing any existing task. No tracker
issues were created. Existing execution/production gates remain open.

| Key | Active scope / implementation | Remaining work |
|---|---|---|
| BIO-509 | **Implemented (CN-028/043):** native flat Python bundle validation, immutable hashes, trial/activation/pins and reproducible authorized upload/download, including the 32-file boundary [PR #51](https://github.com/hixam001/battle-it-out/pull/51) | Final limits, deployment acceptance and later language compatibility are tracked separately |
| BIO-510 | **Implemented (CN-039):** reviewed digest per exact release, public catalogue, verified snapshot and reproducible export [PR #47](https://github.com/hixam001/battle-it-out/pull/47) | Future package selection and review are follow-up work under CN-028 |
| BIO-612 | Team-private match disputes, comments, staff review, versions/idempotency, PostgreSQL audit/history and scoped dashboard notices (CN-089) | Appeals/reopening/outcome correction policy and inbox/email delivery |
| BIO-613 | Read-only Admin operations/incidents/dead-job/audit console | Additional mutation controls and resume authority policies |
| BIO-710 | Private native-engine numeric live boards and current-scope React polling. The client serializes polls, retries stalled requests and clears stale data (CN-095). The adapter targets the Java 21 engine baseline (CN-098). The text snapshot includes scoped robot positions (CN-101), and the team cards show actual kings and cheese reserve (CN-107). The server supplies the delay status (CN-108). Engine-map cheese mines appear on the canvas and in the tile inspector (CN-115). Damaged snapshots leave match metadata available (CN-117) | Production scale/reconnect evidence and full viewer overlays |
| BIO-711 | Team/version/map/round/failure/latency analytics with CSV and React views | Owner analytics acceptance and production data/load evidence |

BIO-401 is now **partially decided**: Django/DRF, PostgreSQL and React/TypeScript
are approved; hosting, email, object storage and remaining production choices
are still open. BIO-405/406 have a feature-scoped native-session/identity/assignment
adapter and operator provisioning, not their complete account/role endpoint
scope. BIO-402/403 remain open for the full existing-library database migration.

## Keeping this file true

- When a task is opened in Jira, write the real key next to the proposed one and keep both until the old references are changed.
- When a task closes, change **State today** with the pull request that closed it, and update the coverage matrix in the same pull request.
- A task that turns out larger than one pull request is split with a new number, never by reusing one.
