# Battle It Out --- API Contract

**Version:** 1.3 (BIO-607 recipient notification API; CN-030)\
**Status:** Proposed core contract with the implemented feature subset identified below\
**API style:** REST/JSON, versioned under `/api/v1`\
**Notation:** Jira issue IDs link endpoint groups to delivery work.

> This contract defines the proposed web-platform API, not the internal
> Battlecode engine interface. Exact engine runner calls must be
> discovered from the repository during BIO-EPIC-00/01. All endpoints
> require server-side authorization. Examples are illustrative schemas,
> not final serialization decisions.

## 1. Contract-wide rules

-   Base path: `/api/v1`.
-   JSON request/response unless uploading a file.
-   Authentication: secure session or bearer token. `[DECIDE]` Select
    auth mechanism and token/session policy.
-   All timestamps use ISO 8601 UTC.
-   IDs are opaque identifiers; never trust client-supplied ownership or
    role.
-   Every protected operation checks role **and** tournament
    assignment/team membership server-side.
-   Error envelope:

``` json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The uploaded file must be named bot.py.",
    "details": {},
    "request_id": "req_..."
  }
}
```

-   Common errors: `400 VALIDATION_ERROR`, `401 UNAUTHENTICATED`,
    `403 FORBIDDEN`, `404 NOT_FOUND`, `409 STATE_CONFLICT`,
    `410 EXPIRED`, `413 FILE_TOO_LARGE`, `415 UNSUPPORTED_MEDIA_TYPE`,
    `422 BOT_VALIDATION_FAILED`, `429 RATE_LIMITED`,
    `500 INTERNAL_ERROR`, `503 SERVICE_UNAVAILABLE`.
-   Do not reveal whether another team's private resource exists; return
    a safe `404` where appropriate.
-   Destructive actions require explicit confirmation payload and a
    non-empty reason.
-   State-changing operations create audit events in the same
    transaction or a durable outbox workflow.
-   Use idempotency keys for operations that may be retried, especially
    match start, upload finalization, deadline extension, and
    destructive actions.
-   Text: request bodies may not contain NUL or unpaired surrogate
    characters, in keys or values. They receive `400` (CN-164).
-   Pagination: `limit` and `offset` query parameters with a nullable
    `next_offset` in the response (decided in CN-154). Pages are separate
    reads, so concurrent changes can shift them. The audit, account,
    Organizer, assignment, dispute, tournament, roster, invitation code and
    submission history lists follow it, and the notification feed takes the
    same parameters. The default page is 50 and the largest 200. Other query
    parameters and repeated ones are refused with `400`. Orders are fixed:
    tournaments by creation time then ID, roster by team and member number,
    codes by issue time then ID, submissions by version (CN-175).
-   File download endpoints must stream only after authorization;
    storage URLs must be short-lived and private.

### 1.1 Implemented HTTP boundary --- BIO-404 / CN-029

The Django feature API now implements the error envelope above for application
and framework responses under `/api/v1`. Every response receives a fresh
server-generated `X-Request-ID` (`req_` plus 32 hexadecimal characters); every
error repeats it in `error.request_id` and includes object-shaped `details`.
Caller-supplied IDs are ignored. Responses use `private, no-store`, including
login failures and framework errors. Idempotent replays receive new request IDs;
stored mutation results do not retain request correlation metadata.

The common status/code pairs above are implemented; additional framework pairs
are `405 METHOD_NOT_ALLOWED` and `406 NOT_ACCEPTABLE`. Original HTTP status,
`Allow`, `Retry-After` and cookies survive normalization. Known library refusals
map to their documented `403`/`404`/`409`/`413`/`503` statuses. Single validation
messages remain actionable; field errors appear in `details`. All `404` errors
use generic identical wording, and all server errors have fixed wording with
empty details, including when debug mode is enabled. Unexpected exceptions,
including ordinary `ValueError`, stay server failures and reach Django logging.
PostgreSQL operational failures in API views return the redacted
`503 SERVICE_UNAVAILABLE` envelope (CN-124). The shared store connection
also gives service callers a generic operational error so incident summaries
can safely report an unavailable store.

GET/HEAD `/health/` is public, returns `200 {"status":"ok"}`, and checks only
web-process liveness. GET/HEAD `/ready/` is public and probes the default
PostgreSQL connection with the web application's credentials (BIO-404 /
CN-051/086/094). A read-only catalogue query verifies the model tables visible
to the connection and the enabled append-only triggers on audit and dispute
history. When PostgreSQL service storage is configured, the probe
also checks the configured connections, readable tables and required
initial state rows (CN-128). It reads no private record payloads and
takes no writer lock. Each connection timeout is 3 seconds and each
probe statement timeout is 2 seconds. Readiness returns
`200 {"status":"ready"}` on success. An unavailable connection, query,
required table, initial state row or history trigger returns a redacted
`503 SERVICE_UNAVAILABLE`.
Both paths use private/no-store and a fresh request ID. HEAD returns no body.
The worker's `check-worker` command shares the read-only PostgreSQL
probe for its configured dependencies (CN-136). Engine, JSON-store and
deployment acceptance remain separate.
The implemented `/auth/login/` takes JSON `username`/`password` (CN-028) and now
returns `415` for unsupported request media types. CSRF refusals use the same
JSON envelope without exposing origin/configuration diagnostics.

This slice does not standardize pagination, add missing core endpoints or
extend idempotency/concurrency to every mutation. Those BIO-404 gaps remain open.

## 2. Authentication and profile --- BIO-EPIC-04

### POST `/auth/register`

**Purpose:** Create account as part of valid participant registration.\
**Access:** Public entry point, but requires official email and
invitation code. Needs the session CSRF token (CN-141).\
**Request:**

``` json
{
  "tournament_id": "cup-2026",
  "email": "participant@example.org",
  "invitation_code": "one-time-code",
  "password": "user-supplied-secret"
}
```

**Success `201`:**

``` json
{
  "user_id": "usr_123",
  "team_id": "team_123",
  "tournament_id": "trn_123",
  "email_verification_required": true,
  "registration_status": "pending_verification"
}
```

**Errors:** `400` malformed input; `409` already registered/code
consumed; `422` email not on roster or code invalid; `410` registration
closed/code expired; `429` rate limited. Invalid attempts must not
consume code or permanently block a legitimate retry. The roster library checks
the current registration deadline after acquiring its write locks (CN-111).

**Implemented (BIO-405 / BIO-502 / CN-141):** the response also carries
`verification_delivery` (`sent`, `failed` or `unavailable`) when a link was
due. Since CN-231 the code proves the email by default, so a valid request
returns `"email_verification_required": false` and
`"registration_status": "active"` with no link. With
`BIO_WEB_EMAIL_VERIFICATION=1` the response is as above until the link is used.
A wrong email and code pair always returns `422 ROSTER_MISMATCH`. `409` covers
a used or revoked code and an existing account whose password was not
confirmed. Passwords must pass the configured validators. A `429` from the
roster limit carries `Retry-After`. Repeating a request with the same password
completes an interrupted registration and sends a fresh link.

### POST `/auth/verify-email`

**Purpose:** Complete email verification.\
**Access:** Public with verification token and the registration password.
Needs the session CSRF token.\
**Request:** `{"token":"...","password":"..."}`\
**Success:** `{"status":"verified","registration_status":"active",
"tournament_ids":["cup-2026"]}`\
**Errors:** `400` invalid link or wrong password, `410` link expired or
registration closed, `409` already verified, `429` repeated wrong passwords.

The link lasts 48 hours (interim). Expiry returns `410 VERIFICATION_EXPIRED`.
After the registration deadline verification succeeds only if an Admin has
extended the deadline (CN-141).

### POST `/auth/verify-email/resend/`

**Purpose:** Request a new verification link for a pending registration (CN-184).\
**Access:** Public with the session CSRF token.\
**Request:** `{"email":"participant@example.org"}`\
**Success `202`:** `{"status":"requested","delivery":"queued"}` for every
valid address when a sender is configured, or `"delivery":"unavailable"`
when it is absent.\
**Errors:** `400` unusable email, `429` address or source request limit,
`503` account store unavailable.

Only a pending roster-linked participant receives a link. The link uses the
existing password and registration deadline rules. The 15-minute window allows
3 requests per address and 10 per source, counted separately from password resets.

