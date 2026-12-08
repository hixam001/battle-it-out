# Interim service runner (BIO-409; CN-027)

Four separate single-host processes run the service libraries. The
[local worker VM](worker_image/README.md) packages the pinned Linux runtime.
Production persistence, deployment and provider/channel selection still need
DEC-11.

The [operations runbook](../../docs/OPERATIONS_RUNBOOK.md) covers triage,
deadline requests, purge recovery and isolated restore rehearsals.

| Role | Work |
|---|---|
| `worker` | Existing queue worker, sandbox enabled, verified bot runtime, notification hooks always on. Trial and tournament games share `host.lock`. |
| `maintenance` | `scheduler.tick` with the official registration store, notifications and replay vault: deadline draw/completion, recover unqueued checks, collect replays, retry interrupted purges and remove expired match and trial logs. Never starts a round. |
| `emails` | `deliver_emails` through a configured adapter; its existing preference, lease, backoff and retry rules apply. |
| `alerts` | Retry pending match, queue and replay incidents, plus failed/no-address emails through a configured Admin channel. This also recovers incidents after a worker dies. |

Run from the repository root using the project interpreter:

```bash
backend/.venvs/py3.15/bin/python -m backend.services.runner --config /absolute/path/services.json maintenance --once
backend/.venvs/py3.15/bin/python -m backend.services.runner --config /absolute/path/services.json worker --once
backend/.venvs/py3.15/bin/python -m backend.services.runner --config /absolute/path/services.json emails --once
backend/.venvs/py3.15/bin/python -m backend.services.runner --config /absolute/path/services.json alerts --once
backend/.venvs/py3.15/bin/python -m backend.services.runner --config /absolute/path/services.json status
backend/.venvs/py3.15/bin/python -m backend.services.runner --config /absolute/path/services.json check-worker
```

Remove `--once` to poll. A worker's one-shot drains jobs currently due; other
roles perform one pass. Recurring maintenance/email/alert passes default to 60
seconds, an **interim operator setting**, not an approved service-level target.
Each pass emits JSON counts; `status` reports queue counts, open/unalerted
incidents and email states without importing adapters. Fatal errors exit 2 and
log only the exception class, since adapter messages may contain credentials.
Maintenance removes raw server and runner logs and structured match logs from
recorded attempts 90 days after completion. It reports
`expired_match_logs_removed` and `match_log_purge_failures`; subsequent passes
retry filesystem failures. The attempt records and replay files remain governed
by their existing retention rules.
Worker validation trials use the same 90-day window measured from each
log's modification time. Maintenance reports `expired_trial_logs_removed`
and `trial_log_purge_failures`.
A one-shot worker exits 1 if any job ends dead or stale. A blocked tournament
remains an incident for the next pass; it does not stop other tournaments.

Backup expiry is an operator command for a private backup root. The
[backup and restore runbook](../../docs/OPERATIONS_RUNBOOK.md#backup-and-restore-rehearsal)
covers the 30-day cutoff, dry run, locking and recovery rehearsal.

`check-worker` verifies the configured Python family and pinned packages,
the engine JAR SHA-256, the default trial map and a minimal Python start
in the sandbox. It prints JSON with `ready` and the check results.
With PostgreSQL worker stores enabled, `postgres_stores` reports whether
their required tables and initial state are readable (CN-136). Run the
check in the configured service environment with psycopg installed.
Failed checks exit 2. A missing or changed JAR fails `engine_artifact`,
and a damaged map catalogue fails `engine_catalogue`. The preflight
creates no service state. The engine smoke test also verifies Gradle game
startup and the full match path.

Copy [config.example.json](config.example.json) to an operator-owned location
and set paths. Paths are absolute or relative to the **configuration file**.
`engine_jar` must point to the installed **1.2.6** engine JAR used by the
launcher. Worker startup checks the recorded release digest. The service
checks stored map-pool hashes at draw time and before
the worker plays a pooled round. A mismatch fails the queue job under its
normal retry policy before recording a game attempt. Restore the expected
JAR to let the next retry run. The service reads the configured JAR directly.
`python_version` must be a tested minor in `versions.lock.json` and defaults to
its primary. Worker startup checks the installed packages/scaffold through
`launcher.verify`; each bot still runs under the existing sandbox/limits.
Use the primary project interpreter for the service itself.

All roles must share the same private `data_dir`, owned by their unprivileged
service user. Its layout matches `work_queue.service`: `registry.json`,
`submissions/`, `queue.json`, `matches.json`, `tournaments.json`,
`registration.json`, `notifications.json`, `host.lock`, and `out/`. The vault
uses `replays/` and `replays.json`; successful failed-email alert receipts use
`email-alerts.json`. Use these same vault paths when the application calls
`tournaments.archive`. Maintenance retries pending deadline and qualification
draw notices. It reports `deadline_notices_pending` and
`qualification_notices_pending`. The CLI creates new state under umask `0077` and makes
new data directories private; existing directory permissions are the operator's
responsibility. Store files are trusted application state, never uploads.

An exclusive role lock prevents a second instance of that role, including
one-shot runs, from sharing the data directory. Other roles remain independent,
so a match, email-provider wait or alert-channel wait does not delay deadline
processing. Do not run the legacy worker CLI alongside the new worker, or run
manual outbox/alert callers concurrently with these services. First SIGTERM or
SIGINT drains the current pass/job and wakes an idle wait; a second signal
interrupts it and the worker hands its queue job back. Interrupted matches still
have the existing attempt-lease and runner-attribution limitations. A graceful
stop may take an entire round; operators should plan shutdowns accordingly.

Provider configuration is executable trusted operator code. An optional
`adapter_factory: "installed_module:build_adapters"` imports a no-argument
factory returning a dictionary of callables:

```python
def build_adapters():
    return {
        "send": provider_send,            # message -> provider ID (or None)
        "address_of": account_address,    # user ID -> address (or None)
        "alert": admin_alert,             # incident summary -> None on successful handoff
    }
```

`send` and `address_of` must appear together; `alert` is optional. The factory
is loaded only by email and alert roles. Supply only the needed callables for a
deployment; keep credentials in its protected environment/secret mechanism,
outside the repository and JSON configuration. Do not choose adapter modules
or recipients from participant input. `registration.official_email` can supply
participant addresses; a production account directory must also cover staff.

The email message contains `to`, `subject`, `text`, `idempotency_key`; raise
`notifications.Permanent` only for a nonretryable failure. Alert summaries
contain incident ID/type and available job/match/submission/tournament IDs and attempt
count. They exclude free-form incident/provider text and addresses. The Admin
recipient/channel is the adapter's responsibility. Treat incident ID (with type
if needed) as its idempotency key. Delivery is **at least once**: a crash after
external handoff but before the receipt can repeat it. Failed alert calls keep
incidents pending; adapter exception text is not persisted by this wrapper.
Failed emails stay discoverable across service restarts until alert handoff
succeeds; dashboard copies survive email failure.

