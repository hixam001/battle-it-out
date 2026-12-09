# Django feature platform (CN-028)

The owner activated BIO-REQ-19–23 on 2026-11-26 and selected Django/DRF,
PostgreSQL and React/TypeScript. The first language expansion is **flat Python
modules plus curated dependencies**; other languages follow engine compatibility
work. Live viewing remains private to signed-in tournament members, assigned
Organizers and Admins. Hosting, email and object storage are still undecided.

This app adds real HTTP endpoints and PostgreSQL records around the existing
execution libraries. Existing tournament/registration/submission/match stores
remain JSON; this is not the full BIO-403 database migration or every core API.

The React app in [frontend](../../frontend/README.md) supplies the public landing
page, private match room, analytics, bot uploads, disputes and an Admin operations
reader. No production deployment is included.

## Install and run

Run commands from the repository root. Provision PostgreSQL and the existing
engine/worker prerequisites first; never put private state under the frontend.

```bash
uv venv --python backend/.venvs/py3.15/bin/python backend/.venvs/web
uv pip install --python backend/.venvs/web/bin/python -r backend/webapp/requirements.lock.txt
```

For development, copy [`.env.example`](../../.env.example) to `.env` at the
repository root, run `chmod 600 .env` and fill it in. `manage.py` (except
`test`), the WSGI application and the service runner read it; variables already
set win, only `BIO_` names are accepted, and a file other users can read is
refused. `BIO_ENV_FILE` names another file, or none when empty. Bots cannot see
the file; keep the repository outside `/usr`, which their sandbox mounts.
Servers should keep a protected environment file of their service manager.

Supply `BIO_WEB_SECRET_KEY` from a protected environment/secret mechanism
(a private random value), `BIO_PGDATABASE`, `BIO_PGUSER`, `BIO_PGPASSWORD`,
`BIO_PGHOST`, `BIO_PGPORT`, and `BIO_DATA_DIR`. All application and service
processes must use the **same** private `BIO_DATA_DIR`/service `data_dir`.
For local HTTP only, set `BIO_WEB_DEBUG=1`; production defaults use secure session
and CSRF cookies. Configure `BIO_WEB_HOSTS` and `BIO_WEB_ORIGINS` for the actual
origin. No deployment topology, TLS or reverse-proxy policy is implied.

Outside debug mode (CN-229) the signing key needs 32 characters or more, the API
redirects HTTP to HTTPS (health and readiness are exempt) and sends HSTS and a
`default-src 'none'` content security policy. Optional settings:

| Variable | Use |
|---|---|
| `BIO_WEB_TRUSTED_PROXIES` | Comma-separated proxy addresses or networks. Required behind a TLS proxy: only these may supply `X-Forwarded-For` and `X-Forwarded-Proto`, and the proxy must overwrite both |
| `BIO_WEB_SSL_REDIRECT` | `0` stops the HTTPS redirect, for a host where something else enforces HTTPS |
| `BIO_WEB_HSTS_SECONDS` | HSTS lifetime, default 3600 |
| `BIO_PGSSLMODE` | libpq `sslmode` for Django's connection; the `BIO_*_DSN` strings need their own |

Admin and Organizer accounts must set up an authenticator app at their next
sign-in and then give its code each time; their sessions end after 12 hours.
`BIO_WEB_STAFF_SECOND_FACTOR=0` removes the requirement (it is already off with
`BIO_WEB_DEBUG=1`; set `1` to try it locally). `manage.py reset_second_factor
<username>` removes a lost authenticator. See CN-230.

Requests above 2 MiB get 413. A team gets 20 uploads, and a user 20 dispute
actions, in 15 minutes (interim). See [manual actions](../../docs/security/MANUAL_ACTIONS.md).