### POST `/auth/password-reset/`

**Purpose:** Ask for a password reset link (CN-172).\
**Access:** Public. Needs the session CSRF token.\
**Request:** `{"email":"participant@example.org"}`\
**Success `202`:** `{"status":"requested","delivery":"queued"}`, the same for
every address; `delivery` is `unavailable` when no sender is configured.\
**Errors:** `400` unusable email, `429` too many requests from this address or
source.

A link is produced only for a roster-linked participant who is active or
awaiting verification.

### POST `/auth/password-reset/confirm/`

**Purpose:** Set a new password with a reset link.\
**Access:** Public with the token. Needs the session CSRF token.\
**Request:** `{"token":"...","password":"..."}`\
**Success `200`:** `{"status":"reset","verified_email":false}`. Every session of
the account ends. `verified_email` is true when the link also completed a
pending verification.\
**Errors:** `400` invalid or used link, or a refused password; `410` expired
link, or registration closed before a pending claim was verified.

### POST `/auth/login`

**Purpose:** Authenticate.\
**Access:** Public.\
**Request:** `{"email":"...","password":"..."}`\
**Success:** Session/token representation `[DECIDE]`.\
**Errors:** `401`, `429`.

The implemented session form at `/login` uses the current JSON
`username` and `password` contract described above (CN-028/070). The interim
PostgreSQL limiter records failed authentication against source and account
separately and returns `429` after ten failures in 15 minutes. Successful
logins leave both existing failure counts intact (CN-093).

### POST `/auth/logout`

**Purpose:** End session.\
**Access:** Authenticated.\
**Success:** `{"status":"logged_out"}`.

### GET `/me`

**Purpose:** Current user's profile and role-scoped memberships.\
**Access:** Authenticated.\
**Success:** user identity, `roles`, `access_version`, verified
team/tournament memberships and active Organizer assignments (IDs only),
notification preferences. An unverified claim is not an authorized
membership. `roles` is a list representation; multiple-role policy remains
`[DECIDE]` (see §2.1). Never return password hashes or invitation secrets.

**Implemented subset (BIO-405 / CN-096):** `GET /api/v1/me/` returns the
session account's `id`, `username`, single effective role in `roles`,
`memberships` with `tournament_id` and `team_id`,
`organizer_tournament_ids`, and `notification_preferences`. Verified team
memberships and active assignments are read at request time and omit deleted
tournaments. Preferences contain the current `email_enabled` and
`dashboard_enabled` values for an explicitly linked participant, or `null`
for other accounts. The route returns `401` without a session and uses
`Cache-Control: private, no-store`. Access revisions and multiple role grants
remain tied to the global role policy.

### POST `/me/password/`

**Purpose:** Change the signed-in account's own password (BIO-405 / CN-219).\
**Auth:** any session, with CSRF.

``` json
{"current_password": "…", "new_password": "…"}
```

`200 {"status": "changed", "csrf": "…"}`. The request's own session stays
signed in and must use the returned CSRF token; the account's other sessions
and unused reset or verification links stop working. `400` covers a wrong
current password, an unchanged one, a password the validators refuse and any
other body. Wrong current passwords count against the sign-in limit, and `429`
follows ten in 15 minutes. The change is audited without either password.

### GET `/me/deletion-request/`

**Purpose:** Current deletion request (BIO-608 / CN-146).\
**Access:** Participant.\
**Success:** `{"status":"none"}`, or `queued`, `scheduled` or `executing` with
`requested_at`, `can_cancel`, `competing_tournaments` and
`teams_left_without_captain` (CN-155).

### POST `/me/deletion-request/`

**Purpose:** Request account deletion.\
**Access:** Participant, with session CSRF.\
**Request:** `{"confirm":true}`\
**Success:** the request as above. Repeating returns the unfinished request.\
**Rules:** `queued` while the team competes; otherwise `scheduled` for the next
processing run. A captain nobody can succeed leaves the team captainless
(DEC-07).\
**Errors:** `400`, `403`.

### DELETE `/me/deletion-request/`

**Purpose:** Cancel a pending deletion request.\
**Access:** Requesting participant only.\
**Success:** `{"status":"cancelled"}`.\
**Errors:** `409` if there is no pending request or execution has started.

### 2.1 Identity and authorization rules --- BIO-406

The user and role routes in §2.2 (CN-157) and the Organizer assignment routes
in §2.3 (CN-140) are implemented, under the owner's approval of CN-026
(CN-154). The application uses Django sessions and active assignments. CN-139
enforces that scope in the tournament and registration libraries, including
draft creation retries.
See PRD §6.6 and DATA_MODEL §7 for the role and scope requirements.

- Authenticate to a server-owned `User.id`, then load current account
  status, effective role grants, active Organizer assignments and verified
  registration memberships. Reject suspended/deleted accounts. A claim
  awaiting email verification gives no team or tournament authority.
- Build each library `Actor` through one trusted adapter: `user_id` from
  authentication; staff role from grants; Organizer `tournament_ids` from
  active assignments; participant `team_ids`, `captain_of` and
  `tournament_ids` from verified registration. The existing
  `registration.actor_for` supplies the participant membership rules, not
  account authentication. Never deserialize an `Actor` from a request.
- Resolve every resource's tournament/team from stored relationships.
  A supplied path ID identifies a target; it never proves ownership.
  Reject unexpected body fields, including client-supplied authority,
  `assigned_by`, `granted_by`, or membership/captain flags.
- Check the operation as well as scope: assignment does not allow
  approving a tournament, replacing codes, editing locked roster fields,
  or changing/activating a participant submission. A platform role is
  separate from the locked roster's member/captain role; changing grants
  cannot create a registration, change a team or bypass verification.
- Apply current authorization before returning an idempotent replay or
  issuing a file response. Revocation must take effect on subsequent
  requests using existing sessions/tokens; stale role claims or caches
  cannot preserve access. Recheck permission with the mutation's commit
  so a concurrent revocation cannot authorize a later write.
- `401` means no valid authentication. On Admin-only user/role routes,
  authenticate and reject non-Admins with `403` before looking up target
  IDs. For tournament routes, hidden and nonexistent tournaments (or
  mismatched child IDs) both return `404 NOT_FOUND`; a caller who can see
  the tournament but lacks the operation receives `403 FORBIDDEN`.
- Role/assignment changes and their redacted audit event commit together
  or through a durable transactional outbox. A failed audit write cannot
  leave changed access without a durable event. A no-op retry creates no
  second transition/event. These are permanent BIO-407 audit records,
  not the current libraries' bounded local audit lists.
- Every role/assignment mutation requires `Idempotency-Key`, an integer
  `expected_version` from the relevant current record, `confirm:true` and a
  non-empty trimmed `reason`. Keys are scoped to authenticated caller and
  method/target; reusing a key with a different payload is `409`. After
  current authorization, an identical replay returns its stored response
  before revision comparison. A fresh request with a stale revision
  conflicts even when it would otherwise be a no-op.

An account holds exactly one role (CN-154). Creating and recovering Admin and
staff accounts stays an operator task, and public registration never accepts a
requested staff role.

### 2.2 Users and roles --- BIO-406

**Implemented (CN-157).** Paths take a trailing slash under `/api/v1`. Account
summaries also carry `username`, because operator-created accounts may have no
email. `status` is `active`, `pending_verification`, `suspended` or `deleted`;
a deleted account has no email or role. `email_verified_at` is set only for
accounts that verified through registration. Lists use `limit` (1–200, default
50) and `offset`. A role change needs an active, verified account with no
deletion request. `GET /me/` also returns `access_version`.

All routes in this subsection are **Admin-only**. Other users use `/me`
and existing scoped team/roster routes. They do not get a global user
directory, account-email lookup or another user's profile.

#### GET `/users`

**Purpose:** Find existing accounts for access administration.\
**Success `200`:** paginated summaries with only `id`, `email`, `status`,
`email_verified_at`, `roles`, `access_version`. Pagination follows the
still-open §1 decision. Deleted-account email is omitted under the
account-deletion policy. No password hashes, tokens, invitation secrets,
source files or cross-tournament membership expansion.\
**Errors:** `400` invalid query, `401`, `403`.

#### GET `/users/{user_id}`

**Purpose:** Read the same account summary and its current role revision
before a change.\
**Success `200`:** one summary in the `/users` shape.\
**Errors:** `401`, `403`, `404` unknown user.

