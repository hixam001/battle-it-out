# Security test results

Run on 2026-12-08, on one Linux x86_64 development machine, against the working tree of
`BIO-EPIC-08-security-audit-hardening`. Dummy data only. Nothing was run against a deployed system.

## Final code

| Check | Result |
|---|---|
| `run_tests.py --integration` (Python 3.15, real engine matches) | 889 passed |
| `run_tests.py --matrix` (unit tests, Python 3.12 to 3.15) | 889 run on each, no failures, 61 skipped |
| Web tests against a disposable PostgreSQL 18.7 | 343 run, no failures, 1 skipped (322 run before the web changes) |
| Library suite on the PostgreSQL adapters | 646 run, no failures, 25 skipped |
| `makemigrations --check` | no changes |
| `check --deploy` | two warnings, W005 and W021 (HSTS subdomains and preload, see M-05) |
| `npm run build` | passed |

## CI on the pull request

Pull request #242: frontend build, backend unit matrix, engine smoke test, and web and browser tests
all passed.

## Browser tests

Run before the last backend corrections; the frontend has not changed since.

| Run | Result |
|---|---|
| Against the development server | 64 passed, 1 failed |
| Against the built site with its content security policy | 60 passed, 6 failed |

- The one development-server failure (`focus covered or off screen: A. Download v1`, participant
  submissions at 390px) also happens on untouched `main` on this machine, and does not happen in CI.
  It is not caused by this change and is not fixed.
- On the built site, five more fail because the accessibility checker injects an inline script, which
  the new policy blocks. A temporary probe visited public and signed-in pages, saw no policy
  violation and confirmed an injected script was blocked. The probe was not kept.

## Do the tests detect the defects?

- With the fixes removed, four of the five hostile-match tests failed. The fifth, the memory test, was
  then strengthened and shown to fail without the outside measurement.
- The environment leak test was split so that it fails without the clean runner environment, both
  with and without a cgroup scope.
- Not every web regression test was run against the unfixed code.

## Dependencies and secrets

| Check | Result |
|---|---|
| `npm audit` | 0 known vulnerabilities in 80 packages |
| OSV query, 72 Python and build pins | RestrictedPython 8.1 and build-tool advisories (SEC-016, D-01) |
| Secret pattern search, tree and 578 commits | no committed secret found; no dedicated scanner was used |

## Unverified

- Everything under "Manual checks on the target host" in the test plan.
- The firewall that SEC-004 needs.
- The worker memory drop-in under real load (its syntax was checked with `systemd-analyze verify`).
- A second review of the corrections made after the automated review.
- A human penetration test.

## CN-230 changes (branch `BIO-406-staff-second-factor`)

| Check | Result |
|---|---|
| `run_tests.py --integration` | 890 run; one test still expected the old team key wording. Corrected, and it passes as a unit test; the integration run was not repeated |
| `run_tests.py --matrix` (3.12 to 3.15) | 890 run on each, no failures, 62 skipped |
| Web tests on PostgreSQL | 354 run, no failures, 1 skipped |
| Library suite on the PostgreSQL adapters | 646 run, no failures, 25 skipped |
| Browser tests | 65 passed; the same local keyboard-walk failure as above |
| Slow-bot match with the thinking budget switched off | the new test fails, as it should |
| Hash-checked install of both lock files into empty environments | passed |

The forced set-up screen was checked once with a temporary browser test with the requirement on.
