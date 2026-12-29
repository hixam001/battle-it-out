# Threat model

Scope: this repository at `origin/main` commit `dc5e81f` plus the audit branch
`BIO-EPIC-08-security-audit-hardening`. Nothing is deployed, and no hosting, email provider or
object storage has been chosen, so everything about a target environment is unverified.

## Components

| Component | Where | Runs as | Holds |
|---|---|---|---|
| Web API | `backend/webapp` (Django 6.1, DRF) | web process | sessions, password hashes, access to every store |
| SPA | `frontend` (React, built by Vite) | browser | nothing durable; session cookie is HttpOnly |
| Database | PostgreSQL | database server | accounts, roster, submissions index, queue, results, audit |
| File storage | `BIO_DATA_DIR` | local disk | bot source, replays, match logs |
| Worker | `backend/services/runner.py worker` | systemd unit | database DSNs in its environment |
| Engine server | Battlecode 1.2.6 (Java, via Gradle) | child of the worker | one game |
| Bot runners | two Python processes | bubblewrap sandbox each | one team's source |
| Router | `backend/match_runner/sandbox.py` | inside the worker | the only path between runners and engine |
| CI | `.github/workflows` | GitHub-hosted runners | disposable fixtures only |

There is no payment, billing, AI/LLM, mobile or third-party webhook component.

## Actors, from most to least dangerous

1. **Bot author.** Any team captain. Their Python runs on our host. The engine's Python
   restrictions do not hold: bot code can reach `__import__` and the real `os` module
   (`backend/match_runner/tests/bots/escape_py/bot.py` does it on purpose). The operating-system
   sandbox and the router are the only real boundary.
2. **Signed-in participant** acting through the API.
3. **Anonymous network client** of the web API, or of any port the worker opens.
4. **Organizer** assigned to one tournament, trying to reach another.
5. **Administrator** is trusted. Compromise of an administrator account is compromise of the platform.
6. **Operator with host access** is trusted.

## Assets

Database credentials and the Django signing key; password hashes; roster emails; teams' unreleased
bot source; match results and the bracket; replays and match logs; worker availability during an
event.

## Trust boundaries and the control at each

| Boundary | Control | Findings |
|---|---|---|
| Bot code → worker host | user, PID, network, IPC and mount namespaces; read-only filesystem; seccomp; resource guard; minimal environment | SEC-001, SEC-002, SEC-019 |
| Bot code → match result | router rebuilds every frame, enforces turn order, host-side deadline, output budget; the launcher trusts neither a runner's exit status nor its records, and bot text cannot start an engine log line | SEC-003, SEC-020 to SEC-022 |
| Network → engine server | none in the engine (listens on all interfaces); the launcher rejects a game that bypassed the router | SEC-004 |
| Browser → API | session cookie, CSRF, object-level checks in each view, rate limits | SEC-005 to SEC-008, SEC-010, SEC-011 |
| API → database | ORM and parameterised psycopg queries; one database role per deployment | SEC-009 |
| Participant → another team's data | `D.tournament`, registry `_can_read`, replay vault, per-side log filtering | none found |
| Staff → another tournament | organizer assignment checked per tournament | none found |
| Repository → build | SHA-pinned actions, checksum-verified engine and Gradle, locked npm packages | SEC-015, SEC-016 |

## Database access model

Clients never receive database credentials: the browser talks only to the API. PostgreSQL
row-level security is not used. The equivalent control is server-side authorization in the API,
with one application database role. This is appropriate for this architecture, and its limit is
plain: any process holding the role's credentials can read every row. That is why SEC-001 is
Critical.

## Abuse cases considered

| Abuse | Result |
|---|---|
| Bot reads secrets from the host | was possible (SEC-001), fixed |
| Bot takes the worker down | was possible (SEC-002, SEC-003), fixed with the limits noted there |
| Bot reads the opponent's source | blocked: separate processes, only its own folder mounted |
| Bot forges engine output or the other team's moves | blocked by the router (earlier review SR-01 to SR-07) |
| Losing bot has the match awarded to itself | was possible (SEC-020), fixed |
| Losing bot voids the match instead of losing | was possible (SEC-021, SEC-023), fixed; what remains is under SEC-022 |
| Hostile bot has its opponent charged | was possible (SEC-035), fixed |
| Outsider plays the engine's client and picks a winner | detected and discarded (SEC-004); blocking needs a firewall |
| Captain floods uploads to delay a round | was possible (SEC-007), fixed |
| Bot keeps its check from finishing to block the draw | was possible (SEC-024), fixed |
| Small upload uses up the web process | was possible (SEC-025), fixed; checked in a limited process |
| Participant reads another team's submissions, logs or replays | blocked; existing permission tests pass |
| Password guessing | rate limited; one bypass fixed (SEC-005) |
| Someone else registers a participant with their invitation code | possible for whoever holds the code and address, staff with the sheet included; accepted when email verification became optional (CN-231, owner decision). A password reset recovers the account |
| Race on activation, deadline lock, round start, queue claim | serialised by store transactions and advisory locks; no defect found |

## Not covered

Kernel, bubblewrap, JVM or engine vulnerabilities; physical and cloud account security; denial of
service by network volume; anything about a host, proxy, TLS certificate or backup destination that
does not yet exist.