#### GET `/roles`

**Purpose:** Read the fixed role catalogue.\
**Success `200`:** `{"roles":["ADMIN","ORGANIZER","PARTICIPANT"]}`.
Wire names map explicitly to the libraries' lowercase role strings.
No custom-role creation or permission-editing endpoint is proposed.\
**Errors:** `401`, `403`.

#### PUT `/users/{user_id}/status/`

**Purpose:** Suspend or reactivate an account (BIO-406 / CN-221). **Admin
only.**\
**Request:** `Idempotency-Key` header and
`{"status": "suspended" | "active", "expected_version": 3, "reason": "…", "confirm": true}`.\
**Success `200`:** `user_id`, `status`, `access_version`, `audit_event_id`.
Asking for the current status returns `audit_event_id: null` and changes
nothing.\
**Rules:** suspension deletes the account's sessions and stops sign-in. Its
role, assignments, roster entries and history stay, so reactivation restores
them. `expected_version` is the account's `access_version`.\
**Errors:** `400` missing or invalid fields, `401`, `403`, `404` unknown user,
`409 STATE_CONFLICT` for a stale revision, your own account, the last active
Admin, an unverified account, or one that is deleted or awaiting deletion.

#### PUT `/users/{user_id}/roles`

**Purpose:** Replace the account's effective role set atomically, after
the role-cardinality decision above.\
**Request:** `Idempotency-Key` header and:

``` json
{
  "roles": ["ORGANIZER"],
  "expected_version": 3,
  "reason": "Appointed to tournament operations",
  "confirm": true
}
```

**Success `200`:** `user_id`, effective `roles`, new `access_version`,
`audit_event_id`. `expected_version` compares the user's `access_version`,
not a profile/settings revision. Duplicate names and unknown roles are
invalid. A list representation does not decide how many grants are legal.\
**Rules (proposed):** only an existing verified active account may receive
grants. A role change never edits locked roster fields or credentials.
With a current revision, replacing roles with the same set is a `200`
no-op: unchanged `access_version` and `audit_event_id:null`.
Removing `ORGANIZER` revokes all active assignments in the same commit;
restoring the role never restores revoked assignments. Serialize changes
that remove Admin access so they cannot remove the last active Admin;
the initial-Admin/recovery path remains separate and unresolved.\
**Errors:** `400` missing/invalid fields, `401`, `403`, `404` unknown user,
`409 STATE_CONFLICT` stale revision, ineligible account, last-Admin
removal, or idempotency key reused with a different request. An identical
retry returns the stored response only after current authorization.

### 2.3 Organizer assignments --- BIO-406

**Implemented for the scoped Django API (CN-140).** Paths use a trailing
slash under `/api/v1`, writes use JSON with session CSRF, and the account IDs
are the current Django account IDs. An eligible Organizer is an active,
non-superuser account provisioned with the single `organizer` identity; there is
no separate email verification step for staff accounts yet.

An assignment grants tournament scope only while its account has the
effective `ORGANIZER` role. Admin access remains global. Assignment does
not change tournament approval, deadlines, team membership or roster locks.
Admin manages assignments; Organizers cannot assign themselves or others.

#### GET `/admin/organizers/`

Admin-only list of assignable accounts for the assignment screen (CN-147):
`{"items":[{"id":"…","username":"…"}],"next_offset":null}`, ordered by
username, with `limit` (1–200, default 50) and `offset`. Only active,
non-superuser accounts with the Organizer identity appear.

#### GET `/tournaments/{tournament_id}/organizer-assignments`

**Access:** Admin or currently assigned Organizer; no participant access.\
**Query:** `limit` (1–200, default 50), `offset` (default 0), `include_revoked`.\
**Success `200`:** `items`, `next_offset` (or `null`) and the tournament's
`access_version`. Each record exposes only `id`, `tournament_id`,
`organizer_user_id`, `assigned_by`, `assigned_at`, `revoked_by`, `revoked_at`,
`active`. `active` is needed because records revoked before CN-140 carry no
revocation time or author; `assigned_by` is also `null` on older records and
`operator` for the operator command.
Default list contains active assignments of eligible accounts; `include_revoked=true` is
Admin-only. Organizer responses do not expand account email/profile or
include audit reasons.\
**Errors:** `400` invalid query, `401`, `403`, safe `404` per §2.1.

The Admin console follows `next_offset` for this list and the Organizer
directory. It requires the same `access_version` across assignment pages
before offering a grant or revocation (CN-212).

#### POST `/tournaments/{tournament_id}/organizer-assignments`

**Access:** Admin only.\
**Request:** `Idempotency-Key` header and:

``` json
{
  "organizer_user_id": "usr_123",
  "expected_version": 2,
  "reason": "Assigned to operate this tournament",
  "confirm": true
}
```

**Success `201`:** `assignment`, new tournament `access_version`,
`audit_event_id`. `assigned_by` and timestamps are server-owned.
`expected_version` compares the tournament's assignment revision
(`access_version`), separate from its settings `version`.\
**Rules:** target account must be verified, active and hold `ORGANIZER`;
tournament must exist and not be deleted. At most one active assignment
per user/tournament. With a current revision, an already-active pair is a
`200` no-op with the existing assignment and unchanged revision (no new
audit event; `audit_event_id:null`). A revoked pair gets a new assignment
ID when reassigned.\
**Errors:** `400`, `401`, `403`, `404` unknown tournament/user,
`409` stale revision, ineligible user, deleted tournament, or key conflict.

#### DELETE `/tournaments/{tournament_id}/organizer-assignments/{assignment_id}`

**Access:** Admin only.\
**Request:** `Idempotency-Key` header and
`{"expected_version":3,"reason":"Assignment ended","confirm":true}`.\
**Success `200`:** revoked `assignment`, new tournament `access_version`,
`audit_event_id`. This revokes access, not the history record. With a
current revision, an already-revoked assignment is a `200` no-op with
unchanged revision and `audit_event_id:null`.\
**Errors:** `400`, `401`, `403`, `404` missing or cross-tournament
assignment, `409` stale revision or key conflict.

**Creator and revocation rules:** the web API records the initial assignment
and audit event when an Organizer creates a draft. If the assignment write
rolls back, an identical creation retry repairs it. A revoked assignment
blocks the retry, and management requires a current assignment even for the
creator. An assigned creator can submit a draft or rejected tournament for
Admin approval. Operator-command grants and revocations use the same
revision and audit records. The operator command may revoke, but not grant, on a
deleted tournament. The rest of CN-026 is proposed. Removing the `ORGANIZER`
role would revoke assignments and increment each affected tournament's
`access_version`; role and assignment mutations must serialize with each
other. Reassignment never revives old records. Tournament deletion would remove
operational assignments while retaining their permanent redacted audit; that
cleanup is not implemented.

## 3. Tournament administration --- BIO-EPIC-06

The draft, detail, edit, approval and opening routes below are implemented for
the scoped Django API (BIO-601 / CN-047). Mutations use JSON and session CSRF.
Detail and mutation responses include a `version` and ISO 8601 UTC deadline
fields. A hidden or missing tournament returns `404`.

### POST `/tournaments/`

**Purpose:** Create tournament draft.\
**Access:** Admin or Organizer.\
**Request:**

``` json
{
  "name": "INNOFEST Battle It Out",
  "description": "Battlecode-style programming competition",
  "registration_deadline": "2027-01-10T18:00:00Z",
  "submission_deadline": "2027-01-12T18:00:00Z"
}
```

**Success `201`:** tournament object with a server-generated ID and
`status:"draft"`. An Organizer receives an explicit assignment to their draft.
The required `Idempotency-Key` binds the normalized request to this account.
An identical retry returns the current tournament, a changed request using the
same key conflicts, and revocation blocks a retry from recreating access.\
**Errors:** `400`, `403`, `404`, `409`.

### GET `/tournaments`

**Purpose:** List tournaments visible to caller.\
**Access:** Authenticated; Admin global, Organizer assigned, Participant
registered/eligible visibility.\
**Success:** `items` and caller `role`, using the existing list response for
the console. A summary keeps `deadlines` in epoch seconds and `teams` limited
to the caller's verified teams. The list is paged (§1) and returns
`next_offset` beside `items` and `role`.

### GET `/tournaments/{tournament_id}`

