# Agent harness

A vendor-neutral, self-draining multi-agent pipeline for Battle It Out (BIO-814, CN-242). It reads
the open tickets of `docs/JIRA_BREAKDOWN.md`, lets several agent CLIs (Claude Code, Antigravity,
the local KVMem/Qwen model through OpenCode, optionally Codex) pick work from one shared queue, and
delivers each ticket as a pull request into `dev` that merges only after every GitHub Actions
check passes.

```
docs/JIRA_BREAKDOWN.md ──sync──▶ state.db (SQLite WAL, shared by every process)
                                     │  claim (BEGIN IMMEDIATE, leases, file locks)
   ┌─────────────────────────────────┼──────────────────────────────────────┐
   ▼                                 ▼                                      ▼
NEEDS_PLAN ─▶ NEEDS_CODE ─▶ NEEDS_REVIEW ─▶ NEEDS_AUDIT ─▶ NEEDS_PR_AND_CI ─▶ MERGED
 planner      coder           reviewer        blind live      merge daemon
 read-only    worktree +      other model     auditor on      rebase, docs, push,
              validators +    than coder,     random-port     PR into dev, Actions,
              verify.sh       quotes checked  stack           squash merge
                  ▲               │               │                 │
                  └───────────────┴── defects ────┴── red CI ───────┘
                       (fresh coder session; breakers hand the ticket to a person)
```

## Commands

```bash
python3 .harness/orchestrator.py init                    # state.db, BOARD.yaml, symlinks
python3 .harness/orchestrator.py state summary           # 20-line snapshot (agents run this at boot)
python3 .harness/orchestrator.py run --profile multi_hybrid --dry-run   # routing preview, changes nothing

# Several agents at once (each line can run in its own terminal)
python3 .harness/orchestrator.py worker --backend antigravity --poll 10
python3 .harness/orchestrator.py worker --backend claude --poll 10
python3 .harness/orchestrator.py worker --backend local_qwen --poll 10
python3 .harness/orchestrator.py merge-daemon --poll 5
# ...or all of them in one process until the queue is drained
python3 .harness/orchestrator.py autopilot --backends antigravity,claude,local_qwen
# ...or a tmux dashboard with one pane per agent, the merge daemon and a live queue table
.harness/start-squad.sh

# One agent alone: it takes every stage, each in a fresh session
python3 .harness/orchestrator.py autopilot --backends local_qwen --solo
.harness/start-squad.sh --solo claude

# Simulation: real queue, claims, locks and breakers; fake agents; no git, verify.sh or GitHub
python3 .harness/orchestrator.py selftest-concurrency    # separate processes, checks for double claims
.harness/start-squad.sh --dry-run

# Manual control
python3 .harness/orchestrator.py state show BIO-810
python3 .harness/orchestrator.py state set-stage BIO-404 NEEDS_PLAN --reason "owner: start without BIO-401"
python3 .harness/orchestrator.py state lock BIO-810 backend/webapp/views.py
python3 .harness/orchestrator.py state unlock BIO-810
python3 .harness/tests/run.py                            # harness tests
```

PyYAML is the only dependency. Without it, the scripts re-run themselves under `uv` with PyYAML.

## How tickets enter the queue

`sync` (run by every worker on each poll) parses every `BIO-NNN` row of `docs/JIRA_BREAKDOWN.md`:

- "State today" starting with Implemented / Complete / Done / Delivered → `DONE`.
- "Needs" naming the owner, a reviewer, a provider, hosting, a domain, a budget, approval or sign-off,
  or a pilot / go-live / deployment task → `BLOCKED_NEEDS_HUMAN` with the reason.
- Everything else → `NEEDS_PLAN`. `BIO-NNN` keys and ranges ("BIO-801 to BIO-805") in "Needs" become
  dependencies; a ticket waits until they are `MERGED` or `DONE`.

New rows are added as they appear; a ticket that a worker has touched is never reset. Tickets that
nothing has touched follow the document and `harness.yaml` again. Use `queue.include`,
`queue.exclude` and `queue.overrides` in `harness.yaml` to steer (priority, file scope, area,
dependencies, migration flag, stage). With today's backlog only BIO-810 is ready: the rest are done,
wait for a person, or depend on BIO-401 (owner decisions on hosting and providers).

## What each stage guarantees