Set `BIO_SOURCE_URL` to the address where users can get the **source of the
deployed version** (AGPL-3.0 section 13). The public page and the console then
show a “Source code” link (CN-171). It must be an `http` or `https` address
without credentials; anything else stops the web process at start. Unset shows
no link. The platform does not check that the address serves that version.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py migrate
backend/.venvs/web/bin/python backend/webapp/manage.py createsuperuser
backend/.venvs/web/bin/python backend/webapp/manage.py runserver 127.0.0.1:8000
```

Run the [service worker/maintenance](../services/README.md) separately and the
[frontend](../../frontend/README.md) on port 5173. Development Vite proxies `/api`
to Django on loopback; a deployed build needs an equivalent same-origin route.
Do not deploy Django's development server. A launch-grade server configuration
and production provider/image/deployment work remain open.

## Accounts and scope

Native Django password hashing and session authentication are the reversible
initial implementation. Session reads and login issue CSRF tokens; login,
logout and authenticated mutations enforce CSRF. Login failure limits are
PostgreSQL-backed. The interim limit is ten failed attempts per source or
account in 15 minutes. Successful sign-ins leave the failure counts intact.

Invitation codes can also be handed to a sender (CN-151). Set
`BIO_INVITATION_SENDER` to the dotted path of a function accepting `email`,
`tournament_id`, `code` and `expires_at`, raising on failure. It runs inside the
request once per code, so it should queue. Staff still see each code once.

### Participant registration (BIO-405 / CN-141)

A participant registers with the tournament ID, official email, invitation
code and a new password. The account name is the lower-case email. The code was
sent only to that email, so the account is active at once (CN-231).

Set `BIO_WEB_EMAIL_VERIFICATION=1` to keep new accounts inactive until the
verification token and that password are submitted. The rest of this section
applies then. Participants awaiting verification can request a new link from
`/resend-verification` using just their official address. The new link still
requires the registration password. Requests have the same per-address and
per-source limits as password reset, counted independently (CN-184).

No email provider is chosen. Set `BIO_VERIFICATION_SENDER` to the dotted path
of a function that queues `email`, `token` and `expires_in` (seconds) promptly
and raises on failure. The link is `/verify-email#token=<token>`. Without the
sender, or after a failed send, an operator can print a
link and deliver it to that official address only:

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py verification_link participant@example.org --reason 'Delivered by the Organizer'
```

A sign-up that was never verified is removed once nothing can activate it:
its last link is more than 48 hours old and none of its claimed tournaments is
still before its draw (CN-215). `expire_pending_accounts` anonymises such
accounts and records `pending_account_expired`; the official roster is kept.
`--dry-run` only counts them. Nothing schedules the command yet.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py expire_pending_accounts --dry-run
```

The link is a secret. The command records an audit event without the token.
The limiter counts the address the web process sees, so a reverse proxy needs
a trusted client-address configuration before launch.

### Password reset (BIO-508 / CN-172)

A roster-linked participant asks for a link with their official email and sets a
new password with it. A link works once, for one hour, and a new password ends
every session of that account. For a claim still awaiting verification the link
also verifies the email. Admin and Organizer accounts are not covered; an
operator recovers them.

Set `BIO_PASSWORD_RESET_SENDER` to the dotted path of a function accepting
`email`, `token` and `expires_in`. It runs inside the request only for a real
account, so it should queue the message and return, or response times can reveal
which addresses have accounts. The link to send is
`/reset-password#token=<token>`. Without a sender, an operator prints one and
delivers it to the official address only:

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py password_reset_link participant@example.org --reason 'Requested through the Organizer'
```

Requests are limited to 3 per address and 10 per source in 15 minutes.

Create ordinary Django accounts through trusted operator administration (for
example the Django shell with `create_user` and an interactively supplied
password). Public APIs cannot set roles, roster links or assignments. Then:

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py provision_access username --roster-user-id EXISTING_VERIFIED_ROSTER_ID --reason 'Official roster account link'
backend/.venvs/web/bin/python backend/webapp/manage.py provision_access staff-user --organizer-tournament TOURNAMENT_ID --reason 'Tournament assignment'
backend/.venvs/web/bin/python backend/webapp/manage.py provision_access staff-user --organizer-tournament TOURNAMENT_ID --revoke --reason 'Assignment ended'
```

A participant's account email must match the verified official roster identity.
Every request derives participant teams/captaincy from the current registration
store, or Organizer scope from active PostgreSQL assignments. No creator bypass
is used by this API. Django superusers have Admin scope; ordinary `is_staff`
does not grant tournament access. Each account holds one role (CN-154). The
command locks the account and records an audit event with the scope change.
Admins list accounts and replace a role over the API and on **Accounts and
roles** (CN-157/161) and manage assignments (CN-140). Removing the Organizer role revokes that account's
assignments, and the API refuses to remove the last active Admin. Operator
commands and database edits are outside that safeguard.

## Account deletion (BIO-608 / CN-146)