### PostgreSQL notification storage rehearsal

The web application and service processes can share PostgreSQL storage for
notifications and their delivery outbox (CN-122). Migrate the application
database through `0004_notification_store`, quiesce notice writers and set
`BIO_NOTIFICATION_STORE_DSN` in their protected environment. Initialize the
target from the private notification snapshot before starting those processes.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py import_notifications \
  /private/service-state/notifications.json
```

A new empty development installation can use `import_notifications --empty`.
Repeating the same import is safe. The command checks existing target state
and refuses to replace it when it has changed. Run the web, worker,
maintenance, email and alert processes with the same database setting; their
Python environment needs the existing psycopg dependency. The file-backed
setup remains the default.

### PostgreSQL work queue rehearsal

The web application, worker and maintenance processes can share PostgreSQL
queue storage (CN-123). Apply Django migration `0005_work_queue_store`,
quiesce queue writers and configure `BIO_WORK_QUEUE_DSN` in each process's
protected environment. Initialize the migrated database from the existing
private queue state.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py import_work_queue \
  /private/service-state/queue.json
```

Use `import_work_queue --empty` for a new empty development queue. Matching
imports can be repeated and target changes are preserved. The configured
service environment needs psycopg. Keep the service directory for the
remaining state and the existing single-host engine lock.

### PostgreSQL tournament storage rehearsal

The web application, worker and maintenance processes can share tournament
state in PostgreSQL (CN-126). Apply Django migration `0006_tournament_store`,
quiesce tournament writers and configure `BIO_TOURNAMENT_STORE_DSN` in the
protected environments of all processes that access this state.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py import_tournaments \
  /private/service-state/tournaments.json
```

Use `import_tournaments --empty` for a new empty development installation.
The command preserves lifecycle and deadline history, including notices
awaiting publication and earlier request receipts. It safely repeats an
identical import and refuses to overwrite newer state.

### PostgreSQL registration storage rehearsal

The web application and service processes can share registration storage in
PostgreSQL (CN-127). Apply migration `0007_registration_store`, stop
registration writers and configure `BIO_REGISTRATION_STORE_DSN` in the
protected environment of every process that uses the roster.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py import_registration \
  /private/service-state/registration.json
```

Use `import_registration --empty` for a new empty development installation.
An identical private snapshot can be imported again. The command refuses to
overwrite changed PostgreSQL state. It preserves claim attempts, invitation
hashes, pending and verified memberships, import receipts and audit.
Keep these data subject to the existing private backup controls.

### PostgreSQL submission registry rehearsal

The web application and service processes can share submission metadata in
PostgreSQL (CN-130). Apply migration `0008_submission_registry_store`,
quiesce writers and configure `BIO_SUBMISSION_REGISTRY_DSN` in the protected
environment of each process that uses the registry.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py import_submission_registry \
  /private/service-state/registry.json