**Purpose:** Tournament detail.\
**Access:** scoped authenticated user.\
**Success:** settings, status and version. Staff also see the creator role
(`created_by_role`) and approval and rejection metadata. Participant detail
is limited to tournaments they have joined once registration opens, including
archived tournaments.

### PATCH `/tournaments/{tournament_id}`

**Purpose:** Edit permitted settings.\
**Access:** Admin or assigned Organizer.\
**Request:** `expected_version` as a positive integer and at least one of
`name`, `description`, `registration_deadline` or `submission_deadline`.
The dedicated map-pool endpoint validates a pool before selecting it.\
**Rules:** Organizer cannot edit unassigned tournament. After deadline,
ordinary change requires Admin deadline extension first. Emergency
override is separate endpoint.\
**Errors:** `400`, `403`, `404`, `409`.

### POST `/tournaments/{id}/submit-for-approval`

**Purpose:** Submit Organizer-created draft for Admin approval.\
**Access:** Creating Organizer with a current assignment (see §2.3).\
**Request:** `{"expected_version":1}`. The same route accepts a rejected
draft at its current version.\
**Success:** updated tournament with `status:"pending_approval"`.

### POST `/tournaments/{id}/approve`

**Purpose:** Approve tournament.\
**Access:** Admin only.\
**Request:** `{"confirm":true,"expected_version":2}`. Admin-created
drafts can be approved directly.\
**Success:** updated tournament with `status:"approved"`.

### POST `/tournaments/{id}/reject`

**Purpose:** Reject tournament with reason.\
**Access:** Admin only.\
**Request:** `{"reason":"Please correct the tournament schedule.","expected_version":2}`.\
**Success:** updated tournament with `status:"rejected"` and
`rejection_reason`. The rejection keeps its audit entry after resubmission.

### POST `/tournaments/{id}/open-registration/`

**Access:** Current Admin or assigned Organizer.\
**Request:** `{"expected_version":3}`.\
**Success:** updated tournament with `status:"registration_open"`.
Only an approved tournament can open, and its registration deadline must be
in the future. A stale version or a conflicting state returns `409`.

### POST `/tournaments/{id}/extend-deadline/`

**Purpose:** Extend registration or submission deadline.\
**Access:** Current Admin session, session CSRF, and `Idempotency-Key`.\
**Request:**

``` json
{
  "deadline_type": "registration",
  "new_deadline": "2027-01-15T18:00:00Z",
  "reason": "Approved extension",
  "confirm": true
}
```

The new time must include a timezone and be later than both the current
deadline and the present time. Registration may not extend past submission.
Unused codes follow the registration deadline. Extending submission reopens
uploads while the tournament is open and its entry versions are unpinned.

### POST `/tournaments/{id}/emergency-override/`

**Purpose:** Admin emergency change after lock without extending
deadline.\
**Access:** Current Admin session, session CSRF, and `Idempotency-Key`.\
**Request:**
`{"setting":"...","value":"...","reason":"...","confirm":true}`\
The supported settings are `name`, `description`, and `map_pool_id`.
A supplied pool ID must exist. The map pool is fixed once entries are
pinned or the draw is recorded. The notice records the setting, reason,
time and authorizer. An override leaves the deadlines in place.

**Implemented (BIO-602 / CN-041):** Both actions return `200` with the
updated `tournament`, `audit_event_id`, `notification_event_id`,
`affected_participants` and `notification_status`. The audience contains
accounts holding an official roster place, including pending verification.
`published` means the dashboard notices exist and eligible email delivery is
queued. `pending` means the change and its notice are durably committed and
service maintenance will retry publication. Repeating the same key and
normalized action as the same Admin reuses the recorded result and can finish
pending publication. A different deadline action under that key returns
`409`. Invalid input is `400`, hidden resources are `404`, and forbidden
or conflicting lifecycle actions return `403` or `409`.

### POST `/tournaments/{id}/archive`

**Purpose:** Archive tournament and delete replay files.\
**Access:** Admin or assigned Organizer, subject to tournament lifecycle
policy.\
**Request:** `{"confirm":true}`\
**Success:** `{"status":"archived","replays_deleted":true}`. Results,
brackets, standings, and match history remain.

**Implemented (BIO-606 / CN-035):** `POST /api/v1/tournaments/{id}/archive/`
requires a current Admin session or explicit Organizer assignment, session CSRF
and exactly the JSON confirmation above. A visible participant receives `403`.
Missing, deleted and out-of-scope tournaments share `404`. An invalid lifecycle
state or exhausted audit capacity returns `409` before vault changes.

The archive transition is recorded once. `200` with `replays_deleted:false`
means archive succeeded and the on-disk purge needs retry. The archive blocks
vault access in either case. Maintenance retries interrupted/failed purges;
another confirmed request verifies the purge again without duplicating the
archive event. The purge covers the shared vault and native replay files in
the private worker directories of the tournament's official match attempts
(CN-182). Maintenance also sweeps worker copies restored from backup. Match
logs and backups follow their own retention policies.

### GET `/tournaments/{id}/deletion-preview/`

**Purpose:** Show what a permanent deletion would remove (BIO-609 / CN-158).\
**Access:** Admin only.\
**Success:** `tournament_id`, `status`, `deletable`, `blocked_reason`,
`operational_data` (`present` or `removed`) and `counts`: `roster_entries`,
`submissions`, `matches`, `notifications`, `jobs`, `organizer_assignments` and
`disputes_kept`.

### DELETE `/tournaments/{id}/`

**Purpose:** Permanently delete tournament operational data.\
**Access:** Admin only, with session CSRF.\
**Request:** `{"confirm":true,"reason":"..."}`\
**Success:** `{"status":"deleted","audit_event_id":"...","operational_data":"removed"}`.
`pending` means a worker took a job after the check; repeating the request or
`finish_tournament_deletions` completes it. Audit logs remain permanently.\
**Errors:** `400` confirmation or reason, `403`, `404`, `409` for a running or
unarchived completed tournament, or while a worker holds one of its jobs.

## 4. Roster, teams, invitations --- BIO-EPIC-05

### POST `/tournaments/{id}/roster/import/`

**Purpose:** Import official roster.\
**Access:** Current Admin or explicitly assigned Organizer, session CSRF
and `Idempotency-Key`.\
**Request:** The existing CN-020 formats are supported. Send one UTF-8 CSV
part named `file` with columns `email,team_key,team_name,member_number,role`,
or JSON containing a `rows` array of those objects. The interim limits are
1 MiB and 2,000 rows.\
**Success:** `200` with `batch_id`, `created`, `updated`, `unchanged` and
redacted `rejected` row numbers and reasons. Rows are assessed individually.
A retry by the same actor for the same tournament and key reuses the batch
summary. A different payload under the same key returns `409`. The roster
store retains the audited summary and discards the file.

### POST `/tournaments/{id}/roster/spreadsheet/`

**Purpose:** Preview or import a registration form response sheet and create
invitation codes (CN-231).\
**Access:** Current Admin or explicitly assigned Organizer, session CSRF.\
**Request:** `multipart/form-data` with `file` (`.xlsx` or `.csv`, up to 1 MiB),
optional `mapping` (JSON `{"team":1,"members":[{"email":3,"name":2}]}`, column
numbers from 0, captain first), optional `apply` and `replace_codes`
(`"true"`/`"false"`). `apply` needs an `Idempotency-Key`. Without `mapping` the
columns are guessed from their headings.\
**Success `200`:** `columns`, `mapping`, `applied`, `teams` (row, name, members),
`new_participants`, `problems` and `notes` (row and reason) and `not_in_sheet`.
A response adds people to a team on the roster only when its first email is that
team's captain; it is then listed in `notes`.
A preview changes nothing. With `apply` it also returns `created`, `rejected`
(email and reason), `codes` (`entry_id`, `code_id`, `code`, `email`, `name`,
`team_name`, and `delivery` if a sender is configured), `registered`,
`already_had_code` and `codes_unavailable` (why no codes could be made, else
`null`). Code values are returned only here. The file and names are not stored.\
**Errors:** `400` unreadable file, bad column choice or missing key, `403`
`replace_codes` by a non-Admin, `404`, `409`, `413`.

### PATCH `/tournaments/{id}/roster/{entry_id}/`

