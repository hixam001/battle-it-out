# Battle It Out — agent rules

INNOFEST Battle It Out: a Battlecode-style competition. Participants upload Python bots that play
in the existing Battlecode 2026 engine (never a replacement engine). Django/DRF + PostgreSQL
(`backend/webapp/`), React + TypeScript + Vite (`frontend/`), standard-library execution packages
under `backend/` (`match_runner`, `match_orchestrator`, `work_queue`, `registration`, ...).
Product context: `PRODUCT.md`. Visual direction: `DESIGN.md`. There is no `backend/package.json`:
the backend is Python.

## Start of a session

Read the latest entries at the bottom of `handoff.md` and the top of `docs/PROJECT_MEMORY.md`.
Never bulk-load `docs/`: `handoff.md` alone is about 80k tokens.

## Hard rules

- **Branches:** task branches come from `origin/dev`; pull requests target `dev`. Never commit to
  `dev` or `main` directly. `main` changes only on the owner's explicit instruction. Never merge
  `dev` into `main`.
- **No co-author or generated-by lines** in commits, pushes or pull requests. Hisham Ahmed is the
  only contributor.
- **Evidence only.** Never claim compatibility, isolation, limits or reliability without a test
  that ran. Report the exact command and result.
- **Do not invent decisions.** `[DECIDE]` items, owner decisions, providers, hosting, limits and
  legal questions belong to the owner. Ask.
- **Do not weaken checks.** No skipped or `.only` tests, no `eslint-disable`, `@ts-ignore`,
  `# noqa`, `# type: ignore`, no `TODO`/`FIXME` placeholders, no lowered assertions, no deleted
  tests, no edits to CI workflows to get green.
- **No mocks in end-to-end tests** of our own API, database or engine. Browser tests run against
  the real Django + PostgreSQL stack seeded by `frontend/tests/seed_fixture.py`.
- **Secrets:** never commit `.env` or credentials. A new `BIO_` setting must be listed in
  `.env.example`. The repository is public: never write exploit details of an unfixed
  vulnerability into it (identifiers, severity and area only).
- **Engine:** real matches run one at a time (fixed port 27185). Use
  `backend/match_runner/launcher.py`, never the stock `run.py` or the Gradle Python launch.
  Preserve `backend/battlecode26-scaffold/matches/*.bc26`.

## Workflow

Follow `handoff.md` §2: Jira-named branch from `origin/dev`, PR into `dev`, merge after green
checks. At the end append the handoff task log, add the change notice, update the changelog,
project memory and coverage in the same PR, and report Jira ID, files, tests run, risks and
decisions. `docs/CI_CD.md` lists the checks that run on a pull request.
