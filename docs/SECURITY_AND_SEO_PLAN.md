# Security and SEO phase plan

**Date:** 2026-12-08\
**Change notice:** CN-232\
**Audience:** the project owner and contributors who carry out this phase.\
**Status (2026-12-09):** BIO-712, BIO-713, BIO-811 and BIO-812 are implemented
as far as local work goes (see the [task list](JIRA_BREAKDOWN.md)). The owner
approved a standard-profile budget of at most 40 agent calls for BIO-809, which
is done (CN-239, CN-240: 70 calls after a 30-call extension, ZAP baseline and all checklists run). BIO-810 is next.

## 1. Goal

Test the whole platform against named security checklists and fix what fails,
keep secrets in an ignored environment file, keep sensitive data out of URLs,
and make the public website readable to search engines.

This phase cannot prove that no vulnerability exists. It records what was
tested, how, and the result. An independent human review (BIO-801) is still
needed before launch.

## 2. Starting point

| Area | Today |
|---|---|
| Audit | One source audit with fixes (CN-229, CN-230, `docs/security/`). Verdict NO-GO |
| Not yet audited | Staff authenticator (BIO-406), form import and one-step registration (BIO-501, CN-231), the corrections made after the first audit's own review |
| URLs | Paths carry record IDs; query strings carry paging and filters. No password, invitation code or email. Account link tokens sit after `#`, which browsers do not send |
| Environment | `.gitignore` already ignores `.env` and `.env.*`. There is no `.env.example` and nothing loads a `.env` file |
| CI | No dependency advisory or secret scanning step |
| SEO | A language attribute, one description and one title for every page. No `robots.txt`, sitemap, favicon or social preview tags. The landing page is rendered by JavaScript |

## 3. Owner decisions (2026-12-08)

1. **Keep normal HTTP methods.** Requests are not all converted to POST. The
   method hides nothing: every request is visible in the browser's developer
   tools. Protection comes from server-side checks. Converting would also remove
   the safe/unsafe method distinction that CSRF protection relies on, break
   health probes and require rewriting the client, API contract and tests.
2. **Deeper audit.** Separate agents search for flaws and others independently
   verify each finding.
3. **Only public pages are indexed.** Sign-in, account and signed-in pages are
   not.

## 4. Order

Each task has its own branch from `dev` and its own pull request into `dev`
(CN-233). `main` changes only when the owner asks.

| Order | Key | Task | Needs |
|---|---|---|---|
| 1 | BIO-809 | Second security audit | Agent budget approved |
| 2 | BIO-810 | Fix the findings | BIO-809 |
| 3 | BIO-811 | Environment file and secret handling | BIO-810 |
| 4 | BIO-812 | URL and API exposure rules | BIO-810 |
| 5 | BIO-712 | Semantic page structure | — |
| 6 | BIO-713 | Search engine optimisation | BIO-712; a domain name for the last items |

A Blocker or Critical finding is fixed as soon as it is confirmed, ahead of
this order. BIO-712 and BIO-713 do not depend on the security tasks and can
move earlier if the event date requires it.

## 5. BIO-809: second security audit

**Method.** The repository's `security-audit` skill in full mode. Before agents
start, report how many are planned and get the owner's agreement, because of
cost. Test only a local copy with made-up accounts and data. Source inspection
is read-only; code under test runs in a sandbox without network.

**Checklists.** Every item gets pass, fail or not applicable, with evidence:

- OWASP ASVS 5.0, Level 2 (the detailed list).
- OWASP API Security Top 10 (2023).
- OWASP Top 10 (2025):

| Category | Existing control to test | Known weak point |
|---|---|---|
| A01 Broken access control | Role-by-route matrix (CN-143), private data sweep (CN-217) | New routes since the first audit |
| A02 Security misconfiguration | HTTPS redirect, HSTS, CSP, secure cookies outside debug | No real deployment to check |
| A03 Supply chain | Hash-checked Python packages, locked npm, pinned actions | No automatic advisory scan (SEC-016) |
| A04 Cryptographic failures | Django password hashing; invitation codes stored hashed | **Authenticator secrets are stored unencrypted** in the database |
| A05 Injection | Parameterised queries, no raw HTML in the client, spreadsheet escaping | See the list below |
| A06 Insecure design | `THREAT_MODEL.md` | A code alone registers its address (CN-231, accepted) |
| A07 Authentication failures | Attempt limits, staff second factor, session expiry | Participants have no second factor |
| A08 Integrity failures | Bot hashes pinned per match, engine digest check | — |
| A09 Logging and alerting | Append-only audit records, redacted logs | No real alert channel |
| A10 Exceptional conditions | One error envelope; checks refuse when unsure | Failure paths of new code |

