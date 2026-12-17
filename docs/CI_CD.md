# CI/CD pipeline

**Audience:** the project owner and contributors.\
**Change notice:** CN-233.

## 1. Flow

```
task branch  ──PR──▶  dev  ──promotion PR, on the owner's instruction──▶  main
                       │                                                  │
                   candidate package                               release package
```

1. Cut a branch from `origin/dev`: `BIO-NNN-description`.
2. Open a pull request with base `dev`. Check the base before merging.
3. Merge it into `dev` after every check that ran has passed.
4. `main` changes only when the owner asks for a promotion.

## 2. Checks

| Workflow | Runs for `dev` and `main` | Does |
|---|---|---|
| Backend unit matrix | changes under `backend/` or the workflows | Unit tests on every locked CPython patch |
| Web and browser tests | changes under `backend/` or `frontend/` | Django tests, library suite on PostgreSQL, Playwright |
| Battlecode engine smoke test | changes under `backend/` | Real engine replays, native worker, a whole tournament over the API |
| Frontend build | changes under `frontend/` | Type check and production build |
| Secret and advisory scan | every change; weekly on the default branch | See §3 |
| Delivery | every change | See §4 |
| Full Battlecode engine integration | every pull request into `main`; on demand | The whole integration suite on each Python family |

A change that touches only documents runs the scan and the delivery
packaging.

The full integration suite can be started on any branch:
`gh workflow run engine-integration.yml --ref dev`.

## 3. Secret and advisory scan

- `python3 -m backend.ci.secret_scan --history` fails on a private key, a
  recognised service token, a password inside a connection address or a
  committed `.env` file, in the tree or in any earlier commit. It cannot
  recognise a plain password stored in a variable. A real secret that reached
  Git must be revoked: deleting the line leaves it in history.
- `python3 -m backend.ci.advisories` asks osv.dev about the pinned Python
  packages. It fails on any advisory that `backend/ci/accepted_advisories.json`
  does not list, on an expired entry and when osv.dev cannot be asked.
- `npm audit` covers the frontend lock file.

Not covered: Java libraries that the engine downloads, the build tools of the
worker image and the pinned GitHub actions.

## 4. Delivery

The Delivery workflow builds the website and packages the commit with it.
Pushes to `dev` store a **candidate** and pushes to `main` a **release**, each
with a manifest holding the commit and the archive's SHA-256, for 90 days
(`Actions` → the run → `Artifacts`). Pull requests build the package without
storing it. The build refuses source maps. Once a domain is chosen, set the
repository variable `BIO_SITE_URL` so the website gets its canonical address
and sitemap.

**Nothing is deployed.** No host, domain or secret store has been chosen, so
there is no target to deploy to. A deployment step belongs to BIO-804 and
should deploy the stored release, not rebuild it.

## 5. Promotion

Only on the owner's instruction. `dev` also carries the owner's local run
scripts, which must never reach `main`, so a promotion goes through a release
branch without them. The Delivery workflow fails a pull request into `main`
that still has them.

```bash
git fetch origin
git switch -c BIO-EPIC-08-promote-dev origin/dev
git rm run-dev.sh run-dev.ps1 .gitattributes
git commit -m "BIO-EPIC-08 Leave dev-only run scripts out of main"
git push -u origin HEAD
gh pr create --base main
```

After that pull request is merged, bring `main` back into `dev`. The merge
would also remove the scripts from `dev`, so restore them in the same step:

```bash
git switch dev && git pull
before=$(git rev-parse HEAD)
git merge --no-commit --no-ff origin/main
git checkout "$before" -- run-dev.sh run-dev.ps1 .gitattributes
git commit -m "BIO-EPIC-08 Merge main into dev, keeping the run scripts"
git push
```

## 6. Not set up

- Branch protection on `dev` and `main`. The checks run, but GitHub does not
  force them to pass before a merge. Required checks also need an answer for the
  path filters above.
- Deployment, environments and their secrets (BIO-804).

## Agent harness (BIO-814, CN-242)

`.harness/` follows this same flow automatically: a branch per ticket from `origin/dev`, its
checks locally (`.harness/verify.sh`), a pull request into `dev`, and a squash merge only after
`gh pr checks` reports every check green. It never targets `main`. See `.harness/README.md`.