**Purpose:** Correct an unregistered roster entry.\
**Access:** Current Admin or explicitly assigned Organizer with session CSRF.\
**Request:** `expected_version` as a positive integer and at least one of
`email`, `team_key`, `team_name`, `member_number`, `role_label`. A claim
locks the entry. Stale versions and closed or locked entries return `409`.
Hidden and mismatched tournament/entry IDs share `404`.

### GET `/tournaments/{id}/roster/` and GET `/tournaments/{id}/roster/report/`

Current Admins and explicitly assigned Organizers can read the roster and
the exclusion report. The roster includes official email addresses and
row versions for corrections. The report lists status counts, teams
missing a roster or registered captain, and entry IDs excluded after the
stored registration deadline. Both responses are private/no-store. The roster
list is paged (§1); the report is not.

These four BIO-501 routes use the existing roster and interim format rules
(CN-020/044). The Admin and assigned Organizer roster screens use them for
import, correction and reporting (CN-061/067).

### GET and POST `/tournaments/{id}/invitation-codes/`

**Implemented (BIO-502 / CN-049):** Current Admins and assigned Organizers
can GET `items` with code IDs, roster entry IDs, statuses and issuance and
revocation dates. The list omits code values, hashes and free-form reasons,
and is paged (§1).
Unused status follows the stored registration deadline, including extensions.

POST requires session CSRF and JSON `{"roster_entry_ids":["..."]}` with
1–2,000 IDs. It issues first codes for eligible entries while registration has
an approved future deadline. The `200` response returns `issued` (each with
`entry_id`, `code_id` and `code`) and `skipped` (each with `entry_id` and
`reason`). A repeated issue returns skips for already-issued entries. The
service stores hashes, and only the first successful issuance response
contains the plaintext code. The Admin and assigned Organizer consoles
use this endpoint to issue codes for a selected group (CN-064).

With an invitation sender configured, each newly issued or replacement code
item also carries `delivery`: `sent` or `failed` (CN-151).

### POST `/tournaments/{id}/invitation-codes/{code_id}/revoke/`

**Purpose:** Revoke lost/compromised code.\
**Access:** Current Admin session and CSRF.\
**Request:** `{"reason":"Reported compromised","confirm":true}`\
**Success:** `200` with revoked code metadata. The first revocation records
the reason in the audit. Repeating it adds no new audit entry.

### POST `/tournaments/{id}/invitation-codes/{code_id}/replace/`

**Purpose:** Issue replacement code.\
**Access:** Current Admin session and CSRF.\
**Request:**
`{"reason":"Replacement for compromised code","confirm":true}`\
**Success:** `200` with `code_id`, `replaces` and the new `code`. A retry on
the old ID returns `409`. The old code remains unusable. All invitation
responses use private/no-store. Public signup, verification and delivery
remain part of BIO-502.

### GET `/tournaments/{id}/teams/{team_id}/`

**Implemented (BIO-503 / CN-045):** Current verified team members, an
explicitly assigned Organizer and Admin can read `id`, `tournament_id`,
`name` and verified `members` in member-number order. Each member has
`member_number`, `role_label` and `is_captain`. The profile has no contact,
account or invitation data. Archived profiles use the same current scope.
Missing, foreign, mismatched and deleted scopes share `404`.

The roster remains authoritative for team size, official name and captain.
The existing CN-020 rules admit corrections only before a claim locks the
affected entries. Account-deletion cleanup and final DEC-12 policy remain
separate work.

The participant console takes its team selection and upload affordance from
the scoped tournament list. Each console row includes `teams` and
`captain_teams`, the subset the current participant captains. The upload
endpoint still checks current authorization and the stored deadline.
The Admin and assigned Organizer team directories use the roster for team
selection and this endpoint for the verified profile (CN-063/067).

### DELETE `/tournaments/{id}/teams/{team_id}/`

**Purpose:** Delete archived tournament team operational profile (BIO-609 /
CN-145).\
**Access:** Admin or assigned Organizer, only while the tournament is archived.\
**Request:** `{"confirm":true,"reason":"..."}` with session CSRF.\
**Success:** `{"team_id":"…","tournament_id":"…","status":"deleted","deleted_at":"…"}`.
Repeating keeps the first record.\
**Errors:** `400` confirmation or reason, `403`, `404`, `409` not archived.

Members lose access as that team and keep the tournament's bracket and results.
Staff still read the roster, bot history and logs, and the team profile carries
`deleted_at`. Results, roster, bot files and audit are retained.

### POST `/tournaments/{id}/teams/{team_id}/restore/`

**Purpose:** Restore a deleted team.\
**Access:** Admin only.\
**Request:** `{"confirm":true,"reason":"..."}`.\
**Success:** `"status":"active"`, `"deleted_at":null`. Not available after
permanent tournament deletion (`404`).

## 5. Bot submissions --- BIO-EPIC-05

### POST `/tournaments/{id}/teams/{team_id}/submissions/`

The registered team captain may upload one multipart `file` with the session
CSRF token and an `Idempotency-Key` header. The file is either a UTF-8
`bot.py` or a flat Python bundle ZIP. The server reads the current submission
deadline from the tournament record.

A successful upload returns `201` with the version record. The check runs
asynchronously on the existing worker. A new version awaiting the check
includes these fields.

``` json
{
  "id": "team-a-v4",
  "version": 4,
  "validation_status": "validating"
}
```

- `400` for missing or duplicate fields and an invalid idempotency key.
- `403` for a visible team without upload privileges, and `404` for hidden or
  mismatched team/tournament scope.
- `409` after the stored deadline or when the same key is used for a different
  submission. A retry of an earlier accepted upload reuses its version.
- `413` for the interim size or ZIP file-count limits, and `415` when the
  request is outside multipart form data.
- `422` for an unsupported filename, invalid ZIP or static bot validation
  failure. A single-file bot that reaches the static check stays in
  history with `error.details.submission_id` and `error.details.reasons`
  including a stable code, actionable message and a line when available.
  No check is queued for it. The active version is retained.
- `429` after 20 uploads for a team in 15 minutes. Refused uploads count; a
  retry of a stored one does not.
- `503` when the source check could not run. Nothing is stored; try again.

### GET `/teams/{team_id}/submissions`

**Purpose:** List own team's submission versions/history.\
**Access:** team members, assigned Organizer, Admin.\
**Success:** version, timestamp, validation status/reason, active flag,
match usage references. Source access remains private.

The implemented route is `GET /tournaments/{id}/teams/{team_id}/submissions/`.
It returns `items` ordered by version, with `match_ids` for official games in
the requested tournament that reference each version (paged, §1). A visible roster team
with no uploads has an empty history. Staff history reads record a
`submission_history_read` audit event.

### GET `/submissions/{submission_id}/download`

**Purpose:** Download source file.\
**Access:** owning team, assigned Organizer, Admin.\
**Success:** authorized file stream. No public URL.

### GET `/submissions/{submission_id}/validation`

**Purpose:** Read validation outcome.\
**Access:** owning team, assigned Organizer, Admin.\
**Success:** structured checks and safe error messages.

The implemented route is `GET /tournaments/{id}/submissions/{submission_id}/validation/`.
It returns `id`, `tournament_id`, `team_id`, `version`, `is_active`,
`validation_status`, `check_in_progress` and ordered `validations`. Each check
has its stage, outcome, findings and recorded timestamps. Trial summaries can
include side, judgment, outcome, classification, round and runtime. Staff
reads record a `submission_validation_read` audit event. Source bytes and
worker claims are excluded. Both reads use current session scope and the
requested tournament. Unknown, foreign and hidden IDs share `404` errors.

### POST `/submissions/{submission_id}/activate`

**Purpose:** Manual activation only if product later requires it.\
**Access:** Admin-only operational override, not a participant action.
`[DECIDE]` Prefer automatic activation of latest valid version and omit
this endpoint if no manual override is required.

## 6. Brackets, matches, results, replays --- BIO-EPIC-03/06

### POST `/tournaments/{id}/bracket/generate`

**Purpose:** Generate single-elimination bracket.\
**Access:** Admin or assigned Organizer before bracket lock.\
**Request:** `{"confirm":true}`, optionally with `"skip_stopped_checks":true`\
**Conflict:** `409` while submission checks are unfinished, with
`error.details.waiting_teams` (a check can still finish) and
`error.details.stopped_teams` (every unfinished check has stopped for good).
`skip_stopped_checks` draws without the second kind only: those teams play with
their active version or are excluded.\
**Success:** bracket version and pairing summary. Random pairing,
automatic byes, human-team bye priority; house-bot rules pending
decision.