```

Keep the existing private `submissions/` directory with the database.
The import copies metadata, including validation history and pinned versions.
Validate source hashes and a scoped download before restarting. An identical
import can be repeated, and the command refuses to replace changed target
state. Use `import_submission_registry --empty` for a new installation.

### PostgreSQL replay index rehearsal

The web application, worker and housekeeping can share the replay index
in PostgreSQL (CN-131). Apply migration `0009_replay_index_store`, stop
index writers and use the same `BIO_REPLAY_INDEX_DSN` in their protected
environments.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py import_replay_index \
  /private/service-state/replays.json
```

Use `import_replay_index --empty` for a new installation. An identical
import can be repeated, and changed target state is preserved. Keep the
existing private replay folders and local lock directory in the service
data root. The migration preserves archive markers and purge history.
Housekeeping still removes a restored replay belonging to an archived
tournament.

### PostgreSQL match orchestration rehearsal

The web application, worker and maintenance roles can store match
orchestration records in PostgreSQL (CN-132). Apply Django migration
`0010_match_orchestration_store`, stop writers and configure
`BIO_MATCH_STORE_DSN` in the protected environment of each process.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py import_match_store \
  /private/service-state/matches.json
```

Use `import_match_store --empty` for a new installation. Identical imports
can be retried and an existing newer store is preserved. Keep the private
attempt logs and replay files at the configured service root and keep the
existing host-level engine lock. The import preserves map checksums,
match leases and attempts, official bracket and series state and incidents.

### PostgreSQL email-alert receipt rehearsal

The alerts role and Admin Operations can share the PostgreSQL receipt table
(CN-121). The regular file-backed setup remains the default. The selected
PostgreSQL database must have Django migration `0003_email_alert_receipt`
and the alert process must use the web Python environment, which has psycopg.

For a staging rehearsal, stop alert delivery and set
`BIO_EMAIL_ALERT_RECEIPTS_DSN` in the protected process environment. Point it
to the project's migrated PostgreSQL database. Copy the existing receipt file
into that table with the web interpreter before restarting the alerts role.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py import_email_alert_receipts \
  /private/service-state/email-alerts.json
```

The command reports inserted and existing counts. Repeating it preserves
the timestamps already in PostgreSQL. Configure the same receipt database
for Django and for the alerts and status commands. Keep the existing
service data directory for the other legacy stores. The outbox uses the
notification storage selected above.

With `adapter_factory: null`, email and alert passes report `configured: false`.
They neither claim deliveries nor acknowledge incidents. This is an explicit
unconfigured state, not evidence of a real email or Admin notification. A real
provider/channel and outage drill remain open; no provider was contacted in
verification of this task.

[battle-it-out@.service](battle-it-out@.service) is a **reviewable systemd
template**, not an installed/deployed unit. Adapt its user/group, repository,
configuration and interpreter paths; provision the existing launcher dependencies
(JDK 21+, bubblewrap, user namespaces, project venvs, Gradle caches and engine)
for that account first. The four instances are `battle-it-out@worker`,
`battle-it-out@maintenance`, `battle-it-out@emails`, and `battle-it-out@alerts`.
Install the [journal retention drop-in](journald@battle-it-out.conf.d/50-retention.conf)
with the units and follow the [retention procedure](../../docs/OPERATIONS_RUNBOOK.md#match-validation-trial-and-service-log-retention).
Install the [worker limits drop-in](battle-it-out@worker.service.d/10-limits.conf)
as `/etc/systemd/system/battle-it-out@worker.service.d/10-limits.conf`, then run
`systemctl daemon-reload`. A system service has no user systemd manager, so the
launcher cannot create a cgroup per team there (match results report
`"cgroup": false`); the drop-in is the host's ceiling for the whole worker. Its
values are interim.
Use `journalctl --namespace=battle-it-out -u battle-it-out@worker` to read
worker service output.
`KillMode=mixed` signals only the main process at first; `TimeoutStopSec=infinity`
lets a round drain without systemd killing its bot runners. Forced termination
requires operator judgment. The local two-tournament integration sends
SIGTERM during a native game and verifies the first round drains before
a replacement claims the next round (CN-116). A separate local systemd
rehearsal verifies automatic restart after abrupt loss during a native game
and recovery across both PostgreSQL leases (CN-211). Target-host acceptance
remains open. [Run the native restart rehearsal](../webapp/README.md#native-worker-supervision-rehearsal).

```bash
backend/.venvs/py3.15/bin/python backend/run_tests.py backend.services
backend/.venvs/py3.15/bin/python backend/run_tests.py backend.services --integration
```

The integration scenario launches the new CLI as separate processes, checks two
bots with real sandboxed games, excludes a third registered team without a bot,
draws without starting a round, plays the Organizer-started final, stores real
replays, repeats the work without replaying games, and archives with deletion
verified on disk. All state and output stay in temporary directories. This does
not close the execution gates, production deployment or full TC-05/TC-08.
