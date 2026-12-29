# Battle It Out — Handoff

> Living document. Read this (and memory) at the start of every task. Append an entry to the **Task log** at the end of every task.
> Owner / sole contributor: Hisham Ahmed. Remote: `https://github.com/hixam001/battle-it-out.git`

## Current checkpoint (verified 2026-12-05)

Read [docs/PROJECT_MEMORY.md](docs/PROJECT_MEMORY.md) and the latest task-log
entries for the complete remaining backlog and owner decisions. Claude's
latest PR #188 was already merged. PRs #189–#193 then reached `main` at
`3186fb9` and delivered private service logging, PostgreSQL library tests,
retained engine counters, bounded dependency-resolution retries and
90-day match-attempt log expiration. The application uses Django/DRF,
PostgreSQL, React/TypeScript and the existing Battlecode engine. Production
cutover, the benchmark, independent review and launch approvals remain open.
Earlier dated sections preserve the original decisions and evidence.

## 1. Project in one paragraph

INNOFEST "Battle It Out" is a Battlecode-2026-style programming competition. Participants submit **Python entry `bot.py`, alone or in a flat-module bundle with curated dependencies (CN-028)**, which plays automatically in the **existing Battlecode 2026 engine** (no replacement engine). The platform covers invitation-based registration, bot submissions, single-elimination brackets, tie-breaks, replays, notifications, audit, and retention. **Order of work: scaffold + Python 3.13 first → bot execution + match automation second → backend → website/landing page last.** CN-028 subsequently authorizes local landing/feature-console work; the execution exit gates still remain open.

## 2. Workflow rules (from the owner — mandatory)

1. **Start of every task:** read this file, read memory, load this handoff into memory, *then* proceed.
2. **New task = new branch** named with Jira notation (e.g. `BIO-101-pin-dependencies`; keys follow the PRD §10 ID scheme in §3 below; for epic-level work use `BIO-EPIC-0N-…`), then commit, **push**, and **open a pull request**.
3. **No co-authors, ever.** No `Co-Authored-By` trailers, no "Generated with Claude Code" lines in commits, pushes, or PRs. Hisham Ahmed is the only contributor.
4. **End of every task:** append an entry to the Task log below and update memory.
5. Per PRD §12: for every change report Jira ID, files changed, tests run, results, risks, new decisions. Never claim compatibility/isolation/limits/reliability without a test that proves it. Don't invent values for `[DECIDE]` items — ask.

## 3. Repository state (as of 2026-11-05, after task BIO-EPIC-00 integration)

- `main` includes PR #1 (merged 2026-11-05, `b9e1be2`): docs, Jira ID fix, scaffold integration. Current work branch: `BIO-EPIC-00-security-audit-skill` (see task log, 2026-11-24).
- Layout: `docs/` (six spec docs), `backend/` (home of the execution foundation and future web backend), `backend/battlecode26-scaffold/` (vendored Battlecode 2026 scaffold, **now tracked by this repo — no nested git**), `handoff.md`, `.github/modernize/java-upgrade/` (tool-use hook scripts; `.gitignore` = `**/*`), `README.md` (title only).
- `backend/README.md` records provenance: upstream `battlecode/battlecode26-scaffold` commit `f69e2ab872a0061c9d4a684aa1dd798a0829da85`; upstream history not kept (updates are manual merges). Backup of the original nested `.git` was only kept in the session scratchpad (temporary) — it is just upstream history; re-clone upstream if ever needed.
- Local modifications imported with the scaffold: `engine_version.txt` 1.2.4→1.2.6 (from `./gradlew update`), rewritten `src/examplefuncsplayer/RobotPlayer.java`. `client_version.txt` = 1.0.6 (upstream now offers client 1.0.7).
- Scaffold files: `build.gradle`, `gradle.properties` (defaults: java vs java, map `DefaultSmall`), Java player `src/examplefuncsplayer/RobotPlayer.java`, Python player `src/examplefuncsplayer_py/bot.py` (`from battlecode26 import *`, `turn()` with global `rc`), test `test/examplefuncsplayer/RobotPlayerTest.java`, `run.py`.
- `run.py` **hard-requires Python exactly 3.12** (`REQUIRED_PYTHON_VERSION = (3, 12)`) and pip-installs the engine from `.temp/`.
- Ignored/local only (not in git): `.venv` (uv CPython 3.12.15, `battlecode26` imports OK; its `activate` script still hardcodes an older path `/home/hixam/Downloads/Innofest/battlecode26-scaffold/.venv` — recreate the venv rather than relying on `activate`), `.gradle`, `build/`, `client/` (AppImage), `matches/`, `.temp/`.
- Agent skill installed (2026-11-24; git-ignored and untracked from this task on, files stay local): `security-audit` from `cloudflare/security-audit-skill` (upstream commit `c1c8a8c1471069fb0e188eeaff69b8e8db6564a8`) at `.agents/skills/security-audit/` (20 files: markdown guides + 4 Node `.cjs` validators using only fs/path/util), `.claude/skills/security-audit` symlink to it, `skills-lock.json` pins source/commit/hash. Guidance mode by default; the full six-phase audit and its artifact files only run when explicitly requested (output goes outside the repo, default `~/security-audit-skill/<repo>/run-N`). Installer scan: Gen Safe, Socket 0 alerts, Snyk "Med Risk". To update: `npx skills add https://github.com/cloudflare/security-audit-skill --skill security-audit`.
- Agent skill installed (2026-11-24): `impeccable` (design skills + anti-pattern detector for UI work) from npm `impeccable@4.10.0` (author pbakaus, Apache-2.0, repo `pbakaus/impeccable`), engine binary 0.1.27. Files: `.claude/skills/impeccable/` (SKILL.md, 50+ reference playbooks, launcher `scripts/impeccable`, browser-live JS) and `.claude/agents/impeccable-*.md` (5 subagents). Installed with `npx impeccable install -y --providers=claude --scope=project`. Relevant mostly to the later website/dashboard phase (BIO-EPIC-07); no UI exists yet. **Skill and agent files are git-ignored and untracked (since 2026-11-24, see task log): each developer installs them locally with `npx impeccable install`; the committed project-level context is `PRODUCT.md`.** Local-only hooks (SessionStart, PostToolUse Edit|Write, Stop → `scripts/impeccable hook`) live in `.claude/settings.local.json`, which is git-ignored on purpose (root `.gitignore` added) — not shared with collaborators. Engine binary is checksum-verified against `engine-checksums.txt`; cached at `~/.impeccable/bin/0.1.27/`. Update: `npx impeccable update`.
- Editor note: the VS Code Java/NetBeans extension may recreate `docs/battlecode26-scaffold/.gradle/nb-cache` at the old path; delete it and reopen the project from `backend/battlecode26-scaffold`.

- Documentation set (2026-11-24): `README.md` (rewritten), `CHANGELOG.md`, `docs/PROJECT_PLAN.md` (scope, phases, risk register R1-R10, decision gates), `docs/ARCHITECTURE.md` (current state vs proposed design, diagrams, ADR log), `docs/TECHNICAL_DOCUMENTATION.md` (layout, build/run, bot contract, DB and endpoint summaries, troubleshooting), `docs/USER_GUIDE.md` (participants + organizers) and `docs/ADMIN_GUIDE.md`. User/Admin guides describe the *planned* platform (it does not exist) and are bannered as such. Keep them in sync with PRD/SRD; the canonical API and schema stay in `API_CONTRACT.md` and `DATA_MODEL.md`.

### Jira / requirement ID scheme (fixed in PRD v1.1, TEST_PLAN v1.1)
- Epics: `BIO-EPIC-00..08`.
- Jira issue keys: `BIO-NNN`, hundreds digit = epic (`BIO-001..005` EPIC-00, `BIO-1NN` EPIC-01 … `BIO-8NN` EPIC-08). Only EPIC-00..03 tasks are defined (PRD §10). EPIC-04..08 tasks get keys when broken down; docs refer to the epic ID until then.
- Requirement IDs (PRD §5 scope list): `BIO-REQ-01..23` (were the duplicate `BIO-101..110`, `201..208`, `301..305`). Not Jira keys. Traceability REQ→epic table in PRD §10 (proposed).
- Test plan Jira references now use defined task keys or epic IDs only (TC-02, 03, 06, 07, 08 changed).
- Real Jira assigns keys sequentially; if the tracker numbers differ from PRD §10, update the docs — never reuse a number.

## 4. Document digest (all in `docs/`; scaffold README is in `backend/battlecode26-scaffold/`)