The implemented route uses a trailing slash and exact JSON confirmation.
It draws one open tournament after its stored submission deadline using the
registered teams, pinned valid versions and its verified map pool. It returns
`{bracket, excluded}` and preserves an existing draw on retry. Neither the
manual request nor the automatic scheduler starts a round. Pending checks,
an invalid map pool or lifecycle state return `409`. An unavailable server
engine catalogue returns `503`.

### POST `/tournaments/{id}/rounds/{round_id}/start`

**Purpose:** Start the next sequential round.\
**Access:** assigned Organizer or Admin.\
**Request:** `{"confirm":true,"idempotency_key":"..."}`\
**Success:** round enters `running`; match jobs queued.

The implemented route is `POST /tournaments/{id}/rounds/{round_number}/start/`.
It requires session CSRF and the exact JSON confirmation and idempotency key
above. The server rechecks staff access before replaying a saved response.
Results contain `round_number`, `status` and `job_id` (`null` for a completed
round). A later round whose predecessor is incomplete, a paused round or
invalid pinned files return `409`. Repeating a start queues at most one job.
For a bracket with a stored map pool, the server checks its engine version and
map hashes before accepting a start. A mismatch returns `409` and an
unavailable catalogue returns `503`. Both allow the same key to be retried
after repair. The configured worker rechecks the pool at execution time.

### GET and PUT `/tournaments/{id}/map-pool/`

Admin or explicitly assigned Organizer. GET returns `selected_id`, `version`
and `items` containing the available immutable pool IDs, map names and engine
versions. PUT requires session CSRF and exactly
`{"map_pool_id":"...","expected_version":3}`. It selects an existing pool
under the normal configuration deadline and optimistic version rules. The
generated bracket retains its stored pool. A stale revision or locked
tournament returns `409`. The Organizer round screen uses this endpoint
and the separate confirmed draw and start routes (CN-062).

### GET and POST `/tournaments/{id}/qualification-draw/`

CN-173 (DEC-14). GET: anybody who can see the tournament; returns
`{"draw": null}` or `{"draw": {"id","teams","slots","selected","drawn_at"}}`, and
staff also see `drawn_by`. POST: Admin or the assigned Organizer, session CSRF,
exactly `{"teams":["a","b","c"],"slots":2,"confirm":true}`: the tied registered
teams (at least two) and the free places (at least 1, fewer than the teams). The
system chooses with the operating system's secure random source and stores the
inputs, the selection, the time and the actor once. Repeating the same request
returns the stored draw; any other request returns `409`, as does a draw outside
open registration or after bot versions are pinned for the bracket. A tied team
the draw did not select is left out of the bracket.

When a new draw is recorded, verified members of the tied teams receive a
dashboard notice for their team's outcome. Delivery follows their email
preference. The recorded draw carries a pending delivery flag until the
notices settle, so maintenance can retry the same delivery (CN-191).

### GET `/tournaments/{id}/bracket`

**Purpose:** View bracket and progression.\
**Access:** authenticated tournament participant/staff with access.\
**Success:** bracket, match statuses, scores, advancement.

**Implemented (BIO-603 / CN-034):** `GET /api/v1/tournaments/{id}/bracket/`
returns `tournament_id` and a `bracket` object once a draw is stored. The bracket
contains the recorded draw, registered playoff teams, map-pool ID when recorded,
rounds, pairings, byes, game IDs/status, advancement and champion. The
`maps` object carries the recorded `play`, `tiebreak_normal` and
`tiebreak_final` name arrays in order (CN-081). The `bracket` field is
`null` before a draw. The series includes win counts by side based on
the recorded game outcomes. Raw engine point totals require additional result data.

### GET `/matches/{match_id}`

**Purpose:** Match details/result.\
**Access:** authenticated user with tournament access.\
**Success:** teams, map, status, result, tie-break details, bot version
identifiers; no source code.

**Implemented (BIO-603 / CN-034):** `GET /api/v1/matches/{match_id}/` takes
a game ID exposed by the bracket pairing's `series.games`. The response contains
`tournament_id`, selected `match_id`, `round_number` and the enclosing `series`.
The series reports the two pinned version IDs, maps, ordered game outcomes,
winner/result type, win counts and recorded coin flip when applicable. Each game
has the engine's final `round` and `decided_by` (CN-176): one of
`kill_all_rat_kings`, `more_points`, `more_robots_alive`, `more_cheese`,
`coin_flip` or `resignation`, from a fixed table of the engine's reason lines,
else `null` (a forfeit, an unplayed game or unrecognised text). A drawn/paused
game without a decision has a `null` result. For new clean games with a readable
Battlecode 1.2.6 replay, `team_totals` contains `A` and `B`, each with integer
`robots_alive` and `cheese_reserve`. The worker saves these counters with the
official game, so they remain after replay archive. Games without verified
counters return `team_totals: null`, including older results and forfeits. The
engine's replay contains the inputs to point scoring. Raw paths, diagnostics
and replay availability stay outside this projection.

Both reads use current participant membership, explicit Organizer assignment or
Admin scope. Archived tournaments retain results. Missing, deleted and hidden
objects return the same `404`. Responses are private and non-cacheable.

### GET `/matches/{match_id}/replay`

**Purpose:** Retrieve replay while retained.\
**Access:** authenticated tournament participant/staff with access.\
**Implemented (BIO-605 / CN-032):** `GET /api/v1/matches/{match_id}/replay/`
streams the current vault artifact as an `application/octet-stream` attachment
with a `.bc26` filename and `Cache-Control: private, no-store`. Use the game
`match_id`, distinct from `series_id`; the live match list exposes both IDs.
A session and current verified roster membership, explicit Organizer assignment,
or Admin scope are required. The route verifies the opened file against the
vault digest and rechecks vault archive state before returning the stream.

**Errors:** `401` for no session. A missing vault entry, deleted tournament or
record outside current scope returns the same `404`. A visible archived replay
returns `410`, including for Admins. An indexed replay with a missing or damaged
file returns `503` and records a staff incident. Errors use the shared JSON
envelope even when the client requests `application/octet-stream`.

The archive boundary blocks new downloads. A download admitted before the
archive boundary may already be in progress. The browser player uses this
download and rechecks replay status while open (CN-200). Production object
storage remains follow-up work.

### GET `/matches/{match_id}/replay-status/`

**Implemented (BIO-705 / CN-054):** The caller must have current access to the
official game. Returns an object with `status` set to `available`, `pending`,
`unavailable` or `archived`. An unfinished game without an indexed replay
returns `pending`; a finished game without a usable index entry returns
`unavailable`. Current tournament archive returns `archived`. Foreign,
deleted and unknown matches share `404`. This status reads the vault index.
The download route verifies the actual bytes and records damaged-file incidents.

### GET `/matches/{match_id}/logs/`

**Implemented (BIO-605 / CN-046):** Returns the official game's redacted
structured log. The default is the newest recorded attempt with a log.
Pass `attempt` from 1 to 100 to select an earlier attempt. The response
contains `match_id`, `tournament_id`, `attempt` and ordered `items`.

Current members of the two playing teams see shared events and only their
own side's output and usage. An explicitly assigned Organizer sees both
teams. An Admin also sees allowlisted diagnostic fields. The API checks
the worker's recorded size, SHA-256, game, attempt and trace identity before
projecting the log. Host paths, raw worker diagnostics and the storage
metadata are excluded. A retained log restored under a new service directory
passes the same verification using its game and attempt location (CN-102).

An unavailable log reference, missing game or unauthorized scope returns
`404`. An attempt log expires 90 days after its recorded completion, and
an authorized request for it returns `410 EXPIRED` even before the next
maintenance pass. A log within its retention window that fails verification
returns `503`. Authorized readers can access retained logs after tournament
archive. Replay purge follows the separate archive rules above.

The browser match log screen uses this endpoint with the current session.
It opens the latest recorded log and accepts an explicit attempt number
(CN-071).

## 7. Notifications and audit --- BIO-EPIC-04/06