Participants request deletion in Account settings. Run the processor on a
schedule you control, with the same environment and data directory as the web
process:

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py process_account_deletions
```

It prints counts of executed, queued, skipped and failed requests. A captain
with no successor leaves the team without one (CN-155). It exits non-zero if a
request failed; the next run repeats it safely. No schedule is installed.
Reviewable systemd [service](battle-it-out-account-deletions.service) and
[timer](battle-it-out-account-deletions.timer) templates are provided. The
service uses the [project journal retention settings](../../docs/OPERATIONS_RUNBOOK.md#match-validation-trial-and-service-log-retention).
After a restore, `reapply_account_deletion USER_ID --reason …` queues a deletion the
snapshot had lost (CN-149).

## Permanent tournament deletion (BIO-609 / CN-158)

There is no undo. The web process needs write access to the shared data
directory. If a deletion is interrupted or reports `pending`, finish it with:

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py finish_tournament_deletions
```

It prints counts of removed, pending and failed tournaments and exits non-zero
on a failure.

## Implemented routes

Canonical paths use a trailing slash, except the CSV export.

| Method | `/api/v1` path | Behavior |
|---|---|---|
| GET/HEAD | `/health/` | Public process liveness only; no database, account, legacy-store or engine access |
| GET/HEAD | `/ready/` | Public PostgreSQL connectivity, model-table visibility and append-only history trigger check |
| GET | `/auth/session/` | Current user or null and masked CSRF token; private/no-store |
| POST | `/auth/login/`, `/auth/logout/` | CSRF-protected session lifecycle |
| POST | `/auth/register/` | Public, CSRF: claim a roster entry with email and code and create a pending account |
| POST | `/auth/verify-email/` | Public, CSRF: verification token and password activate the account |
| GET | `/me/` | Signed-in account's effective role, verified team memberships, current Organizer assignments, and applicable notice preferences |
| GET | `/notifications/` | Linked recipient's bounded feed, unread/tournament filters and counts |
| GET | `/organizer/approval-notices/` | Recent review history for the creating Organizer with a current assignment |
| GET/POST | `/tournaments/{id}/organizer-assignments/` | Admin or assigned Organizer lists; Admin grants with confirmation, revision, reason and idempotency key |
| DELETE | `/tournaments/{id}/organizer-assignments/{assignment_id}/` | Admin revokes and keeps the history record |
| PATCH | `/notifications/{id}/` | Recipient-only read/unread setter; same-team notices remain private |
| GET/PATCH | `/me/notification-preferences/` | Shared worker email preference; dashboard always enabled |
| POST | `/tournaments/{id}/announcements/` | Current staff publish to the verified roster with session CSRF and an idempotency key |
| GET/POST | `/tournaments/` | Scoped list and staff draft creation with an idempotency key |
| GET/PATCH | `/tournaments/{id}/` | Scoped detail and version-checked staff settings edit |
| POST | `/tournaments/{id}/submit-for-approval/`, `/approve/`, `/reject/`, `/open-registration/` | Current scope and a version check, with approval confirmation or rejection reason |
| POST | `/tournaments/{id}/archive/` | Admin/assigned Organizer, exact JSON `{"confirm":true}` and CSRF; completed/archived only, purge status in response |
| POST | `/tournaments/{id}/extend-deadline/`, `/tournaments/{id}/emergency-override/` | Current Admin only, CSRF, confirmation, reason and idempotency key; returns affected account count and notice status |
| GET | `/tournaments/{id}/roster/`, `/tournaments/{id}/roster/report/` | Admin/assigned Organizer only, official roster and exclusion report |
| POST | `/tournaments/{id}/roster/import/` | Staff-only bounded CSV or JSON, session CSRF and idempotency key |
| POST | `/tournaments/{id}/roster/spreadsheet/` | Current staff preview or import a form response sheet and receive new invitation codes; only an Admin replaces codes |
| PATCH | `/tournaments/{id}/roster/{entry_id}/` | Current staff, exact roster entry version and registration lock |
| GET/POST | `/tournaments/{id}/invitation-codes/` | Current staff list metadata or issue initial codes for selected roster entries |
| POST | `/tournaments/{id}/invitation-codes/{code_id}/revoke/`, `/replace/` | Admin only with session CSRF, confirmation and reason |
| GET | `/users/`, `/users/{id}/`, `/roles/` | Admin-only account summaries and the fixed role list |
| PUT | `/users/{id}/roles/` | Admin replaces the single role with revision, reason, confirmation and idempotency key |
| PUT | `/users/{id}/status/` | Admin suspends or reactivates an account, same safeguards (CN-221) |
| GET | `/admin/organizers/` | Admin-only list of active Organizer accounts for assignment |
| GET/POST/DELETE | `/me/deletion-request/` | Participant: show, request and cancel account deletion |
| POST | `/me/password/` | Signed-in account: replace its own password with the current one (CN-219) |
| GET | `/tournaments/{id}/deletion-preview/` | Admin: counts and blockers before a permanent deletion |
| DELETE | `/tournaments/{id}/` | Admin, confirmation and reason: permanently delete operational data and keep audit |
| GET | `/dependencies/` | Public curated dependency names, versions and hashes |
| GET | `/tournaments/{id}/live/` | Authoritative match metadata and allowlisted numeric latest boards; authorization on every poll; archived returns 410 |
| GET | `/matches/{match_id}/replay/` | Current-scope `.bc26` attachment from the private replay vault; hidden/missing 404, archived 410, unavailable 503 |
| GET | `/matches/{match_id}/replay-status/` | Official game scope, replay availability from the vault index and current tournament state |
| GET | `/matches/{match_id}/logs/` | Official game's verified structured attempt log, redacted by current team or staff scope |
| GET | `/tournaments/{id}/analytics/` | Team win rates/byes, series decisions, failures, maps, version results, round progress and median/p95 attempt time |
| GET | `/tournaments/{id}/bracket/` | Current-scope recorded bracket, with `null` before draw, game IDs and progression |
| GET/PUT | `/tournaments/{id}/map-pool/` | Staff list and optimistic selection of a stored map pool |
| POST | `/tournaments/{id}/bracket/generate/` | Staff confirmed draw after the deadline; uses `BIO_ENGINE_JAR` for native map verification |
| POST | `/tournaments/{id}/rounds/{round_number}/start/` | Staff confirmed and idempotent start through the shared worker queue |
| GET | `/matches/{match_id}/` | Current-scope game and enclosing series result, including pinned version IDs and stored coin flip |
| GET | `/tournaments/{id}/analytics.csv` | Authorized team CSV with formula escaping; still available, byte-identical, after archive |
| GET | `/tournaments/{id}/teams/{team}/` | Team member/assigned Organizer/Admin profile with verified slots and captain, private/no-store |
| DELETE | `/tournaments/{id}/teams/{team}/` | Admin/assigned Organizer, archived tournament, confirmation and reason: hide the team from its members |
| POST | `/tournaments/{id}/teams/{team}/restore/` | Admin only, confirmation and reason |
| GET/POST | `/tournaments/{id}/teams/{team}/submissions/` | Team-private history with game references; one multipart bot.py or bounded flat ZIP, current captain and stored deadline, idempotent queued validation |
| GET | `/tournaments/{id}/submissions/{version}/validation/` | Current validation status and ordered check details for a visible version |
| GET | `/tournaments/{id}/submissions/{version}/download/` | Streams verified source or an exported ZIP after scope checks. Staff reads are audited. Private/no-store. |
| GET/POST | `/tournaments/{id}/disputes/` | Team-private dispute list/create tied to a real match |
| GET/POST | `/tournaments/{id}/disputes/{uuid}/` | Team/staff comments and review transitions with optimistic revision |
| GET | `/tournaments/{id}/dispute-notices/` | Up to three recent filings for staff or own-team review updates for participants |
| GET | `/staff/notifications/` | Paged read-only dispute filings and Organizer approval decisions under current staff scope |
| GET | `/admin/operations/` | Admin-only counts, safe incident metadata, dead jobs, recent feature audit events and unfinished account deletion requests |
| POST | `/admin/operations/matches/{id}/resume/` | Admin confirms a paused game incident and queues its round for another attempt |
| POST | `/admin/operations/jobs/{id}/revive/` | Admin confirms a dead job incident and returns the same job to the queue |
| POST | `/admin/operations/incidents/{id}/close/` | Admin closes an incident that nothing else resolves, with a reason |
| GET | `/tournaments/{id}/audit-logs/` | Current tournament scope, role-specific redacted audit, bounded pages |
| GET | `/admin/audit-logs/` | Admin-only audit with bounded pages and optional tournament filter, including deleted tournament history |