### PRD.md — product requirements (v1.0, 2026-11-04)
- Goals: BIO-G01 reproducible scaffold on Python 3.13; G02 safe deterministic bot execution (bot failure ≠ platform failure); G03 automated match lifecycle (advance, tie-break maps, final coin flip); G04 controlled tournament/registration/submission mgmt; G05 visible, auditable outcomes/notifications.
- Personas: Participant (own team only), Organizer (assigned tournaments only; may view/download source, may NOT alter submissions/locked identity/codes), Admin (global; sole authority for code revoke/replace, restore team, permanent tournament delete, emergency override).
- Priorities: **P0** repo audit, Py3.13 scaffold, run single `bot.py`, validate, isolated execution w/ global limits, failure classification, sequential matches/bracket/tie-breaks/coin flip, replay lifecycle, retry policy, prove engine before website. **P1** auth/roles, tournament lifecycle, roster/codes, submissions, audit, notifications, dashboards, deletion lifecycle. **P2** landing page, live viewing, extra languages/multi-file, analytics, disputes.
- Rules: Organizer-created tournaments need Admin approval (reject needs reason; resubmit allowed); registration & submission deadlines independent; Admin may extend (even after expiry); post-deadline edits need extension or emergency override (reason + notify). Invitation = official roster email + single-use code; invalid attempts don't consume code; unused codes expire at close/extension; registration locks email/team/member#/role. Submissions: only `bot.py`, latest valid becomes active, invalid replacement keeps previous active, immutable versions, match stores exact version. Matches: sequential, Organizer starts each round, single-elimination, random pairing, automatic byes (humans before house bots), house bots can't advance/win; normal tie → 1 tie-break map, final tie → 3 maps sequentially, then 50/50 coin flip (no rerolls, logged, displayed); qualification-cutoff tie → automatic random draw. Bot crash/timeout/instruction-limit = auto loss, no rematch. Platform failure → restart same map + same bot versions, **new seed**, retry up to 10 then alert Admin. Replays kept until archive, then deleted for everyone; results/brackets/history remain. Notifications: dashboard mandatory, email optional. Audit logs immutable, permanent, scope-filtered. Deletion: account deletion queued while team competing (cancelable), participant removed entirely from historical rosters (no placeholder), captaincy transfers; team delete only after archive (Admin/Organizer; Admin restores); only Admin permanently deletes tournaments (audit survives).
- NFRs: isolation (P0), global fixed benchmarked limits (don't invent numbers), pinned reproducible runtime, exact-version match records, server-side authz everywhere, append-only audit, private submission files, backups/recovery, secret-free logs, load targets via testing.
- Proposed (NOT approved) stack: React+TS, Django+DRF, PostgreSQL, Celery+Redis, isolated container workers, S3-compatible private storage, polling first, containerized behind reverse proxy.
- Roadmap: EPIC-00 Discovery → 01 Scaffold modernization → 02 Bot runner/sandbox → 03 Match/tournament automation → 04 Backend → 05 Registration/submissions → 06 Tournament ops → 07 Website → 08 QA/pilot/launch. Phase 0–3 task breakdown is in PRD §10.
- Open decisions DEC-01..DEC-14 (PRD §11).

### SRD.md — software requirements
SRD-001..012 (engine/scaffold/sandbox/limits/failure), 020..028 (bracket/ties/results), 030..044 (lifecycle/registration), 050..058 (submissions/privacy), 060..070 (notifications/audit/deletion/retention). AC-SRD-01..12 acceptance checks. Deferred: landing page, other languages, ZIP/multi-file, user deps, anonymous results, live streaming, analytics, disputes, per-tournament limits, any replacement engine. Build notes: treat bot code as hostile; keep worker separate from API; explicit auditable state transitions; no cascading deletes of history; permissions server-side.

### API_CONTRACT.md — proposed REST `/api/v1`
Groups: auth/profile (`/auth/register|verify-email|login|logout`, `/me`, `/me/deletion-request`), tournaments (CRUD, `submit-for-approval`, `approve`, `reject`, `extend-deadline`, `emergency-override`, `archive`, `DELETE`), roster/invitations/teams (`roster/import`, `roster/{id}`, `invitation-codes` issue/revoke/replace, `teams/{id}` get/delete/restore), submissions (`POST/GET /teams/{id}/submissions`, `/submissions/{id}/download|validation`, optional manual `activate`), bracket/matches (`bracket/generate`, `rounds/{id}/start`, `bracket`, `/matches/{id}`, `/replay`, `/logs`), notifications/audit. Standard error envelope + codes; idempotency keys; destructive actions need `confirm` + `reason`; safe 404 for other teams' resources; short-lived private file URLs. Internal match-worker contract (queue boundary, not public): inputs (match, map version, engine version, runtime image digest, two submission versions, seed, limit profile, attempt, trace id) → outputs (`completed|bot_failure|platform_failure`, winner/tie, reason, resource usage, replay ref, logs); idempotent, duplicate delivery must not double-advance. Open: auth mechanism, pagination style, upload cap, roster file format, code granularity, uploader authority.

### DATA_MODEL.md — proposed logical model
Entities across identity (User, Role, UserRole, OrganizerAssignment, NotificationPreference), tournament (Tournament, Approval, Deadline, Setting, Map, Archive), roster/team (ImportedRosterEntry, RosterImportBatch, Team, TeamMember, InvitationCode(+Issue)), execution (BotSubmission, SubmissionValidation, ExecutionProfile, Match, MatchAttempt, MatchReplay, MatchLog, Round, Bracket, BracketSlot, HouseBot), ops (Notification(+Delivery), AuditLog, AccountDeletionRequest, TeamDeletionEvent, SystemIncident). State machines for tournament / submission / match / account deletion. Key constraints: immutable submissions, one active per team, new seed on retry, RESTRICT not CASCADE for history, partial unique index for active submission, retention matrix, access matrix. Open: multi-role users, code granularity, team size/captain, roster retention, upload cap, retry-cap post-state, house-bot representation, replay artifact shape, anonymization/legal, log storage.

### TEST_PLAN.md
Environment: clean Linux, approved Py 3.13 patch, pinned engine/client/packages, worker image matching prod. Fixtures: valid/invalid/crashing/timeout/limit-exceeding bots, simulated engine failure, fixture tournaments. **Eight critical cases:** TC-01 clean install + Py3.13 (BIO-101/102); TC-02 bot validation + activation; TC-03 two-bot match + resource enforcement; TC-04 bot vs platform failure + retry; TC-05 automation/tie-breaks/bracket; TC-06 registration/invites/deadlines; TC-07 permissions/privacy/audit/deletion; TC-08 replay/notifications/archive/recovery. Plus unit/integration/security/reliability categories, pre-demo checklists (scaffold / tournament / web), severity levels and release gate (no Blocker/Critical open, all P0 pass, pilot done). **Never mock the engine as the sole proof of Py3.13 compatibility; record exact versions in every report.**

### APP_FLOW.md
Entry points; FLOW-01 developer scaffold setup (error states: unsupported Python → stop with guidance, no silent unpinned downloads), FLOW-02 tournament creation/approval, FLOW-03 roster + invitation registration, FLOW-04 submission, FLOW-05 organizer runs a round, FLOW-06 results/replay, FLOW-07 account deletion, FLOW-08 archive/delete. Error/edge matrix, navigation map, route inventory (`/login`, `/register`, `/dashboard`, `/participant/*`, `/organizer/*`, `/admin/*`, `/matches/{id}`…), IF–THEN decision list, UX notes, unresolved flow decisions.

### backend/battlecode26-scaffold/README.md
Stock Java scaffold README: `./gradlew build|run|update|zipForSubmit|tasks`, config in `gradle.properties`, player code under `src/`, maps under `maps/`, matches under `matches/`.

## 5. Unresolved `[DECIDE]` items (do not invent answers)

DEC-01 code per participant vs team (rec: per participant) · DEC-02 captain-only upload (rec: yes) · DEC-03 exact Python 3.13 patch + OS matrix · DEC-04 numeric time/memory/instruction limits (benchmark first) · DEC-05 retry cap 10 total vs 10 retries (rec: 10 total) · DEC-06 house-bot bracket algorithm · DEC-07 captain deleted with no successor (rec: captainless/inactive) · DEC-08 separate config-freeze deadline · DEC-09 live viewing (rec: defer) · DEC-10 replay format/player (rec: engine-native first) · DEC-11 stack/hosting/email/storage · DEC-12 team size/captain/name edits · DEC-13 account recovery + disputes · DEC-14 qualification-draw inputs + audit method. Also: DEC-04 numbers: interim profile in force by delegation (CN-005 D1), still needs a real benchmark · uncaught robot exception does NOT forfeit (CN-005 D2, reversible) · engine tie-break seed uncontrollable (blocks TC-04 'new random seed') · auth/session model, pagination, upload size cap, roster file format, manual vs scheduled registration opening, deadline-vs-validation timing, post-retry-cap match state, source retention, log storage.

## 6. Key finding (updated 2026-11-24)

**Python target is now the latest stable CPython (3.15.2), per owner instruction (`docs/CHANGE_NOTICES.md` CN-001); Java bots are removed (CN-002).** The engine package officially supports only 3.12 (`Requires-Python <3.13`, `main()` rejects others, `instrument.py` fails on import on 3.13+ with `KeyError: 'KW_NAMES'`), but `Instrument.instrument()` is never called, so `backend/match_runner/runner_entry.py` just lets the import succeed and calls `play()`. Tested: 3.12.15, 3.13.18, 3.14.10, 3.15.2, identical results; Linux x86_64 only. Engine authors do not support this.

### Additional findings (2026-11-24, from reading code and running commands)
- **Version "drift" is not drift (corrected 2026-11-24):** `engine_version.txt` 1.2.6 is the Java engine; the official 1.2.6 Python release artifact contains package `battlecode26` 1.2.2 (`.temp/battlecode.tar.gz` is byte-identical, SHA-256 `bf52c038…8b03f9`). Server also reports client 1.0.7 (local 1.0.6) and a private `1.2.7.private2`. `run.py` therefore reinstalls the package on every Python run (1.2.2 ≠ 1.2.6). System `python3` is 3.14.10 and `run.py` rejects it.
- **Python-bot match via Gradle — causes found (2026-11-24):** (1) `build.gradle` runs `python3` from `PATH` (system 3.14, no package) → `No module named battlecode26`; a running Gradle daemon keeps its old `PATH`, use `--no-daemon`. (2) With the venv on `PATH`, `runPyLocal --new-process` deadlocks on Linux: the spawned runner keeps Gradle's pipe open while waiting for the Java server that Gradle starts only after it. **Workaround verified:** start `.venv/bin/python -m battlecode26 …` in the background (output redirected), then `./gradlew runJavaLocal --no-daemon --offline -PlanguageA=python …`. Full Python-vs-Python control match completed: A wins round 1290, 706 s, 64 KB replay, exit 0 (used a `TCP_NODELAY` wrapper in the scratchpad, not in the repo). **Slow:** ~1.6–1.8 rounds/s, runner ~0% CPU, latency-bound; neither Python client nor Java `CrossPlay` sets `TCP_NODELAY`, two writes per message; wrapper gave ~2x; rest unexplained. Java vs Java: ~2 s.
- **Import allowlist:** the engine's Python runner lets a bot import only its own modules plus `random`, `math`, `enum`, `battlecode26`; PRD says "standard library and preinstalled libraries". Needs a decision (bot contract, BIO-201).
- **Isolation (updated 2026-11-24, BIO-203/204, CN-005):** the engine itself is language-level only and runs both teams' robots as threads of ONE runner process behind ONE TCP connection (main thread waits per turn with no timeout; bytecode counter charges game calls only). `backend/match_runner` now runs **one sandboxed process per team** (bubblewrap: no network, ro root, only own bot folder, seccomp denylist, optional cgroups) behind a host-side `Router`, with a wall-clock/memory guard and classification; tested with hostile bots (`docs/TECHNICAL_DOCUMENTATION.md` §3.6). Remaining: no independent security review, interim (not benchmark-approved) limits, engine tie-break seed not controllable.
- **Weak validation:** `run.py verify` only checks `bot.py` exists and contains the text `def turn():`; the only Java test is `1 + 1`; there are no Python tests.
- **License (decided 2026-11-24, CN-003):** project is **AGPL-3.0-only**, same as the vendored scaffold. Battlecode is mixed: scaffold AGPL-3.0, Python package MIT, **Java engine declares no license** (open: ask the Battlecode team). See `docs/LICENSING.md`, `THIRD_PARTY_NOTICES.md`. No legal analysis beyond reading the sources.
- **Gap in API contract:** the Admin navigation lists user/role/organizer assignment, but `API_CONTRACT.md` has no endpoints for it.

## 7. Next recommended steps

1. Bot execution safety (BIO-203/204, CN-005), failure classification (BIO-205, CN-006), structured logs (BIO-206, CN-007), a first security self-review (CN-008) and now **match jobs with platform retry (BIO-306, CN-009, `backend/match_orchestrator`, library only)** are built. **Tie-break maps and the 50/50 coin flip (BIO-304, CN-010, `tiebreak.py`) and the bracket with byes and Organizer-started rounds (BIO-302/303, CN-011, `bracket.py`; house bots refused until DEC-06) are built too, as libraries.** **Replay storage, access and purge (BIO-305, CN-012, `replays.py`) is built too, as a library.** **A job queue and worker process (BIO-EPIC-03, CN-017, `backend/work_queue`) now run the upload check and tournament rounds outside the web process.** **PRs #11-#13 were stacked and merged into their parent branches, not `main`; PR #14 brings them to `main`; do not stack PRs on an unmerged parent again.** Next: (a) a *human or third-party* review/pen test of the sandbox (open: SR-06, parameter-type residual of SR-03); (b) benchmark with realistic bots and replace the interim limits (DEC-04); (c) an engine-side seed so retries can use a new seed (TC-04 is **not met** until then); (d) BIO-303 bracket/byes/house bots (needs DEC-06), where tie-break maps are stored and chosen, the qualification-cutoff draw (DEC-14), the replay endpoint/object storage/player, a real queue/service around `run_match_job`, and who may resume a paused match; (e) replace the JSON `JsonFileStore` when DEC-11 (stack, database, hosting) is decided and wrap the worker in a container.
2. Confirm with the owner: 3.15.2 as the approved patch and Linux x86_64 as the only OS (DEC-03); whether 3.12 stays as fallback.
3. Decide the `backend/` layout for the first built-on-top component (suggested: sibling packages next to `battlecode26-scaffold/`, e.g. bot validator and runner, before any Django code — execution foundation comes first).
4. Get decisions on DEC-03/04/05 before BIO-EPIC-02.
5. Owner: written confirmation from the Battlecode team about the unlicensed Java engine; copyright holder; participant terms; upload size cap; whether to take upstream client 1.0.7 (`./gradlew update`, own PR). Bot import/builtins policy is decided (CN-004).
6. Add endpoints for user/role/organizer assignment to `API_CONTRACT.md` before BIO-EPIC-04.

## 8. Task log (append newest at the bottom)

### 2026-11-05 — Onboarding: analyze docs, create handoff, seed memory
- Jira ID: none yet (no code changes; no branch/commit/PR made).
- Read PRD, SRD, API_CONTRACT, DATA_MODEL, TEST_PLAN, APP_FLOW, scaffold README, plus scaffold versions/`run.py`/`bot.py`.
- Files created: `handoff.md` (this file). Memory seeded: user profile, workflow rules, project overview, one memory per doc, scaffold state, open decisions, handoff pointer.
- Tests run: none (documentation task).
- Risks / findings: Py 3.12 vs 3.13 mismatch (§6); nested git repo in `docs/`; overlapping Jira IDs in PRD; version files vs nested git log differ.
- New decisions needed: Jira ID scheme; how to track the scaffold in the repo (submodule / vendor / exclude).

### 2026-11-05 — BIO-EPIC-00: integrate scaffold into backend + fix duplicate Jira IDs
- Branch `BIO-EPIC-00-backend-scaffold-integration` (epic-level branch because no task key exists for this work yet — rename if a Jira issue is created). Commits: (1) add six spec docs unchanged, (2) fix Jira IDs, (3) move scaffold into `backend/` and track it, (4) handoff update.
- Files changed: `docs/PRD.md` (v1.1: §5 scope IDs → `BIO-REQ-01..23`, new "ID scheme" subsection + traceability table in §10), `docs/TEST_PLAN.md` (v1.1: Jira refs on TC-02/03/06/07/08), `backend/README.md` (new), `backend/battlecode26-scaffold/**` (16 source files, moved from untracked `docs/battlecode26-scaffold`, nested `.git` removed), `handoff.md`.
- Tests run: `./gradlew build --offline` in the new location → exit 0 (only prints the "new client 1.0.7 available" notice); `.venv/bin/python` = 3.12.15 and `import battlecode26` OK. Not run: Python bot match, Java match, anything on Python 3.13. `git add -n` confirmed only the 16 source files + handoff/README are tracked (no `.venv`/`build`/`client`).
- Risks: upstream sync is now manual; `.venv/bin/activate` has a stale hardcoded path (venv still imports fine); IDE may recreate the old `docs/` path stub; REQ→epic table is my proposed mapping, needs owner confirmation.
- Decisions made by owner: vendor scaffold into backend and build on top of it; fix reused Jira IDs. Decisions I made (reversible): layout `backend/battlecode26-scaffold/`; `BIO-REQ-nn` naming; epic-level branch name.
- Still open: all `[DECIDE]` items (§5); Python 3.13 compatibility still unverified.



### 2026-11-24 — BIO-EPIC-00: install `security-audit` agent skill
- Branch `BIO-EPIC-00-security-audit-skill` (epic-level; no Jira task key exists for tooling). Started from updated `main` (`b9e1be2`, PR #1 merged). `handoff.md` previously said PR #1 was open; corrected.
- Command run (as given by owner): `npx skills add https://github.com/cloudflare/security-audit-skill --skill security-audit`. Exit 0.
- Before running: confirmed the repo exists under the `cloudflare` org (MIT, not archived), read `SKILL.md` (first ~120 lines) and grepped the `.cjs` validators for network/exec/eval calls (none; only `fs`, `path`, `util`). After: compared installed `SKILL.md` and both validators byte-for-byte with upstream (identical); grepped all companion docs for injection/exfiltration patterns (only vulnerability-class descriptions; no URLs).
- Files added: `.agents/skills/security-audit/**`, `.claude/skills/security-audit` (symlink), `skills-lock.json`.
- Tests run: none beyond the checks above; the skill itself was not executed and the bundled `*.test.cjs` suites were not run. No audit of this repo has been done yet.
- Risks: skills run with full agent permissions (installer warning) and its prompts steer the agent, so treat updates as code review items; Snyk rated it "Med Risk" (details at skills.sh, not reviewed); I read only part of `SKILL.md` and skimmed the rest by grep, not line by line. Skill is not visible to the current session until a new session starts.
- Decisions: none needed. Open items unchanged (all `[DECIDE]`s; Python 3.13 unverified). Suggested follow-up when ready: a scoped `security-audit` run on `backend/` once bot execution/sandbox code exists (BIO-EPIC-02).

### 2026-11-24 — BIO-EPIC-00: install `impeccable` design skill
- Branch `BIO-EPIC-00-impeccable-design-skill` (epic-level; no Jira task key for tooling), cut from `main` (`b9e1be2`). PR #2 (security-audit skill) has since merged; the resulting `handoff.md` conflict was resolved by merging `main` into this branch (both task-log entries kept, in merge order).
- Owner command: `npx impeccable install`. Needed flags because the session is non-interactive: `-y --providers=claude --scope=project` (Claude Code only, repo-local; the default would also have offered other harnesses/global scope). Hooks left on (default) but kept local, see §3.
- Verified before/after running: npm metadata (maintainer, Apache-2.0, repo, created 2026-03-30), tarball has no preinstall/install/postinstall scripts and the JS launcher verifies engine downloads against a bundled SHA-256 manifest; installed engine sha256 equals manifest (`41d66e94…ccfd`); manifest identical to npm's; scanned installed md/agents for injection/exfiltration patterns (none) and URL hosts (github, raw.githubusercontent, impeccable.style, localhost, w3.org); no `child_process`/`eval` in the bundled JS; `scripts/impeccable engine-probe` → `impeccable-engine 0.1.27`.
- Files: added `.claude/skills/impeccable/**` (about 65 files), `.claude/agents/impeccable-*.md` (5), `.gitignore` (ignores `.claude/settings.local.json`), `handoff.md`. Not committed: `.claude/settings.local.json` (local hooks).
- Not verified: the engine binary's own behavior (closed native code; only hash-verified against the vendor's manifest); `hook`/`detect`/`live` were not exercised; the skill's prose was scanned by pattern, not read line by line; no UI exists to test it on. The installer printed an optional `impeccable login` account prompt (not done) and noted Flatpak browsers can't run the live-mode host.
- Risks: hooks execute a vendor binary on session start, every Edit/Write and Stop for the owner locally (5s/5s/30s timeouts); the 5 subagent definitions and skill prompts steer agent behavior, so review future updates like code.
- Decisions: owner to say whether collaborators should get the hooks (would mean committing hook config to shared `.claude/settings.json`); I chose not to.

### 2026-11-24 — BIO-EPIC-00: PRODUCT.md for impeccable + ignore agent/skill files
- Branch `BIO-EPIC-00-impeccable-product-context`, originally stacked on `BIO-EPIC-00-impeccable-design-skill` (PR #3) because the skill files it untracks existed only there; PR #3 has since merged into `main`. PR #2 has since merged, so `main` tracks the security-audit skill files; this branch untracks those too (see conflict resolution below). PR #3 added the impeccable files this task makes ignored; it merged first, so this branch's untracking now applies on top of it.
- Added `PRODUCT.md` (repo root; impeccable's canonical name and location, schema 1, platform `web`) written from PRD v1.1, SRD, APP_FLOW, API_CONTRACT, DATA_MODEL and TEST_PLAN. No interview was run: the docs were treated as the explicit brief, as the owner instructed. Provenance note is inside the file; confirmed / proposed / `[DECIDE]` labels follow the docs; Positioning and Accessibility standard are recorded as undecided rather than invented. Contains no visual direction (impeccable's init rules forbid it).
- `.gitignore` now ignores `.claude/settings.local.json`, `.claude/skills/`, `.claude/agents/`, `.agents/`, `skills-lock.json`. The already-tracked impeccable skill (63 files) and agents (5 files) were removed from the index with `git rm --cached`; they remain on disk (68 files verified).
- Tests run: `.claude/skills/impeccable/scripts/impeccable context` before: `NO_PRODUCT_MD`, `productPath: null`; after: `productPath: "PRODUCT.md"`, `platform: "web"`. Ignore rules checked with `git check-ignore -v` on a file from each ignored location. Not run: any other impeccable command; no DESIGN.md exists or was created.
- Risks: (1) ignored skills mean a fresh clone has no skills or hooks until someone runs the install commands; the install commands are recorded in this file. (2) PR #3 merged first and put the impeccable files on `main`; this PR then untracks them (files stay on disk), so `main` briefly tracks files that the ignore rules say it should not. (3) `handoff.md` is edited by every task PR, so expect trivial task-log conflicts when more than one is open. (4) PRODUCT.md must be kept in sync with the docs by hand.
- Decisions made by owner: file derived from docs; agent and skill dirs/files ignored. Decisions I made: used the canonical name `PRODUCT.md` (owner typed `product.md`); untracked the files with `--cached` so the ignore actually takes effect; did not ignore `.impeccable/` (impeccable says its shared config there should be committed).
- Open: all `[DECIDE]` items; no DESIGN.md yet (not needed until the website phase).
- Conflict resolution (2026-11-24, after PR #2 merged into `main`): merged `main` into this branch; `handoff.md` conflicts resolved by keeping both sides in merge order. Because `main` now tracks the security-audit skill (`.agents/skills/security-audit/`, `.claude/skills/security-audit` symlink, `skills-lock.json`), those were untracked with `git rm --cached` as well, so the ignore rules take effect on all agent/skill files; they remain on disk. The sibling PR #3 got the same `main` merge and its own conflict resolution.
- Second conflict resolution (2026-11-24, after PR #3 merged into `main`): merged `main` into this branch again. Only `handoff.md` conflicted; kept this branch's side in both regions (its wording for the skill bullets supersedes `main`'s older text, and `main` had nothing else in the task log). Git handled the impeccable files as a clean untrack (they were unchanged on `main`). Local ignored skill files were backed up beforehand.

### 2026-11-24 — BIO-EPIC-00: project documentation set
- Branch `BIO-EPIC-00-project-documentation` (epic-level), cut from `main` after PRs #1-#4 merged. Owner request: Project Plan & Scope Statement, Architecture & Design, Technical & API Documentation, README & Changelog, User & Admin Guides.
- Files added/changed: `docs/PROJECT_PLAN.md`, `docs/ARCHITECTURE.md`, `docs/TECHNICAL_DOCUMENTATION.md`, `docs/USER_GUIDE.md`, `docs/ADMIN_GUIDE.md`, `README.md` (was a one-line title), `CHANGELOG.md`, `handoff.md`. Written for: developers/reviewers (architecture, technical), the owner and stakeholders (plan), and competitors/organizers/admin (guides, as planned-behaviour guides).
- Method: read `build.gradle`, `gradle.properties`, `run.py`, both example bots, the test, and the installed `battlecode26` package (runner, crossplay, entry point) before writing; derived endpoints/DB/rules from the existing docs and labelled confirmed / proposed / `[DECIDE]` / observed. No future dates invented (PRD forbids). Did not copy the full API contract or data model; summarized and linked.
- Tests / commands run: `./gradlew tasks --group battlecode --offline` (task list), `./gradlew version --offline`, `./gradlew runLocal --offline -Preplay=<scratchpad>` Java vs Java (OK, 2 s, replay written outside the repo), `.venv/bin/python run.py tasks|verify|test` (verify passes for `examplefuncsplayer_py`, fails for Java package; `test` = "No tests found"), `python3 run.py tasks` (rejected: needs 3.12), Python-vs-Python via Gradle twice (failed, then hung; see §6), relative-link check of all new docs (0 broken). Not run: any test of the proposed backend (nothing exists), cold-clone build, the desktop client, `./gradlew update`.
- Safety notes: my first baseline command included deleting `matches/*.bc26` and was blocked by the permission layer; I did not delete your replay, and reran with `-Preplay` pointing to the scratchpad. One stray `python -m battlecode26` process from the hung run was stopped by PID; Gradle daemons left alone.
- Risks: docs must be kept in sync by hand with PRD/SRD/API/DATA_MODEL; the user and admin guides describe a platform that is not built (bannered); several statements about engine behaviour come from reading code, not tests (labelled).
- Decisions needed: project license (AGPL scaffold); allowed-imports policy; plus the existing `[DECIDE]` register.

### 2026-11-24 — BIO-EPIC-00: version alignment and Python-vs-Python baseline
- Branch `BIO-EPIC-00-version-alignment-python-baseline` (epic-level), cut from `main` after PR #5 merged. Task chosen from §7 step 1 ("Moving on to the tasks").
- Result: Python-vs-Python control match on 3.12 reproduced (A wins round 1290, Gradle exit 0, 706 s) via manual runner launch; shipped Gradle command still fails (wrong `python3`; `--new-process` deadlock). Earlier "version drift" finding was wrong: the 1.2.6 release artifact contains package 1.2.2 (hash-identical). No scaffold or version files were changed.
- Files changed: `README.md`, `CHANGELOG.md`, `docs/ADMIN_GUIDE.md`, `docs/ARCHITECTURE.md`, `docs/PROJECT_PLAN.md`, `docs/TECHNICAL_DOCUMENTATION.md`, `handoff.md` (docs corrected to the verified facts).
- Commands run: Gradle runLocal/runJavaLocal with Python teams (several, `--no-daemon`, timeouts), runner wrapper in the scratchpad (`TCP_NODELAY` + single write; outside repo), `javap` on the 1.2.6 jar's `CrossPlay`, download of the 1.2.6 package artifact from `releases.battlecode.org` into the scratchpad and hash/diff against `.temp/`, read-only query of `api.battlecode.org` for release versions. `installPyLocal` reinstalled package 1.2.2 into the git-ignored `.venv`; nothing tracked changed except docs.
- Not done / unverified: Python 3.13 (TC-01); unpatched full-match time and outcome equality; cause of the remaining per-round latency; Java-side fix (jar, not editable); containerised run.
- Safety: stopped only my own runner processes by PID (one `pkill -f` attempt matched my own shell and was a no-op); left the two pre-existing Gradle daemons alone; all logs/replays outside the repo.
- Risks: docs describe a workaround, not a supported command; throughput may force a custom crossplay transport or a different match-scheduling budget.
- Decisions needed: unchanged (project license vs AGPL scaffold; allowed-imports policy; DEC-03/04/05).

### 2026-11-24 — BIO-EPIC-00: match launcher and version pins
- Branch `BIO-EPIC-00-match-launcher`, stacked on `BIO-EPIC-00-version-alignment-python-baseline` (PR #6 was still open; this PR will include its commit until #6 merges, then retarget/rebase). Task: handoff §7 step 1 (own launcher, pin versions, measure throughput).
- Added `backend/match_runner/` (`launcher.py`, `nodelay_shim.py`, `versions.lock.json`, `README.md`, `tests/test_launcher.py`) and a layout line in `backend/README.md`; docs/CHANGELOG updated. Scaffold untouched. Launcher uses only the standard library; verifies venv Python 3.12, package 1.2.2, `engine_version.txt` 1.2.6, `.temp` tarball SHA-256; refuses a busy port 27185; starts runner (no `--new-process`, logs to file, own session), runs `runJavaLocal` with timeout, stops its own runner; prints JSON.
- Tests / runs: 10 unit tests pass. Java vs Java via launcher: A wins r860, 5 s. Python vs Python full matches via launcher: without shim 1400.1 s (0.92 rounds/s), with shim 703.9 s (1.83); both A wins r1290, exit 0, runner exit 0; the three replay files (incl. the earlier manual run) have identical SHA-256. Busy-port case: exit 2 with message. 20 s timeout: server stopped (daemon cancels on client kill), runner cleaned, port free, no stray processes.
- Not verified: Python 3.13; other bots/maps with the shim; cause of the remaining latency; Windows/macOS; running two matches at once (fixed port 27185); sandboxing. The pins describe this machine's working set, not a compatibility matrix (DEC-03).
- Safety: only my own runner processes were started/stopped; Gradle daemons untouched; all logs and replays outside the repo.
- Decisions needed: unchanged, plus whether the TCP shim should become the default.

### 2026-11-24 — BIO-EPIC-01: latest Python, Java removed, matches as fast as Java
- Branch `BIO-EPIC-01-python-latest-python-only` (cut from `main`; merged the stale `BIO-EPIC-00-version-alignment-python-baseline` branch because PR #7 had been merged into that branch *after* PR #6 landed on `main`, so the launcher was not on `main`). Owner request: Python matches take the same time as Java; remove Java support per requirements; run on the latest Python.
- **Speed:** root cause of 12 to 23 min matches was Nagle + delayed ACK (no `TCP_NODELAY` either side, two writes per message). `runner_entry.py` sets `TCP_NODELAY`, one write per message, `TCP_QUICKACK` around receives: example match ~3 s (Java baseline was 5.2 s via launcher for a shorter game); replay byte-identical to the slow runs. Heavier bots are CPU-bound (CPU-load bot 4-6 s).
- **Python versions:** matrix 3.12/3.13/3.14/3.15 via `setup_env.py` + `launcher.py --python-version`; feature bot output identical (32 lines, `tests/expected_featuretest.txt`), example replay identical SHA `a08779089a8c…` on all. `dis.opmap` is a frozendict on 3.15 (swap the module attribute, don't mutate).
- **Java removal:** deleted `src/examplefuncsplayer/RobotPlayer.java`, Java placeholder test, Java defaults in `gradle.properties`, launcher `--lang*`/Java paths, `nodelay_shim.py` (replaced by `runner_entry.py`). Java *engine server* stays (it is the engine). Side effect found: with no Java classes dir the server logs `Error while loading player ...` and the game runs to round 2000 by coin flip; launcher now passes an empty `-PclassLocationA/B` dir and marks server errors as failed runs.
- **Sandbox/limits findings (evidence in TECHNICAL_DOCUMENTATION §3.5):** engine `exec()`s bot source with reduced builtins, no RestrictedPython compile; `open` present; attribute-walk allowed; `eval/exec/os/sys` blocked; no `dict/sum/min/max/map/super/type/property/print`…; bytecode counter only charges game API calls, so `while True` never stops (launcher timeout stops it).
- Files: new `docs/CHANGE_NOTICES.md` (+ pointer notices in PRD/SRD/TEST_PLAN/APP_FLOW headers, original text untouched), `backend/match_runner/{launcher,runner_entry,setup_env}.py`, `versions.lock.json`, tests + bots, README/CHANGELOG/ARCHITECTURE/PROJECT_PLAN/TECHNICAL/ADMIN/backend README updates, `.gitignore` (`backend/.venvs/`, `.cache/`).
- Tests: 14 unit tests pass on 3.12-3.15; integration tests (`BIO_INTEGRATION=1`) pass; `./gradlew build --offline` OK without Java sources; doc link check 0 broken; full matches on all 4 versions × 3 bots.
- Not verified: other OS, free-threaded/3.16, other maps/bot pairs, memory-heavy bots, run-to-run replay variation for do-nothing bots (two hashes in 5 runs, same round/winner), cold-clone build, whether TEST_PLAN TC-01 wording should be revised (only notices added).
- Decisions needed: confirm 3.15.2 + OS matrix (DEC-03); bot builtins/imports policy; license vs AGPL; whether the requirement docs should be revised to reflect CN-001/CN-002.

### 2026-11-24 — BIO-EPIC-01: AGPL license and engine bot policy
- Branch `BIO-EPIC-01-license-and-bot-policy`, stacked on `BIO-EPIC-01-python-latest-python-only` (PR #8 still open when started). Owner: "implement the same policy and license as we are going to be compliant of battlecode licenses". Interpreted as: project license = Battlecode's (AGPL-3.0) and bot policy = the engine's own policy. Slip: I ran `git checkout main` while checking something, which moved me off the PR #8 branch; no work lost, switched back.
- **License facts (read from sources):** scaffold AGPL-3.0 (GitHub + LICENSE); Python package `battlecode26` MIT (metadata); Java engine repo `battlecode/battlecode26` and jar/POM: **no license declared**. Gradle wrapper jar is tracked (Apache-2.0). Added root `LICENSE` (identical to scaffold's, 661 lines), SPDX `AGPL-3.0-only` headers on our 7+ Python files, dated modification notice in `gradle.properties` (AGPL 5a), `THIRD_PARTY_NOTICES.md`, `docs/LICENSING.md` (obligations incl. section 13 network source offer; open items). No copyright holder written anywhere (owner/INNOFEST decision).
- **Bot policy:** `backend/bot_validator/` (`generate_policy.py` reads allowed imports/builtins/globals from the engine into `policy.json`; `validator.py` stdlib-only; codes E-FILES/ENCODING/SIZE/SYNTAX/NO-TURN/TURN-SIGNATURE/IMPORT/NAME, W-RISKY-NAME/ATTRIBUTE). Policy = engine's: imports only random/math/enum/battlecode26; 83 builtins; risky-but-engine-allowed things (`open`, `setattr`, `delattr`, `__import__`, attribute walks) are warnings only, by decision (same policy as Battlecode). `max_bytes` left empty (DEC). Found and fixed a false positive (`__import__`). `docs/BOT_POLICY.md` documents it; CN-003/CN-004 added; pointer notices in PRD/SRD/TEST_PLAN/APP_FLOW updated.
- Tests: validator 13 tests pass on 3.12-3.15 (incl. validator-vs-engine agreement on 11 module-level cases and policy drift check); launcher tests still pass (14); `generate_policy.py --check` clean; doc link check; Gradle build.
- Not verified: legal sufficiency of any of this (not legal advice); engine Java licensing; that validator catches every runtime NameError (over-approximates bound names; function-body-only errors are static); behaviour on other OS.
- Decisions needed: contact Battlecode about the Java engine; copyright holder; participant terms; whether warnings should become rejections (needs a new change notice); upload size cap.

### 2026-11-24 — BIO-EPIC-01: bot execution limits and sandbox (first version)
- Branch `BIO-EPIC-01-bot-execution-limits`, cut from `main` after PR #9 merged. Task: handoff §7 step 1 (BIO-203/204).
- **Findings (read from the engine, then tested):** all robots of both teams are threads in one runner process; the main thread waits per turn with no timeout and runs a bot's top-level code itself, so `while True` hangs the match; the engine kills only the robot on an uncaught exception (a 4-billion-element list gives `MemoryError`, the match continues). `RLIMIT_NPROC` counts per user namespace under bubblewrap, so it can cap fork bombs (stopped at 508 of 512). A bridge over a unix socket needed `TCP_QUICKACK` on its TCP leg, otherwise matches ran at about 2 rounds/s (Nagle/delayed ACK again; seen as a 5-minute hang first).
- **Added:** `backend/match_runner/guard.py` (watchdog thread, memory check at activity end, rlimits, usage, exception counts, `BIO-GUARD-*` stdout lines), `sandbox.py` (bwrap command, `Bridge`), `limits.provisional.json`, launcher changes (sandbox and limits on by default, `--no-sandbox`, `--no-limits`, classification `normal`/`bot_violation`/`platform_failure`, server stopped 3 s after the runner dies), `runner_entry.py` flags (`--limits`, `--measure`, `--in-sandbox`, `--ipc-socket`), test bots `hang_init_py`, `memhog_py`, `allocbomb_py`, `escape_py`, `tests/escape_probe.py`, `tests/test_limits_sandbox.py` (25 tests; 10 need `BIO_INTEGRATION=1`). Docs: TECHNICAL_DOCUMENTATION §3.6, BOT_POLICY §5, ARCHITECTURE §4.4/A-04, PROJECT_PLAN R4, README/CHANGELOG, THIRD_PARTY_NOTICES (bubblewrap LGPL-2.1-or-later, external tool).
- **Tests run:** unit tests on 3.12, 3.13, 3.14, 3.15 (39 each in limits/sandbox + validator, 8 skipped without integration); `BIO_INTEGRATION=1` on 3.15: 54/54 pass across `test_launcher` (15), `test_limits_sandbox` (25) and the bot validator (14), 56 s; `generate_policy.py --check` clean; `./gradlew build --offline` OK; doc link check 0 broken. Sandboxed example match on all four Pythons: same replay SHA-256 `a08779089a8c…` and round 1290, 3.4-3.7 s. Escape probe (host canary file, TCP listener on host loopback, internet, writes to `/usr` and bot dir, visible PIDs, fork bomb): all blocked or contained. `hang_py`/`hang_init_py`/`memhog_py` forfeit the right team in about 2-4 s with no stray processes.
- **Measured (3 small bots, DefaultSmall, 3.15.2):** longest turn 19 ms, start-up 1.4 ms, peak RSS 22 MiB, VmPeak 329 MiB, 4 threads, 2.4 s CPU. Provisional profile: turn 1.0 s, init 2.0 s, RSS 512 MiB, AS 4096 MiB, CPU 900 s, files 256, output 16 MiB, tasks 512. **Invented-by-me rule of thumb, not approved.**
- **Not verified / gaps:** one process per team (a hostile bot can reach the guard and the other team: designed, not built); no seccomp/cgroups; representative benchmark; other distros/kernels without unprivileged user namespaces; two matches at once; Windows/macOS; the guard does not stop a bot that finishes turns just under the limit; output flooding through the bridge is not capped; sandbox shows empty parent directory names (e.g. `/home/<user>`).
- **Decisions needed:** approve or replace the numeric limits (DEC-04); uncaught-exception policy (forfeit or not); whether to take the per-team-process split next; target runtime (bubblewrap vs container image) for DEC-11.
- Safety: ran only my own launcher/test processes; stray-process checks after each batch showed none; all replays/logs went to the scratchpad or temp dirs, not the repo. `git status` shows only intended files.

### 2026-11-24 — BIO-EPIC-01: bot execution safety, owner-delegated decisions and per-team isolation (same branch/PR #10)
- Owner said "handle all of this according to yourself, then push to the PR branch". I took the open decisions and recorded them as **CN-005** (reversible, engineer's choices): D1 interim limits profile stays (not benchmark-approved); D2 an uncaught exception in one robot does not forfeit (counted per team); D3 runtime = bubblewrap + seccomp + cgroups, one process per team, container later (DEC-11); D4 accepted behaviour change: bots of the two teams no longer share module state or the `random` stream.
- **Built:** one runner process per team, each in its own bwrap sandbox, joined to the engine by `Router` in `sandbox.py` (the Java server accepts exactly one connection; routing: `spawn_bot` by team, `start_turn` by id, `destroy_bot` to the owner without switching, `end_game` to both, else active team). Hand-assembled seccomp denylist (46 BPF instructions, no libseccomp). Optional kernel cgroup limits via `systemd-run --user --scope`. Launcher: two runner logs, per-team usage merge, **team in a guard record is never trusted** (taken from the writing process; `claimed_team` kept), `--no-cgroup`/`--require-cgroup`. New hostile bots `forge_py`; `escape_py` also probes `/work`, other team's folder, `ptrace`.
- **Tests:** 64 tests pass with `BIO_INTEGRATION=1` on 3.15 (launcher 15, limits/sandbox 36, validator 13), unit tests (13 skipped without integration) pass on 3.12-3.15; sandboxed example match `normal`, round 1310, 3.5-4.1 s on all four Pythons with `cgroup: true`; seccomp probe: `ptrace`/`bpf`/`io_uring_setup`/`unshare(NEWUSER)` give `EPERM`, 20 threads and `fork` still work; cgroup manual check: 400 MB in a 300 MB scope is killed; `generate_policy.py --check` clean; no stray processes, port 27185 free.
- **Findings:** (1) the old golden (round 1290, A wins, hash `a08779…`) came from both bots sharing one `random` stream in one process; now identical seeded bots tie at round 1310 and the engine's **coin flip** decides, winner varies (A 4/6, B 2/6) and no seed property exists among `bc.*` server settings; golden-hash test replaced by round/turn-count assertions. (2) Without seccomp a nested `unshare(CLONE_NEWUSER)` succeeds inside the sandbox. (3) `destroy_bot` can arrive nested inside a reply, which is why routing does not need reply-state tracking.
- **Not verified / gaps:** no independent security review; seccomp is a denylist on x86_64 only; limits are interim, from 3 small bots; memory is per team process not per robot; an unrecorded runner death is a `platform_failure` (not a forfeit); router forwards runner frames up to 8 MiB to the engine; other distros without unprivileged userns; two matches at once; the Java server is trusted code.
- **Decisions needed from owner (all have a default in force):** confirm or overrule CN-005 D1-D4; real benchmark and approval of limits; engine seed (ask Battlecode team?); upload size cap.
- Safety: only my own processes started/stopped; an unrelated `codex-daemon` bwrap process was left alone; replays/logs in scratchpad or temp dirs.

### 2026-11-24 — BIO-205: bot failure versus platform failure (branch `BIO-205-failure-classification`, stacked on PR #10's branch)
- **Gap found first:** ran four crashing bots (`os._exit(3)`, `os._exit(0)`, segfault, `SIGKILL` of itself) through the existing launcher: all four were `platform_failure`, which the retry policy would replay up to 10 times. A bot could dodge a loss by crashing. Also: when a runner dies the Java server crashes within milliseconds (`Socket IPC failed: EOFException`, bug-report banner), so server error text is a consequence, not a cause; bwrap reports a signal as exit 128+N.
- **Decision (CN-006, engineer's call under the owner's delegation, reversible):** if the match did not finish and no limit breach was recorded, whoever hung up the engine connection first decides, as seen by the host-side `Router` (new `stats.connected`, `stats.first_end`; a bot cannot forge it, a runner log line it can). Runner first -> `bot_crash`, that team loses; server first -> `platform_failure`, no loser; a runner never connected -> `platform_failure`. `outcome` = `completed|bot_failure|platform_failure` added to the result (the worker contract values) plus `evidence` (leg, exit status, signal). Launcher also stops 3 s after a runner hangs up with exit 0 mid-game (it only did so for non-zero exits).
- **Files:** `backend/match_runner/{launcher,sandbox}.py`, new `tests/test_failure_classification.py`, new hostile bots `tests/bots/{crash_py,exit0_py,segv_py,sigkill_py}`; docs: CHANGE_NOTICES CN-006, TECHNICAL_DOCUMENTATION §3.6 + §4.3, ARCHITECTURE isolation table, launcher README, CHANGELOG.
- **Tests:** new file 24 tests (16 unit, 8 real matches incl. SIGKILL of the engine JVM mid-match found by listening port + `-Dbc.game` arg); `BIO_INTEGRATION=1` on 3.15 over launcher + limits/sandbox + failure + validator: 88 tests, OK, 3 skipped (engine package not installed in the host interpreter); the unit tests also pass on 3.12, 3.13, 3.14, 3.15; port 27185 free and no stray runner processes afterwards; doc link check 0 broken.
- **Known limits:** an engine-Python crash inside a team's runner is charged to that team (same process as the bot; the alternative lets a bot force replays); a kill from outside (kernel OOM killer outside our cgroup, an operator) is charged the same way; no retry loop yet; no structured log format yet (BIO-206).
- **Decisions for the owner (default in force):** confirm or overrule CN-006's attribution rule.
- Safety: killed only the engine JVM my own test started (matched on its `-Dbc.game` argument); the shared Gradle daemon and an unrelated `codex-daemon` process were not touched.

### 2026-11-24 — BIO-206: structured logs, and a log-forgery defect in my earlier work (branch `BIO-206-structured-logs`, stacked on PR #11's branch)
- **Defect found while designing the logs (my own earlier code, now fixed; CN-007):** the launcher parsed winner/reason/server errors from the engine's console log with unanchored regexes, first match wins, and a bot can write arbitrary lines into that log with `log("...\n[server] ...")` (the Java server prints it unescaped; bots have `log`, not `print`). Reproduced before fixing: a losing bot was reported as the winner with a forged reason; a forged `[server:error]` line turned a normal match into `platform_failure` (a bot could force replays). Same through an exception message (tracebacks are printed too). No sandbox escape needed.
- **Fix:** `Router` now parses and rebuilds every runner frame (`canonical_runner_frame`: null or `{method:int, params:list}`, strict JSON, malformed -> that runner's connection ends and the team is charged); every line break kind in any text becomes newline + `  | ` (`sanitise_text`), other control chars dropped; `parse_result` anchored to line start, last match wins, whole-line banner. New counter `router.text_rewrites`. Proved the new tests fail on the old router (monkeypatched in memory) and pass now.
- **Structured log:** new `backend/match_runner/match_log.py` (stdlib only): `build_events`, `view(events, role, team)`, `Redactor`, `parse_server_log`, JSONL read/write. Events `match.start/team.usage/team.output/team.failure/match.result/platform.diagnostics/match.end` with visibility `all|team:A|team:B|staff`. `launcher.py run` writes `match-<stamp>.events.jsonl`, returns `structured_log`, takes `--trace-id --match-id --attempt --submission-a/b`; new `launcher.py logs FILE --role ... --team ...`. Guard-record fields are type-checked before entering events (a bot can write to its runner log).
- **Decisions I made (CN-007, reversible):** participant = `all` + own team; organizer = `all` + both teams; admin = everything incl. `staff` diagnostics; redaction best effort; `seed` is `null` (engine seed not controllable); `ts` only on start and end (events are derived after the match, not timed).
- **Files:** new `match_log.py`, `tests/test_structured_log.py` (36 tests), hostile bots `tests/bots/{inject_py,injectexc_py}`; changed `launcher.py`, `sandbox.py`, `tests/test_limits_sandbox.py` (one assertion: frames are now canonical JSON); docs: CHANGE_NOTICES CN-007, TECHNICAL_DOCUMENTATION new §3.7 + router gap bullet + §4.3, ARCHITECTURE table, launcher README, CHANGELOG.
- **Tests:** 124 tests with `BIO_INTEGRATION=1` on 3.15 (launcher, limits/sandbox, failure classification, structured log, validator), 100 s, all pass; unit level 124 (25 skipped) on 3.12/3.13/3.14/3.15; doc link check 0 broken; `./gradlew build --offline` OK; port 27185 free, no stray processes. `generate_policy.py --check` clean after the final edit.
- **Not verified / gaps:** log storage, retention and the API endpoint (DATA_MODEL `MatchLog` still a proposal); redaction is pattern based, no end-to-end secret scan; a valid-but-hostile engine call can still be sent (size cap only); a bot can still write forged guard records but only blames itself; not re-run on other OSes; no independent security review (step 1(a) is now more important, since this defect was found by accident).
- **Decisions for the owner (default in force):** confirm or overrule CN-007's visibility defaults; whether Organizers may see staff diagnostics; log storage place (DB vs object storage) and retention.
- Safety: only my own launcher/test processes were started; the single "disable the fix" experiment was done in memory (monkeypatch), no repo file was changed for it; replays/logs in scratchpad or temp dirs.

### 2026-11-24 — Security self-review of `backend/match_runner` (branch `BIO-EPIC-02-match-runner-security-review`, stacked on PR #12's branch)
- **Task:** handoff §7 step 1(a). Guidance-mode review with the `security-audit` skill (full six-phase workflow and report files not run; no agents spawned). **Not independent**: I reviewed code I mostly wrote. Wrote `docs/SECURITY_REVIEW.md` (SR-01..06) and CN-008.
- **Findings, each reproduced in a real sandboxed match before fixing:** SR-01 (High) a bot's thread could send engine calls during the other team's turn and the Java server read them as the other team's robot (5 runs: 2x A wins round 1 as `normal`, 2x victim B charged `bot_crash`, 1x `platform_failure`); SR-02 a bot can `SIGSTOP` itself, freezing the in-process guard, so the match waited out the whole timeout and was a retryable `platform_failure`; SR-03 an engine method number outside 1..107 crashes the Java server -> `platform_failure`; SR-04 validator followed symlinks (`/dev/zero` -> MemoryError), blocked on FIFOs, read any size, crashed on deep nesting; SR-05 team folder names unchecked; SR-06 Java `Exception in thread` lines are not counted as server errors (open).
- **Fixes (CN-008):** `sandbox.py` `check_turn` (call only from the current runner, null only as the answer to a forwarded `spawn_bot`/`destroy_bot`), method range check (`MIN_METHOD..MAX_METHOD`, drift test against the installed engine), router response deadline (`2 x max(turn, init) + 2 s`, passed by the launcher), new kinds `protocol_violation` / `runner_unresponsive` (under `bot_crash`); validator: `O_NOFOLLOW|O_NONBLOCK`, regular files only, 2 MiB safety ceiling (not the upload cap), parse errors -> `E-SYNTAX`; launcher team-name regex.
- **Tests:** new `tests/test_security_review.py` (26 tests: 3 real matches, router state machine, validator hostile files, names), new hostile bots `oot_py`, `stop_py`, `badmethod_py`. After the fix: injection 3/3 `bot_crash` loser A (victim untouched); `stop_py` `bot_crash` in 8.8 s; unknown method `bot_crash`. Full suite with `BIO_INTEGRATION=1` on 3.15: 150 tests; unit level on 3.12/3.13/3.14: 150 each, OK (28 skipped); `generate_policy.py --check` clean; `./gradlew build --offline` OK; port 27185 free, no stray processes.
- **Found along the way:** `test_normal_match_is_completed_and_the_server_closed_first` is flaky on the OLD code too (1 run in 6): after `end_game` the runners exit at once, so which leg closes first is a race. The test no longer asserts the leg (result is `normal` regardless).
- **Not verified / open:** a human review; SR-06; valid-method-bad-parameter frames (attribution depends on which side closes first); output flooding (one bounded attempt was stopped by the turn limit, effect unverified); deadline slack is a guess and a heavily loaded host could charge a healthy runner (benchmark, DEC-04); validator still unsandboxed and without a product upload cap.
- **Decisions for the owner:** CN-008 (deadline rule, charging the sender for protocol violations) **confirmed by the owner 2026-11-24 ("The rules stay")**; the deadline's numeric slack stays tied to the benchmark (DEC-04). Still open: whether server-side Java exceptions should block a result (SR-06).
- Safety: only my own launcher/test processes ran (all inside the project's bubblewrap sandbox, no network); validator hostile-file tests ran under `ulimit -v` and `timeout`; a `rm -rf *` I wrote for a scratch directory was blocked by the permission layer and was unnecessary (not retried); scratch files, replays and logs are in the session scratchpad, not the repo.

### 2026-11-24 — BIO-306: match jobs with platform retry (branch `BIO-306-match-orchestration-retry`, based on `main`, PR to `main`)
- **Start-of-task check found a process defect:** PRs #11, #12, #13 had each merged into their stacked parent branch, so `main` (`0a10422`) lacked BIO-205, BIO-206 and the security review. Opened **PR #14** (`BIO-EPIC-02-match-runner-security-review` -> `main`, 4 commits, no new code). This task's branch is cut from that branch's head and targets `main`, so it also shows those 4 commits until #14 merges.
- **Task chosen by me from handoff §7 (the owner gave no task name; "next task" under the standing delegation):** BIO-306 retry loop plus the core of BIO-301/302. Built `backend/match_orchestrator/` (`orchestrator.py`, `store.py`, README, 34 tests): bot failure = forfeit, no retry; platform failure retried with the same map and submissions, cap 10 in total (D1, DEC-05 interim); at the cap `paused` + incident + alert function (D2); lost workers replaced after a lease (D3); inconsistent launcher answers are platform failures (D4); configuration errors pause at once (D5); advancement taken once. CN-009 in `docs/CHANGE_NOTICES.md`; README, backend/README, CHANGELOG, ARCHITECTURE, TECHNICAL_DOCUMENTATION updated. One line added to the launcher: `PortBusyError`.
- **Found by the real run, not by a unit test:** the launcher's `structured_log` is a dict (`path`, `events`, ...), not a path; fixed and covered by a unit test.
- **Tests:** 34 in the new suite (30 unit with a fake run function, 4 integration: 3 real matches + a missing-bot pause); all pass on Python 3.12, 3.13, 3.14, 3.15 (unit) and on 3.15 with `BIO_INTEGRATION=1`; existing runner suites and the validator tests still pass; `generate_policy.py --check` clean. Not re-run: the full runner integration suite (only unit level for those suites after the one-line launcher change).
- **Not met / open:** TC-04's "new random seed" per retry (engine seed not controllable; attempts store `seed: null`); real Admin alert channel; resume authority; lease vs match length (no heartbeat); the JSON store is a stand-in (DEC-11); `take_advancement` is only the first guard (BIO-303 must be idempotent); no independent review.
- Safety: only the project's own sandboxed test matches ran; port 27185 free afterwards; an idle Gradle daemon from the test runs is still alive (normal, not killed).

### 2026-11-24 — BIO-304: tie-break maps and the 50/50 coin flip (branch `BIO-304-tiebreak-maps-coin-flip`, cut from BIO-306's head, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14 and #15 are still open (`main` lacks BIO-205/206, the security review and BIO-306), so this branch again carries their commits and its PR targets `main`. Task chosen by me under the standing delegation (the owner said "moving on to next task" without naming one).
- **Found in the engine source:** there is no tie result. On equal points, robots alive and cheese the engine calls an unseeded `Math.random()` and still names a winner (`The winning team won arbitrarily (coin flip).`). So the platform must define "tie": **CN-010 D1 = the engine's reason line is that coin flip; the engine's pick is ignored.**
- **Built** `backend/match_orchestrator/tiebreak.py` (+ `tests/test_tiebreak.py`, 31 tests): a match is a series of games, each an ordinary CN-009 match (own retry cap, incident, exactly-once); tied game 0 -> 1 tie-break map (normal) or 3 (final, all always played in order); more map wins decides; equal -> one `secrets` coin flip stored in the same transaction, never redrawn; bot failure in any game forfeits the series; `take_series_advancement` once; `public_view` without host details. CN-010 D1-D7 in `docs/CHANGE_NOTICES.md`.
- **Changes to existing code:** `orchestrator.py` got `_create_in` (create inside an open transaction), a `series_game` flag (a game's own result is not handed to advancement) and `interpret(require_reason=True)` for series games (a completed result without the engine's reason line is a retryable platform failure). Standalone matches behave as before.
- **Tests:** 31 new + 34 existing pass on Python 3.12-3.15 (unit) and 65 on 3.15 with `BIO_INTEGRATION=1`. Mutation checks (tie not detected, one tie-break game short, tie never flips, advancement not held, missing reason accepted) each fail the suite; the first version of the no-reroll guard was an `assert`, replaced by a real exception after a mutation showed it was untested. A real example-bot-vs-itself final series ties on all four games (round 1310) and ends in a coin flip (3 of 3 probes + the integration test).
- **Not met / open:** where tie-break maps come from (TournamentMap), the qualification-cutoff draw (separate rule, DEC-14), the audit log and the screen showing the flip, who may resume a paused game, the engine seed (TC-04), no independent review. D1 and D3 (final = all three maps, majority of map wins) are my readings of PRD 6.4; the owner may want a different reading.
- Process note: one of my mutation-test commands ended with a `git checkout` of an uncommitted file; the tool blocked it before anything ran and I redid the check with scratchpad backups and `cp`. No work was lost.

### 2026-11-24 — Requirements coverage audit (branch `BIO-EPIC-00-requirements-coverage`, cut from BIO-304's head, PR to `main`)
- **Owner instruction:** whatever the requirements need and Battlecode does not provide, we must develop; make sure of it for all requirements.
- **Done:** read all 91 requirements (SRD-001..070 = 56, BIO-REQ-01..23, BIO-NFR-01..12) and the engine/scaffold, and wrote `docs/REQUIREMENTS_COVERAGE.md`: per requirement what Battlecode provides (Provides 2, Partly 10, None 79), status from the code and tests (DONE 9, PARTIAL 28, TODO 49, DEFERRED 5), where it is built or planned, and what is still ours to develop, plus an ordered backlog. A script check confirmed every ID in the SRD/PRD has exactly one row.
- **Main finding:** the execution foundation is largely built, only as libraries; the platform around it (backend, auth, registration, submissions, tournament operations, notifications, deletion, website, replay lifecycle, bracket) has no code. No requirement is silently assumed to come from Battlecode. Statuses are my reading of repo evidence, not owner acceptance. The doc's counts are hand-maintained from a generator kept outside the repo (scratchpad).
- **Not done:** no new feature code in this task; the backlog is the next work. Task keys for EPIC-04..08 still do not exist ('to be broken down').

### 2026-11-24 — BIO-302/303: bracket, byes and the round runner (branch `BIO-303-bracket-round-runner`, cut from the requirements-coverage branch, PR to `main`)
- **Owner said "first the backlog"** (my question offered: start the backlog from the execution gate, or first break EPIC-04..08 into Jira tasks). I read it as: start developing the backlog. If they meant the Jira breakdown, that is still undone.
- **Chosen from the backlog:** the human bracket and round runner, because it is unblocked; house bots are NOT built (DEC-06 undecided; CN-011 D7 refuses them with an error naming DEC-06 instead of inventing who can win).
- **Built** `backend/match_orchestrator/bracket.py` + `tests/test_bracket.py` (23 tests: 22 unit, 1 real 3-team tournament): one recorded random draw; byes in round 1 only, one per pair, humans only; last round = final (3 tie-break maps); `start_round` only after the previous round completes; `run_round` plays sequentially; `settle` advances winners once and marks the series advancement taken (closes CN-009's crash gap); paused game pauses the round. CN-011 D1-D7.
- **Tests:** 89 across the orchestrator, tie-break and bracket suites pass with `BIO_INTEGRATION=1` on 3.15 (about 75 s), unit tests on 3.12 and 3.15. 8 deliberate breakages: 7 caught; the 8th (equivalent) produced an extra test. One of my own tests had a wrong expectation (fixed the test, not the code).
- **Docs:** CN-011, README, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` regenerated (DONE 10, PARTIAL 29, TODO 47, DEFERRED 5).
- **Open:** house bots (DEC-06), API/authorization for starting a round, queue/service, tournament and map storage, qualification draw, replay lifecycle, resume authority, no independent review. Reading D1 (draw once, not per round) is mine.

### 2026-11-24 — BIO-305: replay storage, access and purge at archive (branch `BIO-305-replay-lifecycle`, cut from `main` after PR #18 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14-#18 all merged, so `main` has everything and this branch is not stacked. The owner said only "moving on to the next task" / "continue"; I chose BIO-305 from the coverage backlog under the standing delegation because DEC-10's recommendation (engine-native replays) makes it unblocked.
- **Built** `backend/match_orchestrator/replays.py` (+ `tests/test_replays.py`, 39 tests): a vault for the engine's `.bc26` files (one per game; hash must equal the launcher's, must be a complete gzip; private files; ids that cannot leave the folder; links never followed), `register_replay` / `register_from_result` (missing or damaged file = `unavailable` marker + staff incident, deliverable through `deliver_alerts`), `collect_bracket`, `fetch_replay` (Admin all, Organizer assigned, participant registered tournaments, any match of it; no access = same `NotFound` as unknown; archived = `Gone` for everyone incl. Admin; damaged = `Unavailable` + incident; hash checked every fetch), `archive_tournament` (mark first, then delete, then verify; `replays_deleted` only after the folder is gone), `purge_pending` (finishes crashed/failed purges; every purge re-sweeps the folder, so restored files go too), `replay_status`. `store.py` got two small hooks so the index reuses `JsonFileStore`'s lock and atomic write. CN-012 D1-D5 in `docs/CHANGE_NOTICES.md`.
- **Tests:** 128 orchestrator-suite tests pass on Python 3.12, 3.13, 3.14, 3.15 (9 skipped without integration); 96 with `BIO_INTEGRATION=1` on 3.15 (replays, orchestrator, bracket; 55 s) including a real engine replay stored, served and purged with the bracket result intact. 8 deliberate breakages: 7 failed the suite at once; the 8th (late registration after archive) survived because the threaded race test did not hit the window, so I added a deterministic test (archive fired between copy and record) and the breakage now fails. No stray processes, port 27185 free.
- **Docs:** CN-012, orchestrator README section, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (SRD-070 TODO -> PARTIAL; counts now DONE 10, PARTIAL 30, TODO 46, DEFERRED 5).
- **Not done / not verified:** HTTP endpoints, how a `Viewer` is built from a session, notifications, vault backups and restore drill, object storage and short-lived URLs, a browser player (DEC-10), whether a replay contains text a bot wrote (indicator strings) and so whether showing every replay to every participant leaks anything, who may archive, scheduling of `purge_pending`, retention if an archive is never run, no independent review. A reader that already opened the file keeps reading after the purge.
- **Decisions for the owner (default in force):** CN-012 D2 (participants may see every match of their tournament, per PRD wording), D3 (archive order and the late-worker refusal).
- Safety: only my own test processes ran; mutation tests edited `replays.py` in place and restored it from the original text in a `finally` (diff checked clean afterwards); no files outside the repo and scratchpad were touched.

### 2026-11-24 — BIO-202: upload check, static check plus trial match (branch `BIO-202-submission-trial-match`, cut from `main`, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14-#18 merged, #19 (BIO-305) still open, so this branch is cut from `main` and is not stacked (it touches no replay code). The owner said only "moving on to the next task"; I chose the runtime half of BIO-REQ-04 from the coverage backlog under the standing delegation because nothing blocks it.
- **Built** `backend/submission_check/trial.py` (+ `tests/test_trial.py`, README): static check via `bot_validator`, then the exact validated bytes play two full games in the real sandbox against the scaffold's example bot (pinned SHA-256), candidate on side A and on side B. Verdict `valid` / `rejected` (actionable reasons: `S-*`, `T-CRASH`, `T-LIMIT`) / `inconclusive` (platform fault or reference bot failed; nobody blamed). `may_activate(verdict, sha256)` is true only for a valid verdict and that exact file. Reasons use fixed wording; the bot's own output is attached only as the redacted participant view of the structured log. Same host lock as tournament matches. CN-013.
- **Tests:** 21 (19 unit with a fake game player, 2 real games with `BIO_INTEGRATION=1`: example bot valid, `hang_py` -> `T-LIMIT`, `crash_py` -> `T-CRASH`), unit tests pass on Python 3.12-3.15. 10 deliberate breakages: 8 caught at once; 2 survived (re-reading the file after validation; skipping the re-validation of the read bytes) until I added a swap-between-validation-and-staging test, then both were caught. No stray processes, port 27185 free.
- **Docs:** CN-013, `backend/submission_check/README.md`, `backend/README.md`, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (BIO-REQ-04 PARTIAL -> DONE, SRD-051 TODO -> PARTIAL; counts DONE 11, PARTIAL 29, TODO 46, DEFERRED 5).
- **Merge note:** PR #19 merged first; I merged `main` into this branch (merge commit, no force-push) and combined the coverage counts to DONE 11, PARTIAL 30, TODO 45, DEFERRED 5 and kept both task-log entries.
- **Not done / not verified:** upload endpoint, storage, activation state and verdict history (SRD-053), the upload size limit (policy `max_bytes` unset), throttling/queueing of checks, which maps and how many trial games the owner wants, trial on Python 3.12-3.14 (real games ran on 3.15 only), no independent review. A bot that behaves for two trial games can still fail later: the trial is a gate, not a proof.
- **Decisions for the owner (default in force):** CN-013 D1 (two games, both sides, `DefaultSmall`, against the example bot), D2 (inconclusive is not a rejection and not active).
- Safety: only my own test processes ran; mutation tests edited `trial.py` in place from a scratchpad backup and restored it (diff checked clean).

### 2026-11-24 — BIO-303/304 follow-up: map pools for tie-breaks (branch `BIO-303-tiebreak-map-pools`, cut from `main` after PR #20 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14-#20 all merged, `main` has everything, branch not stacked. The owner said only "moving on to the next task"; I chose this from the coverage backlog under the standing delegation because BIO-304 left "where tie-break maps come from" open and nothing blocks it.
- **Built** `backend/match_orchestrator/maps.py` (+ `tests/test_maps.py`, 34 tests): `load_engine_maps` (names and SHA-256 of the maps inside the pinned engine jar, read as a zip, size and count caps), `create_pool` (played maps, 1 normal and 3 final tie-break maps, engine version and file hashes pinned, never edited, same content = same pool, different content under one id = conflict), `verify_pool`, `create_bracket_from_pool` (refuses a pool that no longer matches the engine, stores the pool id on the bracket). CN-014 D1-D4.
- **Tests:** 34 pass: 32 unit, 1 on the real pinned jar, 1 real two-team final played on three real tie-break maps (`BIO_INTEGRATION=1`, 26 s); unit tests and the bracket suite pass on Python 3.12, 3.13, 3.14, 3.15. 12 deliberate breakages: 11 caught; the survivor "second pool with identical maps" became a test; the 12th (declared-size check) is equivalent because the bounded read behind it catches the same file. No stray processes, port 27185 free.
- **Docs:** CN-014, orchestrator README, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (SRD-024/025 gap text; counts unchanged: DONE 11, PARTIAL 30, TODO 45, DEFERRED 5).
- **Not done / not verified:** custom (Organizer-uploaded) maps, who chooses a pool and where tournament settings live (EPIC-04), re-verification before each round (draw time only), no independent review. Whether the real maps are balanced or suitable as tie-break maps was not judged.
- **Decisions for the owner (default in force):** CN-014 D3 (a tie-break map may not also be a played map) is my reading of "predefined tie-breaker maps".
- Safety: only my own test processes ran; mutation tests edited `maps.py` in place from a scratchpad backup and restored it (diff checked clean).

### 2026-11-24 — TC-05 partial: whole-tournament simulation (branch `BIO-303-simulated-tournament`, cut from `main` after PR #21 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14-#21 all merged, `main` = `c18e655`, branch not stacked. The owner said only "moving on to the next task"; I chose the "full simulated tournament" item of the coverage backlog under the standing delegation because every piece existed only as separately tested libraries and nothing blocks it.
- **Built** `backend/match_orchestrator/tests/test_tournament_e2e.py` (test only, no product code changed; CN-015): real engine jar pool -> five-team bracket (3 byes) -> `start_round`/`run_round` per round with real sandboxed matches -> `collect_bracket` after each round -> a second worker repeats every round (nothing changes) -> replay access rule -> archive, checked on disk. Teams: four example bots and one `crash_py`.
- **Result:** passed on the first real run (about 48 s) and found **no defect**. The crashing team got a bye, lost its first real match as a single-game `bot_forfeit`; the normal matches tied game 0 and played the pool's tie-break map; the final played `DefaultSmall, jail, pipes, keepout`; a stored coin flip exists exactly when `result_type` is `coin_flip`; advancement taken once for every series.
- **Mutation checks:** 4 breakages (pool tie-break map ignored, advancement never taken, collect stores nothing, archive reports a purge without deleting). Three failed the suite at once; the fourth survived the first version (`Gone` is returned before any file is looked at), so the test now lists the vault folder before and after the archive and the breakage fails. Sources restored from scratchpad copies, `git diff` clean.
- **Also tested:** orchestrator suite unit level 163 tests (11 skipped without integration) on Python 3.12, 3.13, 3.14, 3.15; the end-to-end test itself ran only with the launcher's default (lock-resolved) bot Python, not once per Python version. Port 27185 free; the only leftover process is the idle Gradle daemon from earlier runs.
- **Docs:** CN-015, orchestrator README section, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (BIO-REQ-10 text and backlog line; counts unchanged: DONE 11, PARTIAL 30, TODO 45, DEFERRED 5).
- **Not done / TC-05 still open:** house-bot fillers (DEC-06), qualification draw (DEC-14), more than five teams, API/authorization, queue or service, Admin alert delivery, a bot-forced platform failure inside a tournament, strong or odd bots. The test shows the pieces fit; it does not show the bracket is fair or the tournament survives load.
- **Next candidates (nothing blocked):** worker service plus queue around `run_round`; upload endpoint, activation and verdict history for the submission check (needs DEC-11 for storage); Jira breakdown of EPIC-04..08 (still undone, owner's earlier answer was ambiguous). Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark.
- Safety: only my own test processes ran; mutation tests edited `maps.py`, `bracket.py`, `replays.py` in place from scratchpad backups and restored them (diff checked clean); nothing outside the repo and scratchpad was touched.

### 2026-11-24 — BIO-EPIC-05 (with BIO-202): submission registry (branch `BIO-EPIC-05-submission-registry`, cut from `main` after PR #22 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14-#22 all merged, `main` = `3edf42a`, branch not stacked. The owner said only "moving on to the next task"; I chose this from the handoff's next candidates under the standing delegation because the upload check (CN-013) had no state around it and nothing blocks it. The worker queue and the Jira breakdown of EPIC-04..08 are still undone.
- **Built** `backend/submission_registry/registry.py` (+ `tests/test_registry.py`, README): every upload is an immutable numbered version (`<root>/<team>-v<N>/bot.py`, folder 0500, file 0400; `<root>` works as the match runner's `bots_dir`); static check at upload (invalid versions stay in the history); `claim_check` / `record_verdict` / `run_check` (one worker per version, 30-minute lease, verdict only for the live claim and the exact stored bytes); highest valid version is active, rejected / inconclusive / invalid never displace it, a late older verdict does not replace a newer one; deadline passed in by the caller (nothing stored at or after it, a later deadline reopens, idempotency key per team returns the same answer on retry); captain-only upload (DEC-02 recommendation), history and download for the team, assigned Organizer and Admin (staff reads audited), `NotFound` for everyone else; stored folders re-hashed before use (`Unavailable` + incident); `pin_tournament` write-once after the deadline, `pinned_folder`, `verify_pins`. CN-016 D1-D8.
- **Tests:** 57 (55 unit, 2 real with `BIO_INTEGRATION=1`: an example bot uploaded twice, really checked, activated, pinned and played through the match runner from the registry folders; a real crashing bot rejected while the active version stays, 34 s). Pass on Python 3.12-3.15 (unit) and 3.15 (real). 24 deliberate breakages: 23 caught at once; the survivor (a rejected or inconclusive verdict about another file, which only the hash check stops) became a test and is caught. Sources restored from a scratchpad copy (diff clean). No existing code was changed.
- **Docs:** CN-016, package README, `backend/README.md`, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (SRD-051/052/053 -> DONE, SRD-054/056/057 TODO or PARTIAL -> PARTIAL, others' text; counts DONE 14, PARTIAL 32, TODO 40, DEFERRED 5, verified by a script over the rows).
- **Not done / not verified:** upload endpoint and error format, authentication and how an `Actor` is built, tournament and deadline storage and the extension / emergency-override flow, link between a user and a team in a tournament (registration), notifications, rate limiting beyond the version cap, deletion and retention of source files (DEC-13), the database (DEC-11), the orchestrator calling `verify_pins`, a queue feeding `run_check`, showing the participant the bot's own output (not stored, D8), no independent review.
- **Decisions for the owner (default in force):** CN-016 D1 (captain-only upload; Admin does not upload on a team's behalf), D4 (upload time counts, a check may finish after the deadline), D6 (256 KiB, 500 versions are interim numbers).
- **Next candidates (nothing blocked):** worker service plus queue around `run_round` and `run_check`; Jira breakdown of EPIC-04..08; walk the upload flow end to end with the bracket (a pinned tournament drawn from the registry). Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark, DEC-13.
- Safety: only my own test processes ran (real games in the project sandbox, no network); mutation tests edited `registry.py` in place from a scratchpad copy and restored it (diff checked clean); nothing outside the repo and scratchpad was touched.

### 2026-11-24 — BIO-EPIC-03: worker and job queue (branch `BIO-EPIC-03-worker-queue`, cut from `main` after PR #23 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14-#23 all merged, `main` = `8678571`, branch not stacked. The owner said only "moving on to the next task"; I chose the worker and queue from the handoff's next candidates under the standing delegation because SRD-007 needs a worker outside the web process and nothing blocks it.
- **Built** `backend/work_queue/` (`jobs.py`, `worker.py`, `handlers.py`, `service.py`, README, 53 tests): one live job per key; claim token plus lease renewed by a helper thread while a handler runs; a dead worker's job is taken over after the lease and counts as a failure; a worker that lost its job cannot overwrite the new outcome; retry with growing waits, `dead` + incident + alert at the cap (5, interim), `Permanent` dead at once, `Defer` for work held by someone else (bounded at 1000); `revive` for operators. Two job kinds with ids only: `check_submission` (registry `run_check`) and `run_round` (`bracket.run_round`). An inconclusive check is a job failure (retried, nobody blamed); a paused round finishes its job. `python3 -m backend.work_queue.service --data-dir DIR run|run --once|enqueue-check|enqueue-round|status`; trial and tournament games share one `host.lock`. CN-017 D1-D7. No existing code changed.
- **Tests:** 52 unit pass on Python 3.12, 3.13, 3.14, 3.15; 1 real test with `BIO_INTEGRATION=1` (the worker as a separate process checks two uploaded example bots, then plays a started final with real sandboxed games, 44 s). Existing registry (57) and orchestrator (163) suites still pass. 29 deliberate breakages: 28 caught at once; the survivor (trial games using another host lock) became a wiring test and is caught. Sources restored from a scratchpad copy (diff clean). Port 27185 free, no stray processes.
- **Docs:** CN-017, `backend/work_queue/README.md`, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (SRD-007 gap text and backlog line; status and counts unchanged: DONE 14, PARTIAL 32, TODO 40, DEFERRED 5), README and ARCHITECTURE status lines.
- **Not done / not verified:** API or scheduler that enqueues work (nothing queues a check at upload, calls `purge_pending`/`verify_pins`, or sends notifications), several hosts (engine port and JSON stores assume one), a worker container or image, a real Admin alert channel (the CLI prints JSON), the orchestrator's own 2400 s per-attempt lease is still not renewed, the database (DEC-11), no independent review. The 120 s lease, 5 attempts and 1000 deferrals are interim numbers.
- **Decisions for the owner (default in force):** CN-017 D4 (an inconclusive check is retried by the queue, not shown to the participant as a result) and D5 (a paused round finishes its job; an operator re-queues it after resuming the game).
- **Next candidates (nothing blocked):** Jira breakdown of EPIC-04..08; walk the upload flow end to end (upload -> queued check -> activation -> pinned tournament drawn from the registry -> queued round). Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark, DEC-13.
- Safety: only my own test processes ran (real games in the project sandbox, no network); mutation tests edited source in place from a scratchpad copy and restored it; nothing outside the repo and scratchpad was touched.

### 2026-11-24 — BIO-EPIC-03: the flow between upload, queue, pins, bracket and round (branch `BIO-EPIC-03-upload-to-round-flow`, cut from `main` after PR #24 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14-#24 all merged, `main` = `75c458e`, branch not stacked. The owner said only "moving on to the next tasks"; I chose the "walk the upload flow end to end" candidate under the standing delegation, as a small library rather than a test only, because it also closes two listed gaps (nothing queued a check at upload; nothing called `verify_pins` before a round).
- **Built** `backend/tournament_flow/flow.py` (+ README, 29 tests): `upload` (submit + queue the check, safe to retry at every point), `sweep_checks` (queue unchecked versions without a job; dead jobs left for an operator), `open_bracket` (pin after the deadline, then draw from a verified pool with exactly the pinned versions; team without an active version excluded and listed; fewer than 2 refused; bracket remembers its tournament), `start_round` (re-hash every pinned file via `pinned_folder`, compare pins with the drawn versions, then start and queue; once per round), `housekeeping` (sweep, store replays, skip archived tournaments, finish interrupted purges). CN-018 D1-D6. No existing code changed.
- **Tests:** 28 unit + 1 real (`BIO_INTEGRATION=1`, 46 s: two example bots uploaded, checked by a separate worker process, activated, pinned, drawn from the real engine maps, round started and queued, played to a champion). Unit tests pass on Python 3.12, 3.14 and the default `python3`; **3.13 and 3.15 were not on this machine's path, so not run here**. Work-queue and registry suites still pass (110). 19 deliberate breakages: 18 caught; the survivor (sorting teams before the draw) is equivalent because stored pins fix the order. Two mutants survived the first test version (archived tournament not skipped; a missing explicit "no tournament" message) and became tests. One design correction while testing: `verify_pins` after `pinned_folder` was redundant (same set, same hash check), so I removed it rather than keep an untestable line. Port 27185 free, no stray processes.
- **Found while writing the tests:** `housekeeping` would have raised `ArchivedRefused` for a bracket whose tournament was archived with unregistered replays; it now skips and lists those.
- **Docs:** CN-018, `backend/tournament_flow/README.md`, backend/README, README and ARCHITECTURE status lines, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (SRD-007, SRD-023, SRD-055 text and backlog line; statuses and counts unchanged: DONE 14, PARTIAL 32, TODO 40, DEFERRED 5).
- **Not done / not verified:** the API that calls these and decides who may; a timer that opens the bracket at the deadline and runs `housekeeping`; tournament, deadline and registration storage; notifications; house bots; no independent review.
- **Decision for the owner (default in force):** CN-018 D4 — a team with no active bot at the deadline is left out of the bracket and listed. Alternatives: forfeit loss, or a house bot (DEC-06). The PRD does not say.
- **Next candidates (nothing blocked):** Jira breakdown of EPIC-04..08 (still undone); the backend API skeleton (needs DEC-11 for stack/database, so ask first); a scheduler for deadline events. Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark, DEC-13.
- Safety: only my own test processes ran (real games in the project sandbox, no network); mutation tests edited `flow.py` in place from a scratchpad copy and restored it (diff checked clean).

### 2026-11-24 — BIO-EPIC-06: tournament lifecycle, deadlines and the deadline timer (branch `BIO-EPIC-06-tournament-lifecycle`, cut from `main` after PR #25 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #14-#25 all merged, `main` = `6e06764`, branch not stacked. The owner said only "on to the next task"; I chose this from the handoff's candidates under the standing delegation (the scheduler for deadline events needed a tournament record first, and nothing blocked it).
- **Built** `backend/tournaments/tournaments.py` (+ README, 53 tests): the tournament record and the state machine of the data model; create (idempotent), submit, approve, reject (reason kept), edit (each field frozen by its own deadline, `expected_version`), `extend_deadline` and `emergency_override` (Admin only, confirm, reason, audit, and the notice participants must get), open registration, mark running and completed, archive (replays purged first), delete (keeps the audit), visibility by role with one `NotFound` for hidden and missing, deadline history. `scheduler.py` (18 tests): `tick` draws the bracket when the submission deadline passes, marks running and completed, runs housekeeping, delivers incidents; a tournament that cannot be drawn gets one staff incident and never stops the others; it never starts a round. CN-019 D1-D8.
- **Defect found and fixed (in existing code):** `flow.open_bracket` wrote the write-once pins before checking that two teams can play; a tournament with fewer than two active bots would pin, fail and could never be drawn again, even after an Admin extension and a new upload. Fix: `registry.preview_pins` (read only, `pin_tournament` shares its code) and the check runs first; pending checks still win over "too few teams". 4 registry and 3 flow regression tests.
- **Tests:** 551 backend unit tests pass on Python 3.12 and 3.14 (48 skipped without `BIO_INTEGRATION`); **3.13 and 3.15 are not on this machine's path, so not run**. 31 deliberate breakages: 30 caught at once; the survivor (pin guard ignoring pending checks) became a test. No real-engine run for the scheduler (the real flow was proven in CN-018). Sources restored from a scratchpad copy (diff clean). Port 27185 free; only the idle Gradle daemon remains.
- **Docs:** CN-019, `backend/tournaments/README.md`, backend/README, README and ARCHITECTURE status lines, CHANGELOG (Added and Fixed), `docs/REQUIREMENTS_COVERAGE.md` (SRD-030..037 and BIO-REQ-12 TODO -> PARTIAL, SRD-054 gap text; counts now DONE 14, PARTIAL 41, TODO 31, DEFERRED 5, checked by counting rows).
- **Not done / not verified:** the API and authentication (an `Actor` is passed in), real Organizer assignments (the creating Organizer counts as assigned), registration and rosters (the timer's default team list is "teams that uploaded"), notifications (the notices are returned, nothing sends them), a timer process or unit, cleanup of data other libraries hold for a deleted tournament, the database (DEC-11), no independent review.
- **Decisions for the owner (default in force):** CN-019 D1 (Admin's own draft is approved directly), D2 (a creating Organizer counts as assigned), D3 (registration deadline not after submission), D4 (field-to-deadline mapping), D5 (no extension after the draw), D7 (manual opening; completed tournaments must be archived before deletion). Still open from CN-018: D4 (team with no active bot is excluded).
- **Next candidates (nothing blocked):** Jira breakdown of EPIC-04..08 (still undone); registration and roster library (needs DEC-01 for codes; roster format open); the API skeleton (needs DEC-11, so ask first). Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark, DEC-13.
- Safety: only my own test processes ran; mutation tests edited source in place from a scratchpad copy and restored it (diff checked clean); nothing outside the repo and scratchpad was touched.


### 2026-11-24 — BIO-EPIC-05: official roster, invitation codes and registration (branch `BIO-EPIC-05-registration-roster`, cut from `main` after PR #26 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #1-#26 all merged, `main` = `2cf7b73`, branch not stacked. The owner said only "on to the next task"; I chose the registration and roster library from the handoff's candidates under the standing delegation (SRD-038..044 had no code, and the participant `Actor` that the registry needs had no source). The Jira breakdown of EPIC-04..08 and the API skeleton (needs DEC-11) are still undone.
- **Built** `backend/registration/registration.py` (+ README, 69 tests): roster import (JSON rows or CSV; each row judged alone; idempotent; no personal data in summaries), correction of unregistered entries, one single-use code per participant (100 bits, plaintext returned once, SHA-256 stored; first issuance Admin or assigned Organizer, revoke and replace Admin only with confirm and reason), `claim` (open and before the deadline; wrong pair consumes nothing and always gives the same answer; failures recorded and limited per email and per source, only waiting, expiring), a right pair consumes the code and locks the entry, `confirm_email` completes it (refused after the deadline until an extension), `actor_for` (participant `Actor` from verified memberships only), `registered_teams`, `team_view` (no emails), staff `report` with the excluded, `list_codes` (expiry computed from the live deadline), `purge_tournament`. CN-020 D1-D8. Small change to existing code: `tournaments.manages` (public form of the managing rule).
- **Defect found while writing it (in my own first draft, not on `main`):** raising `Mismatch` inside the store transaction discarded the failed-attempt record, so the limiter never counted; the refusal is now raised after the block is written (mutation "failed attempt not recorded" proves the test catches it).
- **Tests:** 69 new tests pass on Python 3.12 and 3.14 (**3.13 and 3.15 are not on this machine's path, so not run**); 348 tests across registration, tournaments, registry, flow, queue, bracket, replays and validator pass. 44 deliberate breakages: 43 caught at once; the survivor (comparing only a hash prefix) became a test with a real 32-bit prefix collision. A real captain upload and a refused member upload in the submission registry use the Actor from `actor_for`. Sources restored from a scratchpad copy (diff clean). No real-engine run (nothing here plays games). Port 27185 free.
- **Docs:** CN-020, `backend/registration/README.md`, backend/README, README and ARCHITECTURE status lines, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (SRD-041/042/043 TODO -> DONE; SRD-038/039/040/044 and BIO-REQ-13 TODO -> PARTIAL; counts now DONE 17, PARTIAL 46, TODO 23, DEFERRED 5, checked by counting rows).
- **Not done / not verified:** HTTP API and error format, account creation, passwords, sessions and the verification email (EPIC-04), delivery of codes, notifications (extension, exclusion), wiring `registered_teams` into `scheduler.tick` (its default is still "teams that uploaded"), captain transfer and account deletion (SRD-065..067), an Admin correction of a locked entry, the database (DEC-11), no independent review.
- **Decisions for the owner (default in force):** CN-020 D1 (CSV/JSON format, ASCII-only emails, team key = team id, 10 members per team), D2 (Organizer issues first codes; replacement Admin only), D4 (a failed-attempt pause per email can delay a victim for up to 15 minutes), D5 (captain comes from the roster; no Admin exception for locked entries), D6 (a team needs one verified member to be drawable). Still open from before: CN-018 D4, CN-019 D1-D7.
- **Next candidates (nothing blocked):** wire `registered_teams` into the timer and add a registration-aware end-to-end test; Jira breakdown of EPIC-04..08; notifications library (SRD-060/061); account deletion and captain transfer (needs DEC-07 for the no-successor case, so ask); API skeleton (needs DEC-11, so ask first). Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark, DEC-13.
- Safety: only my own test processes ran; mutation tests edited `registration.py` in place from a scratchpad copy and restored it (diff checked clean); nothing outside the repo and scratchpad was touched.


### 2026-11-25 — BIO-EPIC-06/05: the deadline timer draws the registered teams (branch `BIO-EPIC-06-timer-registered-teams`, cut from `main` after PR #27 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #1-#27 all merged, `main` = `0467fea`, branch not stacked. The owner said only "moving on to the next task"; I took the first loose end from the last entry's candidates under the standing delegation (the roster existed, the timer did not use it).
- **Built:** `scheduler.tick(..., registration=...)` draws `registration.registered_teams`; a registered team without a bot is pinned `None` and named as excluded, a team off the roster is never drawn, nobody registered blocks with one staff incident; `teams_of` plus `registration` together, or a registration of another tournament record, is a `ValueError`. The default (teams that uploaded) is unchanged. CN-021 D1-D3. 9 new tests in `test_scheduler.py`, including roster import -> codes -> claim -> verify -> captain upload with `actor_for` -> deadline -> draw -> round -> completed.
- **Tests:** 629 backend unit tests pass on Python 3.12 and 3.14 (**3.13 and 3.15 not on this machine's path, so not run**). 5 deliberate breakages, all caught; source restored from a scratchpad copy (diff clean). No real-engine run (nothing here plays games). Port 27185 free.
- **Docs:** CN-021, tournaments/registration/backend READMEs, ARCHITECTURE, CHANGELOG, REQUIREMENTS_COVERAGE (SRD-044 gap text only; counts unchanged: DONE 17, PARTIAL 46, TODO 23, DEFERRED 5).
- **Not done:** the timer as a running process, the API, exclusion notices, a roster-less path (use the default or `teams_of`), no independent review. **Note:** the session's attribution reminder asked for a Co-Authored-By trailer; the owner's standing rule (no co-authors) takes precedence, so none was added.
- **Decisions for the owner (default in force):** CN-021 D1 (unregistered team never drawn), D3 (nobody registered blocks with an incident). Still open: CN-018 D4, CN-019 D1-D7, CN-020 D1/D2/D4/D5/D6.
- **Next candidates:** notifications library (SRD-060/061, several libraries already return notices); Jira breakdown of EPIC-04..08; account deletion and captain transfer (needs DEC-07, ask); API skeleton (needs DEC-11, ask first). Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark, DEC-13.
- Safety: only my own test processes ran; nothing outside the repo and scratchpad was touched.


### 2026-11-25 — BIO-EPIC-06: notifications library (branch `BIO-EPIC-06-notifications`, cut from `main` after PR #28 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #1-#28 all merged, `main` = `9cf009d`, branch not stacked. The owner said only "moving on to the next task"; I took the first candidate of the last entry (notifications, SRD-060/061) under the standing delegation.
- **Built** `backend/notifications/notifications.py` (+ README, 71 tests; CN-022): dashboard copy always created per recipient (idempotent by event key), ten fixed event templates with checked parameters, feed/read/mark-all-read for the recipient only, `update_preferences` (only `email_enabled`; the dashboard cannot be switched off), email outbox `deliver_emails` (lease, provider outside the lock, retry 1/4/16/64 min, 5 attempts, give-up with audit, preference re-read at send time, no addresses stored, provider errors stripped of addresses), Admin delivery record, `purge_tournament`, `from_notice`/`notify_notice` for the extension and override notices. `registration` gained `account_ids` and `official_email`.
- **Tests:** 700 backend unit tests pass on Python 3.12 and 3.14 (**3.13 and 3.15 not on this machine's path, so not run**). 32 deliberate breakages, all caught (one survived first: duplicate recipients; assertion tightened). Source restored from a scratchpad copy (diff clean). No real provider, database or engine.
- **Docs:** CN-022, `backend/notifications/README.md`, backend/README, README and ARCHITECTURE status lines, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (SRD-060, SRD-061, BIO-REQ-16, BIO-NFR-07 TODO -> PARTIAL; SRD-035/037 gap text; counts now DONE 17, PARTIAL 50, TODO 19, DEFERRED 5, checked by counting rows).
- **Not done:** HTTP API, real email provider, calling `notify` from validation/match/qualification/elimination/exclusion/announcement sources (only the two `tournaments` notices have an adapter), TC-08 provider-outage drill, mandatory security emails (open), account deletion, no independent review. **Note:** the session's attribution reminder asked for a Co-Authored-By trailer; the owner's standing rule (no co-authors) takes precedence, so none was added.
- **Decisions for the owner (default in force):** CN-022 D2 (English wording, unreviewed), D3 (unverified claimants are notified), D5 (retry numbers). Still open: CN-018 D4, CN-019 D1-D7, CN-020 D1/D2/D4/D5/D6, CN-021 D1/D3.
- **Next candidates:** wire event sources to `notify` (validation result from the queue handler, round results from `bracket`, exclusion from `tick`); Jira breakdown of EPIC-04..08; account deletion and captain transfer (needs DEC-07, ask); API skeleton (needs DEC-11, ask first). Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark, DEC-13.
- Safety: only my own test processes ran; mutation tests edited `notifications.py` in place from a scratchpad copy and restored it (diff checked clean); nothing outside the repo and scratchpad was touched.


### 2026-11-25 — BIO-EPIC-06: notification sources (branch `BIO-EPIC-06-notification-sources`, cut from `main` after PR #29 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #1-#29 all merged, `main` = `ed1b7f4`, branch not stacked. The owner said only "moving on to the next task"; I took the first candidate of the last entry (wire the event sources to `notify`) under the standing delegation.
- **Built** `backend/notifications/sources.py` (CN-023): `validation_result` (valid and active -> accepted; invalid -> rejected with the recorded reasons; inconclusive is not news), `round_results` (every decided match, also of a paused round: result for both teams, qualified, eliminated, byes), `draw_exclusions` (registered team without a bot; claimed-but-unverified accounts). Hooks: `check_submission_handler(on_decided=)` (also fires when a retry finds the verdict stored, so a crash between verdict and notice heals), `run_round_handler(on_round=)`, `tick(notifications=, registration=)` (notifies before `mark_running`; a failure leaves the tournament open and blocked with an incident, the next tick finishes), worker program `--notify` / `build_worker(notify=True)` / `notification_hooks`. `tick` now reports `excluded`.
- **Tests:** 30 new tests; 730 backend unit tests pass on Python 3.12 and 3.14 (**3.13 and 3.15 not on this machine's path, so not run**). 25 deliberate breakages: 24 caught at once, one equivalent mutant (dropping the team from an event key; the notification id already includes the recipient); two first survived (key collision between two versions of one team; a paused round's hook failure not asserted) and became tests; the CLI flag survived once and became a test. Sources restored from a scratchpad copy (diff clean). No real engine game, provider or API. Port 27185 free.
- **Docs:** CN-023, notifications/tournaments/work_queue READMEs, README and ARCHITECTURE status lines, CHANGELOG, `docs/REQUIREMENTS_COVERAGE.md` (SRD-060/061, BIO-REQ-16 gap text; counts unchanged: DONE 17, PARTIAL 50, TODO 19, DEFERRED 5).
- **Not done:** announcements (need the API), calling `notify_notice` automatically after an extension/override, the worker and timer as running services, mandatory security emails, account deletion, TC-08 drill, no independent review. **Note:** the session's attribution reminder asked for a Co-Authored-By trailer and a "Generated with" line; the owner's standing rule (no co-authors) takes precedence, so none was added.
- **Decisions for the owner (default in force):** CN-023 D2 (team events go to verified members only), D3 (what counts as news), D4 (round notice wording and who gets which), D6 (a notification failure blocks the draw). Still open: CN-018 D4, CN-019 D1-D7, CN-020 D1/D2/D4/D5/D6, CN-021 D1/D3, CN-022 D2/D3/D5.
- **Next candidates:** Jira breakdown of EPIC-04..08; account deletion and captain transfer (needs DEC-07, ask); API skeleton (needs DEC-11, ask first); a runner that wires the timer + `deliver_emails` + worker (a "service" entry point) is possible without DEC-11 but would be another JSON-file stand-in. Needs the owner: DEC-06, DEC-14, DEC-11, DEC-04 benchmark, DEC-13.
- Safety: only my own test processes ran; mutation tests edited `sources.py`, `handlers.py`, `scheduler.py`, `service.py` in place from scratchpad copies and restored them (diff checked clean); nothing outside the repo and scratchpad was touched.


### 2026-11-25 — BIO-EPIC-04..08: Jira breakdown (branch `BIO-EPIC-04-jira-breakdown`, cut from `main` after PR #30 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #1-#30 all merged, `main` = `ad7cd89`, branch not stacked. The owner said only "moving on to the next task"; I took the Jira breakdown of EPIC-04..08, which every "next candidates" list since CN-018 named and which needs no owner decision (the other candidates need DEC-07 or DEC-11).
- **Built (documents only, no code):** `docs/JIRA_BREAKDOWN.md` (CN-024): 46 proposed tasks `BIO-401..410`, `501..508`, `601..611`, `701..709`, `801..808`; each has the requirements and test cases it covers, "State today" (library done with its CN, not started, or owner first) and what must come first. A carry-over table keeps the open parts of earlier epics under their old keys (BIO-204 benchmark, BIO-203 review, BIO-303 house bots and qualification draw, BIO-306 seed and alert, BIO-305 replay endpoint, BIO-102 Python 3.13/3.15 runs) so no key has two meanings. Dependency order and critical path at the end. Pointers added in PRD §10, PROJECT_PLAN §6 table and README.
- **Also corrected:** PROJECT_PLAN §6.1 and §6.2 still said "Phase 0 is in progress; no later phase has started" and "no pinned dependencies, no automated tests"; they now state the coverage-matrix position (DONE 17, PARTIAL 50, TODO 19, DEFERRED 5) and point to the breakdown.
- **Checked:** a script confirmed that every BIO key mentioned in the breakdown is defined, and read the dependency column for cycles (none). No tests were run (no code changed); coverage counts unchanged.
- **Not done / not verified:** no issue was created in any tracker (no Jira access here); no estimates or dates (the PRD forbids dates before the benchmark); no owner review of the list. **Note:** the session's attribution reminder asked for a Co-Authored-By trailer and a "Generated with" line; the owner's standing rule (no co-authors) takes precedence, so none was added.
- **Decisions for the owner (default in force):** CN-024 D1 (the proposed numbering) and D4 (requirement-to-epic mapping, including deletion in epic 06 and load, recovery, licensing and pilot in epic 08). Still open: CN-018 D4, CN-019 D1-D7, CN-020 D1/D2/D4/D5/D6, CN-021 D1/D3, CN-022 D2/D3/D5, CN-023 D2/D3/D4/D6.
- **Next candidates:** stack-neutral work from the breakdown: the API-contract gap of BIO-406 (users, roles, Organizer assignments), a service runner (worker + timer + `deliver_emails`, BIO-409, another JSON-file stand-in), account deletion and captain transfer (needs DEC-07, ask), API skeleton (needs DEC-11, ask first). Needs the owner: DEC-11, DEC-06, DEC-14, DEC-04 benchmark, DEC-13, DEC-07, DEC-10.
- Safety: only reads and edits inside the repo; no processes started.

### 2026-11-25 — BIO-102: Python 3.13 and 3.15 verified; protocol-violation race fixed (branch `BIO-102-python-313-315-runs`, cut from `main` after PR #31 merged, PR to `main`)
- **Start-of-task check:** handoff and memory agreed; PRs #1-#31 all merged, `main` = `839cda7`, branch not stacked. The owner said only "on to the next task"; I took the BIO-102 carry-over because `uv` now provides 3.13.18 and 3.15.2 and every handoff since CN-018 said they were not run.
- **Ran:** all 22 backend test modules on 3.12.15, 3.13.18, 3.14.10, 3.15.2: unit (730, all pass) and with real games (`BIO_INTEGRATION=1`, about 6-7 min per Python).
- **Found a real defect:** one real-game test (`test_security_review ... test_out_of_turn_frames_cannot_hurt_the_other_team`) failed on 3.15 and 3.14 in the full run and once in 12 standalone runs on 3.13 (never on 3.12 in 12): the router refused A's out-of-turn frame but the engine had already logged the game as finished, `classify` returned `normal`, **the hostile sender won**. Not a version difference; a timing race that SR-01's "3 of 3 runs" could not show. **Fixed (CN-025 D2):** a protocol violation recorded by the router is charged to the sender whether or not a result was logged (`launcher.py`: `_router_protocol_violation`, `_runner_fault`); guard breach and match timeout keep precedence; other router endings still never override a finished game.
- **Built:** `backend/run_tests.py` (finds every `backend/<pkg>/tests/test_*.py`, `--matrix`, `--integration`, prefix filter; a missing Python, a module that does not import, zero tests run or any failing version is a failure) - the command BIO-804's CI should call. Docs: CN-025, CHANGELOG, SECURITY_REVIEW SR-01 follow-up, TECHNICAL_DOCUMENTATION, README, coverage SRD-003 note, PROJECT_PLAN, JIRA_BREAKDOWN BIO-102 row.
- **Tests:** 21 new (5 rules, 16 runner); **751 pass on Python 3.12, 3.13, 3.14 and 3.15** as unit tests and with real games on each (3 skipped without the engine package in the interpreter; those 3 pass in `backend/.venvs/py<version>`). After the fix the race test ran 20 times each on 3.13 and 3.15 (120 real matches) with no failure. Mutation checks: 2 of the fix, 8 of the runner, all caught (one looked missed only because Python reused cached bytecode for an equal-length replacement; cleared the cache and it was caught). Sources restored from a scratchpad copy (diff clean). Port 27185 free afterwards.
- **Not done / not verified:** 3.16 and free-threaded builds; other OSes; no CI; the failure rate before the fix was not measured (2 of 4 full runs, 1 of 12 standalone), so "fixed" rests on the rule being deterministic plus 120 clean matches; other router timing races were not hunted beyond the suite. Coverage counts unchanged (DONE 17, PARTIAL 50, TODO 19, DEFERRED 5).
- **Decisions for the owner:** none new. Still open: CN-018 D4, CN-019 D1-D7, CN-020 D1/D2/D4/D5/D6, CN-021 D1/D3, CN-022 D2/D3/D5, CN-023 D2/D3/D4/D6, CN-024 D1/D4; DEC-03/04/06/07/10/11/13/14.
- **Next candidates:** the API-contract gap of BIO-406 (users, roles, Organizer assignments; documents), service runner (BIO-409: worker + timer + `deliver_emails`, another JSON-file stand-in), account deletion and captain transfer (needs DEC-07, ask), API skeleton (needs DEC-11, ask first).
- Safety: only my own test processes ran (real games in the project sandbox, no network); mutation tests edited source in place and restored it from a scratchpad copy; nothing outside the repo and scratchpad was touched. **Note:** the session's attribution reminder asked for a Co-Authored-By trailer and a "Generated with" line; the owner's standing rule (no co-authors) takes precedence, so none was added.


### 2026-11-26 — BIO-EPIC-00: Claude-to-Codex project memory intake (branch `BIO-EPIC-00-codex-project-memory`, based on merged `origin/main`, PR to `main`)

- **Request and sources:** reconstruct the complete project and where Claude stopped. Inspected the 43-note Claude memory inventory and relevant workflow/specification/component/backlog notes; indexed all 22 project session logs and read the final session, owner instructions and corrections; reviewed project specifications, coverage, change notices, package interfaces and integration source. No raw transcript or credential material imported; original Claude records left unchanged.
- **Reconciled state:** the initial clean local `main` / `origin/main` was `839cda7` (PR #31), while memory described PR #32. GitHub confirmed #32 merged on 2026-11-25 at 09:40:40 Asia/Karachi; fetched `origin/main` = `7322441`, containing `8c32719` (BIO-102, CN-025). No open PRs at intake. The branch starts at the merged main, with no stacked implementation dependency. Local `main` itself was not rewritten.
- **Saved:** `docs/PROJECT_MEMORY.md` with the latest checkpoint, source map, owner workflow, module and flow map, confirmed/default/open decisions, historical vs fresh test evidence, stale-context corrections and complete remaining backlog. Added the current-checkpoint pointer here and a README documentation link; updated CHANGELOG. `.gitignore` now covers root `AGENTS.md` and `.codex/`; the local Codex entrypoint reads the shared memory and handoff, respecting the owner's agent-file policy.
- **Fresh verification:** `python3 backend/match_runner/launcher.py verify` passed. `backend/.venvs/py3.15/bin/python backend/run_tests.py`: 751 discovered, 706 passed, 45 skipped (integration opt-in cases), 10.853 s. The first restricted attempt failed with socket `PermissionError` and bubblewrap network setup denial; rerunning the unchanged suite outside Codex's restricted sandbox passed. No new tests or application code, no new four-version or real-game matrix. The four-version and 120-match evidence remains attributed to Claude/CN-025.
- **Memory checks:** verified Markdown links and frontmatter, ignored local agent files, unchanged requirement counts (17 DONE / 50 PARTIAL / 19 TODO / 5 DEFERRED = 91), whitespace and privacy scan. No configured vault graph/index or skill update was needed; repository Markdown is the durable project memory destination.
- **Risks/decisions:** no new product decisions or requirement-status changes. Earlier handoff snapshots and some coverage gap descriptions are stale; memory explicitly points to code and CN-018–025. No production stack, auth, API, database or website was implemented during intake.
- **Next work retained:** stack-neutral BIO-406 API-contract gap or interim BIO-409 service wiring; DEC-11/BIO-401 before backend implementation, DEC-07 before account deletion. Full gaps and pending owner decisions are in `docs/PROJECT_MEMORY.md`, with `docs/REQUIREMENTS_COVERAGE.md` and `docs/JIRA_BREAKDOWN.md` remaining the detailed scope sources.

### 2026-11-26 — BIO-406: access-control API contract proposal (branch `BIO-406-access-control-contract`, from merged `origin/main`, PR to `main`)

- **Start-of-task check:** read shared project memory, handoff and relevant PRD/SRD/API/model/test specifications. Confirmed PR #33 merged and fetched `origin/main` = `3e4f867`; clean new branch, no stacked dependency. Chose the next stack-neutral candidate from the prior entry: BIO-406's documentation slice. This does not complete the BIO-406 implementation task or approve the backend stack.
- **Changed files:** `docs/API_CONTRACT.md` adds seven user/role/Organizer-assignment routes, trusted Actor/scope rules, safe `403`/`404`, access revisions, idempotency, revocation and durable audit behavior; `/me` describes its safe fields. `docs/DATA_MODEL.md` aligns proposed records, constraints and access matrix. `docs/TEST_PLAN.md` adds 14 planned TC-07 cases. `docs/CHANGE_NOTICES.md` records CN-026; `docs/JIRA_BREAKDOWN.md` and `docs/REQUIREMENTS_COVERAGE.md` distinguish the drafted contract from unimplemented behavior. Updated `CHANGELOG.md`, this log and `docs/PROJECT_MEMORY.md` with the full remaining backlog retained.
- **Source finding and risk:** `tournaments._manages` grants creator access independently of assignment scope. A future assignment-revocation endpoint would be ineffective for creators unless implementation replaces that fallback. CN-026 proposes an explicit assignment at draft creation, with no continuing creator bypass. No code changed or vulnerability proof is claimed.
- **Decisions:** CN-026 D1–D3 are proposals for review (Admin-only access administration, creator/revocation behavior, revisions/audit/last-active-Admin invariant), not approved requirements or implemented interim defaults. D4 keeps single/multiple roles, staff/participant combinations, permission composition and initial Admin/staff provisioning/recovery unresolved. DEC-11 remains necessary before backend implementation, DEC-07 before account deletion; existing execution gates remain open.
- **Checks/results:** documentation validation passed: eight fenced JSON examples; unique method/path pairs with seven added routes; 14 unique planned cases; local Markdown links; all 91 requirement statuses unchanged (17 DONE / 50 PARTIAL / 19 TODO / 5 DEFERRED); nine-category project backlog preserved; frontmatter, whitespace (`git diff --check`) and added-line credential scan. No application code, backend test suite, real engine game or HTTP permission test was run for this documentation-only task. Historical Python/integration evidence remains attributed to CN-025 and the prior intake.
- **Memory/workflow:** used Obsidian memory closeout with repository Markdown as the established memory destination, and security-audit guidance for permission boundaries; no full security audit, skill update, generated graph/index or raw chat import. Configured commit author preserved; no co-author/generated-by attribution. PR explicitly targets `main`; do not merge without the owner's request.
- **Next work / whole backlog:** interim BIO-409 service wiring is an independent candidate; BIO-401/DEC-11 unlocks production backend work. Review CN-026 and role/provisioning policy before implementing BIO-406. All nine backlog categories remain in `docs/PROJECT_MEMORY.md`: backend foundation; supervised services/alerts; execution gates; registration/submissions; tournament operations/deletion; notifications; replays/logs/privacy; website/launch; owner/legal/deferred work. No requirement status was advanced by this proposal.


### 2026-11-26 — BIO-409: interim configured service runner (branch `BIO-409-service-runner`, from merged `origin/main`, PR to `main`)

- **Start/scope:** read project memory, the complete handoff/latest log and relevant SRD/PRD/test/Jira specifications and source interfaces. Confirmed PR #34 merged to `main`; fetched base `a74e699`; new branch with no stacked dependency. Chose the independent interim service candidate from the previous log under the standing delegation; production BIO-409 remains open.
- **Built (CN-027):** `backend/services/runner.py` with strict operator configuration and separate `worker`, `maintenance`, `emails`, `alerts` and `status` commands. Worker verifies the installed runtime and always enables notification hooks/sandbox. Maintenance always supplies roster, notifications and replay vault; draws/completes tournaments, recovers unqueued checks, collects replays and retries interrupted purges, never starts rounds. Optional trusted adapters supply email/address lookup and Admin-alert handoff. Absent adapters leave deliveries/incident acknowledgments pending. Failed-email alert receipts survive restarts; callbacks receive IDs/type/counts, not raw provider/incident text. One role per data directory, graceful signals, private new state and JSON counts/status.
- **Files/docs:** new service package, tests, example JSON and reviewable `battle-it-out@.service`; README/backend/package READMEs, architecture, technical documentation, CHANGELOG, change notice, Jira/requirement evidence and these memory/handoff notes updated. No legacy library behavior or bot/engine implementation changed.
- **Verification:** 18 service tests, 17 unit cases pass on 3.12.15/3.13.18/3.14.10/3.15.2; all 18 pass with the real-engine subprocess lifecycle on project 3.15.2 (37.336 s). Real workers check two uploaded bots, maintenance excludes a registered third team with no bot and draws without starting, an Organizer starts the final, real games/replays complete, repeated commands replay nothing, archive deletion is checked on disk with match history retained. Unit tests also cover missing adapters, failed delivery/retry, incident and failed-email recovery, role-lock exclusion and idle SIGTERM. Full backend: 769 discovered, 723 passed, 46 skipped (unit mode). A local-path temporary copy of the systemd template passes `systemd-analyze verify`; no unit installed/started. Restricted uv discovery and systemd checks needed unrestricted reruns; full backend/real games ran outside the restricted sandbox. No current four-version full-backend/integration matrix is claimed. Final documentation checks passed: 57 local links across 20 changed/new files, Python/JSON syntax, whitespace, frontmatter, added-line credential scan, all 91 unchanged requirement statuses and all nine backlog categories.
- **Risks/decisions:** CN-027's single-host process/configuration/interval/adapter/shutdown choices are reversible interim engineering defaults. Systemd supervision is an example, not target-host evidence. No real provider/channel was contacted, no services deployed, no worker image/digest or CI. The fixed engine port, existing retry defaults, nonrenewed 2400 s match-attempt lease, forced-stop limitations and all execution gates remain. DEC-11 still gates the production stack, DEC-07 account deletion; CN-026 role policy remains proposed. Requirement statuses stay 17 DONE / 50 PARTIAL / 19 TODO / 5 DEFERRED; evidence/gaps updated.
- **Memory/workflow:** Obsidian memory closeout uses the established repository Markdown, with no raw chat/credentials or external vault/graph/index/skill changes. Temporary state/output only; existing user replays preserved. Configured author retained with no co-author/generated-by lines. Commit/push and PR explicitly target `main`; do not merge without the owner's request.
- **Next work / complete backlog:** BIO-401/DEC-11 approval and remaining execution gates are the main unlocks; written launch/runbook work can proceed independently. Deploy/supervise CN-027 only after provisioning the runtime and approving actual provider/channel adapters; implement BIO-406 only after role/provisioning decisions and its backend dependencies. All nine backlog categories remain in `docs/PROJECT_MEMORY.md`: backend foundation; supervised services/alerts; execution gates; registration/submissions; tournament operations/deletion; notifications; replays/logs/privacy; website/launch; owner/legal/deferred work. Include eventual deletion/retention of operational email-alert receipts.


### 2026-11-26 — BIO-EPIC-06: activate all five deferred feature groups (branch `BIO-EPIC-06-deferred-feature-suite`, from merged `origin/main`, PR to `main`)

- **Owner scope/decisions:** requested work on all five deferred features; selected Django/DRF + PostgreSQL and React/TypeScript, Python multi-file/curated dependencies first with other languages after compatibility work, and private viewing for signed-in tournament members/assigned Organizers/Admins. CN-028 records confirmed choices separately from interim caps, auth/provisioning/transport/review defaults. No production hosting/provider or gate waiver is inferred.
- **Start/workflow:** read memory, handoff, relevant PRD/SRD/API/model/test/flow/engine sources. Confirmed PR #35 merged; fetched current main `2e06a4b`; new Jira-named umbrella branch with no stacked dependency. Existing engine remains the simulator, Java remains internal engine/transport code, and other bot languages are not enabled in this phase.
- **Implementation/files:** new `backend/submission_bundle/` validates bounded flat Python ZIPs and exact curated source, with complete digest/trial/activation/pin/download binding; additive validator/registry/trial changes preserve single-file semantics. `backend/live_view/` supplies a no-socket transport-only NetServer adapter, native numeric board state, optional launcher/worker wiring and archive cleanup. `backend/webapp/` adds pinned Django/DRF/PostgreSQL settings/migrations, native sessions/CSRF, independent login limits, verified roster/explicit assignment scope, operator provisioning, real submission endpoints, analytics/CSV, transactional versioned/idempotent disputes and append-only audit/history, plus an Admin operations reader. `frontend/` adds pinned React/TS/Vite, responsive landing and feature console and Playwright checks. Updated DESIGN.md, PRODUCT.md, README/package guides, PRD/SRD/API/model/flow/test/architecture/technical/plan/Jira/coverage/CN/CHANGELOG and shared continuation notes.
- **Verification/results:** full backend Python 3.15.2 unit mode: 779 discovered, 731 passed, 48 skipped; complete real-engine mode: all 779 passed in 332.531 s. Targeted bundle/live/service integration: 28 passed; 18 service tests separately pass with live-frame/replay deletion checked on archive. Real live checks observe board changes before completion, no port-6175 listener, numeric-only schema/mode0600 and baseline engine round/reason equivalence; native multi-file/curated-source bots pass both trial sides. Bundle/validator unit checks pass on 3.12.15/3.13.18/3.14.10 (22 discovered, 19 passed/3 expected skips each). PostgreSQL web suite: 20 cases for HTTP/CSRF/scope/source privacy/role revocation/deadlines/upload/dispute versions/idempotency/rollback/history/provisioning. Frontend type/production build and three desktop/mobile browser flows pass, including real login, analytics, dispute/comments, catalogue/logout and Admin operations. Browser download completed but installer extraction stalled; repaired its cached archive under /tmp and reran successfully. Fixture data is explicitly labeled; no production users/events/provider/channel were touched. Existing replays preserved; current evidence is separate from Claude's historical matrix.
- **Coverage/risks:** all five former deferred groups are active PARTIAL, not completed launch features. Counts now 17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED = 91. Proposed keys extend to BIO-509/510, BIO-612/613 and BIO-710/711, alongside BIO-709; no tracker issue or duplicate key created. Full core JSON-to-PostgreSQL migration, public registration/recovery, global roles/policy, remaining screens, full replay/overlays/accessibility, production deployment/providers/image/CI and all prior execution gates remain open. Initial dependency catalogue is biohelpers only; arbitrary installs/custom runtimes are unapproved. Dispute review never changes results or reruns games; appeals/corrections/notifications remain open.
- **Skills/memory:** Sites local repository/design workflow and Obsidian memory closeout; two bounded read-only engine/native-module research agents under Sites research-delegation guidance, with no agent file edits or independent audit. No external Site created/published, no raw chat/credentials imported, no public skill or generated graph/index update needed. Updated the ignored local AGENTS.md entrypoint to reflect these explicit owner choices; shared context remains in project memory. Configured author/no co-author or generated-by attribution preserved. Commit/push and PR explicitly target main; do not merge without owner instruction.
- **Closeout checks:** 69 changed/new tracked-candidate files, 80 local Markdown links, Python/JSON syntax, added-line/new-file whitespace, credential-pattern scan, all 91 requirement IDs with current counts, 52 later proposed Jira tasks without duplicate definitions, and all nine complete backlog categories checked. Only named project files are staged; generated assets, runtime data, local environments, browser downloads and agent files remain ignored/untracked.
- **Whole remaining backlog retained:** all nine detailed categories in `docs/PROJECT_MEMORY.md`: full backend/account/global-access/persistence foundation; supervised production services/providers/image; execution gates; remaining roster/registration/submission contracts/limits/later languages; tournament operations/disputes/deletion lifecycle; notifications; replay/log/privacy; remaining website/accessibility/capacity/deployment/CI/pilot; owner/legal/follow-up scope. Next engineering work follows these gaps; no new release date or production acceptance is declared.

### 2026-11-26 — BIO-404: consistent HTTP errors and process liveness (branch `BIO-404-api-errors-health`, from merged `origin/main`, PR to `main`)

- **Start/scope:** read shared memory, handoff/latest log and relevant API/SRD/test/Jira specifications and implementation. Confirmed PR #36 merged into main; fetched base `7f25963`; new task branch with no stacked dependency. Chose the next backend-foundation slice under standing delegation: common HTTP errors/request IDs and process liveness. BIO-404 remains open for its broader scope.
- **Implementation/files:** `backend/webapp/api_errors.py` adds the outer Django response normalizer and known-library DRF mapping, fresh server-owned request IDs, no-store API responses, generic hidden-resource/server-failure wording and safe CSRF responses. Settings/URLs/views wire it in, add public GET/HEAD `/api/v1/health/`, and require JSON login (`415` otherwise). `tests_http.py` and `tests.py` verify framework errors and real PostgreSQL/session/receipt/privacy behavior. Updated web README, API_CONTRACT, TEST_PLAN, JIRA_BREAKDOWN, REQUIREMENTS_COVERAGE evidence, CHANGE_NOTICES (CN-029), CHANGELOG and shared memory/handoff.
- **Behavior/decisions:** original status, method/retry headers and cookies survive normalization. Single validation messages stay actionable; field details stay structured. Unexpected exceptions, including ordinary `ValueError`, remain server failures and reach Django logging; their text is hidden in normal/debug responses. Every retry gets a fresh matching header/body ID without persisting correlation IDs in receipts. Caller-supplied IDs are ignored; completion logs include only ID/status. Liveness deliberately accesses no database/accounts/legacy stores/engine and does not claim readiness. These are reversible implementation choices; no new product/provider/hosting decision is inferred.
- **Checks/results:** Python 3.15.2: all 40 web tests pass (23 PostgreSQL feature + 17 boundary cases); the standalone boundary suite also passes with database access forbidden. Tests include both CSRF paths, login, malformed input/media, method/retry headers, content negotiation, view/downstream-middleware exceptions, debug redaction, identical hidden/missing errors and stored `409` replay with a fresh request ID and unchanged state. Django system and migration-drift checks pass. Full backend unit mode: 779 discovered, 731 passed / 48 skipped, 11.470 s. No new engine/browser/four-version run; CN-025/028 evidence remains historical. Disposable private PostgreSQL clusters under `/tmp` are stopped after checks; existing user data/replays are untouched.
- **Corrections and limits:** initial directory-label Django discovery failed because `backend` is a namespace directory; documented explicit labels `backend.webapp.tests backend.webapp.tests_http` pass. The new helper was renamed from `http.py` to `api_errors.py` after the first import check exposed stdlib shadowing. No schema migration needed. Production dependency readiness, Django exception-log access/retention, pagination/global idempotency/concurrency and remaining core APIs stay open. Requirement evidence updated without status changes (17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED = 91).
- **Memory/workflow:** Obsidian memory closeout uses the established repository Markdown. No external vault, raw chat/credentials, public skill or generated graph/index change. Named task files only; preserve configured author and add no co-author/generated-by attribution. Commit/push and PR target `main`; do not merge without owner instruction.
- **Complete remaining backlog:** all nine detailed categories remain in PROJECT_MEMORY.md: backend/account/global-access/persistence foundation; supervised production services/providers/image; execution gates; roster/registration/submission contracts/caps/later languages; tournament/dispute/deletion operations; notifications; replay/log/privacy; remaining website/accessibility/capacity/deployment/CI/pilot; owner/legal/follow-up decisions. Next independent backend candidates are a bounded core schema/store-migration slice or recipient-only notification API wiring. Public recovery, global roles, deletion/house-bot/qualification policy and production choices still need their documented decisions.
- **Closeout validation:** 15 task files, six Python sources parsed, 33 local Markdown links, eight fenced API JSON examples, unique numbered API/test sections, whitespace and credential-pattern scan pass. All 91 requirement IDs/statuses and all nine backlog categories retained; backlog categories 2–9 are byte-for-byte unchanged from main. No generated runtime/frontend/agent files are included.

### 2026-11-26 — BIO-607: recipient notification API (branch `BIO-607-notification-api`, from merged `origin/main`, PR to `main`)

- **Start/scope:** read project memory, handoff/latest log, API/SRD/data-model/
  test/Jira requirements and existing account/notification/service code. Confirmed
  PR #37 merged; fetched base `f551850`. Chose the prior handoff's recipient
  notification API candidate under standing delegation; no stacked dependency.
  This is a bounded BIO-607 slice, not full notification or backend acceptance.
- **Files/implementation:** `backend/webapp/domain.py`, `views.py`, `urls.py`
  and `api_errors.py` wire GET feed, PATCH read/unread and GET/PATCH preferences
  to the existing notification library/store. New `tests_notifications.py`
  covers the HTTP/account/outbox boundary; the notification module docstring
  and package/root READMEs describe it. Updated API_CONTRACT, TEST_PLAN,
  JIRA_BREAKDOWN, REQUIREMENTS_COVERAGE, CHANGE_NOTICES (CN-030), CHANGELOG,
  project memory and this log. No schema migration or frontend change.
- **Behavior/decisions:** require the explicit operator-created participant
  roster link on every request. Numeric Django IDs cannot select a legacy
  inbox; staff privileges never grant recipient access. Unlinked/staff accounts
  return `403`; anonymous `401`; another recipient's notice, including within a
  team, is indistinguishable from missing `404`. Historical personal notices
  remain readable independently of tournament scope. Feed has bounded interim
  offset pages, deterministic equal-time order and strict filters/query fields;
  new notices can shift pages, so no global pagination decision is claimed.
  JSON/CSRF setters are naturally idempotent. Preference and its audit share
  the legacy-store transaction; workers see the same email switch and keep
  mandatory dashboard notices. Shared errors/no-store/request IDs apply;
  provider/recipient/internal metadata is excluded. These are reversible local
  adapter choices, with no new product/provider/hosting approval.
- **Checks/results:** project Python 3.15.2: **57 web tests pass** (23 existing
  PostgreSQL feature + 17 boundary + 17 notification), 5.228 s; Django system and
  migration-drift checks pass, no migration. New cases cover real sessions/CSRF,
  deactivation, recipient/numeric-ID collision privacy, current links,
  historical notices, safe projections, filters/paging/order/query refusals,
  repeated setters, preference rollback and fresh service runtime with
  email-off/queued deliveries/injected provider outage. Full backend unit mode:
  **779 discovered, 731 passed / 48 skipped**, 11.576 s. No new engine/browser/
  four-version matrix or real-provider drill. Disposable private PostgreSQL
  clusters are stopped; test state stays under `/tmp`; existing user data and
  replays remain untouched.
- **Risks/remaining:** notifications are still JSON-backed. Staff/unlinked
  recipient provisioning, notification screens, announcement API, automatic
  deadline/override/approval/dispute notices, affected-user counts,
  wording/retry/mandatory-security-email policy, providers/deployment and real
  outage/backup drills remain. No SQL/JSON cross-store atomicity or concurrent
  link-revocation commit invariant is claimed. Requirement evidence updated;
  statuses stay **17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED = 91**.
- **Memory/workflow:** Obsidian memory closeout uses the established repository
  Markdown, with no external vault, raw chat/credentials, public skill or
  generated graph/index update. Configured author preserved; no co-author or
  generated-by attribution. Named task files only; commit/push and PR explicitly
  target `main`; do not merge without owner instruction.
- **Complete remaining backlog:** all nine detailed categories remain in
  PROJECT_MEMORY.md: backend/account/global-access/persistence foundation;
  supervised production services/providers/image; execution gates;
  roster/registration/submission contracts/caps/later languages;
  tournament/dispute/deletion operations; remaining notifications;
  replay/log/privacy; remaining website/accessibility/capacity/deployment/CI/
  pilot; owner/legal/follow-up decisions. Next independent candidates are
  recipient notification UI (BIO-703) or a bounded core schema/store-migration
  slice; policy/provider/production choices remain open as documented.
- **Closeout validation:** 18 named task files, six Python sources parsed,
  64 local Markdown links, eight fenced API JSON examples, unique API sections
  and method/path pairs, whitespace and credential-pattern scan pass. All 91
  requirement statuses are unchanged; backlog categories 1–5 and 7–9 are
  byte-for-byte unchanged, with category 6 reconciled to this implementation.
  No generated/runtime/frontend/agent artifacts are included.

### 2026-11-26 — BIO-703: participant dashboard and inbox

- Started `BIO-703-notification-inbox` from fetched `origin/main` at `22ec3dc`
  after PR #38 merged. Used the Sites local repository workflow and the shared
  repository memory closeout.
- Added dashboard and inbox routing in `frontend/src/main.tsx`, the shared
  session client in `api.ts`, the inbox and scoped notice preview in
  `notifications.tsx`, and responsive styling. Dashboard deadline times follow
  the browser timezone. The inbox includes historical notices, unread filtering,
  20-item pages and confirmed read/unread and email changes. Unauthorized
  accounts receive a refusal screen. Staff recipient provisioning and final
  pagination remain separate work.
- Updated browser tests and added the local fixture seeder. TypeScript and Vite
  production build passed. All five Playwright tests passed in 10.0 s against
  disposable Django/PostgreSQL and local JSON state. The preference test uses
  a click and waits for the saved state because the checkbox reflects server
  confirmation. Services were stopped after verification. No engine, provider
  or production deployment was exercised.
- Updated the design and frontend guides, API/flow/test/Jira/coverage evidence,
  changelog, CN-031 and project memory. All 91 statuses remain 17 DONE /
  61 PARTIAL / 13 TODO / 0 DEFERRED. All nine categories remain in the complete
  project backlog. Next independent candidate is BIO-605 private replay delivery
  with the current vault. The configured author and explicit PR base `main`
  workflow apply.

### 2026-11-26 — BIO-605: private replay download

- Cut `BIO-605-private-replay-download` from fetched `origin/main` at
  `22ec3dc`. BIO-703 PR #39 was open against main when this task started.
- Added the replay route and game ID discovery in the web app. The vault opens
  a regular file without following links in its storage tree, verifies its
  registered digest and size, and rechecks archive state before handing off the
  stream. Current participant/Organizer/Admin scope applies on every request.
  Missing, hidden and deleted records return the same `404`. A visible
  archived record returns `410`; a damaged or missing indexed file returns
  `503` and records one incident.
- Django system and migration-drift checks passed. All 66 web tests passed
  (nine new, 6.314 s), including archive during verification, session scope
  changes and on-disk purge with history intact. The initial streaming test
  duplicated Django's response-close hook; consuming the Django test iterator
  closes the stream once. Backend unit mode ran 779 tests with 731 passed and 48
  skipped. All 39 targeted replay tests passed (18.735 s) in real-game mode.
  Test state/replays stayed temporary.
- Updated replay API and test docs, web README, Jira, coverage, changelog,
  CN-032 and project memory. All nine backlog categories and all 91 requirement
  statuses remain. Role-scoped log HTTP, offline playback, indicator-text
  review, backup/purge of all production copies and object storage are open.
  An already-admitted stream may finish after archive. Next independent
  candidate is BIO-805 operator runbooks for the interim services.

### 2026-11-26 — BIO-805: interim operator runbook

- Cut `BIO-805-interim-operator-runbooks` from fetched `origin/main` at
  `22ec3dc` while PRs #39 and #40 were open against main. Read the merged
  project memory/handoff and checked the current service, web and policy
  interfaces. The runbook focuses on the existing single-host setup.
- Added `docs/OPERATIONS_RUNBOOK.md` for incident status, paused matches,
  dead jobs, email failures, deadline requests, purge, backup/restore and
  key rotation. Updated `USER_GUIDE.md` and `ADMIN_GUIDE.md` for current
  provisioned accounts, console features and unfinished Admin actions.
- Rehearsed PostgreSQL and filesystem capture/checksum/restore using private
  disposable fixtures. Verified scoped login, a submission digest, match and
  dispute references, email preference, readable active replay and absent
  archived artifact. A local signing-key replacement refused an old session
  and allowed fresh CSRF login. The rehearsal check uses the registry's
  `content_hash` field. All 18 real-game service integration tests, 34 queue
  tests and 53 tournament tests passed. Temporary clusters stopped after
  verification. No external provider or production state was used.
- Updated test/Jira evidence, service/root documentation, CN-033 and shared
  memory. The 91 statuses and nine backlog categories remain. Production
  restore, approved adapters, runbook sign-off, and operational mutation
  authority remain. Next independent candidate is BIO-603 bracket HTTP reads.

### 2026-11-26 — BIO-603: scoped bracket and game results

- Cut `BIO-603-bracket-result-api` from fetched `origin/main` at `22ec3dc`,
  while BIO-703, BIO-605 and BIO-805 PRs were open against main. Read the
  merged memory/handoff, API contract, requirements and bracket/series rules.
- Added `backend/webapp/results.py`, routes and seven scoped web cases.
  Exposes existing draw/bracket/byes, per-game IDs and states, result and
  pinned bot version IDs, tie-break order and the stored coin flip.
  Before a draw the bracket is null. Results survive archive. Signed-in
  scope changes apply on the next request. Worker internals stay private.
- All 64 Django tests passed in 5.786 s with disposable PostgreSQL. System
  and migration-drift checks passed. Bracket/series unit mode found 55 cases,
  51 passed and four integration cases skipped. No new engine run for this
  read-only change.
- Updated API/test docs, web README, Jira, coverage, CN-034 and memory.
  SRD-028 moved to PARTIAL, for 17 DONE / 62 PARTIAL / 12 TODO / 0 DEFERRED
  across 91 rows. All nine backlog categories remain. Round starts and
  generation, map-pool selection, score fields and full results UI are open.

### 2026-11-26 — BIO-606: confirmed tournament archive API

- Cut `BIO-606-tournament-archive-api` from fetched `origin/main` at
  `22ec3dc` while earlier task PRs were open against main. Read the merged
  memory/handoff and archive, role, vault and recovery requirements.
- Added the CSRF-protected archive route for Admins and explicitly assigned
  Organizers. It requires `{"confirm":true}` and checks the lifecycle, current
  grant and audit capacity before touching the shared vault. The tournament
  store lock protects the audit slot through the transition. A per-tournament
  purge lock serializes archive and maintenance for the same vault folder.
- Added six archive HTTP cases and a vault lock regression. 63 PostgreSQL web
  cases passed in 6.143 s, including denial, malformed requests, one history
  event, on-disk purge and no replay access after a failed purge. System and
  migration checks passed. All 111 targeted replay/tournament/service tests
  passed in real-engine mode in 48.461 s. Temporary outputs only.
- Updated API/web/test/Jira/coverage docs, CN-035 and shared memory. The
  requirement statuses and nine backlog categories remain. The endpoint
  reports the shared vault purge state. Retention of worker output and
  production backups, supervision and permanent deletion remain open.
- Follow-up batch check combined the code from PRs #39–43 in a disposable
  checkout. All 79 Django tests and the frontend production build passed.
  Adjusted the archive module import placement so the bracket and archive
  URL additions apply together. Shared documentation overlaps between the
  independent PRs and must be preserved when the branches land.

### 2026-11-26 — Merge reconciliation for PRs #39–43

- The owner authorized direct merges. BIO-703 #39 was already in `main`
  at `f849dd9`. Reconciled and merged BIO-605 #40, BIO-805 #41 and BIO-603 #42
  in order. BIO-606 #43 brings the confirmed archive API into that merged set.
- Preserved all CN-031–035 entries, the five task logs and all nine backlog
  categories. Consolidated the API and test documentation and refreshed the
  user guide for the merged dashboard, inbox, replay, results and archive
  features. Coverage is 17 DONE / 62 PARTIAL / 12 TODO / 0 DEFERRED.
- Verified the reconciled #43 tree on project Python 3.15.2. All 79 Django
  tests passed, with system and migration-drift checks. All 111 targeted replay,
  tournament and service integration tests passed, along with the frontend
  production build and all five Playwright tests. Tests used disposable
  PostgreSQL, local services and temporary replay paths. No provider or
  production environment was used.

### 2026-11-26 — BIO-505: submission read endpoints

- Started from merged `origin/main` `d66b95d` on
  `BIO-505-submission-read-api`. The approved current upload paths were
  available for this task.
- Added validation details for one version and game IDs on history. Scope
  checks bind history and validation to the requested tournament. Official
  roster teams can read empty history before the first upload. Staff history
  and validation reads create PostgreSQL audit records. Existing source and
  bundle downloads retain integrity checks and legacy audit.
- All 85 Django tests passed in 9.713 s with disposable PostgreSQL, including
  six new cases. System and migration-drift checks passed. Registry and bundle
  units ran 70 cases, 67 passed and three real-engine cases skipped. Test state
  stayed temporary. No new engine or browser tests were needed for the reads.
- Updated API/test docs, coverage, CN-036, Jira and project memory. BIO-505
  closes under the current automatic activation rule. Production storage and
  retention remain in the backlog. SRD-057 moves to DONE for 18 DONE /
  61 PARTIAL / 12 TODO across 91 requirements. Continued on independent
  frontend foundation work (BIO-701) from merged main.

### 2026-11-26 — BIO-701: frontend foundation

- Started from merged `origin/main` `d66b95d` on
  `BIO-701-frontend-foundation`, with the independent BIO-505 PR pending.
- Finished the client error envelope and request ID support in `api.ts`.
  `main.tsx` now guards restricted direct links, preserves the destination
  through sign-in and supports keyboard skip navigation in both the public
  page and private console.
- TypeScript and Vite build passed; all eight Playwright cases passed in
  12.1 s with a disposable PostgreSQL database and real Django sessions.
  New cases check keyboard focus, restricted route refusal and the request ID
  on a real failed login. Local processes stopped after the suite.
- Updated the design, development guide, coverage, Jira, changelog,
  CN-037 and project memory. BIO-701 closes for the current console.
  All 91 requirement statuses and the nine backlog categories remain.
  Full usability/accessibility acceptance is tracked under BIO-708.

### 2026-11-26 — BIO-603: bracket and round actions

- Started `BIO-603-bracket-round-actions` from merged main `d66b95d` with the
  previous bracket reads in place and independent BIO-505/701 PRs open.
- Added scoped staff pool selection, manual draw and sequential round start.
  The scheduler and API share the draw; current deadlines and map hashes are
  checked before pins. Draw records exclusions and never starts a round.
  Start checks idempotency, current authorization and pinned integrity; it
  cannot requeue a paused round. Read projections show recorded game win counts.
- All 85 Django tests passed (six new action tests, 9.221 s). System and
  migration-drift checks passed. Selected scheduler/flow/map/service integration
  mode passed all 164 tests in 79.846 s with temporary real-game outputs.
- Updated the API/README, Jira, coverage, CN-038 and shared memory. Existing
  code and the three staff actions complete BIO-603. SRD-023 moves to DONE.
  Organizer screens, raw engine points, production deployment, house bots
  and cutoff draw are tracked separately. All nine backlog categories remain.

### 2026-11-27 — BIO-510: exact curated dependency releases

- Started BIO-510-curated-dependency-pins from fetched origin/main at d66b95d
  while PRs #44–46 were open against main. Read the merged memory, latest
  handoff and bundle, API, data-model and requirements specifications.
- Updated the bundle catalogue and validator, HTTP catalogue and React list.
  Each exact release has a reviewed digest. Publication and ingestion verify
  the shipped bytes. Stored bundles use their declared release to verify
  their existing bytes. Reject duplicate declarations and preserve the
  biohelpers 1.0.0 digest, manifest and aggregate content hashes.
- All 73 targeted bundle/registry tests passed with the real engine
  (31.063 s). All 80 web tests passed with disposable PostgreSQL (8.154 s).
  Django system and migration-drift checks and the production frontend
  build passed. Confirmed the original CN-028 fixture hash with the base
  implementation. Tests used temporary outputs.
- Updated the bundle guide, API contract, Jira, test plan, coverage, changelog,
  CN-039 and project memory. All 91 requirement statuses and nine backlog
  categories remain. An additional module name needs a collision review
  against previously accepted local modules. No new package was added.

### 2026-11-27 — BIO-504: submission upload contract

- Started BIO-504-upload-contract from fetched origin/main at d66b95d while
  PRs #44–47 were open against main. Read project memory, latest handoff and
  the upload, deadline, requirements and acceptance specifications.
- Updated the HTTP upload route, bundle size errors and tournament flow.
  Exactly one multipart bot.py or bounded ZIP is accepted from the current
  captain. The tournament store lock protects the deadline while the shared
  flow stores and queues the upload. The 201 version shape stays compatible.
  Actionable static 422 details identify the stored rejected version and its
  findings. The console refreshes history after a rejected attempt.
- All 84 Django cases passed with disposable PostgreSQL on the final run
  (7.784 s), with system and migration-drift checks. All 102 targeted
  bundle/registry/tournament-flow integration cases passed (62.693 s).
  The production frontend build and all five Playwright cases passed (9.8 s).
  Checks used disposable state and replays.
- Updated the API and app guides, Jira, requirement coverage, test plan,
  changelog, CN-040 and project memory. SRD-050 and SRD-054 are DONE for the
  upload contract. All 91 rows and nine backlog categories remain. The
  product size limits and deployed edge request limits remain open.

### 2026-11-27 — BIO-602: deadline actions and participant notices

- Started BIO-602-deadline-notices from fetched origin/main at d66b95d with
  PRs #44–48 open against main. Read the project memory, latest handoff and
  tournament, notification, API, requirements and acceptance specifications.
- Added confirmed Admin deadline extension and emergency override routes.
  Current authorization is checked for each request and again under the
  account lock before committing. The tournament change, audit record,
  same-key receipt and notice audience share one store transaction.
  Notification publication is idempotent, respects the existing email
  preference and recovers through maintenance. The service reports pending
  events. Pinned entry versions block reopening and map overrides.
- Reused the fresh-deadline draw lock from the parallel BIO-603 work in the
  scheduler so this branch can land independently. A regression extends
  the deadline after the scheduler reads its initial snapshot and verifies
  the timer does not pin or draw early.
- All 87 Django cases and system/migration checks passed with disposable
  PostgreSQL (8.639 s). All 200 targeted tournament/notification/service
  integration tests passed, including the stale-deadline case and real
  engine service lifecycle. Test state and replays stayed temporary.
- Updated the API and service guides, runbook, Jira, test plan, changelog,
  CN-041, coverage and memory. All 91 statuses and nine backlog categories
  remain. Email production delivery, Admin screens and DEC-08 remain open.

### 2026-11-27 — BIO-610: role-scoped audit feeds

- Cut BIO-610-scoped-audit-log from fetched origin/main at d66b95d.
  Read project memory, the latest handoff and the audit requirements,
  existing API contract, data model, tests and event sources.
- Added read-only tournament and Admin global audit APIs. The endpoints
  combine the existing audit stores, order entries by timestamp/source/
  sequence, and return bounded offset pages. Current verified team and
  assigned Organizer permissions apply. The Admin global filter retains
  access to deletion records and omits free-form or secret fields.
- All 85 Django tests passed on disposable PostgreSQL in 8.496 s, including
  six new scope, retention, pagination and redaction cases. System and
  migration-drift checks passed. This change adds no database migration.
- Updated the Admin and web guides, endpoint contract, test plan, coverage,
  Jira, changelog, CN-042 and project memory. All 91 statuses and nine
  backlog categories remain. Production audit migration, series/incident
  coverage and the dedicated Admin screen remain.

### 2026-11-27 — BIO-509: reproducible Python bundle downloads

- Started BIO-509-reproducible-bundle-exports from fetched origin/main at
  d66b95d. Read the project memory and handoff, and the CN-028 bundle,
  data-model, upload and verification contracts.
- Updated authorized ZIP export to write stable ordered members and metadata.
  The canonical requirements file is included when dependencies are declared.
  Omitting it for dependency-free bundles preserves the 32-file limit on
  re-upload. Existing stored manifests and content hashes stay compatible.
- All 72 selected bundle/registry cases passed in 30.468 s with the real
  engine. The unit matrix found 72 cases on each of Python 3.12–3.15, with
  69 passes and three expected integration skips each. Tests use temporary
  state and outputs.
- Updated Jira, the bundle guide, test plan, requirement coverage, changelog,
  CN-043 and project memory. All 91 requirement statuses and nine backlog
  categories remain. The final cap, production acceptance and later
  language work stay open.

### 2026-11-27 — BIO-501: official roster endpoints

- Cut BIO-501-roster-endpoints from fetched origin/main at d66b95d. Read
  project memory, latest handoff and the roster, scope, date and test
  requirements. Reused the CN-020 CSV/JSON formats and interim limits.
- Added current-staff roster and report reads, exact multipart CSV or
  bounded JSON import, and optimistic correction with existing registration
  locks. The registration transaction stores the import receipt and audit
  together. The response reports rejected row numbers and safe reasons.
- All 84 Django tests passed against disposable PostgreSQL in 8.545 s,
  including five roster HTTP cases. System and migration checks and all
  149 targeted roster/tournament unit cases passed. The final parser uses
  the 1 MiB route limit before JSON decoding so oversized CSV and JSON
  both return 413.
- Updated the web guide, API contract, Jira, coverage, test plan,
  changelog, CN-044 and project memory. All nine backlog categories and
  91 requirement rows remain. SRD-038 is DONE. The owner has yet to
  finalize the format defaults and any correction exception after claim.

### 2026-11-27 — BIO-503: private team profiles

- Cut BIO-503-team-profile from fetched origin/main at d66b95d. Read the
  project memory, handoff, team access contract and roster policies.
- Added the tournament-scoped team route. Current verified members, assigned
  Organizers and Admin see the official name and verified slots with the
  captain designation. Missing, mismatched and foreign scope share 404.
  Archive keeps current access. Claimed-name and team size rules reuse
  the existing roster implementation.
- All 83 Django cases passed on disposable PostgreSQL in 8.521 s, including
  four new team/profile cases. System and migration checks and all 69
  targeted registration tests passed.
- Updated the web and API guides, test plan, Jira, requirement evidence,
  changelog, CN-045 and memory. All 91 statuses and nine backlog categories
  remain. DEC-12 and historical account deletion are still open.

### 2026-11-27 — BIO-605: private structured match logs

- Cut BIO-605-scoped-match-log-api from fetched origin/main at d66b95d.
  Read project memory, handoff, existing replay/attempt APIs and CN-007
  visibility policy. Continued BIO-605 after its earlier replay download.
- Added the scoped log route for official game attempts. It checks current
  role and exact game-side membership, selects the latest recorded log
  unless an attempt is requested and verifies normal worker storage, size,
  SHA-256, event order and identity. Reuses the structured-log role filter
  and projects known fields. Archive leaves retained log history readable.
- All 86 Django cases passed with disposable PostgreSQL (8.653 s), including
  seven new log access and integrity cases. System and migration checks passed.
  All 54 targeted structured-log and service integration cases passed
  with real engine coverage (38.965 s). Test replay paths were temporary.
- Updated the API and web guides, coverage, Jira, test plan, CN-046,
  changelog and project memory. All 91 statuses and nine backlog categories
  remain. Browser playback, durable production log retention and object
  storage decisions remain open.

### 2026-11-27 — Merge reconciliation for PRs #44–54

- Reconciled the eleven separate Jira branches in a disposable worktree
  from origin/main at d66b95d. Preserved CN-036–046, eleven task logs, all
  nine backlog categories and all 91 requirement rows. The combined
  requirement counts are 22 DONE / 57 PARTIAL / 12 TODO.
- Combined Django checks passed (127 in 15.254 s), with system and
  migration-drift checks. All 412 targeted integration tests passed
  (102.163 s, including real Battlecode games). Full backend unit mode
  found 786 tests with 738 passes and 48 expected integration skips.
  The frontend production build and all eight Playwright checks passed.
  Test databases, services and replays used temporary state.
- The owner authorized the merges. The pull requests landed individually
  on main in numerical order, using the verified conflict resolutions.
  Forty-five tracked Jira items remain.

### 2026-11-27 — BIO-601 tournament lifecycle API

- Started `BIO-601-tournament-lifecycle-api` from fetched main at `2ff7bcd`.
  The new Django lifecycle module exposes draft creation and scoped detail,
  edits, creator submit/resubmit, Admin review and manual registration opening.
  `backend/tournaments/tournaments.py` checks the transition version under
  the same store lock as its audit. The collection keeps the console response.
- Creation requires `Idempotency-Key`. A stable generated ID allows the same
  request to recover from an interrupted PostgreSQL assignment commit. An
  Organizer assignment is explicit and audited; a revocation blocks replay.
  Final approval notification delivery and management UI remain open.
- All 132 Django cases passed with system and migration-drift checks using
  disposable PostgreSQL. Python 3.15 backend unit mode found 786 tests, with
  738 passes and 48 expected integration skips. Loopback and bubblewrap needed
  permission outside the shell sandbox. Existing replays were preserved.
- Updated the API contract, Jira, CN-047, coverage and project memory. SRD-030
  through SRD-033 move to DONE for the local HTTP contract. BIO-REQ-15 moves
  from TODO to PARTIAL for the tested operations. Coverage is 26 DONE,
  54 PARTIAL and 11 TODO. All nine backlog categories remain, with 44 Jira
  tasks still open after this implementation.
- All 137 Django tests passed with the Python code from PRs #55–57 applied
  together in a disposable checkout, with system and migration checks. The PRs
  remain individually based on main. Shared documentation appends overlap.

### 2026-11-27 — BIO-407 official series and match incident audit

- Started `BIO-407-match-audit-history` from fetched main at `2ff7bcd` while
  BIO-601 PR #55 was open against main. `backend/webapp/audit.py` now reads
  official bracket-linked series history and match-worker incidents. Team
  and Organizer scopes apply to series. Admin incident openings and resolutions
  have separate IDs and use typed fields, with game scope from stored pairings.
- All 129 Django tests passed on disposable PostgreSQL, including actual
  library-generated coin flip and pause/resume records, cross-tournament
  filters, and a verified participant without a series. System and migration
  checks passed. Tests used disposable state and no engine match was run.
- Updated the API, Jira, coverage evidence, CN-048 and project memory. All
  status counts and nine backlog categories remain. BIO-407 still needs the
  permanent legacy audit migration, queue/replay incident sources and full
  deletion and recovery verification.

### 2026-11-27 — BIO-502 staff invitation code API

- Started `BIO-502-staff-invitation-codes` from fetched main at `2ff7bcd`
  with #55 and #56 open against main. The roster API now provides listing
  and initial issuance for current staff, and Admin-only revoke and replace
  with confirmation and a reason. It reuses `backend/registration` as the
  authority for eligibility, status, hashes, single use and audit.
- Initial issuance retries skip already-issued entries and replacement
  retries return conflict. Plaintext appears only in successful create
  responses, and the listing excludes reasons and hashes. Current roster
  deadlines determine expiry. Account claims, delivery and verification
  remain tracked under BIO-502.
- All 130 Django tests passed against disposable PostgreSQL, with system and
  migration checks. The tests exercised CSRF, current scope, exact Admin
  rights and old-code refusal. Updated the API and web guides, test plan,
  coverage evidence, Jira, CN-049 and project memory. All 91 requirement
  statuses and nine backlog categories remain. User replay files were preserved.

### 2026-11-27 — BIO-407 queue and replay incident audit

- The owner requested merging the prior batch. PRs #55–57 merged into main
  with the documentation reconciled, ending at `4413b90`. All 91 coverage
  rows and CN-047–049 are present. The earlier combined checkout passed 137
  Django tests. This task started from the merged commit on
  `BIO-407-queue-replay-audit`.
- `backend/webapp/audit.py` now includes queue and replay incident openings
  and resolutions for Admin. Queue scope comes from a stored submission or
  bracket; replay scope is recorded in the vault. Unassigned incidents appear
  only in the unfiltered Admin feed. Worker notes and paths are omitted.
- All 138 Django cases passed on disposable PostgreSQL in 15.619 s, including
  both job kinds, job revival, replay-unavailable, cross-tournament and role
  scope. System and migration checks passed. Existing replays were preserved.
- Updated Jira, API, coverage evidence, CN-050 and memory. Requirement counts
  remain 26 DONE / 54 PARTIAL / 11 TODO; permanent audit persistence and its
  retention/restore verification remain in the full backlog.

### 2026-11-27 — BIO-404 PostgreSQL readiness

- Started `BIO-404-postgres-readiness` from merged main at `4413b90` while
  BIO-407 PR #58 was open against main. Added `/api/v1/ready/` in the Django
  views and routes. The probe uses the configured PostgreSQL credentials and
  a separate connection with three-second connect and two-second statement
  timeouts. It returns a redacted `503` on operational failure. Liveness
  continues to operate during database outages.
- All 139 Django tests passed on disposable PostgreSQL in 15.884 s. System
  and migration checks passed. The 18 standalone HTTP boundary cases passed.
  The readiness tests cover healthy PostgreSQL, real connection refusal via a
  temporary absent socket, HEAD and recovery after restoring the connection.
- Updated the API, web guide, test plan, operator runbook, Jira, CN-051,
  requirement evidence and project memory. All 91 requirement statuses and
  nine backlog categories remain. Worker/engine readiness and production
  monitoring remain open. Existing replays were preserved.
- All 140 Django tests passed in 15.287 s with the Python changes from #58
  and #59 applied together to `4413b90`, including system and migration
  checks. The two independently based PRs overlap in the handoff and change
  notice entries.

### 2026-11-27 — Merge reconciliation for PRs #58 and #59

- The owner approved merging both PRs. BIO-407 #58 landed at `45eafc4`.
  Reconciled the two shared documentation files in BIO-404 #59 and kept both
  task records and CN-050–051. Requirement counts stay at 26 DONE,
  54 PARTIAL and 11 TODO across 91 rows. The full backlog remains in memory.
- The reconciled candidate passed all 140 Django tests on disposable
  PostgreSQL in 16.070 s, plus system and migration-drift checks. Existing
  replay files were preserved.

### 2026-11-27 — BIO-607 tournament announcement publishing

- Started `BIO-607-tournament-announcements` from fetched main at
  `eda8358`. Added the scoped endpoint in `backend/webapp/announcements.py`,
  wired its staff audit projection and reused `backend/notifications` for
  dashboard and email delivery. The author must be an Admin or currently
  assigned Organizer. The audience is the verified roster of a published,
  unarchived tournament. Email remains optional.
- The shared notification transaction commits the audit, retry receipt,
  dashboard entries and email queue together. An unchanged request with the
  same author/tournament key returns the original counts. The existing
  deletion helper removes announcement receipts and content and keeps the
  safe audit metadata.
- All 145 Django tests passed on disposable PostgreSQL in 15.761 s,
  including five new API cases. Django system and migration checks and all
  101 notification library tests passed. Tests used temporary state and
  did not run any matches.
- Updated the API and web guides, test plan, Jira, CN-052, changelog,
  coverage evidence and project memory. All nine backlog categories and
  all 91 requirement statuses remain. Staff authoring UI, staff recipients,
  other notice sources and production delivery stay open.

### 2026-11-27 — BIO-704 participant team and submissions

- PR #60 merged into main at `9255e2a`. Started
  `BIO-704-participant-team-submissions` from that commit. Updated the React
  console, participant components and scoped tournament response. My team
  shows verified slots and bracket standing. Bot submissions shows current
  lock state, the active version, validation findings and private downloads.
- The captain upload affordance uses the server's current captain teams.
  Refresh reloads deadline and history. Direct routes and the existing hash
  route resolve through the console. In-console navigation retains the
  tournament selection.
- The production build passed. All 10 Playwright tests passed in 15.8 s,
  including member-only access, deadline lock and invalid/queued uploads
  against disposable Django and PostgreSQL. All 145 Django tests passed in
  16.980 s. System and migration-drift checks passed. No real matches ran.
- Updated the API and user guides, flow, test plan, Jira, CN-053, coverage,
  changelog and project memory. All 91 statuses and nine backlog categories
  remain, with 43 Jira items open. Full accessibility and flow acceptance
  remain BIO-708.

### 2026-11-27 — BIO-705 bracket, game results and replay pages

- PR #61 merged into main at `3158801`. Started
  `BIO-705-bracket-match-results` from that commit. Added scoped React
  bracket, match and replay routes, plus a link from the live room. The
  pages show round progression, game wins, pinned versions, tie-break
  order and the recorded 50/50 decision.
- Added an official-game replay status route in `backend/webapp/results.py`
  using the authorized vault index. The replay page serves downloads
  through the existing verified stream. A visible archived game keeps
  its history and loses the download link. The index is the status source.
- The production build, all 12 Playwright tests (18.4 s) and all 147
  Django tests (17.727 s) passed, with system and migration-drift checks.
  The orchestrator unit selection had 153 passes and 11 expected skips.
  The first browser run reached the login limiter. The successful run
  reused test sessions and preserved dedicated login coverage. All test
  state and replay fixtures were disposable.
- Updated the API, user and frontend guides, test plan, Jira, CN-054,
  changelog, coverage and memory. All 91 requirement statuses and nine
  backlog categories remain. Browser playback, raw engine scores and
  full acceptance keep BIO-705 open.

### 2026-11-27 — BIO-707 Admin tournament approval queue

- PR #62 merged into main at `84c6e13`. Started
  `BIO-707-admin-approval-queue` from that commit. Added the Admin-only
  `/admin/approvals` route in the React console. The selected review shows
  tournament details, deadlines and map pool, and uses the existing API
  version with a confirmed approval or required rejection reason.
- Successful decisions leave the queue. A concurrent decision requires
  reloading the selected tournament. Registration opening remains separate.
- The production build and all 14 Playwright tests (22.2 s) passed against
  disposable Django and PostgreSQL. The browser cases check both review
  outcomes, refusal of a stale version and participant access. No backend
  or schema change was needed. No real tournament or replay was changed.
- Updated the Admin and frontend guides, test plan, Jira, CN-055,
  requirements, changelog and memory. All 91 statuses, nine backlog
  categories and 43 open Jira items remain. Other Admin controls and
  formal acceptance stay open.

### 2026-11-27 — BIO-706 Organizer tournament management

- PR #63 merged into main at `88594e1`. Started
  `BIO-706-organizer-tournament-management` from that commit. Added
  Organizer list, draft creation and versioned tournament detail routes
  in the React console. The form validates deadlines through the existing
  API and puts local times on the wire as UTC.
- The creating Organizer can submit or revise a rejected draft and
  resubmit it. Assigned Organizers can open registration after approval.
  Server scope, locks and versions remain authoritative. No API or schema
  change was needed.
- The production build and all 16 Playwright tests (23.5 s) passed.
  New browser tests cover both Organizer and Admin lifecycle steps and
  direct link refusals. The first run's populated textarea selector was
  corrected to use its accessible name. Fixtures and sessions were
  disposable.
- Updated the user, Admin and frontend guides, test plan, Jira, CN-056,
  changelog, coverage and memory. All 91 statuses, nine backlog categories
  and 43 open Jira items remain. Roster, round and dedicated team screens
  remain under BIO-706.

### 2026-11-27 — BIO-607 staff announcement screen

- PR #64 merged into main at `300b9d7`. Started
  `BIO-607-announcement-composer` from that commit. Added the React staff
  route and form for a selected published, unarchived tournament. It
  shows inbox and queued-email counts and uses the existing scoped API.
- The same payload retries with the same key after an interrupted
  response. The server chooses the verified roster and respects each
  email preference. The browser suite drops an already-committed response,
  checks the retry counts and verifies one copy in a participant inbox.
- The production build and all 17 Playwright tests (55.3 s) passed using
  disposable PostgreSQL and Django. No real announcement or email was
  sent. No API or schema change was needed.
- Updated the guides, API, test plan, Jira, CN-057, changelog, coverage
  and project memory. All 91 statuses, nine backlog categories and 43
  open Jira items remain. Additional notice sources, recipient provisioning
  and production delivery still need work.

### 2026-11-27 — BIO-707 global audit screen

- PR #65 merged into main at `4c19c20`. Started
  `BIO-707-global-audit-screen` from that commit. Added the Admin-only
  global audit route and a link from Operations. The screen uses bounded
  offset pages and accepts exact tournament IDs, including deleted ones.
- Expandable event details show the existing allowlisted projection.
  The feed can shift between pages as new events arrive. There were no
  API or schema changes.
- The production build and all 18 Playwright tests (32.5 s) passed on
  disposable Django and PostgreSQL. The audit test checks both paging
  directions, a retained deletion event, redaction and participant
  refusal. The first run used the wrong test role for the datalist input
  and was corrected to use its combobox role.
- Updated the Admin and frontend guides, test plan, Jira, CN-058,
  changelog, coverage and memory. All 91 statuses, nine backlog
  categories and 43 open Jira items remain. Other Admin mutation
  controls and permanent audit persistence remain open.

### 2026-11-27 — BIO-707 Admin deadline controls

- PR #66 merged into main at `8077df2`. Started
  `BIO-707-admin-deadline-controls` from that commit. Added Admin routes
  for deadline extension and emergency override. The console shows
  current dates, accepts a reason and explicit confirmation, and reports
  the affected-account count and dashboard notice state.
- The existing API enforces current Admin role, lock state, deadline
  order and pinned maps. Retrying an unchanged request uses the same
  key. No API or schema change was needed.
- The production build and 19 Playwright tests passed on disposable
  services, including extension, locked override and participant notices.
  All 147 Django tests and system and migration-drift checks passed.
  The Python 3.15 backend suite recorded 738 passes of 786 with 48
  integration cases skipped in unit mode. Existing replays were preserved.
- Updated the Admin and frontend guides, test plan, Jira, CN-059,
  changelog, coverage and memory. All 91 statuses, nine backlog categories
  and 43 open Jira items remain. Remaining Admin management, invitations,
  incident controls and formal acceptance stay open.

### 2026-11-27 — BIO-707 Admin invitation controls

- PR #67 merged into main at `711c289`. Started
  `BIO-707-admin-invitation-controls` from that commit. Added the Admin
  invitation route for listing metadata, revoking and replacing. Both
  actions require a reason and confirmation through the existing API.
- A replacement value is shown only after success and is cleared when
  dismissed, refreshed or leaving the view. The list omits plaintext,
  hashes and reasons. No API or schema changes were needed.
- The production build and all 20 Playwright tests passed in 31.5 s on
  disposable sessions, PostgreSQL and Django. The browser checks replacement,
  revocation, metadata and role refusal. No real invitations were changed.
- Updated Admin and frontend guides, test plan, Jira, CN-060, changelog,
  coverage and memory. All 91 statuses, nine backlog categories and 43
  open Jira items remain. Staff initial issuance UI, public registration,
  delivery and remaining Admin operations are open.

### 2026-11-27 — BIO-706 Organizer roster screen

- PR #68 merged into main at `8271400`. Started
  `BIO-706-organizer-roster-screen` from that commit. Added the assigned
  tournament roster view and a link from tournament management. The page
  displays registration counts, captain gaps, claim lock and exclusions.
- The form uses the existing API for idempotent CSV or JSON import, row
  rejection summaries and version-checked corrections. No API or schema
  changes were needed.
- The production build and all 21 Playwright cases (29.8 s) passed on
  disposable services. The browser verifies CSV and JSON upload, row
  rejection, correction, a claimed entry and unassigned Organizer refusal.
- Updated the API, user and frontend guides, test plan, Jira, CN-061,
  changelog, coverage and project memory. All 91 statuses, nine backlog
  categories and 43 open Jira items remain. Staff initial issuance, rounds
  and dedicated team management remain open.

### 2026-11-27 — BIO-706 Organizer round controls

- PR #69 merged into main at `377940d`. Started
  `BIO-706-organizer-round-controls` from that commit. Added the assigned
  Organizer route for map selection, separate confirmed bracket generation
  and idempotent start of the next ready round.
- The console shows round readiness and queueing status and links to
  the recorded bracket. The existing API remains authoritative for
  scope, deadlines, map pins and ordering.
- The production build and all 22 Playwright cases (32.2 s) passed.
  The browser case exercised map selection, draw, start and unassigned
  scope with a disposable synthetic catalogue and no match worker.
  The first run's map selector was corrected to use its accessible
  combobox role.
- Updated the API, user and frontend guides, test plan, Jira, CN-062,
  changelog, coverage and memory. All 91 statuses, nine backlog categories
  and 43 open Jira items remain. Dedicated team management and staff
  invitation issuance remain open.

### 2026-11-27 — BIO-706 Organizer teams and source downloads

- PR #70 merged into main at `77ee8da`. Started
  `BIO-706-organizer-team-source` from that commit. Added the Organizer
  team directory and reused the verified roster, bracket standing and
  submission history views. Only assigned tournaments enter the page.
- The source link uses the current private download and audit
  checks. Participant history and upload screens reuse the same
  history rendering. No API or schema change was needed.
- The production build and all 23 Playwright tests (35.2 s) passed.
  The new browser case verifies team selection, exact fixture source
  bytes, staff download audit and refusal of an unassigned tournament.
- Updated the API, user and frontend guides, test plan, Jira, CN-063,
  changelog, coverage and project memory. All 91 statuses and nine backlog
  categories remain. Local BIO-706 screens are complete, leaving 42
  tracked Jira items open. Initial issuance, deletion and formal
  acceptance are tracked under BIO-502, BIO-609 and BIO-708.

### 2026-11-27 — BIO-502 staff first invitation issuance

- PR #71 merged into main at `5e4247f`. Started
  `BIO-502-staff-initial-invitation-issuance` from that commit. Added
  selection of eligible unregistered entries to the Organizer roster
  and Admin invitation pages. The existing API still decides eligibility.
- The successful response shows the new values paired with official
  roster emails. The receipt can be dismissed. The list contains code
  metadata only. No API or schema change was needed.
- The production build and all 24 Playwright tests (39.1 s) passed.
  The test covers both staff roles, an already-issued entry, receipt
  dismissal and metadata. All codes and accounts were disposable.
- Updated the API, Admin, user and frontend guides, test plan, Jira,
  CN-064, changelog, coverage and memory. All 91 statuses, nine backlog
  categories and 42 open Jira items remain. Public claim, verification
  and automated delivery remain open.

### 2026-11-27 — BIO-707 Admin tournament management

- Confirmed PR #72 merged into `main` at `8765fbd`. Started
  `BIO-707-admin-tournament-management` from the fetched commit.
- The Admin console shares tournament listing, draft creation and versioned
  settings components with the Organizer console. The existing lifecycle API
  directly approves an Admin-created draft after confirmation and opens
  registration in a separate action. Staff detail includes the persisted
  creator role. Existing deadline routes link to and from settings.
- The production build, 25 Playwright tests, 147 Django tests, Django system
  and migration-drift checks passed. Python 3.15 backend unit mode passed
  738 cases with 48 expected integration skips. The test reruns used loopback
  permissions and explicit Django module labels. The browser used disposable
  services, and existing replays were preserved.
- Updated the Admin and frontend guides, API and flow specs, test plan, Jira,
  CN-065, changelog, coverage and memory. All 91 statuses, nine backlog
  categories and 42 open Jira items remain. Staff archive controls are ready
  for the next PR. Incident mutations still need their authority policy.

### 2026-11-28 — BIO-606 Staff archive controls

- Confirmed PR #73 merged into `main` at `9f83f3c`. Started
  `BIO-606-staff-archive-controls` from the fetched commit.
- The shared tournament management component adds explicit archive
  confirmation, replay vault purge receipts and a link to retained
  bracket results. Current Admin and Organizer scope comes from the
  existing API. Archived tournaments can check the purge again.
- The production build and all 26 Playwright tests passed (52.8 s).
  The Admin browser case verifies retained results and the disappearance
  of a disposable replay after archiving. The Organizer case covers an
  unassigned denial, simulated pending receipt and purge check after
  reload. Desktop and mobile panels were inspected. Existing replays
  were preserved.
- Updated the Admin, user and frontend guides, flow, test plan, Jira,
  CN-066, changelog, coverage and memory. All 91 statuses, nine backlog
  categories and 42 tracked Jira items remain. Production retention and
  permanent deletion stay open. Admin roster and team views can reuse
  the existing staff endpoints.

### 2026-11-28 — BIO-707 Admin roster and teams

- Confirmed PR #74 merged into `main` at `c3971ec`. Started
  `BIO-707-admin-roster-and-teams` from the fetched commit.
- Admin tournament settings link to the existing staff roster and team
  views. Both consoles use the same roster actions, verified profiles,
  submission history and audited source download. The return links
  preserve the current role's management route.
- The production build and all 27 Playwright tests passed (45.0 s).
  The browser imported a disposable CSV entry, checked a verified profile
  and exact source bytes, found the Admin audit event and verified that
  an Organizer direct visit makes no scoped request. Desktop and mobile
  render checks used local fixture data. Existing replays were preserved.
- Updated API and flow specs, Admin and frontend guides, test plan, Jira,
  CN-067, changelog, coverage and memory. The 91 statuses, nine backlog
  categories and 42 tracked Jira items remain. Admin incident triage can
  proceed using the available read-only data.

### 2026-11-28 — BIO-604 Admin Operations triage

- Confirmed PR #75 merged into `main` at `28dd7c5`. Started
  `BIO-604-admin-operations-triage` from the fetched commit.
- The Admin Operations screen now has a direct `/admin` address, a
  refresh button, incident attempts and alert state, and dead job IDs,
  types and failure counts. It uses the existing read-only API and
  retains the earlier hash route and global audit link.
- The production build and all 27 Playwright tests passed (44.1 s).
  Browser fixtures recorded a synthetic paused match and dead job via
  existing libraries, checked refresh and role denial, and used only
  temporary state. Desktop and mobile views were inspected.
- Updated the Admin guide, runbook, frontend guide, test plan, Jira,
  CN-068, changelog, coverage and memory. The 91 statuses, nine backlog
  categories and 42 tracked Jira items remain. Mutation authority stays
  open. Participant email preferences can be exposed at account settings.

### 2026-11-28 — BIO-702 Participant account settings

- Confirmed PR #76 merged into `main` at `449fa64`. Started
  `BIO-702-participant-account-settings` from the fetched commit.
- The `/account/settings` console reuses the inbox email preference and
  existing current-recipient API. Both locations show the saved setting.
  Staff access is guarded before requests and dashboard delivery stays on.
- The production build and all 28 Playwright tests passed (46.3 s).
  The browser checks keyboard toggling, dashboard notice retention and
  refusal for staff and unlinked users. The final run waits for server
  confirmation and reuses fixture sessions within the existing login limit.
  Desktop and mobile renders used disposable data.
- Updated the user and frontend guides, flow and API specs, test plan,
  Jira, CN-069, changelog, coverage and memory. The 91 statuses, nine
  backlog categories and 42 tracked Jira items remain. The dedicated login
  address can use the existing session form. Registration, verification
  and deletion stay open.

### 2026-11-28 — BIO-702 Dedicated sign-in

- Confirmed PR #77 merged into `main` at `dcd6278`. Started
  `BIO-702-dedicated-sign-in` from the fetched commit.
- The landing guide links to the dedicated `/login` session form.
  Successful sign-in and already authenticated visits open the dashboard.
  Sign-in on protected pages continues to open the original destination.
  The existing username/password and session CSRF contract applies.
- The production build and all 28 Playwright tests passed (48.5 s).
  The browser checks the public link, the dashboard redirect, an existing
  session, invalid credentials with the request ID, and protected links.
  Desktop and mobile renders used disposable data.
- Updated user and frontend guides, flow and API specs, test plan, Jira,
  CN-070, changelog, coverage and memory. All 91 statuses, nine backlog
  categories and 42 tracked Jira items remain. Public signup, verification
  and deletion stay open. A console view for the existing structured match
  logs is ready for the next results PR.

### 2026-11-28 — BIO-705 Structured match log view

- Confirmed PR #78 merged into `main` at `7e9cea2`. Started
  `BIO-705-structured-match-log-view` from the fetched commit.
- Selected games link to a browser view for their verified attempt log.
  It opens the latest recorded attempt and accepts an explicit attempt
  number. Event details and team output use the existing role-filtered
  API response. The output is rendered as text.
- The production build and all 29 Playwright tests passed (45.7 s).
  The browser checks the latest and missing attempts, participant side
  filtering, assigned Organizer output, Admin diagnostics and return
  navigation. Desktop and mobile renders used a disposable log fixture.
- Updated API and flow specs, user and frontend guides, test plan, Jira,
  CN-071, changelog, coverage and memory. All 91 statuses, nine backlog
  categories and 42 tracked Jira items remain. Browser replay playback,
  raw engine scores and log retention are open. Mobile console navigation
  has a ready accessibility improvement for the next PR.

### 2026-11-28 — BIO-708 Console navigation accessibility

- Confirmed PR #79 merged into `main` at `0a1e028`. Started
  `BIO-708-console-navigation-accessibility` from the fetched commit.
- The shared navigation marks the current section on nested pages and
  scrolls the navigation area to keep the link visible. Keyboard activation
  moves focus to the main content. Focus outlines stay within the link bounds.
- The production build and all 30 Playwright tests passed (45.5 s).
  The browser verifies deep-link visibility on mobile, keyboard focus,
  current navigation and Sign out on a short desktop after resizing.
  Desktop and mobile renders used disposable services.
- Updated the frontend guide, test plan, Jira, CN-072, changelog,
  coverage and memory. The 91 statuses, nine backlog categories and 42
  Jira items remain. The scoped tournament audit endpoint is ready for
  its Organizer console link and view.

### 2026-11-28 — BIO-610 Staff tournament audit view

- Confirmed PR #80 merged into `main` at `879a04e`. Started
  `BIO-610-staff-tournament-audit-view` from the fetched commit.
- Added tournament audit links and views for Admins and assigned
  Organizers. Both views share the existing audit rows and pagination.
  The API continues to supply the current role's event projection.
- The production build and all 31 Playwright tests passed (44.8 s).
  The browser verifies scoped event details, return links and refusal
  before an unassigned Organizer makes a scoped audit request. The first
  run uncovered an intermittent navigation assertion. Rounding scroll
  offsets and observing the active link size resolved it on the rerun.
- Updated both staff guides, API and flow specs, frontend guide, test plan,
  Jira, CN-073, changelog, coverage and memory. All 91 statuses, nine backlog
  categories and 42 tracked Jira items remain. The next lifecycle check can
  pair a deadline extension with a participant's disabled email setting.

### 2026-11-28 — BIO-611 Local web lifecycle acceptance

- Confirmed PR #81 merged into `main` at `e75d797`. Started
  `BIO-611-web-lifecycle-acceptance` from the fetched commit.
- Browser coverage now disables email in participant settings before Admin
  deadline actions and verifies the disabled email status on both new
  dashboard notices. The archive case checks the exact replay fixture, a
  `410` from the archive-blocked URL and equality of the official result
  payload. The only code changes are in the browser tests.
- The production build, 31 Playwright tests (45.0 s), 147 Django tests
  (15.7 s), and Django system and migration checks passed. CPython 3.12.15,
  3.13.18, 3.14.10 and 3.15.2 each passed 735 backend unit cases with 51
  skips. Python 3.15.2 passed all 235 targeted orchestration, queue and
  service cases with real-engine integration enabled (278.3 s). Test
  artifacts stayed in disposable locations.
- Updated the test plan, Jira, CN-074, coverage and memory. The 91
  statuses, nine backlog categories and 42 Jira items remain. Deletion
  and production recovery still gate acceptance. The repository's enabled
  GitHub Actions can run the frontend build for the next CI slice.

### 2026-11-28 — BIO-804 Frontend build CI

- Confirmed PR #82 merged into `main` at `a299868`. Started
  `BIO-804-frontend-build-ci` from the fetched commit.
- Added `.github/workflows/frontend.yml`. It runs `npm ci` and
  `npm run build` on Ubuntu 24.04 and Node.js 26.13.1 for frontend and
  workflow updates to `main`. Checkout and Node setup use pinned commits.
- A clean local export passed the install and build with Node.js 26.13.1
  and npm 12.2.3. Hosted evidence is recorded by the PR's build check.
- Updated the frontend guide, project and test plans, Jira, CN-075 and
  project memory. All 91 statuses, nine backlog categories and 42 Jira
  items remain. Backend matrix and real-engine CI, browser CI and deployment
  remain open.

### 2026-11-28 — BIO-804 Backend unit matrix CI

- Confirmed PR #83 merged into `main` at `f18d7c1` after the [hosted frontend
  build](https://github.com/hixam001/battle-it-out/actions/runs/46113820481)
  passed. Started `BIO-804-backend-unit-matrix-ci` from the fetched commit.
- Added `.github/workflows/backend-units.yml`. It discovers the Python
  families from the execution lock, prints the managed interpreter patch
  versions, creates the primary pinned launcher environment and runs the
  existing unit matrix on Ubuntu 24.04. The workflow uses uv 0.13.10 and
  commit-pinned actions.
- Shell parsing and local lock discovery passed. The hosted run supplied by
  the PR verifies the workflow on a fresh GitHub runner. CN-074 records the
  separate local unit and integration evidence.
- Updated the backend guide, project and test plans, Jira, CN-076, coverage
  and memory. All 91 statuses, nine backlog categories and 42 Jira items
  remain. Hosted web, browser and real-engine checks and deployment stay open.

### 2026-11-28 — BIO-804 Web and browser CI

- Confirmed PR #84 merged into `main` at `0ba1ce6` after the
  [hosted unit matrix](https://github.com/hixam001/battle-it-out/actions/runs/46114109966)
  passed. CPython 3.12.16, 3.13.18, 3.14.10 and 3.15.2 each passed
  729 of 786 cases with 57 skips. Started `BIO-804-web-and-browser-ci`
  from the fetched commit.
- Added `.github/workflows/web-tests.yml`. It runs Django system,
  migration and HTTP tests with disposable PostgreSQL 18.7. It seeds
  synthetic browser data and runs Chromium Playwright against loopback
  Django and Vite. Signing material is generated per job. CI uses the
  runner's installed Chromium and prints its version in the log.
- Shell syntax passed locally. Hosted results are in the PR check.
  CN-074 records the matching local Django and Playwright evidence.
- Updated web and frontend guides, project and test plans, Jira, CN-077
  and memory. All 91 statuses, nine backlog categories and 42 Jira items
  remain. Hosted real-engine verification and deployment remain open.

### 2026-11-28 — BIO-804 Hosted Battlecode engine smoke test

- Confirmed PR #85 merged into `main` at `874e567` after the Django and
  Chromium, backend unit and frontend build checks passed. Started
  `BIO-804-hosted-engine-smoke` on that commit and reused the local draft.
- The CI workflow installs bubblewrap, selects JDK 21, prepares the locked
  primary Python launcher and resolves the pinned Java runtime. It verifies
  sandbox startup and runs the replay integration suite with disposable data.
- The first GitHub attempt on Ubuntu 24.04 hit a permission error setting up
  the sandbox loopback. The job now uses Ubuntu 26.04, which carries the
  [distribution's bubblewrap namespace profile](https://documentation.ubuntu.com/release-notes/25.04/#apparmor-profile-for-bwrap).
- All 40 replay cases passed on Python 3.15.2 in 20.362 seconds. All five
  workflow shell steps passed syntax checks. Hosted results are in the PR.
- Updated the backend guide, test and project plans, Jira, coverage, CN-078
  and memory. All 91 statuses, nine backlog categories and 42 Jira items
  remain. Wider hosted integration, the worker image and deployment are open.

### 2026-11-28 — BIO-803 Archived replay restore reconciliation

- Confirmed PR #86 merged to `main` at `3c89849`. The Ubuntu 26.04 smoke
  run passed all 40 replay cases, and the unit matrix and web/browser checks
  passed. Started `BIO-803-reconcile-restored-replays` from that merge.
- Updated vault maintenance in `replays.py` to sweep files restored under a
  completed archive purge receipt and record invalid-folder failures. Added
  two regressions, plus staging reconciliation steps in the operations runbook.
- The new regressions failed before the fix. The Python 3.15.2 unit suite
  passed 740 of 788 cases with 48 expected skips and the real-engine replay
  suite passed all 42 cases. PostgreSQL 18.7 backup and restore into a
  disposable target passed checksum, stale file purge, Admin `410` and
  unchanged match and bracket checks. No existing replays were used.
- Updated backend guides, test plan, coverage, Jira, CN-079, changelog and
  memory. BIO-NFR-09 moves to PARTIAL. All nine backlog categories and
  42 Jira items remain, including target-host backups, retention and restore.

### 2026-11-28 — BIO-304 Recheck map pools before a round

- Confirmed PR #87 merged into `main` at `43a178f` after all three hosted
  checks passed. Started `BIO-304-verify-maps-before-rounds` from that merge.
- The round-start API and configured worker recheck the stored immutable
  pool against the engine catalogue. A mismatch leaves the round ready or
  retries the queued job before a match attempt. A restored catalogue can
  be retried with the same HTTP key. Completed rounds remain idempotent.
- Python 3.15.2 passed 741 backend unit cases with 48 expected skips. All
  148 Django cases and the system and migration checks passed. Tests use
  a disposable PostgreSQL cluster and temporary fixtures. All 52 service
  and map cases passed with real-engine integration in 65.656 seconds.
- Updated the worker and orchestrator guides, API and test plans, Jira,
  coverage, CN-080, changelog and memory. All 91 statuses, nine backlog
  categories and 42 Jira items remain. The engine JAR configuration must
  point at the launcher's installed runtime.

### 2026-11-28 — BIO-705 Bracket map order

- Confirmed PR #88 merged into `main` at `5547f08` after all three hosted
  checks passed. Started `BIO-705-bracket-map-order` from that merge.
- The existing scoped bracket response includes the recorded main and
  tie-break map names. The console uses a keyboard-operable section and
  lists the final tie-break maps in order. Authorized archive reads retain
  the map lists.
- The production build, 148 Django cases, system and migration checks,
  and all 32 browser cases (41.9 seconds) passed. Verification used
  disposable services and fixtures.
- Updated the bracket API, React screen, scope and browser tests, user guide,
  test plan, coverage, Jira, CN-081, changelog and memory. All 91 statuses,
  nine backlog categories and 42 Jira items remain. Replay playback and raw
  engine points remain open.

### 2026-11-28 — BIO-804 Real-engine Python smoke matrix

- Confirmed PR #89 merged to `main` at `1cfdc10` after all four hosted
  checks passed. Started `BIO-804-real-engine-python-matrix` from that merge.
- The engine smoke job installs the Python families in the execution lock
  and runs the replay integration module on each one. The module verifies
  the interpreter written to the match attempt alongside replay and archive.
- All 42 cases passed locally on each of Python 3.12.15, 3.13.18, 3.14.10
  and 3.15.2. All five shell steps passed syntax checks.
- The first hosted unit and smoke runs exposed a replay registration race
  (BIO-606). All real match cases passed. The repair checks archive state
  under the replay index lock before creating an incoming file. A purged
  copy reports archive refusal and leaves no false missing-replay incident.
  The regression reproduced both failure paths and the patched race tests
  passed 20 repetitions each on Python 3.13.18 and 3.15.2.
- Updated the backend guide, test and project plans, Jira, coverage,
  CN-082 and memory. All 91 statuses, nine backlog categories and 42 Jira
  items remain. Wider integration and deployment remain open.

### 2026-11-28 — BIO-802 Worker-loss recovery and redelivery

- Started `BIO-802-worker-loss-redelivery` from verified `main` at `1cfdc10`
  during PR #90's hosted run. Fast-forwarded to `26d61af` after PR #90 merged
  to `main`. All hosted checks for #90 passed, including 43 engine/replay
  cases per Python family.
- The new queue test exits a disposable worker after a recorded game claim.
  Its replacement defers until the match lease expires. It records
  `worker_lost`, retries with the stored map and submissions, and advances
  each winner once. Another delivery leaves the official state unchanged.
- The queue suite passed 54 of 55 cases on the four pinned Python families
  with one expected integration skip. Python 3.15.2 passed all 55 with
  real-engine integration and passed 743 of 791 backend unit cases with 48
  expected skips. The new failure injection uses fixture games.
- Updated the test plan, Jira, coverage, CN-083 and memory. All nine backlog
  categories and 42 Jira items remain. Target-host crash recovery, capacity,
  provider outage and multi-host verification remain open.

### 2026-11-28 — BIO-606 Archive during replay maintenance

- Started `BIO-606-archive-during-maintenance` from `26d61af` while PR #91
  was in CI. Fast-forwarded to `8237351` after all hosted checks passed and
  PR #91 merged into `main`.
- Maintenance now skips a bracket when its tournament is archived during
  collection, then visits other tournaments and finishes pending purges.
  The deterministic regression reproduced the interrupted pass before the
  repair. It observes the continued pass and unchanged official records.
- All 51 tournament-flow and service tests passed with real-engine
  integration on Python 3.15.2 in 81.662 seconds. The full backend suite
  passed 744 of 792 with 48 expected skips. Tests used disposable state.
- Updated the runbook, test plan, Jira, coverage, CN-084, changelog and
  memory. All nine backlog categories and 42 Jira items remain, including
  production scheduling, worker-output retention and target-host recovery.

### 2026-11-28 — BIO-408 Stream private submission downloads

- Started `BIO-408-stream-private-submissions` from current main at
  `8237351` while PR #92 was in CI. Fast-forwarded to `590fbd2` once all three
  hosted checks passed and PR #92 merged.
- The scoped Django download routes now stream verified source or ZIP
  attachments with exact length and the existing cache policy. The
  verification and export paths still buffer the bounded bytes.
- All 148 Django cases, system and migration checks and 32 browser cases
  passed with disposable services. The HTTP tests check exact file contents,
  ZIP members, denial, attachment metadata and audit. Browser checks the
  Admin and Organizer source download paths.
- Updated the web guide, API and test plans, Jira, coverage, CN-085,
  changelog and memory. BIO-NFR-08 moves to PARTIAL. The nine backlog
  categories and 42 Jira items remain, including production storage,
  short-lived storage links, caps and retention.

### 2026-11-28 — BIO-404 PostgreSQL schema readiness

- Started `BIO-404-postgres-schema-readiness` from `590fbd2` during PR #93's
  hosted checks. Fast-forwarded to `6eb8ca5` after all three passed and PR #93
  merged into `main`.
- Readiness now checks visibility of the managed Django tables in its
  existing bounded PostgreSQL probe. A missing table reports redacted `503`.
  The disposable regression reproduced false readiness before the fix and
  checks GET/HEAD, liveness and recovery. All 149 Django cases and system
  and migration checks passed.
- Updated the web guide, API and test plans, operations runbook, Jira,
  coverage, CN-086, changelog and memory. All nine backlog categories and
  42 Jira items remain. Full migration checks, worker readiness and
  production monitoring remain open.

### 2026-11-28 — BIO-204 Sandbox resource measurement controls

- Started `BIO-204-resource-measurement-harness` from `6eb8ca5` during
  PR #94's checks and fast-forwarded to `fdd473c` after its verified merge.
- Added `backend/match_runner/measure_resources.py` to run sandboxed
  reference and CPU-load fixtures repeatedly and report timing, usage,
  runtime and input hashes. Artifacts use temporary directories.
- All six Python 3.15.2 and Battlecode 1.2.6 sandboxed `DefaultSmall`
  matches completed with cgroups active. Reference and CPU-load medians
  were 4.3 and 5.3 seconds. CLI help, invalid input and report checks passed.
- Updated the runner guide, test plan, Jira, coverage, CN-087, changelog
  and memory. All nine backlog categories and 42 Jira items remain.
  DEC-04 needs an approved target and representative bots and maps.

### 2026-11-28 — BIO-607 Organizer approval notices

- Confirmed PR #95 merged to `main` at `fdb8203` after all three hosted
  checks passed. All 792 backend cases also passed locally in real-engine
  mode on Python 3.15.2 in 457.594 seconds. Started this task from the merge.
- The Organizer console lists recent review decisions and rejection reasons
  for the creating Organizer's current assignments. Decisions come from the
  saved review history and link back to the tournament.
- The production build, all 150 Django tests plus system and migration
  checks, and all 32 browser tests passed with disposable services.
- Updated the HTTP and browser tests, API and user guides, test plan, Jira,
  coverage, CN-088, changelog and memory. All nine backlog categories and
  42 Jira items remain. General staff inbox, preferences, dispute notices
  and production delivery remain open.

### 2026-11-28 — BIO-607 / BIO-612 Dispute dashboard notices

- Started from `fdb8203` on `BIO-607-dispute-dashboard-notices` and
  fast-forwarded to `3b159e2` after PR #96 merged into `main` with all four
  hosted checks passing.
- Django reads up to three committed events for the current role, tournament
  and team. Staff see filings and the filing team sees review updates. The
  React dashboard links to the scoped dispute queue.
- The production build, all 151 Django tests, system and migration checks,
  and all 32 browser cases (48.0 seconds) passed with disposable state.
  The tests cover denied and revoked scope, order, audit rollback, repeat
  requests, mobile layout and navigation to the full review.
- Updated API and user guides, test plan, coverage, Jira, CN-089, changelog
  and memory. All nine backlog categories and 42 Jira items remain.
  Inbox state, email, comment notices and outcome policies remain open.

### 2026-11-28 — BIO-804 Full hosted engine integration

- Started `BIO-804-full-engine-integration` at `3b159e2` during PR #97's
  checks and fast-forwarded to `bec3e2b` after its verified merge to `main`.
- On-demand GitHub Actions runs the full backend integration suite on each
  locked Python family, with a separate host for each fixed-port engine.
  Workflow-definition PRs also exercise this path. `--require-no-skips`
  fails when prerequisites leave coverage incomplete.
- All 18 runner tests and seven workflow shell syntax checks passed locally.
  Replay fixtures run with the matrix interpreter and default-runtime
  fixtures use the primary launcher specified in the lock.
- Updated the backend guide, test and project plans, coverage, Jira, CN-090,
  changelog and memory. All nine backlog categories and 42 Jira items remain.
  A pinned worker image, deployment and further OS support remain open.
- Local full integration passed all 794 cases with zero skips in 500.570
  seconds. The first hosted run failed live transport and the configured
  service lifecycle. The workflow now selects JDK 21 for both Gradle and
  the live adapter compiler, and the live test includes bounded server-log
  diagnostics if another fixture start fails.
- All 794 hosted integration cases passed with zero skips on each locked
  Python family after the JDK repair. PR #98 merged into `main` at `ac5236d`
  after all eight hosted jobs passed.

### 2026-11-28 — BIO-705 Match result links from notices

- Started `BIO-705-match-result-notice-links` from verified `main` at
  `bec3e2b` while PR #98 was running its engine matrix. Incorporated `ac5236d`
  after its verified merge.
- The dashboard and inbox link match-result notices to the official series
  and its last recorded game. The HTTP projection resolves saved notice IDs
  with current team access, including archived results. Personal notice text
  remains available after a participant loses that access.
- The production build, all 152 Django cases plus system and migration
  checks, 101 notification library cases and 32 browser cases (49.2 seconds)
  passed using disposable data.
- Updated the notification source, result projection, React notice item,
  tests, API and user guides, test plan, coverage, Jira, CN-091, changelog
  and memory. All nine backlog categories and 42 Jira items remain. Raw
  engine points, browser replay playback and formal acceptance remain open.

- PR #99 merged into `main` at `53d947e` after all four hosted checks passed.

### 2026-11-28 — BIO-802 Two-tournament worker rehearsal

- Started `BIO-802-two-tournament-worker-rehearsal` at `bec3e2b` during
  PRs #98 and #99's hosted checks. Incorporated `53d947e` after both merged.
- The existing real-service test runs four bot checks and two queued rounds
  on the same configured worker with different main maps. It verifies scoped
  results, notices, live boards and replay files. Archive removes the first
  tournament's artifacts and retains the other tournament's replay digests,
  live boards and both official brackets. The next delivery is idle.
- All 47 local service, scheduler and live-view cases passed with real-engine
  integration on Python 3.15.2 and JDK 21 in 101.069 seconds.
- Updated the regression fixtures, test plan, coverage, Jira, CN-092 and
  memory. All nine backlog categories and 42 Jira items remain. Target-host
  capacity, outages and multi-host operation remain open.

- PR #100 merged into `main` at `1e50004` after all three hosted checks passed.

### 2026-11-28 — BIO-405 Count failed sign-ins

- Started `BIO-405-count-login-failures` from verified `main` at `bec3e2b`.
  Incorporated `1e50004` after the earlier PRs merged.
- The Django login route checks and records failures inside the existing
  PostgreSQL source and account locks. Valid credentials leave failure
  counts intact. The interim threshold and time window still apply.
- All 152 Django tests and system and migration checks passed, including
  twelve successful sign-ins from one source and the existing refusal tests.
- Updated the web guide, API and test plans, Jira, CN-093, changelog and
  memory. All nine backlog categories and 42 Jira items remain. Public
  registration, verification email and account recovery remain open.

- PR #101 merged into `main` at `5717a60` after all three hosted checks passed.

### 2026-11-28 — BIO-407 / BIO-404 Audit and dispute history readiness

- Started `BIO-407-audit-trigger-readiness` at `ac5236d` and incorporated
  `5717a60` after the earlier backlog PRs merged.
- The bounded read-only PostgreSQL query checks for enabled append-only
  triggers on the visible audit and dispute history tables. Unprotected
  test tables return redacted `503`; liveness stays `200` and restoring the
  search path recovers readiness.
- All 154 Django cases and system and migration checks passed on the
  reconciled branch with isolated disposable PostgreSQL.
- Updated the web and API guides, runbook, test plan, coverage, Jira,
  CN-094, changelog and memory. All nine backlog categories and 42 Jira
  items remain. Permanent legacy audit, deletion and production recovery
  remain open.

- PR #102 merged into `main` at `760605b` after all three hosted checks passed.

### 2026-11-28 — BIO-710 Serial live polling and timeout recovery

- Started `BIO-710-serialize-live-polling` from verified `main` at
  `53d947e` and incorporated `760605b` after PR #102 merged.
- The match room waits for each live request, clears the board and previous
  match metadata on error, and resumes polling after an access refusal or
  a ten-second timeout. Leaving the page cancels pending work.
- The production build and all 33 browser cases (47.7 seconds) passed. A
  fixture advances the browser clock through slow, denied and stalled
  requests, then verifies recovery. The API still checks each read's scope.
- Updated the React page, browser regression, user guide, test plan,
  coverage, Jira, CN-095, changelog and memory. All nine backlog categories
  and 42 Jira items remain, including production capacity and reconnect tests.

- PR #103 merged into `main` at `27c9829` after the frontend build and
  web/browser checks passed.

### 2026-11-28 — BIO-405 Current account profile

- Started `BIO-405-current-account-profile` from `760605b` while PR #103
  ran checks. Incorporated its verified `27c9829` merge before publication.
- `GET /api/v1/me/` reads the signed-in account's effective role, verified
  team memberships, active Organizer tournament assignments and applicable
  notice preferences. Pending claims and deleted tournaments are excluded.
- All 156 Django tests and system and migration checks passed in an
  isolated disposable PostgreSQL fixture. HTTP coverage includes role
  projections, private caching, anonymity and assignment revocation.
- Updated the Django route and tests, web guide, API and test plans,
  coverage, Jira, CN-096, changelog and memory. All nine backlog categories
  and 42 Jira items remain. Public registration, verification and global
  role policy remain open.

- PR #104 merged into `main` at `df3f0f1` after all three hosted checks passed.

### 2026-11-28 — BIO-409 Worker preflight

- Started `BIO-409-worker-preflight` at `27c9829` while PR #104 ran checks.
  Incorporated `df3f0f1` after its verified merge to `main`.
- `check-worker` checks the configured Python family and pinned packages,
  the engine's default trial map and a real sandboxed Python start. The
  JSON report uses no service state or delivery adapters.
- The installed engine passed the CLI check. A missing JAR returned exit 2.
  Both checks left the service data directory absent. All 19 service cases
  passed with real-engine integration in 103.569 seconds, with zero skips.
- Updated the service guide, operations runbook, test plan, Jira, CN-097,
  changelog and memory. All nine backlog categories and 42 Jira items remain.
  Target-host deployment, capacity and providers remain open.

- PR #105 merged into `main` at `8936cac` after all three hosted checks passed.

### 2026-11-28 — BIO-710 Java 21 live adapter target

- Started `BIO-710-pin-live-adapter-bytecode` from `df3f0f1` while PR #105
  ran checks and incorporated `8936cac` after its verified merge.
- The optional live adapter compiles for release 21 and includes the target
  in the cache digest. The existing engine continues to run the games.
- `javac` 27.0.1.1 produced Java 21 class files and a stable cache target.
  All 19 real integration cases in live view and services passed with
  JDK 21.0.13.1 and Python 3.15.2 in 108.188 seconds, with zero skips.
- Updated backend setup, the test plan, Jira, CN-098, changelog and memory.
  All nine backlog categories and 42 Jira items remain, including live
  capacity and target deployment.

- PR #106 merged into `main` at `1e1b92e` after all three hosted checks passed.

### 2026-11-28 — BIO-604 Admin Operations service counts

- Started `BIO-604-operations-service-counts` at `8936cac` and incorporated
  `1e1b92e` after PR #106's verified merge.
- Admin Operations shows worker queue and email delivery counts from its
  existing read-only snapshot. The same refresh updates incidents, dead
  jobs, audit and service counts.
- The production build passed, and all 33 browser cases passed in 49.8
  seconds. The Admin test compares each row with the refreshed response
  and checks mobile width.
- Updated the React page, Admin guide, test plan, coverage, Jira, CN-099,
  changelog and memory. All nine backlog categories and 42 Jira items remain.
  Recovery authority and production monitoring remain open.

- PR #107 merged into `main` at `e806b0d` after both hosted checks passed.

### 2026-11-28 — BIO-804 Hosted worker preflight

- Started `BIO-804-hosted-worker-preflight` at `1e1b92e`. Fast-forwarded
  to `e806b0d` after PR #107 passed its checks and merged.
- The shared GitHub Actions setup obtains the pinned JAR from Gradle's
  runtime classpath and runs `check-worker` for each locked Python family.
  It confirms that the temporary service data directory stays absent.
- All six workflow shell blocks passed syntax checks. The actual Gradle
  resolver and all four sandboxed preflights passed locally.
- Updated the workflow, backend guide, test plan, Jira, CN-100, changelog
  and memory. All nine backlog categories and 42 Jira items remain.
  Production worker images, deployment and other OSes remain open.

- PR #108 merged into `main` at `b241fcb` after all three hosted checks passed.
  Preflight and all 43 replay checks passed on each locked Python family.

### 2026-11-28 — BIO-708 / BIO-710 Live board text snapshot

- Started `BIO-708-live-board-text-view` at `e806b0d` and fast-forwarded
  to `b241fcb` after PR #108 merged.
- The match room exposes a keyboard-accessible, on-demand text snapshot of
  the authorized round, map dimensions, tile counts and robot positions,
  health and carried cheese. It clears with the board on failed polls or
  when the game changes.
- The production build and all 34 Chromium cases passed (50.3 seconds).
  The mobile test verifies keyboard opening and refresh, named table headers
  and stable rows across polls. The failure test verifies removal on denial.
- Updated the React view and tests, design, user guide, test plan, coverage,
  Jira, CN-101, changelog and memory. All nine backlog categories and 42 Jira
  items remain. Formal accessibility and full play-by-play remain open.

- PR #109 merged into `main` at `84afa17` after both hosted checks passed.

### 2026-11-28 — BIO-803 Match log access after restore

- Started `BIO-803-restore-match-logs` at `b241fcb` and fast-forwarded to
  `84afa17` after PR #109 merged.
- Retained attempt log files open under the configured restore directory
  using the official game/attempt location. Current scope, integrity and
  event identity verification apply. The match records need no rewrite.
- The relocation regression failed with `503` before the fix. All 157
  Django cases and system/migration checks passed after it. A disposable
  PostgreSQL and service-tree restore verified identical authorized log,
  result, bracket, pinned submission history/digest and account scope.
- Updated the log reader and test, API, operations runbook, test plan,
  coverage, Jira, CN-102, changelog and memory. All nine backlog categories
  and 42 Jira items remain. Target recovery and log retention remain open.

- PR #110 merged into `main` at `d8172a9` after all three hosted checks passed.

### 2026-11-28 — BIO-708 / BIO-706 / BIO-707 Local deadline entry

- Started `BIO-708-validate-local-deadline-time` at `84afa17` and
  fast-forwarded to `d8172a9` after PR #110 merged.
- Draft, edit and extension forms validate that local deadline input survives
  conversion to UTC. A skipped clock time produces a field-specific error
  before the API call.
- The production build and all 35 Chromium cases passed (51.7 seconds).
  The fixture confirms that both forms block the New York spring transition
  gap and send the exact UTC values requested on either side of it.
- Updated the shared timestamp validation, staff forms, test, user guide,
  test plan, Jira, coverage, CN-103, changelog and memory. All nine backlog
  categories and 42 Jira items remain. Full flow acceptance remains open.

- PR #111 merged into `main` at `3c7e534` after both hosted checks passed.

### 2026-11-28 — BIO-304 / BIO-409 Damaged engine map catalogue

- Started `BIO-304-handle-unreadable-engine-maps` at `d8172a9` and
  fast-forwarded to `3c7e534` after PR #111 merged.
- The shared map reader reports damaged entries as catalogue errors.
  `check-worker` reports `engine_catalogue: false`, exits 2 and leaves
  the service state absent.
- Both regression cases reproduced the original failure. All 75 cases in
  map, service and worker integration passed with zero skips in 145.450
  seconds on Python 3.15.2 and JDK 21.
- Updated the map reader, tests, service guide, test plan, Jira, CN-104,
  changelog and memory. All nine backlog categories and 42 Jira items
  remain. Production deployment and custom map acceptance remain open.

- PR #112 merged into `main` at `5aaba39` after all three hosted checks passed.

### 2026-11-28 — BIO-606 Archive cleanup during an engine outage

- Started `BIO-606-purge-during-map-outage` at `d8172a9` and incorporated
  `5aaba39` after PR #112 merged.
- Maintenance retries archived replay purges and clears archived live boards
  when engine maps cannot load. It reports the catalogue error after cleanup.
- The missing-JAR regression reproduced both files being left behind. All
  63 service and replay cases passed with real-engine integration and zero
  skips in 100.312 seconds. The branch updated to main passed 53 map and
  service unit tests with two expected integration skips.
- Updated the service and regression, runbook, test plan, Jira, coverage,
  CN-105, changelog and memory. All nine backlog categories and 42 Jira
  items remain. Deployed supervision and worker-output retention remain open.

- PR #113 merged into `main` at `b108256` after all three hosted checks passed.

### 2026-11-28 — BIO-803 Pending replay collection after restore

- Started `BIO-803-restore-uncollected-replays` at `3c7e534` and incorporated
  `b108256` after PR #113 merged, preserving both service regressions.
- Maintenance collects an unindexed replay from the restored service
  directory using the recorded attempt location. It verifies the saved
  digest and format and leaves official history intact.
- The restore fixture failed before the fix. All 63 local service and replay
  cases passed with real-engine integration and zero skips in 99.367 seconds.
  After reconciliation, 62 unit cases passed with two expected integration skips.
- Updated the vault and runtime integration, regression, operations runbook,
  Jira, test plan, coverage, CN-106, changelog and memory. All nine backlog
  categories and 42 Jira items remain. Target-host recovery remains open.

- PR #114 merged into `main` at `f1f7d6a` after all three hosted checks passed.

### 2026-11-28 — BIO-710 Decode live team counters

- Started `BIO-710-decode-live-team-counters` at `5aaba39` and fast-forwarded
  to `f1f7d6a` after PRs #113 and #114 merged.
- The scoped Django live view reads the existing native team counter and
  reports the actual king count and team cheese reserve separately. The
  match room displays both with the other numeric counters.
- The live-engine regression compares decoded kings with robot positions.
  All 157 Django tests and system and migration checks, the production
  build, and all 35 browser cases (53.2 seconds) passed.
- Updated the HTTP and React views, three regression layers, live and user
  guides, API, test plan, Jira, coverage, CN-107, changelog and memory. All
  nine backlog categories and 42 Jira items remain. Raw score totals and
  production live acceptance remain open.

- PR #115 merged into `main` at `3955821` after all four hosted checks passed.

### 2026-11-29 — BIO-710 Live delay uses server time

- Started `BIO-710-use-server-clock-for-live-delay` at `b108256` and
  incorporated `3955821` after PRs #114 and #115 merged.
- The scoped live API marks an unfinished board delayed when the server
  sees a snapshot older than five seconds. The React room reads that
  status on each successful poll.
- The production build, 158 Django cases and system/migration checks,
  and all 35 Chromium cases (48.6 seconds) passed. Tests cover a browser
  clock a minute ahead, fresh and delayed boards, and terminal frames.
- Updated the API, React room, regressions, live guide, test plan, Jira,
  coverage, CN-108, changelog and memory. All nine backlog categories and
  42 Jira items remain. Multi-host capacity and live acceptance remain open.

- PR #116 merged into `main` at `e2471d7` after all four hosted checks passed.

### 2026-11-29 — BIO-804 / BIO-409 Java engine artifact pin

- Started `BIO-804-verify-java-engine-artifact` at `f1f7d6a` and incorporated
  `e2471d7` after PRs #115 and #116 merged.
- The published Battlecode 1.2.6 JAR and installed cache have identical bytes.
  The execution lock stores the size and SHA-256. Worker checks, live
  adapter compilation and the resolved runtime classpath verify the pin.
- Gradle refused an incorrect digest before creating a replay. All four
  locked Python preflights passed, and all 37 real launcher, service and
  live-view tests passed in 100.230 seconds with zero skips.
- Updated the runtime lock, Gradle task, launcher, service and transport
  checks, tests, backend and operations guides, coverage, Jira, CN-109,
  changelog and memory. All nine backlog categories and 42 Jira items
  remain. Worker images, target deployment and supported OSes remain open.

- PR #117 merged into `main` at `8cad91b`. The hosted matrix passed
  all 798 integration cases with zero skips on each of the four runtimes.

### 2026-11-29 — BIO-607 Email delivery claim checks

- Started `BIO-607-recheck-email-delivery-claim` at `3955821` and incorporated
  `8cad91b` after PRs #116 and #117 merged.
- The sender rechecks account preference and the claimed attempt after
  looking up the address. Only that attempt can record its provider receipt.
- Both race regressions failed before the fix. The notification, service and
  scheduler matrix passed 151 tests on each family with one expected skip.
  All 158 Django tests and the two focused browser flows passed.
- Updated the sender, regressions, API, test plan, Jira, runbook, coverage,
  CN-110, changelog and memory. All nine backlog categories and 42 Jira items
  remain. Provider deployment and target outage acceptance remain open.

- PR #118 merged into `main` at `fc38830` after its hosted checks passed.

### 2026-11-29 — BIO-507 / BIO-502 Registration cutoff at write time

- Started `BIO-507-recheck-registration-deadline-at-write` at `e2471d7`
  and incorporated `fc38830` after PRs #117 and #118 merged.
- Claims and confirmations validate the effective registration state and
  deadline while holding the tournament and roster locks, then write the
  original attempt and verification records.
- The fixture reproduces waiting past cutoff and verifies successful retries
  after extension. The local four-family matrix passed 318 cases per family
  with one expected engine skip. All 158 Django and three focused browser
  cases passed.
- Updated the registration library, fixture, API, test plan, Jira coverage,
  CN-111, changelog and memory. All nine backlog categories and 42 Jira
  items remain. Public registration and email delivery stay open.
- The initial hosted browser check exposed a live-board test that could
  close the page during a poll. The test now drains the intercept before
  teardown, and CI prints both application logs on failure.

- PR #119 merged into `main` at `6f1ffe3` after its hosted checks passed.

### 2026-11-29 — BIO-708 / BIO-710 Inspect live board tiles

- Started `BIO-708-inspect-live-board-tiles` at `e2471d7` and incorporated
  `6f1ffe3` after the preceding verification changes merged.
- The text snapshot lets a viewer pick a row and column with the keyboard
  and read the tile's terrain and occupants. The same current-scope board
  supplies the canvas, text table and tile description.
- The production build, 158 Django cases and all 35 Chromium cases passed.
  The mobile test checks a robot tile before refresh and reads empty and
  wall tiles after refresh.
- Updated the React view and regression, design, user guide, test plan,
  Jira, coverage, CN-112, changelog and memory. All nine backlog categories
  and 42 Jira items remain. Formal accessibility and play-by-play stay open.

- PR #120 merged into `main` at `dfd033d` after both hosted checks passed.

### 2026-11-29 — BIO-804 Exact Python patches in hosted backend checks

- Started `BIO-804-pin-hosted-python-patches` at `8cad91b`, reconciled the
  registration and live tile changes, and incorporated `dfd033d`.
- The backend unit matrix, engine smoke and reusable full-engine workflow
  install 3.12.16, 3.13.18, 3.14.10 and 3.15.2 from the execution lock.
- Four isolated launcher installs reported the expected versions. All 20
  runner cases passed per exact patch and all eight shell blocks parsed.
- Updated the workflows, setup and test runner, regression tests, test
  plan, Jira, coverage, CN-113, changelog and memory. All nine backlog
  categories and 42 Jira items remain. The production patch policy, worker
  image and supported OSes stay open.

- PR #121 merged into `main` at `f27f3a8` after its hosted checks passed.

### 2026-11-29 — BIO-803 Staging backup preflight

- Started `BIO-803-verify-restore-inputs` at `6f1ffe3` and incorporated
  `f27f3a8` after the Python pin merged.
- A read-only operator command checks both artifact digests and readability
  before staging restoration. It prints neither dump nor archive contents.
- The four verifier cases passed on each exact Python patch. A disposable
  PostgreSQL 18.7 and private-file restore matched both source artifacts.
  Incomplete manifests and damaged or unreadable artifacts were refused.
- Updated the verifier, tests, runbook, Jira, coverage, CN-114, changelog
  and memory. All nine backlog categories and 42 Jira items remain.
  Target-host scheduling, retention and recovery objectives stay open.

- PR #122 merged into `main` at `133137f` after its hosted checks passed.

### 2026-11-29 — BIO-710 / BIO-708 Live cheese mine coordinates

- Started `BIO-710-show-cheese-mine-locations` at `dfd033d` and incorporated
  `133137f` after the preceding backlog changes merged.
- The pinned engine header supplies cheese mine positions. The existing
  private API, canvas and keyboard tile inspector share those coordinates.
- Verified all four coordinates with the pinned DefaultSmall engine map and
  preserved baseline game results. The frontend build, all 158 Django cases
  and all 35 Chromium cases passed.
- Updated the live adapter, API, React, three regression layers and the API,
  live and user guides, test plan, Jira, coverage, CN-115, changelog and memory.
  All nine backlog categories and 42 Jira items remain. Further overlays and
  production reconnect and capacity evidence stay open.

- PR #123 merged into `main` at `893b861` after its hosted checks passed.

### 2026-11-29 — BIO-802 / BIO-409 Graceful worker drain and restart

- Started `BIO-802-rehearse-graceful-worker-restart` at `f27f3a8` and
  incorporated `893b861` after the live overlay merged.
- The real service test requests graceful stop during an unfinished game,
  confirms the current round is recorded and the next round unclaimed,
  and starts a replacement worker for the remaining round.
- All 21 real service integration tests passed without skips in 68.992
  seconds. Existing notice, replay, archive and scope checks still pass.
- Updated the service regression, runbook guide, test plan, Jira, coverage,
  CN-116 and memory. All nine backlog categories and 42 Jira items remain.
  Production supervision, forced termination and target capacity stay open.

- PR #124 merged into `main` at `a483731` after its hosted checks passed.

### 2026-11-29 — BIO-710 Damaged live snapshot handling

- Started `BIO-710-reject-corrupt-live-snapshots` at `133137f` and
  incorporated `a483731` after the live overlay and worker drill merged.
- Damaged frame metadata leaves the scoped match feed usable with an
  unavailable board. Valid boards retain only correctly typed numeric rows.
- System and migration checks and all 160 Django tests passed against
  disposable PostgreSQL. The fixture covers nonfinite and overflowing
  timestamps, incorrect dimensions/rounds and malformed engine rows.
- Updated the API, Django tests, live guide, test plan, Jira, coverage,
  CN-117, changelog and memory. All nine backlog categories and 42 Jira items
  remain. Further overlays and production live acceptance stay open.

- PR #125 merged into `main` at `dd15ac7` after its hosted checks passed.

### 2026-11-29 — BIO-804 / BIO-710 Routine native live engine verification

- Started `BIO-804-verify-live-board-in-smoke` at `893b861` and incorporated
  `dd15ac7` after worker restart and live read changes merged.
- The engine smoke job exercises the existing live native and replay
  fixtures with zero skips on each exact interpreter. The live test
  checks the engine's recorded Python family.
- All 44 local cases passed on each of the four exact versions. The full
  hosted matrix at `f27f3a8` passed 803 per patch with zero skips
  ([run 46248556152](https://github.com/hixam001/battle-it-out/actions/runs/46248556152)).
- Updated the engine workflow, native test, plan, coverage, Jira, live
  guide, CN-118, changelog and memory. All nine backlog categories and 42
  Jira items remain. Target deployment and supported OSes stay open.

- PR #126 merged into `main` at `4671d85` after its hosted checks passed.

### 2026-11-29 — BIO-708 Automated accessibility findings

- Started `BIO-708-address-accessibility-findings` at `893b861` and
  incorporated `4671d85` after the preceding backlog changes merged.
- Raised contrast in the landing and console, made the mobile Sign out
  target at least 24 CSS pixels tall and made the Open incidents region
  focusable and horizontally scrollable by keyboard.
- Scanned 38 role/viewport states with axe-core 4.14.1. The 36 affected
  states now return no automated violations. The tool flags contrast for
  manual review. The production build, two Playwright regressions and 158
  Django cases passed before reconciliation.
- Updated the console CSS, Operations view, Playwright regressions, design,
  test plan, Jira, coverage, CN-119, changelog and memory. All nine backlog
  categories and 42 Jira items remain. Full accessibility acceptance is open.

- PR #127 merged into `main` at `067118b` after its hosted checks passed.

### 2026-11-29 — BIO-EPIC-00 Reconcile the verified backlog

- Started `BIO-EPIC-00-reconcile-verified-backlog` at `dd15ac7` and
  incorporated `067118b` after the accessibility verification merged.
- Confirmed 17 verified local scopes and 42 open items among 59 proposed Jira
  rows. Recorded BIO-102 and BIO-304 under implemented development scope.
- Verified 36 real tournament and map integration cases with no skips and
  cross-checked the hosted 803-case result per exact Python patch.
- Updated the tracker, plan, coverage, CN-120 and memory. All nine backlog
  categories remain. Production runtime and deployment stay under BIO-804.

- PR #128 merged into `main` at `363713e` after docs-only verification.

### 2026-11-29 — BIO-403 / BIO-402 PostgreSQL email-alert receipts

- Started `BIO-403-migrate-email-alert-receipts` at `4671d85` and incorporated
  `363713e` after the backlog reconciliation.
- An optional PostgreSQL table records email-alert handoffs and shares
  them with Operations status. The import command preserves existing
  receipt times and leaves the source snapshot available.
- All 163 Django tests passed, including repeat and concurrent import,
  service restart parity and rollback after a process exits before commit.
  All 25 native service integration tests passed with zero skips. The four
  exact Python unit runs passed 24 of 25 cases with one expected engine skip.
- Updated the table, service and import command, tests, recovery guide,
  Jira, coverage, CN-121, changelog and memory. The notification outbox and
  other legacy stores remain open under BIO-403. All nine backlog categories
  and 42 open Jira items remain.

- PR #129 merged into `main` at `124ec84` after its hosted checks passed.

### 2026-11-29 — BIO-403 / BIO-607 PostgreSQL notification store

- Started `BIO-403-migrate-notification-outbox` at `363713e` and incorporated
  `124ec84` after the PostgreSQL email-alert receipt migration.
- The optional backend preserves existing notification and delivery
  transactions, guarded by a PostgreSQL row lock and section constraints.
  An explicit import preserves every legacy section and refuses a changed
  target. New local environments can explicitly initialize empty state.
- All 166 Django tests passed. The real two-tournament worker, maintenance,
  restart and archive rehearsal passed against PostgreSQL in 67.784 seconds.
  The local backend matrix passed 181 of 183 cases per exact patch with two
  expected real-engine skips in unit mode.
- Updated the notification store, migrations, command, tests, operations
  guide, data model, Jira, coverage, CN-122, changelog and memory. All nine
  backlog categories and 42 Jira items remain. Remaining legacy stores,
  relational migration and production acceptance stay open.

- PR #130 merged into `main` at `8877805` after its hosted checks passed.

### 2026-11-29 — BIO-403 / BIO-802 PostgreSQL work queue

- Started `BIO-403-migrate-work-queue` at `124ec84` and incorporated
  `8877805` after the notification migration merged.
- The queue importer preserves live claims and history. The database
  enforces one live job per key. Queue and notification persistence share
  transaction code. The file-backed configuration remains available.
- All 169 Django tests passed, including expired lease takeover,
  duplicate prevention and rollback before commit. The real two-tournament
  lifecycle passed with the new stores in PostgreSQL in 69.445 seconds.
- Updated the queue, migration, import command, tests, runbook, data
  model, Jira, coverage, CN-123, changelog and memory. All nine backlog
  categories and 42 Jira items remain. Other legacy stores and production
  load and recovery evidence stay open.

- PR #131 merged into `main` at `09239f3` after its hosted checks passed.

### 2026-11-29 — BIO-404 / BIO-802 PostgreSQL API outage handling

- Started `BIO-404-report-postgres-store-outages` at `8877805` and incorporated
  `09239f3` after the queue migration merged.
- PostgreSQL operational errors in the API use the shared redacted 503.
  Fixtures make the optional notification and queue databases unavailable,
  verify the response envelope and restore access. Store adapters also give
  services a generic error message for connection failures.
- All 171 Django cases and system/migration checks passed.
  Existing generic 500 behavior remains for other unexpected errors.
  The hosted suite at `09239f3` passed all 807 cases on each exact patch
  without skips ([run 46252722039](https://github.com/hixam001/battle-it-out/actions/runs/46252722039)).
- Updated the API boundary and regressions, contract, test plan, Jira,
  coverage, CN-124, changelog and memory. All nine backlog categories and
  42 Jira items remain. Target-host outage acceptance stays open.

- PR #132 merged into `main` at `25cf914` after its hosted checks passed.

### 2026-11-29 — BIO-803 Restore PostgreSQL service state in staging

- Started `BIO-803-rehearse-postgres-service-restore` at `8877805` and
  incorporated `25cf914` after the queue and outage changes merged.
- The CN-114 preflight accepted a disposable PostgreSQL custom dump and
  private file archive. A restore to a new database and root reproduced the
  queue, notifications, 25 alert receipts, brackets and Admin Operations.
- Verified current schema readiness and compared state with the old
  file-store copies outside the restored directory.
- Updated the runbook, test plan, Jira, coverage, CN-125 and memory. All
  nine backlog categories and 42 Jira items remain. Production backup
  scheduling, retention and recovery objectives stay open.

- PR #133 merged into `main` at `8800ea9` after its docs-only verification.

### 2026-11-29 — BIO-403 PostgreSQL tournament lifecycle

- Started `BIO-403-migrate-tournament-state` at `09239f3` and incorporated
  the outage and restore changes through `8800ea9`.
- The tournament adapter, migration and import preserve private settings,
  deadline history, idempotency keys, notification receipts and audit.
  Repeat imports preserve newer state and the existing file mode is available.
- All 174 Django cases passed, including pending notice publication, concurrent
  creation and rollback before commit. System and migration checks passed.
  The real two-tournament worker drain/restart and archive rehearsal passed
  with tournaments, queue, notifications and receipts in PostgreSQL.
- Updated the service runbook, data model, Jira, test plan, coverage, CN-126,
  changelog and memory. All nine backlog categories and 42 Jira items remain.
  Remaining legacy migrations and deployment acceptance stay open.

- PR #134 merged into `main` at `ad189e0` after its hosted checks passed.

### 2026-11-29 — BIO-403 / BIO-502 PostgreSQL roster and registration

- Started `BIO-403-migrate-registration-rosters` at `8800ea9` and rebased
  to `ad189e0`. Migration `0007_registration_store`, the adapter and the
  import command preserve roster, invitation hashes, membership, receipts,
  failed attempts and audit.
- PostgreSQL json columns preserve the existing escaped separator in
  idempotency keys. Identical imports and scoped retries succeed without
  rewriting newer state. Invitation claim and deadline semantics remain.
- All 177 Django cases passed, including concurrent roster writes, single
  claim, a retry after process exit and the schema checks. The real
  two-tournament worker drain, restart and archive passed using all five
  optional PostgreSQL stores.
- Updated the runbooks, data model, Jira, test plan, coverage, CN-127,
  changelog and memory. All nine categories and 42 Jira items remain.
  Production rollout and public registration remain open.

- PR #135 merged into `main` at `efe157a` after its hosted checks passed.

### 2026-11-29 — BIO-404 / BIO-802 PostgreSQL service readiness

- Started `BIO-404-probe-postgres-service-stores` at `ad189e0` and incorporated
  `efe157a`. The web probe now checks enabled PostgreSQL service database
  schema and required initialization. The probe leaves private payloads and
  writer locks alone.
- All 179 Django cases, system and migration checks passed. Tests
  cover unreachable and visible-but-unmigrated stores, uninitialized queues,
  empty receipt tables, writer locks and redacted recovery on GET/HEAD.
- Updated the contract, test plan, runbook, coverage, Jira, CN-128,
  changelog and memory. All nine backlog categories and 42 Jira items
  remain. Production monitoring and target-host outage acceptance stay open.

- PR #136 merged into `main` at `0ad947e` after its hosted checks passed.

### 2026-11-29 — BIO-606 / BIO-803 Concurrent replay collection

- Started `BIO-606-serialize-replay-registration` at `ad189e0` and
  incorporated `0ad947e`.
- Replay registration rechecks archive and any winning record under
  the same lock as file replacement. Identical copies share the original
  record and conflicting bytes leave that record and file intact.
- The race regression verifies both cases and staging cleanup. All 43
  unit cases passed per supported local Python family, and all 44 cases
  passed with the native engine test enabled on Python 3.15.
- Updated test plan, coverage, Jira, CN-129, changelog and memory. All
  nine backlog categories and 42 Jira items remain. Production retention
  and recovery are open.

- PR #137 merged into `main` at `5a8deac` after its hosted checks passed.

### 2026-11-29 — BIO-403 / BIO-505 PostgreSQL submission registry

- Started `BIO-403-migrate-submission-registry` at `ad189e0` and rebased
  to `5a8deac`. The registry adapter, migration and import
  preserve versions, validation, pins, idempotency and audit. Immutable
  source files remain in the existing private folders.
- All 182 Django cases passed. Existing upload receipts and
  pinned files survive import and restart. Concurrent retries create
  one version. A child exits after writing a file but before SQL commit,
  and the retry safely reuses the uncommitted version's path.
- System and migration checks passed. The real two-tournament worker
  drain, restart and archive passed with six optional PostgreSQL stores.
- Updated the service and recovery runbooks, data model, coverage, Jira,
  test plan, CN-130, changelog and memory. All nine backlog categories
  and 42 Jira items remain. Production storage and rollout stay open.

- PR #138 merged into `main` at `03bfa80` after its hosted checks passed.

### 2026-11-29 — BIO-403 / BIO-606 PostgreSQL replay index

- Started `BIO-403-migrate-replay-vault-index` at `efe157a` and incorporated
  `03bfa80`. Migration `0009_replay_index_store`, its adapter and its
  repeatable import preserve replay, archive, purge and incident state.
- All 185 Django cases, system and migration checks passed. Coverage
  includes restored archived files, concurrent writers and a retry
  after process exit during registration. The native worker lifecycle
  passed with seven PostgreSQL stores in 57.340 seconds.
- Updated the runbooks, data model, test plan, coverage, Jira, CN-131,
  changelog and memory. All nine backlog categories and 42 Jira items
  remain. Production private storage, retention and rollout stay open.

- PR #139 merged into `main` at `582d195` after its hosted checks passed.

### 2026-11-29 — BIO-403 / BIO-802 PostgreSQL match orchestration

- Started `BIO-403-migrate-match-orchestration` at `0ad947e` and integrated
  `582d195`. Match, bracket, series and map-pool transactions now
  share an optional PostgreSQL adapter with a repeatable legacy import.
- All 188 Django cases and schema checks passed. Coverage includes lease
  takeover, stale completion, concurrent claims and process exit before
  commit. The native worker drain, restart and archive rehearsal also
  passed with all eight PostgreSQL stores enabled.
- Updated the runbooks, data model, test plan, coverage, Jira, CN-132,
  changelog and project memory. All 42 Jira items and nine backlog
  categories remain, including production cutover and load acceptance.

- PR #140 merged into `main` at `4b7f8f2` after its hosted checks passed.

### 2026-11-29 — BIO-804 / BIO-802 Hosted native PostgreSQL verification

- Started `BIO-804-verify-postgres-native-service` at `5a8deac` and
  incorporated `4b7f8f2`. Routine engine smoke provisions a fixture
  database, initializes all eight SQL stores and exercises the existing
  native lifecycle with the exact primary Python.
- The new step ran locally on Python 3.15.2 with no skips. The workflow
  and its shell commands passed parser checks.
- Updated the test plan, coverage context, Jira, CN-133, changelog and memory.
  All nine backlog categories and 42 Jira items remain. Production monitoring,
  runtime approval and load acceptance stay open.

- PR #141 merged into `main` at `71b995d` after its hosted checks passed.

### 2026-11-29 — BIO-803 Restore all PostgreSQL service stores

- Started `BIO-803-rehearse-all-postgres-stores` at `03bfa80` and included
  `71b995d`. A disposable combined fixture imported legacy state into
  all eight SQL stores. The preflight verified the PostgreSQL dump and
  private state archive before restoration into a separate target.
- The restored target matched the eight stores and 24 alert receipts,
  readiness and Admin Operations, private download hashes and the official
  log. A stale restored archived replay remained unavailable and was purged.
- All 35 Chromium browser cases also passed on merged code with all eight
  stores enabled and the old JSON copies outside the fixture.
- Updated the runbook, coverage, test plan, Jira, CN-134 and memory. All
  nine backlog categories and 42 Jira items remain. Production backup
  retention, recovery objectives and target-host rehearsals remain open.

- PR #142 merged into `main` at `4542580` after its docs-only verification.

### 2026-11-29 — BIO-802 PostgreSQL worker-loss recovery

- Started `BIO-802-verify-sql-worker-redelivery` at `582d195` and
  incorporated `4542580`. The existing worker-loss fixture
  runs in a disposable PostgreSQL-backed Django test as well as the
  file-backed library matrix.
- The replacement waits across both leases, keeps pinned inputs,
  records worker loss, completes the round once and advances each
  winner once. A repeat delivery leaves match state unchanged.
- All 189 Django cases and system and migration checks passed.
  Updated requirement coverage, reliability test plan, Jira, CN-135
  and memory. All nine categories and 42 Jira items remain.

- PR #143 merged into `main` at `640c280` after its hosted checks passed.

### 2026-11-29 — BIO-409 / BIO-802 Worker PostgreSQL preflight

- Started `BIO-409-check-worker-postgres-dependencies` at `4b7f8f2` and
  incorporated `640c280`. Worker and web now use the same
  read-only PostgreSQL probe. The worker checks the stores used for jobs.
- The real CLI distinguished uninitialized, ready and offline
  PostgreSQL stores, recovered after reconnection and created no service
  files. All 190 Django cases and schema checks passed. The four local
  family runs passed 20 service unit cases each.
- Updated API contract, service and recovery runbooks, test plan, coverage,
  Jira, CN-136, changelog and memory. All nine backlog categories and
  42 Jira items remain. Production monitoring and rollout stay open.

- PR #144 merged into `main` at `0fcf421` after its hosted checks passed.

### 2026-11-29 — BIO-403 / BIO-802 Consistent PostgreSQL snapshots

- Started `BIO-403-read-postgres-snapshots-without-writer-lock` at
  `71b995d` and incorporated `0fcf421`. Read-only snapshots use
  repeatable reads; mutation and import ownership use the state row lock.
- All 191 Django cases and schema checks passed. Tests hold a writer lock
  during a read and commit a queue job between the reader's two queries.
  Match, bracket and series lookups also read through a held writer lock.
  The native worker lifecycle passed with all eight SQL stores enabled.
- Updated the data model, coverage, test plan, Jira, CN-137, changelog
  and memory. All nine backlog categories and 42 Jira items remain.

- PR #145 merged into `main` at `b7a3f2d`.

### 2026-11-30 — BIO-604 / BIO-613 / BIO-707 Admin incident recovery

- Started `BIO-604-admin-incident-recovery` from merged `b7a3f2d`.
- Admin Operations can resume an official paused match with 10 additional
  attempts or revive an eligible dead job under its existing ID and key.
  Both actions confirm the current incident and record a reason with the
  Admin and timestamp. A live job blocks duplicate queueing.
- Added the web routes, match and queue recovery integration, Admin audit
  projection, React controls, regressions and operator instructions.
  Django passed all 192 tests with system and migration checks. Chromium
  passed all 35 cases with PostgreSQL match and queue storage. The frontend
  build passed and Python 3.15.2 ran 808 unit-mode cases with 48 expected
  integration skips. All 44 targeted bracket and queue cases passed with
  native integration enabled on Python 3.15.2 and JDK 21.
- Updated CN-138, requirement coverage and the full backlog. The local tally
  is 20 implemented scopes and 39 open items. An interrupted match write
  and stale incident requests were exercised locally. Target-host recovery
  remains open. Supabase migration and email are deferred to the owner.

- PR #146 merged into `main` at `749f9a5` after hosted checks passed.

### 2026-11-30 — BIO-406 Current Organizer assignment enforcement

- Started `BIO-406-enforce-current-organizer-assignments` at `b7a3f2d`
  and incorporated `749f9a5`. The owner authorized merging verified PRs
  against `main` during the backlog run.
- Tournament and roster libraries require a current assignment even for
  creators. Draft creation records the assignment, and a retry recovers
  an interrupted assignment write. Revocation blocks subsequent reads,
  edits, approval submissions and creation retries.
- Updated library and Django regressions, browser fixtures, the contract,
  coverage, Jira and CN-139. The backend ran 810 cases with 48 expected
  integration skips. All 21 service cases passed with native integration.
  All 192 Django tests, system and migration checks passed. The 39 open
  items and nine backlog categories remain, including the global role and
  assignment administration routes.

### 2026-12-01 — BIO-406 Organizer assignment administration

- Continued Codex's uncommitted work on `BIO-406-manage-organizer-assignments`
  from `a695f40` (PR #147 merged).
- Added Admin list, grant and revoke routes, tournament access revisions,
  assignment history (migration `0011`) and transactional audit. The creator
  and operator-command paths use the same store.
- Fixed a pagination crash in the draft, and restored operator revocation on a
  deleted tournament. Added HTTP and PostgreSQL concurrency regressions.
- Django passed all 197 tests with system and migration checks. The backend ran
  810 cases on Python 3.15.2 with 48 expected integration skips.
- Updated the contract, data model, guides, coverage, test plan, Jira, CN-140,
  changelog and memory. The 39 open items and nine categories remain, including
  user and role administration, deletion cleanup and an assignment console.

### 2026-12-01 — BIO-405 / BIO-502 Public registration and email verification

- Started `BIO-405-public-registration` from merged `16b3cfa` (PR #148).
- Added `/auth/register/` and `/auth/verify-email/`, the `AccountVerification`
  model (migration `0012`), the shared password limiter module, the
  `verification_link` operator command and the optional
  `BIO_VERIFICATION_SENDER` hook. Email sign-in now ignores letter case.
- Decisions (CN-141): tournament ID in the request, password required again at
  verification, 48-hour interim link, no provider chosen.
- Django passed all 213 tests with system and migration checks. The backend ran
  811 cases on Python 3.15.2 with 48 expected integration skips.
- Risks: a pending claim whose password is lost has no reset tool, abandoned
  accounts are not removed, and the source limit trusts the connection address.
- Updated the contract, data model, guides, coverage, test plan, Jira, CN-141,
  changelog and memory. The 39 open items and nine categories remain.

- PR #149 merged into `main` at `a23c431` after hosted checks passed.

### 2026-12-01 — BIO-702 Registration and verification screens

- Started `BIO-702-registration-screens` on top of the CN-141 branch and rebased
  it onto merged `main` (`a23c431`).
- Added `/register` and `/verify-email`, links from the landing page and
  sign-in, and the “Email or username” label. Fixed low-contrast error text on
  the sign-in card.
- The frontend build passed and all 36 Playwright cases passed locally.
- Open: password recovery, account deletion screens, email provider and a
  formal accessibility pass. The 39 open items and nine categories remain.

- PR #150 merged into `main` at `41d109e` after hosted checks passed.

### 2026-12-01 — BIO-410 Route permission matrix

- Started `BIO-410-permission-matrix` after the registration screens and rebased
  it onto merged `main` (`41d109e`).
- Added `backend/webapp/tests_permissions.py`: every route and method against
  anonymous, outsider, foreign Organizer, captain, other team, assigned
  Organizer and Admin, with CSRF and unchanged-state checks.
- All 222 Django tests passed. Two of three removed-check mutations failed the
  matrix; the third is also enforced by the roster library.
- No product code changed and no permission defect was found. The exit suite
  still lacks combined store recovery and the CN-026 role cases.

- PR #151 merged into `main` after hosted checks passed.

### 2026-12-01 — BIO-708 / BIO-802 Whole-tournament web acceptance

- Started `BIO-708-web-acceptance-run` after the permission matrix and rebased
  it onto merged `main`.
- Added `backend/webapp/tests_acceptance.py`. The engine-smoke step that runs
  it could not be pushed (the `gh` token lacks the `workflow` scope) and is kept
  on local branch `BIO-804-web-acceptance-ci`.
- It passed locally with the real worker and engine in 82 seconds. No product
  defect was found.
- Not covered: browser screens in the same run, forfeits, platform failures,
  extensions, deletion and production services. The 39 open items remain.

- PR #152 merged into `main` after hosted checks passed.

### 2026-12-01 — BIO-609 Archived team deletion and restore

- Started `BIO-609-archived-team-deletion` after the web acceptance run and
  rebased it onto merged `main`.
- Added `delete_team`/`restore_team`, the DELETE and restore routes, membership
  filtering for deleted teams and staff controls on the archived team view.
- Decisions (CN-145): soft delete, former members keep tournament results,
  files are retained, restore also takes a reason.
- 226 Django tests, 815 backend unit cases (48 expected skips), the frontend
  build and 37 Playwright cases passed.
- SRD-068 is DONE and BIO-REQ-18 PARTIAL. Permanent tournament deletion and
  account deletion remain.

- PR #153 merged into `main` after hosted checks passed.

### 2026-12-01 — BIO-608 Participant account deletion

- Started `BIO-608-account-deletion` after the team deletion work and rebased it
  onto merged `main`.
- Added `removal_blockers`/`remove_account`, `forget_recipient`, the
  `AccountDeletion` model (migration `0013`), the request routes, the
  processing command and the Account settings panel.
- Decisions (CN-146): interim meaning of competing, lowest member number
  succeeds, no-successor requests held (DEC-07), account row anonymised.
- 233 Django tests, 820 backend unit cases (48 expected skips), the frontend
  build and 38 Playwright cases passed.
- Open: deployed schedule, held-request screen, permanent tournament deletion
  and retention of participant-written text.

- PR #154 merged into `main` after hosted checks passed.

### 2026-12-01 — BIO-406 Organizer assignment screen

- Started `BIO-406-assignment-console` after account deletion.
- Added `/admin/organizers/` and the Assigned Organizers screen with revision,
  reason and confirmation.
- Django, the frontend build and 39 Playwright cases passed.
- Open: role administration, role-removal cascade, assignment cleanup on
  permanent deletion and the last-Admin rule.

### 2026-12-01 — BIO-708 Accessibility checks for new screens

- Started `BIO-708-new-screen-accessibility` after the assignment screen.
- Added pinned `axe-core` 4.14.1 and `frontend/tests/z-accessibility.spec.ts`.
- 41 Playwright cases and the build passed; reverting the contrast fix made the
  new checks fail, so they detect real faults.
- Manual screen reader, zoom and formal audit work remain.

### 2026-12-01 — BIO-805 Account operations runbook

- Started `BIO-805-account-operations-runbook` after the accessibility checks.
- Added registration, deletion and post-restore procedures, systemd templates
  and `reapply_account_deletion`; corrected the held-request guidance.
- Django passed; templates verified with `systemd-analyze`. Nothing installed.
- Owner attention: DEC-07 blocks one-person teams from deleting accounts after
  their roster locks.

### 2026-12-01 — BIO-609 Permanent deletion proposal

- Started `BIO-609-permanent-deletion-proposal` after the runbook work.
- Documentation only (CN-150): the audit feed reads operational records, so
  deletion needs an audit copy first. Five owner decisions listed.
- No tests apply. SRD-069 stays TODO.

### 2026-12-01 — BIO-502 Invitation code sender hook

- Started `BIO-502-invitation-delivery` after the deletion proposal.
- Added `delivery.py`, `BIO_INVITATION_SENDER`, per-code delivery outcomes and
  receipt text.
- Django, the frontend build and Playwright passed. No provider configured.
- Open: real provider, retries and queueing.

### 2026-12-01 — BIO-609 Single snapshot for team membership

- Started `BIO-609-single-membership-snapshot` after the sender hook.
- Fixed a race introduced with CN-145: access read memberships and deleted
  teams from two snapshots and could fail if a purge landed between them.
- The new registration test fails on the previous code; 81 registration tests
  and Django passed.

### 2026-12-01 — BIO-604 Deletion requests on Operations

- Started `BIO-604-account-deletion-visibility` after the snapshot fix.
- Operations now counts unfinished account deletions and lists held ones.
- Django, the frontend build and Playwright passed. Read-only; no override.

### 2026-12-01 — BIO-205 Engine exceptions and unfair forfeit (SR-07)

- Started `BIO-205-server-exception-evidence` after the Operations summary.
- Recorded Java server exceptions as staff evidence and kept their stack traces
  out of team output.
- Found and fixed a High defect: a bad move parameter crashed the engine and,
  in 1 of 16 runs, the opponent was recorded as loser.
- Verification: 827 backend unit cases, 168 real-engine runner tests, five
  repeats of the real log tests, 80 hostile and 40 normal matches on Python
  3.15 and 3.13. No opponent charged; 3 hostile runs charged nobody.
- Open: whether to charge the engine-named team instead of retrying (CN-153).

### 2026-12-01 — BIO-EPIC-00 Checkpoint after PRs #149–#162

- All fourteen PRs target `main` and merged after their hosted checks. `main` is
  at `028555f` with no open PRs.
- Verified on that code: 238 Django tests including the engine acceptance run,
  827 backend unit cases (49 skips), frontend build and 41 Playwright cases.
- Coverage: 29 DONE, 58 PARTIAL, 4 TODO. The Jira table keeps 39 open items.
  The full remaining backlog is in `docs/PROJECT_MEMORY.md`.
- The four TODO requirements: house bots (DEC-06), qualification draw
  (DEC-14), permanent tournament deletion (CN-150) and load capacity.
- Waiting on the owner: DEC-07, CN-150 D1–D5, the CN-153 blame choice, review of
  the CN-141/145/146 defaults, and the `workflow` scope for local branch
  `BIO-804-web-acceptance-ci`.
- The owner keeps Supabase, email, hosting, review and legal gates.

### 2026-12-01 — BIO-403 New features on PostgreSQL stores

- Started `BIO-403-verify-new-features-on-postgres` from merged `889c9da`.
- Verification only: 41 Playwright cases, the engine acceptance run and 59 web
  tests passed with all eight PostgreSQL stores. The per-test runner was a
  temporary local script and is not committed.
- PR #163 (checkpoint) merged into `main`; it is documentation only, so no
  hosted workflow applied.
- Open: library-suite parity on PostgreSQL, relational normalisation and
  production cutover.

### 2026-12-01 — BIO-EPIC-00 Record the owner's decisions

- Started `BIO-EPIC-00-record-owner-decisions` from merged `a53dd40`.
- CN-154 records the approval of every recommended decision, the TC-04 waiver
  and what stays open. House bots need one confirmation: the approved bye rule
  leaves no slot for them (checked for 2 to 19999 teams).
- Documentation only. SRD-010 moved to DONE: 30 DONE, 57 PARTIAL, 4 TODO.

### 2026-12-01 — BIO-608 Captain deletion without a successor

- Started `BIO-608-captainless-deletion` from merged `b996263`.
- Implemented the approved DEC-07 answer, removed the held state from the API,
  command and screens, and added inactive-team reporting.
- SRD-067 is DONE: 31 DONE, 56 PARTIAL, 4 TODO. BIO-608 is implemented locally
  (21 scopes, 38 open).

### 2026-12-01 — BIO-305 Replay disclosure review

- Started `BIO-305-replay-text-review` after the captainless deletion work.
- Probed a real replay: indicator strings and timeline markers are readable by
  opponents; source, logs, exceptions and paths were absent.
- Added a real-engine test, an upload-screen notice and policy wording. Dots,
  lines, squeaks and shared arrays were not probed.

### 2026-12-01 — BIO-406 User and role administration

- Started `BIO-406-role-administration` after the replay review.
- Added `/users/`, `/roles/`, role replacement, `UserAccess` (migration `0014`)
  and `access_version` on `/me/`.
- The two-Admin race test failed five of five times without the role lock and
  passed five of five with it.
- Open: account screen, assignment cleanup on deletion, operator-command
  safeguard. BIO-406 is implemented locally (22 scopes, 37 open).

### 2026-12-01 — BIO-609 Permanent tournament deletion

- Started `BIO-609-permanent-deletion` after role administration.
- Added registry, bracket and queue removal, per-submission check output,
  retained audit columns (migration `0015`), preview and delete routes and
  `finish_tournament_deletions`.
- 254 Django cases, 830 backend unit cases, 41 Playwright cases, the engine
  acceptance run ending in a deletion, the migration over existing audit rows
  and the deletion tests on PostgreSQL stores passed.
- Irreversible. Open: Admin screen, backup retention, older check output.
- Coverage: 31 DONE, 57 PARTIAL, 3 TODO.

### 2026-12-01 — BIO-609 Permanent deletion screen

- Started `BIO-609-deletion-screen` after the deletion API.
- Added the review-then-confirm panel on Admin tournament settings.
- The frontend build and 42 Playwright cases passed, including a deletion walk
  and an accessibility check of the review state.
- SRD-069 is DONE, BIO-609 implemented locally: 32 DONE, 56 PARTIAL, 3 TODO;
  23 scopes implemented, 36 open.

### 2026-12-01 — BIO-708 Accessibility checks on every console screen

- Started `BIO-708-all-console-screens` after the deletion screen (#170 merged).
- Added one browser case over 32 routes (participant, Organizer, Admin) at 390
  and 1280 pixels. It found keyboard-unreachable scrolling tables, a
  low-contrast empty message and a 66-pixel sideways scroll on the roster page;
  all fixed. Every table wrapper is now a named focusable region.
- The frontend build and 43 Playwright cases passed. Backend code unchanged.
- Open: manual keyboard and screen-reader review, error states, formal
  acceptance. Coverage counts unchanged: 32 DONE, 56 PARTIAL, 3 TODO.

### 2026-12-01 — BIO-707 Account and role screen

- Started `BIO-707-account-role-screen` after the accessibility scan (#171
  merged).
- Added `/admin/accounts` over the CN-157 role API, with its route in the
  accessibility scan. Compacted the table after a phone screenshot showed the
  role and action off-screen.
- The frontend build and 45 Playwright cases passed. Backend code unchanged.
- Open: search, account creation, suspension and recovery. Coverage counts
  unchanged: 32 DONE, 56 PARTIAL, 3 TODO.

### 2026-12-01 — BIO-708 Reflow at 320 pixels

- Started `BIO-708-narrow-reflow` after the account screen (#172 merged).
- Added a 320-pixel pass to the screen checks. Three sign-in error states
  scrolled sideways because the request ID could not wrap; messages now wrap.
- The frontend build and 45 Playwright cases passed.
- Open: text spacing, text resize, focus obscuring, manual review. Coverage
  counts unchanged: 32 DONE, 56 PARTIAL, 3 TODO.

### 2026-12-01 — BIO-404 Paged dispute queue

- Started `BIO-404-dispute-pages` after the reflow fix (#173).
- The dispute list dropped everything past the newest 200. It now uses `limit`,
  `offset` and `next_offset`, with a shared helper and a pager on the screen.
- 255 Django cases (1 skipped acceptance), the frontend build and 46 Playwright
  cases passed.
- Open: paging the tournament, roster, code and submission lists. Coverage
  counts unchanged: 32 DONE, 56 PARTIAL, 3 TODO.

### 2026-12-01 — BIO-801 Unstorable text in requests

- Started `BIO-801-unstorable-text` after the dispute pages (#174 merged).
- A probe found `500` responses from sign-in and several writes, and two ways a
  staff account could break a read for everyone with file stores.
- Added `SafeJSONParser`, the same check on the plain JSON views, library
  surrogate checks and route-wide tests (they fail without the fix).
- 260 Django cases (1 skipped acceptance, passed separately with the engine),
  831 backend unit cases (50 skipped), 46 Playwright cases and the new tests on
  PostgreSQL stores passed.
- Open: independent security review. Coverage counts unchanged: 32 DONE, 56
  PARTIAL, 3 TODO.

### 2026-12-01 — BIO-708 Text spacing

- Started `BIO-708-text-spacing` after the text input fix (#175 merged).
- Added a widened-spacing pass to every screen check, proven to catch a
  deliberately clipped heading. Wrapped long identifiers on Admin Operations.
- The frontend build and 46 Playwright cases passed.
- Open: text resize, focus obscuring, manual review. Coverage counts unchanged:
  32 DONE, 56 PARTIAL, 3 TODO.

### 2026-12-01 — BIO-306 Match lease starts with the game

- Started `BIO-306-lease-start` after the text spacing check.
- The attempt lease counted time spent waiting for the one-match host. It now
  restarts when the game begins, and a replaced worker does not play.
- 834 backend unit cases (50 skipped), the real-engine orchestrator cases, the
  web acceptance run and the PostgreSQL match store and recovery cases passed.
- Open: no heartbeat during a game. Coverage counts unchanged: 32 DONE, 56
  PARTIAL, 3 TODO.

### 2026-12-01 — BIO-708 Keyboard walk

- Started `BIO-708-keyboard-walk` after the match lease change.
- Added a Tab walk over every screen at two widths, proven to catch removed
  focus outlines. Fixed a phone menu link that stayed off screen when focused.
- The frontend build and 47 Playwright cases passed.
- Open: screen-reader review, focus order and manual acceptance. Coverage counts
  unchanged: 32 DONE, 56 PARTIAL, 3 TODO.

### 2026-12-01 — BIO-EPIC-00 Checkpoint after PRs #163–#178

- Verified the tree merged at `2a0e4ab`: 260 Django and 834 backend unit cases
  with integration on and no skips, the frontend build and 47 Playwright cases.
  No open PRs.
- Local work still possible: list paging, raw engine score fields, log exposure
  review, PostgreSQL library suites. Everything else waits on the owner; see the
  decision register in project memory.
- The web acceptance CI step stays on local branch `BIO-804-web-acceptance-ci`
  until the `gh` token has the `workflow` scope.
- Coverage: 32 DONE, 56 PARTIAL, 3 TODO.

### 2026-12-01 — BIO-EPIC-00 House bots closed and remaining decisions recorded

- The owner answered: close house bots as proposed (CN-168) and go with the
  assistant's recommendation for the still-open items (CN-169).
- No house bot is placed; the bracket message and tests say so. SRD-021 and
  SRD-022 are DONE: 34 DONE, 55 PARTIAL, 2 TODO.
- To build from CN-169: qualification draw (DEC-14), password reset and
  verification resend (DEC-13), source code link.
- Owner only: hosting, email and storage, benchmark, outside reviewer, engine
  permission and copyright holder, participant terms, branding, launch.
- 835 backend unit cases passed (50 skipped).

### 2026-12-01 — BIO-701 Source code link

- Started `BIO-701-source-link` after the decision record.
- `BIO_SOURCE_URL` adds a source link to the public page and console.
- 262 Django cases (1 skipped acceptance) and 48 Playwright cases passed.
- Owner/operator: choose the address of the deployed source. Coverage counts
  unchanged: 34 DONE, 55 PARTIAL, 2 TODO.

### 2026-12-01 — BIO-804 Web acceptance in engine smoke

- The owner authorised the `workflow` scope. Pushed the held branch and added
  its documentation (CN-170). The step passed in hosted engine smoke on #182.

### 2026-12-02 — BIO-508 Participant password reset

- Started `BIO-508-password-reset`; rebased after #182 (CI acceptance step).
- Added the request and confirm routes, screens, operator command and optional
  sender. Fixed a long-heading overflow the spacing check found on narrow
  screens.
- 272 Django cases (1 skipped acceptance) and 49 Playwright cases passed.
- Open: a real email sender. Next: the qualification draw (DEC-14). Coverage
  counts unchanged: 34 DONE, 55 PARTIAL, 2 TODO; 24 scopes implemented, 35 open.

### 2026-12-02 — BIO-303 Qualification draw

- Started `BIO-303-qualification-draw` after the password reset PR.
- Added the draw to the tournament library, a staff and member route, the
  bracket filter, the rounds and bracket screens, and two fixture tournaments.
- Library and scheduler cases, 4 HTTP cases and 50 Playwright cases passed.
- SRD-027 is DONE: 35 DONE, 55 PARTIAL, 1 TODO (BIO-NFR-11); 25 scopes
  implemented, 34 open.

### 2026-12-02 — BIO-708 Tournament picker on narrow phones

- Started `BIO-708-narrow-picker` after the draw PR. A screenshot at 320 pixels
  showed the console's tournament list squeezed to one letter; fixed with its
  own line and a browser check.
- The frontend build and 51 Playwright cases passed.

### 2026-12-02 — BIO-EPIC-00 Checkpoint after PRs #180–#185

- Verified the tree merged at `fa0b33d`: 274 Django and 842 backend unit cases
  with integration on and no skips, the frontend build and 51 Playwright cases.
  No open PRs.
- Done from the owner's answers: house bots closed (CN-168), remaining decisions
  recorded (CN-169), CI acceptance step (CN-170), source link (CN-171), password
  reset (CN-172), qualification draw (CN-173), tournament list on phones (CN-174).
- Coverage: 35 DONE, 55 PARTIAL, 1 TODO (BIO-NFR-11 load capacity).
- Owner only: hosting, email and storage providers, the benchmark, an outside
  reviewer, engine permission and copyright holder, participant terms, branding
  and launch approvals. Local work possible: list paging, raw engine score
  fields, log exposure review, PostgreSQL library suites.

### 2026-12-02 — BIO-404 Paged tournament, roster, code and submission lists

- Started `BIO-404-list-paging` from `origin/main` (`b4bec8c`), first of the
  local items left after the checkpoint (CN-175).
- The four lists take `limit`/`offset` and return `next_offset`, with fixed
  orders. Screens needing the whole list read every page; the roster and
  invitation screens page. First-code issuing no longer receives the roster's
  page, which would have offered only 50 entries.
- 277 Django cases (1 skipped acceptance) and 52 Playwright cases passed on a
  disposable PostgreSQL 18.7 and seeded fixture. The browser suite cannot be
  rerun on a used fixture database. The new test fails if issuing reads one page.
- Backend library suites were not rerun: only the web layer changed.
- Local work left: raw engine score fields (SRD-028), log exposure review
  (BIO-NFR-10), library suites on PostgreSQL (BIO-403). Owner-only items
  unchanged. Coverage counts unchanged: 35 DONE, 55 PARTIAL, 1 TODO.

### 2026-12-02 — BIO-306 Decision reason for each game

- Started `BIO-306-raw-score-fields` from `origin/main` (`8762ea4`, PR #187
  merged), the first of the local items left (CN-176).
- Read the engine source first: the console prints only the winner, the final
  round and one of six fixed reason lines. No point, robot or cheese totals;
  they are inside the replay only. So "raw score fields" became what exists:
  `decided_by` on each game, from a fixed table of the exact engine lines;
  anything else, a forfeit or an unplayed game gives `null`. The raw line is
  never sent. The match screen shows "Decided by …" beside the engine round.
- Checks: library suite 36 cases (4 new, 3 skipped); 846 backend unit cases
  (50 skipped) on Python 3.15.2; 277 Django cases (1 skipped acceptance) and
  migration-drift check; 52 Playwright cases on a fresh disposable PostgreSQL
  18.7 and seeded fixture. Replays untouched.
- Decision: SRD-028 stays PARTIAL. Numeric totals would mean parsing the
  `.bc26` schema pinned to the engine version, and vanish after archive; the
  owner may prefer not to build that.
- Local work left: log exposure review (BIO-NFR-10), library suites on
  PostgreSQL (BIO-403), optional numeric totals from the replay. Owner-only
  items unchanged. Coverage counts unchanged: 35 DONE, 55 PARTIAL, 1 TODO.

### 2026-12-05 — BIO-206 Service log privacy

- Started from `origin/main` at `888da72` after confirming PR #188 was merged.
  Reviewed Django request, CSRF and development server sinks, plus service,
  worker and email diagnostics against BIO-NFR-10.
- `backend/webapp/service_logging.py`, settings and HTTP tests cover allowlisted
  Django log output. The notifications library and tests retain the delivery
  exception type alone. The configured app handler replaces default Django
  exception email. Existing worker artifacts and historical records need their
  own access and retention controls.
- 19 HTTP contract and 103 notification library tests passed under Python
  3.15.2 in a disposable, network-isolated sandbox. Coverage remains 35 DONE,
  55 PARTIAL, 1 TODO. Next local items are PostgreSQL library suites and
  evaluation of numeric results from the pinned replay format.

### 2026-12-05 — BIO-403 PostgreSQL library-suite parity

- Started from `origin/main` at `b4e5cb4` after PR #189 merged. Its Python
  matrix, 278 Django cases (one opt-in skip), 52 Playwright cases and native
  engine smoke and web acceptance checks passed.
- Added `backend/webapp/postgres_library_suite.py`, wired it into web CI, and
  selected configured stores in the service library fixtures. The PostgreSQL
  runner reseeds all eight stores between cases. It skips nine legacy JSON
  corruption and file-restore cases that continue in the ordinary suite.
- On Python 3.15.2 and disposable PostgreSQL 18.7, 603 of 628 library cases
  passed (25 skipped, including the opt-in engine cases), and all 28 separate
  adapter concurrency, interrupted-write and recovery checks passed. The first
  run caught a receipt test tied to the legacy file store. The rerun uses the
  shared receipt interface. Ordinary backend unit mode ran 846 cases with 50
  expected skips. Existing replay files were preserved.
- The coverage counts remain 35 DONE, 55 PARTIAL, 1 TODO. Production rollout
  and normalization are open. Next local item is final engine counters in results.

### 2026-12-05 — BIO-306 Retain final engine team counters

- Started from `origin/main` at `599f096` after PR #190 merged with all hosted
  PR checks passing. Its first post-merge engine check hit HTTP 429 resolving
  the Scala library POM from Maven Central and was rerun.
- The bounded 1.2.6 replay reader in `backend/match_runner/replay_totals.py`
  checks the final round and winner against the official match. The match and
  series records preserve robots alive and cheese reserve for each team. The
  scoped results API and game screen show them after replay archive.
- Python 3.15.2 backend unit mode ran 848 cases with 50 expected skips, and
  50 Django results and archive tests passed on disposable PostgreSQL 18.7.
  The production build and targeted Chromium results/archive case passed.
  The native acceptance regression compares the counters with the independent
  live board. Existing replay files were preserved.
- Raw points are absent from the engine's serialized output. Older games and
  games without verifiable final round data return null counters. No backfill
  or new scoring rule was added. Coverage remains 35 DONE, 55 PARTIAL, 1 TODO.

### 2026-12-05 — BIO-804 Retry rate-limited engine dependency resolution

- Started from `origin/main` at `5857ca0` after PR #191 merged. The hosted
  frontend build, Python matrix, web/browser and native engine workflows
  passed. The local native tournament also verified that the final counts
  match the live board and persist after replay archive.
- `.github/workflows/engine-smoke.yml` retries Gradle dependency resolution
  only for explicit HTTP 429 responses, up to three attempts with 15- and
  30-second waits. The post-merge rerun for PR #190 passed, so this change
  handles the same intermittent condition in the shared workflow itself.
- `bash -n` and four disposable resolver scenarios passed: immediate success,
  one 429 then success, repeated 429 with bounded failure, and an unrelated
  failure with its original exit status. `git diff --check` passed. Application
  coverage counts remain 35 DONE, 55 PARTIAL and 1 TODO.

### 2026-12-05 — BIO-805 Apply 90-day match-attempt log retention

- Started from `origin/main` at `87ff676` after PR #192 merged with engine
  smoke green. Its post-merge engine job hit three Maven Central 429s. The
  new retry logic waited 15 and 30 seconds and stopped at its cap. Retried
  the hosted job after that run.
- Added `backend/match_runner/match_log_files.py` for the attempt directory
  and cutoff, reused it in the match-log endpoint, and wired the cleanup into
  service maintenance. Matched files are removed from finished attempts only.
  A currently authorized reader receives `410` on expired logs. Raw and
  structured match logs are covered, with official results and replay bytes
  preserved. Deployment journal and proxy retention remain open.
- Python 3.15.2 ran 849 backend unit cases with 50 expected skips. All 35
  Django log and HTTP cases passed on disposable PostgreSQL 18.7. The earlier
  opt-in PostgreSQL library parity rerun passed all 619 applicable cases,
  including native engine cases, with nine legacy-file cases skipped.
  Coverage remains 35 DONE, 55 PARTIAL and 1 TODO.

### 2026-12-05 — BIO-EPIC-00 Checkpoint after PRs #189–#193

- Confirmed each of the five implementation PRs targeted `main` and merged.
  The most recent application merge is `3186fb9`. PR #192's main engine job
  passed on its second run after the earlier Maven Central rate limit.
- The retention PR ran the four-version unit matrix, 279 Django tests (one
  integration skip), 629 PostgreSQL library tests (26 hosted unit skips),
  52 Chromium cases and native engine smoke. Local verification on the
  retention tree passed 604 PostgreSQL library cases with 25 skips and ran
  849 backend unit cases with 50 skips. The earlier native PostgreSQL parity
  run passed all 619 applicable cases, with the nine legacy-file scenarios
  covered separately. The result/archives work includes a native tournament
  comparison against the live board on final counters.
- Updated the current handoff, project memory and the complete nine-category
  backlog. Coverage is 35 DONE, 55 PARTIAL and 1 TODO. Outstanding release
  gates include hosting and service providers, target-host retention and load
  verification, representative benchmark inputs, independent sandbox review,
  legal terms and engine permission, branding and launch approvals. The pinned
  engine supplies final robot and cheese reserve counts. Raw points require
  upstream engine support.

### 2026-12-05 — BIO-606 Purge worker replay copies at archive

- Started from `origin/main` at `5af4de1`. The archive previously swept the
  shared replay vault and left native replays in the worker attempts.
- Updated `replays.py` and the configured service vault to resolve the
  tournament's official matches and remove worker replay copies. The archive
  receipt waits for both sweeps. Maintenance handles worker-only restored
  copies and records cleanup failures for retry.
- The Python 3.15.2 backend run found 849 cases with 50 expected opt-in skips.
  The HTTP regressions exercise archive, failure recovery, replay access and
  retained match logs on disposable PostgreSQL. The native tournament check
  verifies the original worker replay bytes are gone before maintenance runs.
- SRD-070 is DONE. Coverage is 36 DONE, 54 PARTIAL and 1 TODO. The full
  backlog remains in project memory. Next local completion work includes the
  registration deadline acceptance and verification-link resend. Deployed
  scheduling and backup policies still depend on the target environment.

### 2026-12-05 — BIO-507 Complete registration deadline acceptance

- Started from `origin/main` at `d59d0fb` after PR #195 passed all hosted
  checks and merged. The archive change also passed the real native tournament
  locally and all 65 focused replay, archive and match-log HTTP cases.
- Added the end-to-end scenario in `backend/webapp/tests_accounts.py`, with
  expired and revived codes, ordinary-edit refusal, Admin extension, an
  independent submission deadline and exclusion of the pending account at
  final close. The tests use pre-existing routes and decisions.
- All 35 Django registration, deadline and roster cases passed on disposable
  PostgreSQL. All 174 registration and tournament library cases passed on
  Python 3.15.2. SRD-034, SRD-036, SRD-040 and SRD-044 are DONE. Coverage is
  40 DONE, 50 PARTIAL, 1 TODO, with 26 locally completed Jira scopes and 33 open.
- Next local implementation is the verification-link resend from CN-169.
  Email provider integration and deployment remain external dependencies.

### 2026-12-05 — BIO-508 Add verification-link resend

- Started from `origin/main` at `40f9d89` after PR #196 merged with its hosted
  unit matrix, web/browser and native engine checks green.
- The request uses `accounts.py`, the existing sender, and a limiter shared
  with `recovery.py` using separate counters. The console links to the new
  form from sign-in and both the pending and expired verification states.
  The API retains the existing 48-hour verification window and participant
  password requirement. Queueing in the sender and real delivery remain
  operator configuration.
- All 64 focused Django cases passed on disposable PostgreSQL. The frontend
  build and four targeted Chromium cases passed. Requirement coverage is
  40 DONE, 50 PARTIAL and 1 TODO. The complete backlog remains in project
  memory. Next is the whole-tournament acceptance run across PostgreSQL
  service adapters, including publication and retained audit.

### 2026-12-05 — BIO-611 Verify the PostgreSQL tournament lifecycle

- Started from `origin/main` at `6a5666c` after PR #197 merged with its four
  hosted checks green. The #197 full local Django run passed 284 cases with
  one native opt-in skip. The backend run passed 799 cases with 50 opt-in skips.
- `tests_acceptance` shares the eight disposable PostgreSQL adapters across
  the API, native worker and maintenance, with no fallback JSON files. It
  verifies email-off notices, result publication before maintenance, replay
  access and purge, confirmed Admin deletion and retained audit. `tests_results`
  verifies an exhausted tie never draws again and the original audit survives
  permanent deletion.
- All 75 focused Django cases and the 100-second native tournament passed on
  disposable PostgreSQL 18.7. Coverage is 46 DONE, 44 PARTIAL and 1 TODO, with
  27 locally completed Jira scopes and 32 open. The complete backlog is in
  project memory. Next is the concurrent Organizer-role and assignment check
  for TC-07. Provider and target-host verification remain open.

### 2026-12-05 — BIO-410 Verify concurrent role and assignment changes

- Started from `origin/main` at `f0936b6` after PR #198 merged with all three
  hosted checks green. All 285 Django cases passed locally on that change with
  native integration enabled.
- Added the AC-11 race to `tests_roles.py`. Either the first request grants and
  the role removal revokes that grant, or removal wins and the grant conflicts.
  The check uses real database locks, two distinct Admin sessions and
  retained audit. The Organizer needs a new assignment after reinstatement.
- All 88 focused Django cases passed on disposable PostgreSQL 18.7. BIO-410
  is complete locally, alongside the earlier all-store restore and worker
  redelivery evidence. Coverage is 48 DONE, 42 PARTIAL and 1 TODO, with 28
  locally completed Jira scopes and 31 open. Next is a native tournament pass
  with both a standalone bot and a curated Python bundle. The independent
  reviewer and target-host recovery gate remain open.

### 2026-12-05 — BIO-708 Keep keyboard focus visible in audit and navigation

- Started from `origin/main` at `712730f` after PR #199 merged with native,
  Python, and rerun web/browser checks green. The first hosted browser run
  reported obscured focus in global audit. All 52 baseline Chromium cases
  passed locally, and a targeted fixture reproduced horizontal clipping.
- `audit.tsx` scrolls focused detail controls into view. `style.css` lets long
  audit fields wrap. A regression in `z-accessibility.spec.ts` verifies
  visibility and opens the last event with the keyboard at both widths. A
  fresh full-browser pass surfaced a separate console navigation resize race.
  `main.tsx` prioritizes the focused link when a resize scrolls the menu.
  The new Chromium case reproduced the failure before the fix and passed
  afterward.
- The frontend build and focused Chromium cases passed, including the console
  scans and keyboard walk. Coverage remains 48 DONE, 42 PARTIAL and 1 TODO.
  Formal accessibility acceptance remains open. The next local task is mixed
  standalone and curated-bundle submission verification.

### 2026-12-06 — BIO-506 Verify private bundles in a real tournament

- Started from `origin/main` at `fd33f49` after PR #200 merged with both
  hosted checks green. All 54 Chromium cases passed locally on that tree.
- `tests_acceptance.py` adds a curated Python bundle to the official
  tournament. Both formats validate and play with exact saved submission IDs.
  The scoped downloads reproduce the accepted bundle digest. The scenario
  covers the rejected version, peer-team refusals and Organizer write refusal.
- All 56 focused Django tests and the mixed native tournament passed on
  disposable PostgreSQL 18.7. The strict native run took 116 seconds. On the
  same application code, 108 bundle, registry and flow integration cases
  passed without skips. Coverage is 53 DONE, 37 PARTIAL and 1 TODO, with 29
  locally completed Jira scopes and 30 open. Production caps, storage and
  independent security review remain open. Next is worker trial log retention.

### 2026-12-06 — BIO-805 Apply retention to validation trial logs

- Started from `origin/main` at `72bcae9` after PR #201 merged with Python,
  browser and native engine checks green. On its exact head the local Django
  suite also passed 285 cases, with the opt-in native case run separately.
- Reused the private directory and launcher log checks in `match_log_files.py`.
  Worker maintenance applies the approved 90-day window to validation trial
  logs using the stored file modification times. It reports separate removal
  and retry counts under the configured worker output root.
- The backend unit run passed 800 cases with 50 expected integration skips.
  All 54 focused match-log and archive HTTP cases passed on disposable
  PostgreSQL 18.7. The new fixture verifies the cutoff, filesystem boundaries
  and cleanup retry. Coverage is 53 DONE, 37 PARTIAL and 1 TODO. The complete
  backlog remains in project memory. Next is the local email-outage drill.

### 2026-12-06 — BIO-607 Rehearse notification provider outage and recovery

- Started from `origin/main` at `f359be7` after PR #202 passed all hosted
  checks and merged. The mixed real-engine tournament also passed locally
  in 126 seconds with trial-log retention enabled.
- Added PostgreSQL outbox and service outage cases in
  `tests_notification_store.py`. Both participants keep their dashboard notice.
  The opted-in delivery retries at its saved time with the same idempotency
  key. A permanent failure alerts the Admin channel once after retry, and the
  receipt survives a new service instance.
- All 68 focused Django cases passed. The notification and service library
  run passed 129 cases with one native opt-in skip. Coverage is 55 DONE, 35
  PARTIAL and 1 TODO. The complete backlog remains in project memory. Next is
  notifying the tied teams of their recorded qualification draw outcome.

### 2026-12-06 — BIO-607 Send qualification draw notices

- Started from `origin/main` at `7a1fe53` after PR #203 passed all three
  hosted checks and merged.
- New draws store a delivery marker with the selection in `tournaments.py`.
  `sources.py` uses one current verified roster snapshot, publishes each
  outcome with a stable key and retries from `runner.py`. The existing draw
  response keeps its shape. Historic results remain available through the
  same bracket and audit interfaces.
- All 49 focused Django cases passed. The 304 library cases include one
  native opt-in skip. The frontend build and focused Chromium scenario passed.
  Coverage is 56 DONE, 34 PARTIAL and 1 TODO. The complete backlog is in
  project memory. Next is a scoped staff inbox for existing staff notices.

### 2026-12-06 — BIO-607 Add scoped staff notices inbox

- Started from `origin/main` at `78cfa2c` after PR #204 passed all four
  hosted checks and merged.
- `staff_notifications.py` reads committed dispute filings and creating
  Organizer decisions within current role and assignment scope. The
  React console links to the existing dispute and tournament views.
  The read-only feed uses the existing sources for staff notices.
- All 54 focused Django cases passed. The full PostgreSQL web suite
  passed 290 cases with one native opt-in skip. The frontend build and
  focused Chromium scenarios passed. Coverage is 56 DONE, 34 PARTIAL and
  1 TODO. The complete backlog is in project memory. Next is the private
  live board's numeric trap overlay and keyboard inspection.

### 2026-12-06 — BIO-710 Show traps on the private live board

- Started from `origin/main` at `4e0a1b9` after PR #205 passed all four
  hosted checks and merged.
- The trusted Java transport follows trap placement, removal and trigger
  events from the pinned engine. The numeric API projects bounded
  coordinates, team and type. The React board uses separate shapes for rat
  and cat traps and the keyboard inspector names the owning team.
- Both native transport cases passed, including the real-game comparison
  and fixture events emitted by the pinned engine writer. The full backend
  run passed 800 cases with 51 native opt-in skips. All four focused Django
  and four Chromium cases passed, including console accessibility checks.
  The frontend build passed. Coverage is 56 DONE, 34 PARTIAL and 1 TODO.
  The complete backlog is in project memory. Next is PostgreSQL
  append-only storage for legacy tournament audit history.

### 2026-12-06 — BIO-407 Preserve tournament audit in append-only PostgreSQL rows

- Started from `origin/main` at `d59016d` after PR #206 passed all four
  hosted checks and merged.
- Migration 0016 preserves the exact tournament audit order. The PostgreSQL
  adapter appends events in the same transaction as lifecycle records, and
  the readiness check verifies the table's history trigger. This preserves
  the existing scoped audit API and library snapshot format.
- All 53 focused Django cases passed, including imports, duplicate requests,
  rollback, trigger checks and permanent deletion. A disposable 0015 to 0016
  upgrade, dump/restore and rollback kept all original and new events. The
  backend suite passed 800 cases with 51 native opt-in skips. The real worker
  tournament passed against the migrated schema. Coverage is
  56 DONE, 34 PARTIAL and 1 TODO. The complete backlog is in project memory.
  Next is append-only storage for the remaining library audit lists.

### 2026-12-06 — BIO-407 Protect registration, submission and notification audit

- Started from `origin/main` at `e833731` after PR #207 passed all three
  hosted checks and merged.
- Migration 0017 moves the three audit lists into append-only PostgreSQL
  tables in their original order. The adapters preserve their existing
  snapshot shape and append audit entries in the same transaction as their
  state changes. Legacy JSON keeps escaped separators intact.
- All 44 focused Django cases, 605 PostgreSQL library cases and the real
  worker tournament passed. The library run had 25 opt-in skips. A
  disposable 0016 to 0017 upgrade and rollback kept old and new events
  and verified the escaped JSON values. Coverage is 56 DONE, 34 PARTIAL
  and 1 TODO. The complete backlog is in project memory. Next is explicit
  append-only storage for official series history.

### 2026-12-06 — BIO-407 Preserve official series history after purge

- Started from `origin/main` at `c02ec66` after PR #208 passed all three
  hosted checks and merged.
- Migration 0018 protects series history in its original sequence. Each
  event is written in the same transaction as the series update, and
  the match adapter restores the existing record format for its callers.
  Permanent purge keeps the journal and prevents reuse of recorded series IDs.
- All 91 focused Django cases passed. The disposable migration rehearsal
  preserved separate series histories, retained a newly written entry
  through rollback and refused a rollback after a series was purged.
  Coverage is 56 DONE, 34 PARTIAL and 1 TODO. The complete backlog is in
  project memory. Next is append-only match, queue and replay incident history.

### 2026-12-06 — BIO-407 Protect worker incident openings and resolutions

- Started from `origin/main` at `6dd8b2c` after PR #209 passed all three
  hosted checks and merged.
- Migration 0019 backfills the existing match, queue and replay incidents.
  The adapters record openings and resolutions in the operation's transaction.
  Admin audit reads the protected records and keeps the same scoped IDs.
- All 56 focused Django cases passed. A disposable upgrade, rollback and
  re-upgrade preserved five actions and rejected a rollback that would have
  discarded retained history. Coverage is 56 DONE, 34 PARTIAL and 1 TODO.
  The complete backlog is in project memory. Next is capturing submission file
  incidents in the protected audit.

### 2026-12-06 — BIO-407 Audit submission-file damage and close local audit work

- Started from `origin/main` at `0676b64` after PR #210 passed all three
  hosted checks and merged.
- Migration 0020 backfills older file incident records. The registry logs
  future damage in the incident transaction, retaining known submission,
  team and tournament IDs. Scoped Admin audit omits raw diagnostics and
  retains events after source purge.
- All 94 focused Django cases passed. A disposable upgrade kept both scoped
  and previously unscoped history and rejected a rollback that would remove
  those rows. BIO-407 is locally implemented. Coverage is 57 DONE, 33 PARTIAL
  and 1 TODO. The complete backlog is in project memory. Next is browser
  acceptance of account recovery from a pending registration.

### 2026-12-06 — BIO-702 Show when password recovery finishes signup

- Started from `origin/main` at `dc46c66` after PR #211 passed all three
  hosted checks and merged.
- The reset screen uses the existing verified-email response to tell a
  participant when a pending signup is complete. The mobile browser test
  drives invitation signup and recovery through the real API and operator
  fallback. It verifies the old link is invalid and sign-in reaches the
  tournament dashboard.
- All 38 focused Django cases and the focused Chromium scenario passed.
  The frontend build passed. BIO-702 is locally implemented. Coverage is
  57 DONE, 33 PARTIAL and 1 TODO. The complete backlog is in project memory.
  Next is private browser playback of recorded native replays.

### 2026-12-06 — BIO-705 Play private replays in the browser

- Started from `origin/main` at `449fa1d` after PR #212 passed both hosted
  checks and merged.
- The playback worker reads the authorized native file and sends numeric
  boards to the existing canvas and text inspector. It supports play,
  pause and direct round selection. The replay page rechecks access and
  removes playback when an archive or scope change takes effect.
- All 73 focused Django cases, both native transport cases and the focused
  Chromium scenarios passed. The 1,310-round native match matched its
  final live snapshot after seeking, and the frontend build passed.
  BIO-705 is locally implemented. Coverage is 57 DONE, 33 PARTIAL and
  1 TODO. The complete backlog is in project memory. Next is the
  90-day service journal retention template.

### 2026-12-06 — BIO-805 Apply the service journal retention policy

- Started from `origin/main` at `568b02c` after PR #213 passed all four
  hosted checks and merged.
- The worker, maintenance, email, alert and account-deletion templates use a
  dedicated persistent journal via a new drop-in. It sets a 90-day
  retention limit and one-day file rotation. The runbook and service
  guides cover inspection, installation and existing host logs.
- Systemd verified temporary copies of all five units and located the
  drop-in. Its vacuum removed a 100-day archived journal file and kept a
  10-day file in a temporary directory. All 27 service cases passed with
  native integration enabled. BIO-805 is locally implemented. Coverage is
  57 DONE, 33 PARTIAL and 1 TODO. Target-host adoption and provider drills
  remain open. The complete backlog is in project memory. Next is local
  pinned worker packaging feasibility under BIO-804.

### 2026-12-06 — BIO-804 Pin Gradle bootstrap for the worker runtime

- Started from `origin/main` at `c7c87bb` after PR #214 passed all three
  hosted checks and merged.
- Gradle 8.10 regenerated the POSIX and Windows launchers and the wrapper
  JAR. The wrapper properties now pin the binary distribution SHA-256.
  The scaffold provenance and coverage record the update.
- The generated JAR matched the official digest. A fresh cache booted
  Gradle 8.10 and a second cache rejected a mismatched archive. Both
  native live transport cases passed on CPython 3.15.2 and JDK 21.
  Coverage is 57 DONE, 33 PARTIAL and 1 TODO. The complete backlog is
  in project memory. Next is a local Linux worker image. A disposable
  Ubuntu 26.04 VM ran the sandbox mount probe with its standard controls.

### 2026-12-06 — BIO-804 Build a pinned local worker VM

- Started from `origin/main` at `5e53cc3` after PR #215 passed all three
  hosted checks and merged.
- The builder archives the selected source revision, verifies the pinned
  Ubuntu base and produces a standalone QCOW2 with a SHA-256 manifest
  and build log. The guest installs pinned Python and OS dependencies.
  The Java engine is provisioned separately from the official release.
- A wrong base digest was refused. The built disk passed the QCOW2 check
  and booted a disposable overlay. The official-JAR digest, map catalogue,
  Python and sandbox preflight all passed under the `bio` account.
  All 27 service cases passed in the guest with native integration enabled.
  Exact versions and the tested image digest are recorded in CN-203.
  Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. Target-host adoption
  remains open. The complete backlog is in project memory. Next is
  scripted usability and accessibility acceptance under BIO-708.

### 2026-12-06 — BIO-708 Keep inbox keyboard focus through updates

- Started from `origin/main` at `9a5a9d5` after PR #216 passed all three
  hosted checks and merged.
- Chromium reproduced focus moving to the document body when the
  participant paged the inbox. The participant and staff inboxes now
  keep paging controls mounted through the request. Participant refresh
  and email preference controls keep focus, and the loaded range is
  announced. A focused paging control remains in view as the list
  changes height.
- The 57 Chromium cases passed with focus retention, and both final
  focused cases passed with viewport and refresh assertions. The
  frontend build passed. Coverage remains 57 DONE, 33 PARTIAL and 1 TODO.
  The complete backlog is in project memory. Next is the scripted role
  walkthrough and copy review.

### 2026-12-06 — BIO-708 Record scripted role acceptance and review notice copy

- Started from `origin/main` at `ecba2ea` after PR #217 passed both
  hosted checks and merged.
- The test plan maps FLOW-01 through FLOW-08 to the developer and all three
  console roles. The flow and product guides reflect the implemented policy,
  and four notification templates use clearer state and action wording.
- All 103 notification cases, both focused Chromium cases and the native
  HTTP tournament with all PostgreSQL service stores passed. Orca 50.3
  spoke sign-in and scope errors, the tournament picker, the inbox pager,
  replay round updates, Admin approval and deletion controls in Chromium.
- BIO-708 is implemented locally. Coverage is 57 DONE, 33 PARTIAL and
  1 TODO. Formal accessibility acceptance remains open. The complete
  backlog is in project memory. Next is private live-view recovery
  acceptance under BIO-710.

### 2026-12-06 — BIO-710 Recheck private live access after a hidden tab

- Started from `origin/main` at `1ac3ffd` after PR #218 passed all four
  hosted checks and merged.
- The match room cancels its active request and drops the current board,
  match links and text snapshot as soon as the browser hides the tab.
  Returning starts a fresh scoped poll and shows a status while it loads.
- Three focused Chromium cases and the frontend build passed. The new
  regression reproduced the retained board before the fix and now
  verifies cancellation, denied access on return and authorized recovery.
  Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. The complete backlog
  is in project memory. Next is board facing indicators under BIO-710.

### 2026-12-06 — BIO-710 Show robot facing on private boards

- Started from `origin/main` at `339118b` after PR #219 passed both
  hosted checks and merged. All 58 Chromium cases also passed locally.
- The shared canvas uses the pinned engine's serialized direction to
  show which way each robot faces. The keyboard-readable table and tile
  inspector give the same direction as text.
- Both native transport cases and both focused Chromium cases passed.
  The mobile test checks the north-facing tick and text against the
  pinned engine mapping. The frontend build passed. Coverage remains
  57 DONE, 33 PARTIAL and 1 TODO. The complete backlog is in project
  memory. Next is live board motion and reduced-motion behavior.

### 2026-12-06 — BIO-710 Live board motion and reduced motion

- Started from `origin/main` at `efcbd2d` after PR #220 passed both
  hosted checks and merged.
- The live canvas animates a robot's single-tile move for 160 ms between
  consecutive rounds. Reduced motion, missing rounds and delayed or
  finished frames show exact positions. The animation is limited to the
  area of the largest map shipped with Battlecode 1.2.6.
- The frontend build passed. Chromium checks intermediate positions,
  reduced motion and skipped rounds, alongside the existing private
  reconnect and replay cases.
- BIO-710 is implemented locally. Coverage remains 57 DONE, 33 PARTIAL
  and 1 TODO. Production scale and reconnect evidence remain open. The
  complete backlog is in project memory. Next is local backup expiry
  under the approved 30-day policy (BIO-803).

### 2026-12-06 — BIO-803 Expire complete private backups

- Started from `origin/main` at `64b1af0` after PR #221 passed both
  hosted checks and merged. All 59 Chromium cases also passed locally.
- `backend.services.backup_retention` expires complete backups at 30 days
  from the manifest's last write, supports a dry run and finishes
  interrupted removals. The runbook coordinates capture, preflight and
  restore with the same local lock.
- Nine focused backup tests passed. A disposable PostgreSQL 18.7 rehearsal
  used the real dump, restore and preflight commands, checked eight storage
  targets and byte-identical private files, and reapplied a deletion from
  a subsequent protected record. The restored audit guard rejected a
  mutation.
- BIO-803 is implemented locally. Coverage remains 57 DONE, 33 PARTIAL
  and 1 TODO. Target-host scheduling and measurable recovery objectives
  remain open. The complete backlog is in project memory. Next is the
  pending team dispute email delivery under BIO-612.

### 2026-12-06 — BIO-612 Team dispute status inbox and email notices

- Started from `origin/main` at `5b667a9` after PR #222 passed all three
  hosted checks and merged. All 32 service integration cases passed locally.
- Migration `0021` records a pending notice alongside the immutable status
  event. After commit, publication checks the current verified team and its
  active linked accounts. The generic inbox and email use the existing
  preference and outbox. The command retries pending events with the same
  event key.
- All 42 Django feature tests, 103 notification tests and two focused
  Chromium cases passed. They cover duplicate requests, rollback,
  a lost acknowledgement, revoked scope and email opt-out. The native
  tournament with all eight PostgreSQL adapters verified the participant
  inbox notice after Organizer review.
- The browser checks the generic dispute notice and verifies inbox
  pagination and unread counts from the current fixture feed.
- BIO-612 is implemented locally. Coverage remains 57 DONE, 33 PARTIAL
  and 1 TODO. Production email delivery remains open. The complete backlog
  is in project memory. Next is abrupt native worker interruption and
  recovery (BIO-802).

### 2026-12-07 — BIO-802 Abrupt native worker loss and automatic restart

- Started from `origin/main` at `3eb4847` after PR #223 passed all four
  hosted checks and merged.
- Added the explicit Django rehearsal using all eight PostgreSQL stores,
  the pinned native engine and a temporary systemd service. It kills the
  fixture worker mid-game, checks engine cleanup and automatic restart,
  exercises both lease expiries, and checks the result and notices after
  redelivery.
- The native rehearsal and the existing PostgreSQL worker-loss regression
  passed in 87.735 seconds on CPython 3.15.2 and PostgreSQL 18.7. The
  rehearsal uses the worker template's supervision settings with a local
  user manager and advances lease deadlines in its disposable database.
- BIO-802 remains open for target-host outages and capacity. Coverage
  remains 57 DONE, 33 PARTIAL and 1 TODO. The complete backlog is in
  project memory. Next is removing Organizer assignment list truncation
  using the existing paged API (BIO-404).

### 2026-12-07 — BIO-404 Organizer directory and assignment paging

- Started from `origin/main` at `17cf31f` after PR #224 passed all three
  hosted checks and merged.
- The Admin screen loads every page of assignable Organizers and current
  grants through the shared paged API client. The existing table pager
  shows 50 grants at a time. A version mismatch between API pages requires
  refreshing the assignment list before a grant or revocation.
- The frontend build and three focused Chromium cases passed. The new
  case reproduced the 200-record ceiling and verifies that a real
  Organizer can be assigned and revoked beyond the first page.
- Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. The remaining BIO-404
  API and production scope is in project memory. Next is local analytics
  and archived CSV acceptance (BIO-711).

### 2026-12-07 — BIO-711 Archived analytics CSV acceptance

- Started from `origin/main` at `17cf31f` while PR #225 (BIO-404) was open.
  After #225 merged as `c79e9b1`, `origin/main` was merged into this branch;
  the CN-212 and CN-213 notes, memory and handoff entries were kept in order.
- Pinned the existing team CSV with disposable PostgreSQL tests: exact
  header and rows, response headers, byte-identical output after a confirmed
  archive for the assigned Organizer, team member and Admin, no export after
  assignment revocation, anonymous access or deletion, and escaping of every
  formula prefix plus a quoted multi-line name. The Chromium archive case
  compares the tied fixture's CSV and analytics JSON, with its coin flip.
- Both new Django cases and the full archive module passed, with the focused
  Chromium case and the frontend build, on CPython 3.15.2 and PostgreSQL
  18.7. The complete suite is left to the hosted checks. No product code changed.
- Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. The CSV still exports
  only the team table. Owner acceptance of analytics scope and production
  data and load evidence remain. The complete backlog is in project memory.

### 2026-12-08 — BIO-306 Renew the match lease during a game

- Started from `origin/main` at `7907592` (PR #226). The owner asked to keep
  working through the backlog and partial items, one PR each, merging after
  checks.
- The attempt lease is 120 s and renewed while the game runs, with the old
  2400 s kept as the ceiling for a stuck worker (CN-214). Recovery after a
  killed worker no longer waits up to 40 minutes.
- The 861 library tests, the PostgreSQL library suite, the match store cases
  and the native rehearsal passed locally. The rehearsal now edits no lease
  and recovered in 146 s.
- Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. Target-host recovery
  evidence remains. The complete backlog is in project memory.

### 2026-12-08 — BIO-405 Remove sign-ups that can no longer be verified

- Started from `origin/main` at `95c38df` after PR #227 passed all three
  hosted checks and merged.
- Added `expire_pending_accounts` with a dry run (CN-215). It anonymises only
  unverified participant accounts whose link has expired and whose claimed
  tournaments are past the point where an email can be confirmed.
- The 33 account and deletion cases passed on PostgreSQL 18.7.
- The rule is a default for the owner to review; nothing schedules the command.
  Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. The complete backlog is in
  project memory.

### 2026-12-08 — BIO-206 Keep provider error text out of stored records

- Started from `origin/main` at `95c38df`; PR #228 passed all three hosted
  checks and merged first.
- Failed Admin alerts now record only the exception type, and the alert and
  email passes reduce older stored text (CN-216).
- The 863 library tests passed. BIO-NFR-10 stays PARTIAL for deployed logs and
  worker artifacts. Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. The
  complete backlog is in project memory.

### 2026-12-08 — BIO-410 Sweep every readable response for private data

- Started from `origin/main` at `1e84119`; PR #229 passed all three hosted
  checks and merged first.
- Added a response sweep over every GET route for seven kinds of account and
  both teams (CN-217). It found no leak; a planted value was reported.
- The two new cases passed on PostgreSQL 18.7. SRD-064 stays PARTIAL for
  production storage, logs and review. Coverage remains 57 DONE, 33 PARTIAL
  and 1 TODO. The complete backlog is in project memory.

### 2026-12-08 — BIO-710 Say what changed between board snapshots

- Started from `origin/main` at `59fc535`; PR #230 passed all three hosted
  checks and merged first.
- The live and replay text views list what changed since the previous
  snapshot (CN-218). The comparison is a pure function with its own case.
- The frontend build and five board cases passed in local Chromium.
- A round-by-round event account and formal accessibility acceptance remain.
  Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. The complete backlog is in
  project memory.

### 2026-12-08 — BIO-405 Change a password while signed in

- Started from `origin/main` at `32a45ff`; PR #231 passed its hosted checks
  and merged first.
- Added the password change route and panel for every account and opened
  Account settings to staff for it (CN-219).
- The recovery, permission and privacy cases, the frontend build and all 61
  browser tests passed on CPython 3.15.2 and PostgreSQL 18.7.
- Forgotten staff passwords stay with the operator. Coverage remains 57 DONE,
  33 PARTIAL and 1 TODO. The complete backlog is in project memory.

### 2026-12-08 — BIO-708 Reflow the public headline without web fonts

- Started from `origin/main` at `7385172` after PR #232 passed its hosted
  checks and merged.
- An intermittent local accessibility failure was a real reflow defect with
  fallback fonts (CN-220). It now has a deterministic case.
- The new case and the landing and sign-in checks passed in local Chromium.
  Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. The complete backlog is in
  project memory.

### 2026-12-08 — BIO-406 Suspend and reactivate accounts

- Started from `origin/main` at `7385172`; PR #233 (BIO-708) passed its hosted
  checks and merged while this branch was open.
- Added Admin suspension and reactivation with session removal and the
  console controls (CN-221).
- The role, permission, privacy and audit cases, the frontend build and the
  full browser suite passed on CPython 3.15.2 and PostgreSQL 18.7.
- Staff account deletion remains. Coverage remains 57 DONE, 33 PARTIAL and
  1 TODO. The complete backlog is in project memory.

### 2026-12-08 — BIO-607 Resolve a tournament block when it clears

- Started from `origin/main` at `58b8729`; PR #234 passed all four hosted
  checks and merged first.
- A cleared `tournament_blocked` incident stayed open and silenced every later
  block of that tournament. Ticks now resolve it, and a new reason alerts
  again (CN-222).
- The 865 library tests and the PostgreSQL library suite passed. Closing
  replay and submission file incidents remains. Coverage remains 57 DONE,
  33 PARTIAL and 1 TODO. The complete backlog is in project memory.

### 2026-12-08 — BIO-607 / CN-223: close incidents that nothing else resolves

- Changed: `match_orchestrator/orchestrator.py` (`close_incident`), `webapp/operations.py`, `urls.py`, `audit.py`,
  `frontend/src/operations.tsx`, tests, browser fixture and docs.
- Checks: 865 library tests (51 skips), 62 focused web tests, 64 browser tests, frontend build.
- Decision to review: closing is limited to incidents with no other way out, and it repairs nothing.
- Open: submission file incidents are not listed in Operations and have no resolved state.

### 2026-12-08 — BIO-409 / CN-224: damaged submission files reach the Admin

- Changed: `submission_registry/registry.py` (`FileIncidents`, one open incident per version), `services/runner.py`,
  `webapp/operations.py`, `audit.py`, `frontend/src/operations.tsx`, tests and docs.
- Checks: 866 library tests (51 skips), PostgreSQL library suite (645), 85 focused web tests, frontend build.
- Behaviour to know: the first alerts pass after deploying sends any file incidents recorded earlier.

### 2026-12-08 — BIO-306 / CN-225: record the engine version per attempt

- Changed: `match_runner/launcher.py`, `match_orchestrator/orchestrator.py` (`SUMMARY_KEYS`), two tests, coverage.
- Checks: 867 library tests (51 skips), real-engine `RealReplay` test.
- Open: the engine seed stays null (engine limit); earlier attempts keep no engine version.

### 2026-12-08 — BIO-802 / CN-226: measure local single-host match capacity

- Changed: `match_runner/measure_resources.py` (`completed_matches_per_hour`, `concurrent_matches`), its new test,
  README sample table, coverage (BIO-NFR-11 now PARTIAL) and Jira table.
- Checks: 868 library tests (51 skips); 30 real sandboxed matches, all completed.
- Open: target hardware, representative bots/maps, queue overhead, multiple hosts.

### 2026-12-08 — BIO-805 / CN-227: status documents match the recorded decisions

- Changed: coverage table and its derived backlog, project memory backlog, Jira table.
- Documentation only; no tests run. No status or decision changed.

### 2026-12-08 — BIO-703 / CN-228: tournament overview address

- Changed: `frontend/src/main.tsx`, `browser.spec.ts`, `z-accessibility.spec.ts`, Jira table.
- Checks: frontend build; 65 browser tests passed in two full runs.
- Watch: the keyboard walk failed once on `admin /account/settings at 390px` (not reproduced in 5 repeats, a delayed
  list probe or 2 further full runs). If it recurs, keep the full log: it prints the fault list.

### 2026-12-08 — BIO-EPIC-08 / CN-229: security audit and hardening

- Changed: `match_runner/` (`sandbox.py`, `launcher.py`, hostile test bots), `webapp/` (`network.py` new,
  `settings.py`, `attempts.py`, `views.py`), `work_queue/jobs.py`, a worker limits drop-in,
  `frontend/vite.config.ts`, `.gitignore`, and eight documents in `docs/security/`.
- Found: 22 issues. Two Critical (bots read the worker environment; a losing bot could be awarded the match)
  and two High (host memory; a losing bot could void a match) are fixed and tested locally.
- Checks: see `docs/security/SECURITY_TEST_RESULTS.md`.
- Verdict: NO-GO for production until the manual actions and deployment checks are done.
- Open: SEC-022, the Low and Informational findings, M-01 to M-13, D-01 to D-06. The corrections made after the
  automated review were not reviewed again.
- Owner: review the behaviour changes listed in CN-229. If a worker ever ran real bots with real credentials,
  rotate them (M-01) and check past results (M-13).

### 2026-12-08 — BIO-406 / CN-230: staff authenticator and open audit findings

- Merged PR #242 on the owner's approval.
- Changed: `webapp/` (`second_factor.py`, `second_factor_api.py`, `attempts.py`, `views.py`, `deletion.py`,
  `delivery.py`, migration `0022`, `reset_second_factor`), `match_runner/` (thinking-time budget, hash-checked
  dependencies), `registration`, `frontend/` (authenticator screens, self-hosted fonts), docs.
- Owner decisions: staff authenticator approved; the 600 s thinking budget is interim and needs confirmation.
- Open: SEC-016, SEC-019, engine-crash part of SEC-022, firewall for SEC-004, manual actions. Verdict NO-GO.

### 2026-12-08 — BIO-501 / CN-231: registration form import and one-step registration

- Changed: `registration/spreadsheet.py` (new, `.xlsx`/`.csv` reader and import plan), `registration.reissue_codes`,
  `webapp/` (roster spreadsheet route, `accounts.py`, `settings.py`), `frontend/src/sheet-import.tsx` (new),
  tests, guides, API contract and coverage.
- Checks: web 351 (1 skipped); PostgreSQL library suite 658 (25 skipped); unit matrix 901 on each of four
  Pythons (61 skipped); integration 901; engine acceptance 1; browser 66 passed and 1 failed. The failure is the
  keyboard walk's "A. Download v1" on captain submissions at 390px, which also happens locally without this change.
- Decisions (owner): one form response per team; the organizer mails a downloaded sheet; the code proves the email.
- Risk: whoever holds a code and its address can register it, staff with the sheet included (see CN-231).
- Open: no email sender, no removal of withdrawn people, not yet tried with the event's own form.
- The owner merged PR #243 (BIO-406); `main` was then merged into this branch. On the merged code: web 362
  (1 skipped), PostgreSQL library suite 658, matrix 902 on each Python, integration 902 and engine acceptance 1 all
  passed. The browser suite was left to CI because the owner's app was using its ports.
- Also: personal run scripts are on the `dev` branch only. Never merge `dev` into `main`.

### 2026-12-08 — BIO-EPIC-08 / CN-232: security and SEO phase plan

- Changed: `docs/SECURITY_AND_SEO_PLAN.md` (new), Jira breakdown, project plan, change notice, project memory.
- Checks: documents only; no tests run.
- Owner decisions: keep HTTP methods; deeper audit with independent verification; index public pages only.
- Noted for the audit: authenticator secrets are stored unencrypted in the database.
- The owner merged BIO-501 (PR #244). Next: BIO-809, after the owner agrees to its agent budget.

### 2026-12-08 — BIO-813 / CN-233: CI/CD pipeline and merging into `dev`

- Owner's new workflow: branch from `dev`, pull request into `dev`, merge it; `main` only on their instruction.
- Changed: `.github/workflows/` (`dev` added, new `security.yml` and `delivery.yml`, full integration on every
  pull request into `main`), new `backend/ci/`, `docs/CI_CD.md`, CN-233 and status documents.
- Checks: 17 pipeline tests, secret scan over tree and history, OSV check of 9 pins, `npm audit` (0 findings).
- Open: branch protection; no deployment target; Java and build-tool advisories are not scanned.

### 2026-12-08 — BIO-712 / CN-234: semantic page structure

- Started from `origin/dev`. Changed: `frontend/src/` (`main.tsx`, `operations.tsx`, `participant.tsx`,
  `style.css`) and both browser specs.
- Checks: frontend build; 69 browser tests passed on disposable local services; landing and sign-in
  screenshots pixel-identical at 1280 and 390 px.
- Owner workflow: pull requests now target and merge into `dev`. Hosted checks do not run for `dev` until
  BIO-813 is pushed (the `gh` token lacks the `workflow` scope).

### 2026-12-08 — BIO-713 / CN-235: search engine optimisation

- Changed: `frontend/` (`landing.tsx`, `page-head.ts`, `prerender.tsx`, `prerender.mjs`, `public/`, `main.tsx`,
  `index.html`, `style.css`, `package.json`), a browser test and the frontend README.
- Checks: build with and without `BIO_SITE_URL`; built page loaded with and without scripting with no console or
  policy errors; 70 browser tests passed on disposable local services.
- Open: preview image, event structured data, domain, Lighthouse run, server rule for `app.html`.

### 2026-12-10 — CN-241: leftover branches merged into dev

- Six branches with commits not in `dev` merged (three no-op stacked PRs, BIO-804 browser CI on PostgreSQL, BIO-606 replay directory sync with one resolved conflict, the PR 44-54 reconciliation branch recorded with `ours`). All local branches pushed. Orchestrator tests: 186 pass.

### 2026-12-10 — BIO-809 / CN-240: audit extension (ZAP, deferred units, checklists)

- Owner approved 30 more agent calls; 70 used in total. Deferred units hunted (no new High from them), engine mode added to the
  sandbox, SEC-035 settled on the real engine and raised to High, API Top 10 (2023), Top 10 (2025) and the injection list run.
- OWASP ZAP baseline (podman image `ghcr.io/zaproxy/zaproxy:stable`) against a disposable local stack: 0 failures.
- Result: 21 records, SEC-023 to SEC-043 (2 High, 5 Medium, 10 Low, 1 informational, 3 leads). Page: `docs/security/SECOND_AUDIT.md`.
- Not done: browser, Excel, deployed site, active ZAP scan; SEC-043 has no verifier; SEC-040 to SEC-042 no final-record check.
- Next: BIO-810, SEC-023 and SEC-035 first, each fix with a test that fails without it.

### 2026-12-08 — BIO-812 / CN-236: URL and response exposure rules

- Changed: `backend/webapp/` (`tests_exposure.py`, `settings.py`), `frontend/index.html`, `frontend/prerender.mjs`.
- Found and fixed: `OPTIONS` described every view; no referrer policy on the website.
- Checks: 13 new tests; web 375 (1 skipped); PostgreSQL library suite 658 (25 skipped); 70 browser tests; build.

### 2026-12-09 — BIO-811 / CN-237: local environment file

- Changed: `.env.example`, `backend/services/env_file.py` and its tests, `manage.py`, `wsgi.py`, `runner.py`,
  `run_tests.py`, a sandbox assertion and two READMEs.
- Checks: unit matrix 911 on each of four Pythons (62 skipped); 37 sandbox tests with real engine games; web 375
  (1 skipped); PostgreSQL library suite 667 (25 skipped); a fresh clone ran from `.env` alone.
- Open: the CI secret and advisory scans wait for BIO-813.

### 2026-12-09 — BIO-713 / CN-238: Lighthouse run

- Documentation only. Lighthouse 13.7.0, installed outside the project at the owner's request.
- Built landing page, served locally: SEO, accessibility and best practices 100; performance 96 mobile, 100 desktop.
- This machine's `node` could not start (`libsimdjson.so.37` missing after a system update); a copy of the library
  from the package cache was used through `LD_LIBRARY_PATH`. A full system upgrade should fix it.

### 2026-12-09 — BIO-809 / CN-239: second security audit

- Standard profile, 40 agent calls used (the owner's cap). Output is outside the repository (public repo, unfixed
  issues); `docs/security/SECOND_AUDIT.md` has identifiers, severity and area only.
- Result: 1 High, 5 Medium, 5 Low confirmed (SEC-023 to SEC-033), 2 leads (SEC-034, SEC-035); ASVS 5.0 level 2: 103
  pass, 51 fail, 76 not applicable, 23 owner. Secret scan and `npm audit` clean.
- Partial coverage: 8 units deferred; no ZAP run; no real engine, browser or spreadsheet application in the sandbox.
- Next: BIO-810, highest severity first, each fix with a test that fails without it.

### 2026-12-17 — BIO-814 / CN-242: multi-agent harness

- Added: `.harness/` (orchestrator, SQLite job queue, worker and merge daemon, prompts, schemas, `verify.sh`,
  isolated stack and live probe), `CLAUDE.md` and `.agent/rules/harness.md` links, `opencode.json`,
  `.worktreeinclude`, `frontend/tests/fixtures/runtime-sensor.ts`. Changed: `frontend/vite.config.ts` reads
  `BIO_WEB_API_URL` (listed in `.env.example`); the `.env` example test also scans the Vite config.
- Flow: one worktree and `feat/<ID>` branch per ticket from `origin/dev`; plan, code, cross-model review, blind live
  audit; the merge daemon rebases, writes the status documents, pushes, opens a pull request into `dev`, waits for
  GitHub checks, then squash-merges (`auto_merge` in `harness.yaml`). Never touches `main`.
- Checks: harness tests 19 OK; concurrency self-test PASS (no double claim, no lock overlap, `local_qwen` peak 1);
  end-to-end runs against a local bare remote with stand-in agents and `gh` (merge, review and CI loop-backs,
  rebase, stop at a green PR); `verify.sh --stage web,build,e2e` with Brave as the browser: web 375 (1 skipped),
  PostgreSQL library suite 669 (26 skipped), build, 70 browser tests, exit 0. One earlier browser run failed a
  canvas pixel test by 1 to 2 colour values; Brave alters canvas reads, the next run passed.
- Not run: `preflight`, `unit` and `engine` stages (no JDK on this machine); real agent CLIs (`agy` and `claude` not
  installed, KVMem server down).
- Open, found here, not part of this ticket: `static` fails on new public advisories for Django 6.1.3 (the pinned
  version); the last `dev` CI run (CN-241 merge) failed `z-accessibility.spec.ts` "every console route can be walked
  with the keyboard", which passes locally.

### 2026-12-17 — BIO-815 / CN-243: Django 6.1.4

- Changed: `backend/webapp/requirements.lock.txt` (`django==6.1.4` with PyPI hashes), `backend/webapp/README.md`.
- Why: seven published Django 6.1.3 advisories failed the CI advisory scan on `dev`; all are fixed in 6.1.4.
- Checks: advisory scan passes (four accepted RestrictedPython advisories remain); static; web 375 (1 skipped);
  PostgreSQL library suite 669 (26 skipped); build; browser 69 of 70 with Brave (the canvas pixel test fails under
  Brave's canvas noise, as it did on 6.1.3). Engine stages not run (no JDK).

### 2026-12-17 — BIO-816 / CN-244: tournament approval browser test race

- Changed: `frontend/tests/browser.spec.ts` waits for "The Admin is reviewing this version." after resubmitting,
  before the Admin refreshes the approval queue.
- Why: the PostgreSQL browser job on PR #256 timed out there; a re-run passed. The previous wait matched text
  already on screen.
- Checks: browser 69 of 70 with Brave (this test passes; the canvas pixel test fails under Brave); static passes.
- Open: the keyboard-walk accessibility test failed once on `dev` CI (2026-12-10).

### 2026-12-29 — BIO-817 / CN-245: agent harness removed

- Owner decision. Removed `.harness/` and its configuration, worktrees and local queue; `CLAUDE.md` is now an
  ordinary file with the project rules. The changelog entry of BIO-814 is dropped because nothing was released.
- Next: BIO-810, SEC-023 and SEC-035 first. The owner has no copy of the private audit report, so each finding is
  worked out again from the code.

### 2026-12-29 — BIO-810 / CN-246: SEC-023 and SEC-035 fixed

- Changed: `backend/match_runner/` (`sandbox.py`, `launcher.py`, tests, six hostile bots), security and technical documents.
- Checks: Python 3.15.2 with the real engine: 443 tests pass, none skipped (`run_tests.py --integration` on the match
  runner, orchestrator, submission check, submission registry and live view); the 17 new tests pass. Other backend unit
  tests pass. On the old code four of the six hostile bots give a wrong result. The late-close bot gives the same
  result on both versions, so it only guards against a later change. The frozen start-up bot was not replayed on the old
  code; its unit test fails there. Not run locally: Python 3.12 to 3.14, web and browser tests.
- Host note: Gradle 8.10 cannot run on this machine's Java 27; the engine runs used a temporary JDK 21.
- Open: SEC-024 to SEC-034 and SEC-036 to SEC-043. SEC-026 needs an owner decision.

### 2026-12-29 — BIO-810 / CN-247: SEC-024, SEC-025 and SEC-037 fixed

- Changed: new `backend/bot_validator/bounded.py`; validator, bundle, registry, trial, draw flow, scheduler, the upload
  and draw endpoints, **Manage rounds**, their tests, and the security, user, admin and API documents.
- Checks (Python 3.15.2, throwaway PostgreSQL): `run_tests.py --integration` on the validator, bundle, check, registry,
  flow, tournament and queue packages: 308 tests pass; 2 need the engine package and pass in `backend/.venvs/py3.15`.
  The same 308 on Python 3.14 pass, 10 skipped (no real engine there). All 463 web tests and the PostgreSQL library
  suite pass. Browser suite with Chromium: 70 of 71 passed; the operations test expected no second dead job in the
  fixture, was adjusted, and passes.
- On the old rule the real `slow_py` trial gives no verdict; it is now rejected as too slow.
- Merged before this: PR #263 (CN-246).
- Open: SEC-026 (owner decision), SEC-027 to SEC-034, SEC-036, SEC-038 to SEC-043. SEC-027 and SEC-028 are next.

### 2026-12-29 — BIO-810 / CN-248: SEC-027 and SEC-028 fixed

- Changed: `backend/registration/spreadsheet.py`, `backend/webapp/attempts.py`, `views.py`, their tests and documents.
- Checks: the new tests fail without the fixes. With them, on Python 3.15.2 and a throwaway PostgreSQL: all
  465 web tests, the PostgreSQL library suite, 970 unit tests (69 skipped: they need the real engine, which this change
  does not touch) and all 71 browser tests pass.
- Open: SEC-026 (owner decision), SEC-029 to SEC-034, SEC-036, SEC-038 to SEC-043.