**Implemented recipient subset (BIO-607 / CN-030):** the notification routes
below use canonical trailing slashes and the existing shared notification store.
The session account must have the explicit operator-provisioned participant
roster link described in CN-028. No recipient ID comes from the request or from
the Django account's numeric ID.
Unlinked and staff accounts return `403` on the participant inbox routes.
Staff notices and the Organizer decision feed have their own scope below.
Anonymous requests return `401`. Link changes take effect on the next request. Personal notices remain
recipient-owned after tournament scope ends; filtering a nonexistent tournament
returns an empty feed without disclosing its existence.

### GET `/notifications`

**Purpose:** List current user's notifications.\
**Access:** linked authenticated recipient, as above.\
**Query:** optional `limit` (1–200, default 50), `offset` (0–2147483647,
default 0), `unread_only` (`true` or `false`, default `false`) and
`tournament_id` (safe opaque identifier). Unknown/repeated parameters and invalid
values return `400`.\
**Success:** `200 {"items":[],"total":0,"unread":0}`. Items contain `id`,
`tournament_id`, `event_type`, `title`, `body`, `created_at`, `read`, `read_at`
and `email_status`. A match-result notice also carries `result_match_id` if
the recipient remains a verified member of the team that received the notice
and the official game is accessible. It links to the series' last recorded
game. The field is omitted when the link is unavailable. Archive retains
access to authorized results. Delivery errors, provider metadata, event keys and recipient
IDs are excluded. Sort is newest first, then ID for equal timestamps. `total`
counts the filtered feed before paging; `unread` counts unread items in the
tournament filter before the `unread_only` filter and paging.

This is the existing library's bounded offset pagination, which CN-154 made the
API standard. Pages are independent reads; concurrent new notices can shift
offsets. This feed reports `total` instead of `next_offset`.

### PATCH `/notifications/{id}`

**Purpose:** Set read/unread state.\
**Access:** linked recipient only, including for same-team notices.\
**Request:** exactly `{"read":true}` or `{"read":false}`, with a JSON boolean.\
**Success:** `200`, the updated notification in the same item format. Repeating
the same state preserves `read_at`; setting unread clears it. Missing/foreign
IDs receive identical generic `404` errors. Mutations require session CSRF and
JSON (`415` for unsupported media, `400` for malformed/invalid bodies).

### GET `/me/notification-preferences`

**Purpose:** Read current recipient's email preference.\
**Access:** linked authenticated recipient.\
**Success:** `200 {"email_enabled":true,"dashboard_enabled":true}` by default.

### PATCH `/me/notification-preferences`

**Purpose:** Configure email preference.\
**Access:** linked authenticated recipient; session CSRF required.\
**Request:** exactly `{"email_enabled":false}` or `{"email_enabled":true}`
as JSON. Extra fields, non-boolean values and dashboard-disable attempts return
`400`; unsupported media returns `415`.\
**Success:** `200`, the preference object above. Dashboard notifications remain
mandatory. The sender rechecks the same preference after address lookup and
before provider handoff (CN-110). Disabling email keeps dashboard notices.
Changes and their preference audit share the notification-store transaction.
Store/audit capacity conflicts return `409` and roll back the preference.

Both PATCH routes set an absolute state and are naturally idempotent; this
slice needs no idempotency-key receipt. Every response uses CN-029's fresh
request ID and `private, no-store`; errors use the shared envelope. No SQL/JSON
cross-store transaction or full notification database migration is claimed.

### GET `/organizer/approval-notices/`

The creating Organizer can read up to 20 recent decisions for tournaments
with a current explicit assignment. Approvals and rejection reasons come
from the saved review history. An approval after resubmission leaves prior
rejections in the recent history. Each item includes `id`, `tournament_id`,
`tournament_name`, `decision`, `created_at` and nullable `reason`. Reviewer
IDs are excluded. Results are newest first, with tournament ID and review
sequence breaking timestamp ties. Other authenticated roles receive `403`.
Decisions on deleted tournaments or revoked assignments are omitted. This
dashboard feed is read-only and uses `private, no-store` (CN-088).
The participant inbox and account settings use these endpoints (CN-031/069).
See the [frontend guide](../frontend/README.md).
Deadline changes publish participant notices (CN-041). Verification and
password recovery are mandatory account messages with independent sender
hooks (CN-154/172/184). Deployment requires the selected email provider.

### GET `/staff/notifications/`

The staff inbox combines committed dispute filings and Organizer approval
decisions in a read-only list with `private, no-store` (CN-192).
Admins see dispute filings from all current tournaments. Organizers see
filings under their current assignments and review decisions for tournaments
they created and still manage. Deleted tournaments are excluded. Other
authenticated roles receive `403`.

The response is `{items, next_offset}` and accepts only `limit` and
`offset` as above. Entries are newest first with deterministic source and
event tie breaks. Each item has `id`, `kind`, `tournament_id`,
`tournament_name` and `created_at`. Items of kind `dispute_opened`
include the dispute `title`. Items of kind `tournament_approved` or
`tournament_rejected` include a nullable `reason`. Case descriptions,
comments, account IDs and email delivery details are omitted.

### POST `/tournaments/{id}/announcements/`

**Implemented (BIO-607 / CN-052).** Current Admin or assigned Organizer,
with session CSRF and a safe `Idempotency-Key` of 1–128 characters. Send an
exact JSON object with `headline` (up to 120 characters) and `message`
(up to 2,000 characters). Both are nonempty plain text without control
characters. The server trims surrounding whitespace.

**Success:** `201` with `id`, `recipients` and `email_queued`. The server
selects verified roster accounts for that tournament. Each gets one dashboard
notice, and accounts with email enabled get one queued email. An empty
audience returns zero counts. The author, event ID and counts are recorded
in staff audit alongside the inbox entries, delivery queue and retry receipt
in one notification-store transaction. The audit omits announcement text.

The key is scoped to the author and tournament. Retrying the same text
returns the original counts without adding recipients or queuing again.
Changing the text with that key returns `409`. The tournament must be
approved, registration open, running or completed on every attempt.
Unavailable lifecycle states and capacity conflicts return `409`.
Hidden, deleted and missing tournaments share `404`. The staff console
uses this route from `/announcements/new` (CN-057). Real email delivery
remains follow-up work.

### GET `/tournaments/{id}/audit-logs/` and GET `/admin/audit-logs/`

**Implemented (BIO-610 / CN-042):** Read-only audit across PostgreSQL feature
actions and existing tournament, registration, submission and notification
audit stores. BIO-407 / CN-048 and CN-050 add official series history and
match, queue and replay incident events. Both routes return `items` and a
nullable `next_offset`.
The optional parameters are `limit` (1–200, default 50) and `offset`
(0–2147483647). Records are ordered newest first with a deterministic
source and sequence tie-break. Appends can shift offset pages.

The tournament route uses current verified roster or explicit Organizer scope.
Participants see public lifecycle events, their own teams' upload/verdict
metadata, disputes and official series history. Assigned Organizers see
tournament staff activity and official series history. Incident openings and
resolutions are visible to Admins. The global route additionally accepts
`tournament_id`, including IDs of deleted tournaments with retained audit.
Missing and hidden scoped tournaments share `404`. Archive retains access
for currently authorized roles.

Records contain `id`, `source`, `action`, `created_at`, `tournament_id`,
an explicit `detail` projection and a role-appropriate `actor_id` for staff.
Series records include the series ID and stage, with a stored coin-flip ID
and winning side and team for a flip. Incidents include their ID, type and
`incident_source` (`match`, `queue` or `replay`), plus game ID, job ID and
kind, or attempt count when recorded. Match and round-job events use the
stored bracket, and submission-check jobs use the stored version's tournament.
Replay incidents use the vault index's tournament ID. Unassigned events
appear only in the unfiltered Admin feed.
Free-form reasons, invitation/provider credentials, source and host paths are
excluded. Private/no-store and the shared error envelope apply.

Admins and assigned Organizers can open the paginated tournament feed from
tournament settings. The global Admin audit view retains its exact
tournament-ID filter (CN-058/073).

## 8. Internal match-worker contract (not public API)

The worker interface should be implemented behind a queue/job boundary,
not exposed as a public HTTP endpoint.

**Input fields:** - `match_id` - `tournament_id` - `map_id` / immutable
map version - `engine_version` - `runtime_image_digest` - two immutable
`submission_id`/version references - seed - resource-limit profile ID -
attempt number - trace/correlation ID