**Injection tests.** SQL; operating system command; stored, reflected and DOM
script injection; spreadsheet formula; XML entities in the sheet import; file
path and ZIP traversal; ZIP and XML expansion bombs; header and line-break
injection; log forging; email header injection; wrong JSON types and extra
fields.

**Tools.** An advisory query for every pinned package, a secret scanner over the
tree and Git history, and an OWASP ZAP baseline scan of the local site. The
scanners are not installed today; getting them is part of this task.

**Done when** `docs/security/` holds the checklist results and the findings,
each with evidence and a severity, and anything not tested is named as such.

## 6. BIO-810: fix the findings

- Highest severity first. Each fix has a test that fails without it.
- Also settle the items still open: SEC-016 (advisory scanning), SEC-019 (bots
  see host paths), and the rest of SEC-022. The engine-crash case stays as the
  owner decided (CN-154) unless that changes.
- SEC-004 needs a firewall rule on the server and waits for hosting.

**Done when** no Blocker or Critical finding is open and every other finding is
fixed or has a recorded owner decision.

## 7. BIO-811: environment file and secrets

- `.env.example` in Git lists every variable, with no secret values.
- `.env` at the repository root stays ignored. One small loader, without a new
  dependency, fills only variables that are not already set. Servers keep using
  their protected environment file.
- The loader refuses a `.env` that other users of the machine can read.
- A hostile test bot proves that it cannot read `.env`. The sandbox mounts only
  the interpreter, the runner folder and that team's bot today.
- CI scans for committed secrets and for package advisories (done early in
  BIO-813, CN-233).

**Done when** a fresh clone runs from `.env` alone and CI fails on a planted
secret.

## 8. BIO-812: URL and API exposure

Each rule gets an automated test:

1. No password, invitation code, token, email, personal name or secret in a
   path or query string. Account links keep their token after `#`.
2. `GET` and `HEAD` never change data. Audit entries that record a read are the
   exception.
3. A resource that is missing and one that is not yours give the same answer.
4. A route accepts only the methods it needs.
5. No browsable API, schema or documentation endpoint. The production build has
   no source maps. Errors carry no internal details.
6. Pages send no full address to other sites (`Referrer-Policy`).
7. IDs that can be guessed, such as team keys made from team names, never grant
   access by being known.

**Done when** these tests run in CI and pass.

## 9. BIO-712: semantic page structure

- One `main` and one `h1` per page; `header`, `nav` and `footer` landmarks.
- Lists and tables for lists and tabular data; links for moving between pages,
  buttons for actions; every field labelled.
- Replace a `div` only where an element with a meaning fits. Styling wrappers
  stay.

**Done when** the accessibility specs pass and a test checks the landmarks and
heading of every route. The look of the site does not change.

## 10. BIO-713: search engine optimisation

Indexable today: the landing page (`/`). Everything else, including sign-in,
registration and password pages, is `noindex`.

- A title for every page and a description for the public one.
- Favicon, Open Graph and social card tags with a preview image.
- `robots.txt` blocks `/api/`. Private pages are marked `noindex` instead of
  being listed there, which would publish their paths.
- The landing page is pre-built into HTML so it reads without JavaScript. Other
  routes use a separate `noindex` shell; the server rule for that belongs to
  deployment (BIO-804).
- Structured data for the event, using confirmed facts only.
- `sitemap.xml` and canonical addresses from a site address setting. They are
  left out while it is unset.

**Done when** the built landing page contains its text without JavaScript, a
local Lighthouse SEO run is recorded and the tests pass.

## 11. Waiting on the owner

| Needed | Blocks |
|---|---|
| Agreement to the audit's agent budget | BIO-809 start |
| Domain name | Sitemap, canonical and social preview addresses |
| Event date and place, preview image and favicon artwork | Structured data and previews |
| Server choice | HTTPS, headers, firewall, DNS and the page-routing rule |