Analytics never changes results. Engine coin-flip picks count as tied games;
series coin flips count separately. Byes do not inflate played games or wins.
Missing runtime samples remain absent rather than invented zeroes. Attempt p95
uses the nearest rank; median uses the ordinary sample median. Version IDs are
match metadata; source bytes, host paths, provider errors and claim tokens are
not part of analytics, live boards or the operations reader.

The match-log endpoint reads the worker's private `out/matches` path under
the shared data directory. Web and worker processes need access to the same
verified attempt files. The response is JSON and contains only the current
role's allowed event fields. Archive removes replays while allowing
authorized access to retained log history.

## Submission upload (BIO-504 / CN-040)

POST requires one `file` in multipart form data, a session CSRF token and
`Idempotency-Key`. A supported upload creates a version and returns `201`.
Static failures return `422` with an actionable message. A rejected
single-file version that reaches the static check remains in history with its
findings and never enters the queue. Invalid ZIPs and wrong filenames are
refused before storage. Size or ZIP member ceilings return `413` under the
interim limits. An Admin deadline extension is reflected on the next upload.
See the [HTTP contract](../../docs/API_CONTRACT.md#5-bot-submissions----bio-epic-05)
for response details.

## Admin deadline changes (BIO-602 / CN-041)

Extension takes an ISO 8601 timestamp with timezone and the deadline type
`registration` or `submission`. Emergency override changes a locked name,
description or map pool on a published tournament and records the reason.
Both require `confirm:true`, session CSRF, a reason and an `Idempotency-Key`.
They store audit, participant count and a pending notice alongside the change.
The Admin response reports `published` or `pending`. Maintenance retries the
same notice if the notification store or receipt write was interrupted.
Published dashboard notices follow the shared recipient and email rules.
See the [API contract](../../docs/API_CONTRACT.md#post-tournamentsidextend-deadline).

## Recipient notifications (BIO-607 / CN-030)

These routes require the explicit operator-created participant roster link.
Legacy inbox recipients are roster IDs; Django numeric account IDs are never
used as a fallback. Unlinked accounts and staff return `403`; staff recipient
provisioning remains open. A staff role never grants another person's inbox.
The link is read again each request. Personal historical notices do not require
current tournament access.

The feed accepts only `limit` (1–200, default 50), `offset` (0–2147483647,
default 0), `unread_only` (`true`/`false`) and `tournament_id`. It returns
`items`, `total` and `unread`, newest first with ID as the timestamp tie-break.
Counts precede paging; `unread` precedes the unread-only filter. Invalid,
unknown or repeated query parameters return `400`. This interim offset adapter
follows the library; concurrent inserts may shift pages and global pagination
is still undecided.

PATCH takes exactly `{"read":true|false}` or `{"email_enabled":true|false}`
on the respective route, with actual JSON booleans and session CSRF. Read-state
retries preserve the timestamp; preference retries add no duplicate audit.
Missing/foreign notification IDs receive the same `404`. Preferences and reads
use the same private `notifications.json` as service workers. Turning email off
keeps dashboard notices and skips queued email when delivery runs. GET
preferences returns `email_enabled` and always-true `dashboard_enabled`.
Delivery errors and provider fields stay private. The existing inbox shows
announcements, deadline changes and emergency overrides. Real providers and
the PostgreSQL migration of notification state remain open.

Match-result notices include `result_match_id` when the recipient's verified
team still has access to the official series. The dashboard and inbox link
to its last recorded game, including after replay archive. The ordinary
notice text stays readable in the personal inbox after access ends.

Admins and assigned Organizers can publish an announcement with JSON
`headline` and `message` fields and an `Idempotency-Key`. The route targets
verified roster accounts of a published, unarchived tournament and returns
the counts of dashboard notices and queued emails. The announcement text
appears in the recipients' inboxes, while the staff audit records the author,
event ID and counts. See the
[announcement contract](../../docs/API_CONTRACT.md#post-tournamentsidannouncements).

## Dispute workflow

Registered members may open a dispute only for a match involving their team;
their team and assigned staff can read it. Staff review states are:

```text
open -> reviewing -> awaiting_participant -> reviewing
                   -> resolved / rejected
open -> rejected
awaiting_participant -> resolved / rejected
```

A reason is required for each staff transition. Team comments and staff review
events increment `version`; send `expected_version` and an `Idempotency-Key`.
Creation also requires an idempotency key. Reused keys with different content
conflict; current scope is checked before a stored response. Mutations, event,
audit and receipt share one PostgreSQL transaction. PostgreSQL triggers refuse
updates/deletes to audit and dispute-event rows.

The dashboard reads the latest three relevant notices from committed events.
Admins and current assigned Organizers see new filings. Verified participants
see staff review updates about their own team's disputes. The notice shows the
title, activity and time. The full comments and reasons remain in the scoped
review. These notices are dashboard-only.

Closing a review **does not change results, redraw randomness, resume matches
or rerun games**. Outcome corrections, appeals, reopening rules, additional
notice channels and a broader Admin mutation console remain open.
Existing source-upload mutations retain the registry's own durable audit and
idempotency; cross-store SQL/JSON transactions are not claimed.

Every route in `urls.py` is classified by `tests_permissions` (CN-143). Add a
new route to its `ROUTES` table with the narrowest role that may use it.

## HTTP errors and request IDs (BIO-404 / CN-029)

Every `/api/v1` response has a fresh server-generated `X-Request-ID` and
`Cache-Control: private, no-store`. Incoming request IDs are ignored. Every
application/framework error uses the API contract's JSON envelope:

```json
{"error":{"code":"STATE_CONFLICT","message":"The dispute changed. Reload before editing.","details":{},"request_id":"req_0123456789abcdef0123456789abcdef"}}
```

The body ID matches the response header, including on idempotent conflict
replays; request IDs are not saved in mutation receipts. Codes are stable
uppercase values from [API_CONTRACT](../../docs/API_CONTRACT.md). Field validation
keeps structured `details`; single validation messages remain actionable.
Login requires JSON and unsupported media types return `415`.

The outer response middleware covers DRF exceptions, directly returned errors,
Django CSRF failures, method refusals and unknown routes. It retains status codes,
cookies and headers such as `Allow` and `Retry-After`. Missing/hidden resources
share generic `404` text. Unexpected failures remain `500`, use fixed wording
with empty details even in debug mode, and still reach Django exception logs.
The API completion logger records only the request ID and status; existing
Django exception-log access/retention still requires operational controls.

This follows Django's [exception-to-response middleware behavior](https://docs.djangoproject.com/en/dev/topics/http/middleware/#exception-handling)
and addresses the [DRF handler's exception-only scope](https://www.django-rest-framework.org/api-guide/exceptions/#custom-exception-handling).
The `/health/` endpoint checks whether the web process can respond. The
`/ready/` endpoint uses a separate PostgreSQL connection for one read-only
catalogue query with connection and statement timeouts. It checks managed
model table visibility and the append-only history triggers on the configured
schema search path. Worker and engine checks, production monitoring,
global idempotency/concurrency and
remaining core routes are still BIO-404 work. Lists are paged with `limit` and
`offset` (CN-154, CN-163, CN-175).

Migrations 0016 and 0017 copy the PostgreSQL tournament, registration,
submission and notification audit lists into append-only tables. Stop the
affected writers during the migrations and restart them on the matching
application version. Rolling back restores each audit array in its original
order, including entries written after migration.

Migration 0018 separates series history from operational records. Stop the
processes using the match store during the migration and restart them on the
matching version. Once a series has been purged, migration 0018 refuses a
rollback that would discard its retained history.

Migration 0019 records match, queue and replay incident audit history from
the existing operational state. Stop the affected writers during migration
and restart them on the matching version. Rollback is allowed while the
operational state still contains every retained audit action.

Migration 0020 extends incident history to submission-file damage. It
records tournament scope where the submission record still exists.
Stop submission registry writers during migration and restart them on
the matching version. Rollback refuses to remove retained submission audit
rows.

## Verification

The **Web and browser tests** workflow runs the Django suite, system check
and migration-drift check against a disposable PostgreSQL 18.7 service.
It then starts loopback Django and Vite for Playwright with seeded fixture
data. See [the workflow](../../.github/workflows/web-tests.yml).

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py check
backend/.venvs/web/bin/python backend/webapp/manage.py test \
  backend.webapp.tests backend.webapp.tests_http backend.webapp.tests_notifications \
  backend.webapp.tests_replays backend.webapp.tests_results backend.webapp.tests_archive \
  backend.webapp.tests_submission_reads backend.webapp.tests_round_actions \
  backend.webapp.tests_deadlines backend.webapp.tests_audit \
  backend.webapp.tests_roster backend.webapp.tests_teams backend.webapp.tests_match_logs \
  backend.webapp.tests_tournament_lifecycle
backend/.venvs/py3.15/bin/python backend/run_tests.py
backend/.venvs/py3.15/bin/python backend/run_tests.py --integration
```

Web tests require a disposable PostgreSQL database/role with permission to create
the test database; no SQLite fallback hides database trigger behavior. Test
fixtures remain in temporary directories. Browser tests use explicitly labeled
local fixture data; no real accounts or competitions are exercised.
Use explicit test-module labels. Directory discovery of `backend.webapp` loses
the package context because `backend` is a namespace directory.
`backend.webapp.tests_http.HTTPContract` runs without a database. The readiness
cases and feature suite use disposable PostgreSQL.
`backend/run_tests.py` covers the separate execution-library suites.
To run the service library suites on all eight PostgreSQL adapters, use the
same disposable PostgreSQL settings with this test label. Django migrates a
test database, and the suite initializes fresh service state before each case.
Legacy JSON corruption and file-restore cases still run via `backend/run_tests.py`.
Set `BIO_INTEGRATION=1` to include real-engine cases with the launcher environments installed.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py test backend.webapp.postgres_library_suite --noinput
```

`tests_notifications` adds real-account/session/CSRF, recipient and numeric-ID
collision privacy, filters/paging, idempotent read/preference, rollback and
shared-worker outbox tests. Injected provider failures are local test doubles,
not evidence of a real provider-outage drill.

`tests_replays` checks streamed bytes, current session scope, archive refusal,
damage incidents and on-disk vault purge without removing results. Use game
`match_id` from the scoped live match list for downloads. `.bc26` is a native
engine attachment. Hosting, browser playback and the match-log route are
separate work.

`tests_results` checks recorded bracket/game data, archived history, current
scope and safe tournament/match refusals. No persisted state is changed on a
read. The bracket exposes individual game IDs as well as series IDs.

Manual draw requires `BIO_ENGINE_JAR` set to the same installed engine JAR
as the service runner. The web process reads and hashes the map resources.
The service worker still runs every match. `tests_round_actions` covers
map-pool selection, draw after deadline, role and CSRF checks, repeat starts
and keeping paused rounds out of the round-start path.

`tests_acceptance` runs one tournament through these routes with the real
worker, engine and all eight PostgreSQL service adapters when
`BIO_INTEGRATION=1` is set (CN-144/185). It uses the migrated Django test
database and a temporary private state directory. Engine smoke runs it and
fails if it is skipped (CN-170); the web workflow skips it.

`tests_archive` verifies confirmation and session scope, on-disk vault purge,
retained history, recovery from failed purge and a refusal before vault changes
when the audit is full. An archived response can have `replays_deleted:false`.
The archive already blocks replay access; the next maintenance pass retries
the pending vault purge. It also pins the team analytics CSV before and after
archive for the Organizer, member and Admin scopes and checks formula escaping
(CN-213).

`tests_submission_reads` checks the validation detail and history routes,
official game references, empty histories and current permissions. Staff
history and validation reads are audited in PostgreSQL. Staff source/bundle
downloads retain the registry's existing audit and integrity checks.

Pinned web versions are Django 6.1.3, DRF 3.18.3 and psycopg 3.3.9; the separate
web environment preserves the bot environment pins. Django documents Python 3.15
support from 6.1.3 in its [6.1 release notes](https://docs.djangoproject.com/en/6.1/releases/6.1/).
The [DRF requirements](https://www.django-rest-framework.org/) informed the chosen
supported runtime; installed versions and actual tests remain the evidence here.

### Native worker supervision rehearsal

Use the same disposable PostgreSQL settings on a Linux development host
with a user systemd manager, the pinned worker runtime and Battlecode engine,
and the local engine port free. The explicit test creates its own transient
service and uses the worker unit's stop and restart settings. It starts a
native game, kills the fixture worker and checks automatic restart, port
release, recovery across both leases and an idempotent round redelivery.
No lease deadline is edited: both lapse because the killed worker stopped
renewing them, and the test prints how long recovery took (146 s on the
development host, CN-214). Allow about five minutes.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py test backend.webapp.worker_supervision_rehearsal --noinput
```