| Stage | Who | Checked by code before the ticket moves on |
|---|---|---|
| Plan | planner, read-only | Output matches `plan.schema.json`: exact files (the ticket's file lock), contract checks, 5+ edge cases, numbered ACs, AC → test matrix |
| Code | coder for the area (backend, engine, frontend) in `.worktrees/<ID>` on `feat/<ID>` | Diff only inside the file scope, no status documents or `.harness/` or workflows, no shortcut patterns (skips, `eslint-disable`, `TODO`, ...), not identical to the last attempt, `verify.sh` exit 0; then the harness commits |
| Review | a different backend from the coder (unless solo) | Each finding's quote must appear verbatim in that file's diff, or it is dropped; blocker/major sends the ticket back |
| Live audit | blind auditor: ACs, product docs and URLs only | Boots an isolated stack (own PostgreSQL, API, website, random ports), drives it through `tools/live_probe.mjs`; blocker/major defects with repro steps and screenshots send it back |
| Delivery | merge daemon, one ticket at a time | Rebase on `origin/dev` (conflict → back to coder), `verify.sh` again if dev moved, status documents written from the handoff, push, PR into `dev`, `gh pr checks --watch`; red → failed job logs to a fresh coder; green → squash merge, branch and worktree removed |

Circuit breakers (`harness.yaml`): 3 coder retries, 2 live-audit cycles, 2 identical diffs, $4.00 per
ticket (Claude reports its cost; the others report none). A tripped breaker, a
`BLOCKED_MANUAL_ACTION` answer or a missing person moves the ticket to `BLOCKED_NEEDS_HUMAN`, writes
diagnostics to `.harness/handoffs/<ID>.md`, releases its locks, and the workers continue with the
rest of the queue.

## Concurrency rules

- One SQLite database in WAL mode; every claim and transition runs in `BEGIN IMMEDIATE`.
- Finish in-flight work first: audit, then review, then code, then plan.
- A coder claim takes the ticket's file locks atomically; overlapping paths (directory prefixes
  included) wait. Tickets that need a Django migration hold a shared migration lock: one at a time.
- Each backend has `max_concurrent` slots, enforced in the database and by process locks
  (`local_qwen`: 1, so one KVMem job at a time across every process).
- Leases last 300 s and are renewed every 60 s while a stage runs; a crashed worker's job returns to
  the pool and the expiry is logged.
- Real Battlecode games use a fixed port (27185): `verify.sh` takes a host-wide lock for them.

## Status documents

Agents never edit `CHANGELOG.md`, `handoff.md`, `docs/PROJECT_MEMORY.md`, `docs/JIRA_BREAKDOWN.md`,
`docs/REQUIREMENTS_COVERAGE.md` or `docs/CHANGE_NOTICES.md`. The coder writes their content in its
structured result; the merge daemon allocates the next `CN-NNN`, writes the entries in the
repository's formats on the ticket branch, and commits them just before pushing. If the ticket goes
back to a coder, that commit is dropped and redone later, so change-notice numbers never collide.

## Branches and GitHub

Branch `feat/<TICKET_ID>` from the latest `origin/dev` (`repo.branch_template`); PR into `dev`;
squash merge with the subject "`<TICKET_ID> <title> (#PR)`" and no co-author lines. The harness
refuses to target `main`. `merge-daemon` and `autopilot` first check `gh auth status` and that
`origin/dev` exists. GitHub does not enforce checks on `dev` (no branch protection), so the daemon
merges only when `gh pr checks` reports every check green; a PR with no checks after
`ci_no_checks_grace_minutes` goes to a person. Set `repo.auto_merge: false` to stop at a green PR.
The primary checkout is fast-forwarded only when it is on `dev` and clean.

## Prerequisites before the first live ticket

- `./run-dev.sh setup` (or `.harness/verify.sh --bootstrap`): JDK 21+, the Python 3.15 match
  environment, `backend/.venvs/web`, `frontend/node_modules`, a Playwright browser (or
  `BIO_BROWSER_PATH`), PostgreSQL 15+ binaries (`initdb`, `pg_ctl`), bubblewrap.
- `.harness/verify.sh` passes in the primary checkout.
- Agent CLIs on `PATH` and signed in: `claude`, `agy` (`omarchy-install-ai-cli-agy`), `opencode`
  with the KVMem server up (`qwen-code --kvmem`; health `http://127.0.0.1:18200/v1/models`).
  A worker stops loudly if its CLI is missing or not signed in.
- `gh auth status` succeeds. Workflow files cannot be changed by the harness (the token lacks the
  `workflow` scope and the path is forbidden).

## Files

| Path | Purpose |
|---|---|
| `AGENTS.md` | Rules for every agent; `CLAUDE.md`, root `AGENTS.md` (ignored, created by `init`) and `.agent/rules/harness.md` link here |
| `harness.yaml` | Branches, backends, roles, profiles, context slices, breakers, queue rules |
| `orchestrator.py` | CLI |
| `harnesslib/` | `db` (state and claims), `board` (backlog parser), `backends` (CLI adapters), `worktree`, `validators`, `stages`, `merge` (delivery), `docsync`, `sim` (dry run), `runner` (loops) |
| `prompts/`, `schemas/` | Role prompts and the JSON each role must return |
| `verify.sh` | Full-product gate mirroring CI, isolated per worktree |
| `tools/stack.sh` | Disposable PostgreSQL + API + website on random ports |
| `tools/live_probe.mjs` | Browser driver for the blind auditor |
| `start-squad.sh` | tmux dashboard |
| `tests/` | Harness tests |

Runtime state (ignored): `memory/state.db`, `memory/dryrun.db`, `BOARD.yaml`, `handoffs/<ID>.*`,
`artifacts/` (verify logs, audit screenshots), `logs/`, and `.worktrees/` at the repository root.
