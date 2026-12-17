# Battle It Out — agent rules

One file for every agent (Claude Code, Codex, Antigravity, OpenCode). `CLAUDE.md`, `AGENTS.md` and
`.agent/rules/harness.md` link here. Two kinds of session read it:

- **Interactive sessions** (a person is talking to you): follow `handoff.md` §2 and the
  "Interactive work" section below.
- **Harness roles** (started by `.harness/orchestrator.py`; your prompt names your role): follow
  "Harness roles" below. Your prompt overrides anything here only where it is stricter.

## Project in brief

INNOFEST Battle It Out: a Battlecode-style competition. Participants upload Python bots that play
in the existing Battlecode 2026 engine (never a replacement engine). Django/DRF + PostgreSQL
(`backend/webapp/`), React + TypeScript + Vite (`frontend/`), standard-library execution packages
under `backend/` (`match_runner`, `match_orchestrator`, `work_queue`, `registration`, ...).
Product context: `PRODUCT.md`. Visual direction: `DESIGN.md`. There is no `backend/package.json`:
the backend is Python.

## Boot sequence (every session)

1. `python3 .harness/orchestrator.py state summary` — the live queue, locks and workers.
2. Read only the documents your role needs (the harness passes them to you; interactive sessions:
   the latest entries at the bottom of `handoff.md` and the top of `docs/PROJECT_MEMORY.md`).
   Never bulk-load `docs/`: `handoff.md` alone is about 80k tokens.
3. Work only inside your ticket's worktree, `.worktrees/<TICKET_ID>`, on its branch. Never work in
   the primary checkout and never on `dev` or `main` directly.

## Hard rules (all sessions)

- **Branches:** task branches come from `origin/dev`; pull requests target `dev`. `main` changes
  only on the owner's explicit instruction. Never merge `dev` into `main`.
- **No co-author or generated-by lines** in commits, pushes or pull requests. Hisham Ahmed is the
  only contributor.
- **Evidence only.** Never claim compatibility, isolation, limits or reliability without a test
  that ran. Report the exact command and result.
- **Do not invent decisions.** `[DECIDE]` items, owner decisions, providers, hosting, limits and
  legal questions belong to the owner. Ask (interactive) or stop (harness).
- **Do not weaken checks.** No skipped or `.only` tests, no `eslint-disable`, `@ts-ignore`,
  `# noqa`, `# type: ignore`, no `TODO`/`FIXME` placeholders, no lowered assertions, no deleted
  tests, no edits to CI workflows to get green.
- **No mocks in end-to-end tests** of our own API, database or engine. Browser tests run against
  the real Django + PostgreSQL stack seeded by `frontend/tests/seed_fixture.py`. New browser specs
  use `frontend/tests/fixtures/runtime-sensor.ts`.
- **Secrets:** never commit `.env` or credentials. A new `BIO_` setting must be listed in
  `.env.example`. The repository is public: never write exploit details of an unfixed
  vulnerability into it (identifiers, severity and area only).
- **Engine:** real matches run one at a time (fixed port 27185). Use
  `backend/match_runner/launcher.py`, never the stock `run.py` or the Gradle Python launch.
  Preserve `backend/battlecode26-scaffold/matches/*.bc26`.

## Harness roles

- **Locked files.** Before editing, check `state summary`: never modify a path locked by another
  ticket. Change only the paths in your ticket's `file_scope`; the harness rejects any diff outside
  it.
- **Status documents are the merge gate's.** Never edit `CHANGELOG.md`, `handoff.md`,
  `docs/PROJECT_MEMORY.md`, `docs/JIRA_BREAKDOWN.md`, `docs/REQUIREMENTS_COVERAGE.md` or
  `docs/CHANGE_NOTICES.md`. Put their content in your structured result; the merge gate writes
  them on the ticket branch, one ticket at a time, so they never conflict.
- **Never edit** `.harness/`, `.github/workflows/`, `AGENTS.md`, `CLAUDE.md`, `.env`,
  `run-dev.sh`, `run-dev.ps1`.
- **Do not commit, push or open pull requests.** The harness commits after its checks pass and the
  merge daemon delivers.
- **Manual actions.** If the work needs anything in `docs/security/MANUAL_ACTIONS.md` (credential
  rotation, firewall, host setup, human security test, HTTPS front end), an owner decision, a
  provider, hosting, real credentials or a person outside the project: stop and return
  `"status": "BLOCKED_MANUAL_ACTION"` with `manual_action` naming exactly what a person must do.
  Never work around it, fake it, or stub it.
- **One stateless session per stage.** You get everything you need in your prompt. Do not rely on
  memory of earlier attempts; on a retry, the defects you must fix are in the prompt.
- **Finish with exactly one JSON object** matching your role's schema. Nothing after it.

## Interactive work

Follow `handoff.md` §2: Jira-named branch from `origin/dev`, PR into `dev`, merge after green
checks; at the end append the handoff task log, add the change notice, update the changelog,
project memory and coverage in the same PR, and report Jira ID, files, tests run, risks and
decisions. To hand a ticket to the harness instead, see `.harness/README.md`.

## Verification

`.harness/verify.sh` mirrors CI: static checks, worker preflight, backend unit and engine tests,
builds, an isolated live stack on random ports, and the Playwright suite. Run it in your worktree;
exit 0 is required. `verify.sh --help` lists the stages.