**Worker output fields:** - `execution_status`:
`completed | bot_failure | platform_failure` - winner/loser or tie - bot
failure reason where applicable - engine exit status - resource usage
measurements - replay artifact reference - structured logs - map, seed,
runtime and submission versions echoed back

**Critical rules:** - Never trust a worker-supplied team or submission
relationship without validating against the match record. - A bot
failure is a game result; a platform failure is a retryable
infrastructure incident. - Platform retry uses the same map and bot
versions with a new seed. - Retry cap alerts Admin. - Worker jobs must
be idempotent; duplicate delivery must not publish duplicate results or
advance a bracket twice.

## 9. Contract rules and unresolved decisions

1.  Confirm auth/session model, upload size, roster file format, and
    storage strategy. Pagination is settled (§1).
2.  Confirm whether invitation codes are per participant or team.
3.  Confirm participant upload authority (captain-only or all members).
4.  Confirm whether manual activation endpoint is needed; automatic
    latest-valid activation is the expected rule.
5.  Confirm exact worker retry attempt count.
6.  Confirm what match logs participants may view versus staff
    diagnostics.
7.  Confirm whether live match state requires a websocket endpoint.
8.  API must never return another team's source file or a long-lived
    public storage URL.
9.  Use optimistic concurrency for settings/bracket state where
    concurrent edits could corrupt tournament state.
10. All important mutations must create immutable audit events and
    notification events where required.
11. `[DECIDE]` One role or multiple roles, staff/participant combinations
    and permission composition; initial Admin/staff account provisioning
    and recovery. CN-026's Admin-only grant/assignment control, last-Admin
    protection and creator/revocation rules are proposals awaiting review.

## 10. Reusable implementation prompt

Implement the API contract for the current Jira epic only. Preserve the
stated HTTP method, route, role, scope, state transition, and error
behavior. Enforce permissions on the server. Do not leak source files,
invitation secrets, or personal data. Add request/response validation
and tests for both allowed and denied cases. Treat `[DECIDE]` items as
unresolved and do not silently choose a behavior. For worker
integration, inspect the real Battlecode runner interface rather than
inventing engine APIs.


## 11. Implemented feature API — CN-028 / CN-029

The owner activated BIO-REQ-19–23 and selected Django/DRF/PostgreSQL with a React
frontend. The authoritative implemented route table, session/CSRF behavior,
private access rules and request shapes are in the
[web application README](../backend/webapp/README.md). These routes are a tested
feature slice; older endpoint groups above remain proposed unless implemented.
Canonical new paths use a trailing slash except `analytics.csv`.

- GET/HEAD `/health/` checks process liveness and `/ready/` probes PostgreSQL.
- Session lifecycle: GET `/auth/session/`, POST `/auth/login/`, POST `/auth/logout/`. The session read also carries `source_url`, the configured source address or `null` (CN-171).
- GET `/tournaments/` lists current accessible records.
- GET `/dependencies/` is public. It returns `items` with a `name`, exact
  `version`, reviewed `sha256` and `description` for each verified release,
  plus the interim `max_files` and `max_bytes` limits. A bundle may declare
  one version per name in `requirements.json`. Stored bundles keep their
  original release pins.
- GET `/tournaments/{id}/live/` supplies numeric board snapshots and safe match metadata, with current authorization on every poll, private/no-store cache policy and 410 after archive. The `board.teams` rows report the actual `alive_kings` count and the separate `cheese_reserve` (CN-107). `board.cheese_mines` lists coordinate pairs from the engine map and is empty for snapshots recorded before CN-115. A board has `delayed: true` when it is unfinished and its snapshot is more than five seconds old on the server clock (CN-108). Damaged frame metadata leaves `board` null with match metadata still available (CN-117).
- `board.traps` lists traps present at the end of the captured round (CN-193). Each entry contains integer coordinates `x` and `y`, owner `team` (1 or 2) and `kind` (0 for rat trap, 1 for cat trap). Both teams can have a trap on one tile. Snapshots recorded before CN-193 yield an empty list.
- GET `/tournaments/{id}/analytics/` and `/analytics.csv` expose results-derived team/version/map/round and failure/timing statistics. No source, host path or bot output is included.
- GET/POST `/tournaments/{id}/teams/{team}/submissions/` and GET `/tournaments/{id}/submissions/{version}/download/` implement team-private history, captain upload using the stored deadline, queued validation and authorized source/bundle delivery. POST accepts one multipart `file` and requires `Idempotency-Key`.
  Successful downloads stream the bounded, verified bytes as `bot.py` or
  `bot-bundle.zip` with an exact `Content-Length` and `private, no-store`
  (CN-085). Staff access remains audited.
- GET `/tournaments/{id}/disputes/` takes `limit` (1–200, default 50) and `offset`, refuses other parameters and returns `items` with a nullable `next_offset`, newest first (CN-163).
- GET/POST `/tournaments/{id}/disputes/` and `/disputes/{uuid}/` support match-bound team-private review. Creation body: `series_id`, `title`, `description`. Update body: `expected_version` and either `message`, or staff `status` plus `resolution`. Both mutation forms require `Idempotency-Key`; state/event/audit/receipt persistence is one PostgreSQL transaction. Closing a review does not change match results or replay a game.
- GET `/tournaments/{id}/dispute-notices/` returns `{items: [...]}` with up to three committed events, newest first with descending event ID for timestamp ties. Current Admins and assigned Organizers see `opened` events. Current verified participants see `status_changed` events for visible own-team disputes. Each item includes `id` (integer event ID), `kind`, `title` and ISO 8601 `created_at`. A scoped read uses `Cache-Control: private, no-store`. Full reasons and comments are available from the scoped dispute detail route.
- A committed staff status change also publishes a `dispute_status_changed`
  participant inbox notice to current verified members of the filing team with
  active linked participant accounts (CN-210). Email follows each member's
  preference. Both copies direct the recipient to the signed-in dispute view.
  The event key keeps publication idempotent after a retry.
- GET `/admin/operations/` returns Admin-only counts, incident metadata, dead
  jobs and recent feature audit events. Recoverable match incidents include
  `can_resume: true`, `tournament_id` and `round_number`. Eligible dead jobs
  include `revive_incident_id`.
- POST `/admin/operations/matches/{id}/resume/` and POST
  `/admin/operations/jobs/{id}/revive/` require a current Admin session, CSRF,
  and JSON with `confirm: true`, the latest `incident_id` and a single-line
  `reason` of 1–500 characters. Both return `job_id` and `status` on success.
  Resume also returns `match_id` with status `retry_queued`. Revival returns
  the original job with status `queued`. An unknown target returns `404`.
  A stale incident, ineligible target or competing live job returns `409`.
  The Admin audit feed records the resolution actor, time and reason.
- POST `/admin/operations/incidents/{id}/close/` requires a current Admin
  session, CSRF and JSON with `confirm: true` and a single-line `reason`. It
  returns `incident_id` and `status: resolved` and changes no match, job or
  replay. It accepts a replay incident other than `purge_failed`, a damaged
  submission file incident (CN-224) and a dead job incident whose job can no
  longer be revived; incident rows carry
  `can_close`. Anything else, including a closed incident and every match
  incident, returns `409`. An unknown ID returns `404` (CN-223).

Existing core stores remain JSON. Native Django accounts/sessions plus operator
roster links and Organizer assignments provide current scope for these routes;
public account registration/recovery, global role APIs and the full CN-026
administration/concurrency contract are still open. No full BIO-403 migration,
production hosting, provider integration or complete backend is claimed.

## Staff authenticator codes (CN-230)

- POST `/auth/login/` also accepts `code`. An enrolled Admin or Organizer without a
  right code gets `401` `SECOND_FACTOR_REQUIRED` and no session.
- The session and login responses carry `user.second_factor`: `setup` or `verify`
  when the account must still act. Until then other routes answer `403`
  `SECOND_FACTOR_REQUIRED`.
- GET `/me/second-factor/` returns `applies`, `enabled`, `required`, `pending` and
  `backup_codes_left`. POST `{"password":"..."}` (staff only) returns a new
  `secret` and `uri`.
- POST `/me/second-factor/confirm/` `{"code":"123456"}` turns it on and returns
  `backup_codes` once, with a new `csrf`.
- POST `/me/deletion-request/` now needs `{"confirm":true,"password":"..."}`.
