# Interim operations runbook

The current single-host setup uses the Django feature API, PostgreSQL and the
[service runner](../backend/services/README.md) for workers, deadlines, email and
alerts. The web app and the four services share one private state directory.
Use these procedures for the local/reference setup. Record the target host,
release, service account and config path before adopting them on a managed host.

## Triage

1. Record the time in UTC, service role, affected tournament/match/job ID and the
   API request ID when available. Use the protected incident record for logs
   and identifiers. Keep credentials, source, roster records and provider
   payloads out of shared incident messages.
2. Sign in with the platform Admin account and open **Operations** (`/admin`) in the
   competition console. Review worker and delivery counts, open incidents,
   dead jobs and recent feature audit events. The page reads the current
   state. Refresh it after a service intervention.
3. From the repo root and under the service account, run the status and
   web checks. Replace the configuration path with the approved local one.

   ```bash
   BIO_SERVICE_CONFIG=/absolute/path/services.json
   backend/.venvs/py3.15/bin/python -m backend.services.runner \
     --config "$BIO_SERVICE_CONFIG" status
   backend/.venvs/py3.15/bin/python -m backend.services.runner \
     --config "$BIO_SERVICE_CONFIG" check-worker
   curl --fail-with-body --silent --show-error \
     http://127.0.0.1:8000/api/v1/health/
   curl --fail-with-body --silent --show-error \
     http://127.0.0.1:8000/api/v1/ready/
   ```

4. Compare queue, `open_incidents`, `unalerted_incidents`,
   `unalerted_failed_emails` and email counts with the previous sample.
   HTTP `200` on health proves process liveness. HTTP `200` on readiness shows
   that the configured connection can reach PostgreSQL, see the Django
   model tables and use the enabled append-only history triggers. Each
   enabled PostgreSQL service store must also have readable tables and
   its required initial state (CN-128). A readiness `503` leaves liveness
   available and carries a request ID for correlation. Check the target
   connections, applied migrations, store imports and schema search path
   using the web process's configuration. Verify
   that the audit and dispute event tables have their history triggers.
   `check-worker` reports Python runtime, engine artifact and trial map,
   sandbox startup and configured PostgreSQL store readiness (CN-136).
   Run it in the service environment. If `postgres_stores` fails, verify
   the worker's store connections, migrations and explicit imports. The
   engine smoke test covers game startup.
   Check a scoped console request and the service logs for worker, engine and
   legacy-store failures. Zero counts
   can mean the wrong data directory. Confirm Django's `BIO_DATA_DIR` matches
   the service config before acting.
5. Where the systemd template is installed, use the actual instance name in
   `systemctl status battle-it-out@worker` and
   `journalctl --namespace=battle-it-out -u battle-it-out@worker --since "-30 minutes"`. Substitute
   `maintenance`, `emails` or `alerts` for the relevant service. An approved
   restart sends a graceful stop. The worker may take the remainder of a round
   to drain. A killed or interrupted worker stops renewing its leases, so the
   replacement takes the game over about two minutes later; wait that long
   before intervening, then check the owned service and engine processes.

## Paused match or dead job

| Signal | Check | Recovery handoff |
| --- | --- | --- |
| `retry_cap_reached` and paused match | Read the incident and exact match/attempt IDs. Check the pinned engine, shared host lock, map, pinned submissions, sandbox prerequisites and engine logs. | Once the cause is fixed, select **Resume match**, record a reason and confirm. The same game gets 10 additional attempts and the round returns to the queue. |
| Dead submission-check job | Read the job kind and failure count. Check registry bytes, runtime verification, reference bot and disk space. | Select **Revive job** for a check in an open or running tournament. The job keeps its ID and gets a fresh failure count. |
| Dead round job | Inspect the corresponding bracket, round, active leases and results. | Use **Revive job** for a running round. For a paused round use **Resume match** on the affected game. |
| Replay unavailable or damaged | Read the match ID. Check the vault, worker output and disk space. | Nothing stores that replay again. Once the cause is fixed and the affected teams are told, select **Close incident** and record why. A failed purge cannot be closed: the next pass retries it. |
| Damaged submission file | Read the submission ID. Compare the private submissions folder with the latest verified backup and check disk health. | The version is refused until the stored bytes match again. Restore them, or ask the captain to upload again before the deadline, then select **Close incident**. A later damaged read opens a new one. |

Only a current Admin can confirm these actions. If a round still has an
active job, let it settle before refreshing Operations and retrying. Check
the resulting job, the official bracket and the resolution in **Global audit
log**. Confirm one result per game and one advancement per winner.

## Email delivery stopped or failed

1. Compare pending/sending/failed counts and inspect the email and alert
   services independently. An unconfigured role reports `configured: false`.
   The dashboard copy still exists. Check whether email was disabled for the
   recipient or the approved account directory lacked an address.
2. For transient failures, correct adapter reachability and wait for backoff.
   The sender rechecks the preference and active claim just before provider
   handoff (CN-110). It currently gives up
   after five attempts, or earlier on permanent failure. A failed delivery or
   missing address remains available to Admin alert processing.
3. Use the incident or notification ID to correlate provider and alert handoff.
   Alerts are retried until accepted. The provider/alert adapter must
   deduplicate by its supplied ID. The platform has no manual resend screen;
   provider remediation belongs to the approved adapter owner. Record whether
   the Admin received the alert and whether dashboard notices stayed readable.

If a recorded dispute status change is missing from the participant inbox
after a notification-store outage, retry publication from the Django
environment. The command processes up to 100 pending events per pass and
reports counts. It checks current team membership and queues eligible email
for the existing delivery worker. A retry preserves the same notification IDs.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py publish_dispute_notices
```

## Registration and verification problems

| Signal | Meaning | Action |
| --- | --- | --- |
| `422 ROSTER_MISMATCH` | The email and code do not match the roster. Nothing is consumed. | Check the official roster entry. An Admin replaces a lost code. |
| `409` about an existing account | The email already has an account and its password was not confirmed, or it is a staff or suspended account. | The participant enters that account's password, or resets it with a password reset link (CN-172). |
| `409` about a used or revoked code | Another account claimed it, or it was revoked. | Check the roster entry and the registration audit. A claimant who lost the password resets it with a reset link, which also verifies the claim (CN-172). |
| `410 VERIFICATION_EXPIRED` | The link is older than 48 hours. | The participant selects **Request a new verification link** and enters their official email (CN-184). |
| `410` on a closed registration | The registration cutoff has passed. | An Admin can extend the registration deadline when the tournament state allows it. |
| `429` | Too many failures for the email, account or connection address. | Wait for the 15-minute window. Behind a proxy, confirm the web process sees real client addresses. |
| `verification_delivery` is `failed` or `unavailable` | The account is pending and no email left. | Fix the sender, or print a link for that official address. |

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py verification_link \
  participant@example.org --reason 'Delivery failed; sent by the Organizer'
```

Treat the printed link as a secret and send it only to the official address.

## Abandoned sign-ups

A pending account whose tournaments are all running, finished or deleted can
never be verified. Count them first, then remove them (CN-215). Removal cannot
be undone; the roster and the audit history stay.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py expire_pending_accounts --dry-run
backend/.venvs/web/bin/python backend/webapp/manage.py expire_pending_accounts
```

## Account deletion processing

Run the processor with the web process's environment and data directory. The
[service](../backend/webapp/battle-it-out-account-deletions.service) and
[timer](../backend/webapp/battle-it-out-account-deletions.timer) files are
reviewable templates; nothing is installed. Execution cannot be undone, and an
eligible request can be cancelled only until a run picks it up.

```bash
backend/.venvs/web/bin/python backend/webapp/manage.py process_account_deletions
```

1. Record the printed counts. A non-zero exit means a request failed. Check the
   web database, roster and notification stores, then run it again; completed
   steps are not repeated.
2. **Queued** requests wait for elimination or the end of the tournament.
3. A captain nobody can succeed does not wait (CN-155). The roster report lists
   teams left without a captain and teams with no members.

## Permanent tournament deletion

An Admin deletes through the API after reading the preview; nothing can undo
it. Take a backup first if policy allows one. If the response is `pending` or
the request failed part way, fix the cause and run
`finish_tournament_deletions` with the web environment until it reports no
pending or failed tournament. Confirm the preview shows
`operational_data: removed` and that the global audit log still lists the
tournament's history.

Still on disk afterwards: backups, check output written before CN-158 (folders
under `out/checks` not named by a submission), and the id-only records each
store keeps for audit.

## Deadline change request

1. Record the tournament ID, the deadline type, current and requested times
   with timezone, and the reason. Verify the current state and whether a
   bracket has been drawn. An affected Organizer can request the change.
2. With a current Admin session, submit the later time, reason and explicit
   confirmation through the [deadline API](API_CONTRACT.md#post-tournamentsidextend-deadline).
   Keep registration at or before submission. If both must move past the
   current submission deadline, extend submission first.
3. Record the audit event ID, affected count and notification status from the
   response. If publication is pending, check the next maintenance pass for
   `deadline_notices_pending`. Retrying the same request with its original key
   can also finish publication. Eligible email delivery runs separately.
4. Confirm the stored deadline and event timezone with an authorized
   participant and verify whether the registration or upload window reopened.
   A drawn bracket locks pins. Escalate a request that arrives after the draw.

## Replay purge incident

1. Confirm tournament archive state and the open `purge_failed` incident using
   **Operations** and the vault record. Check that maintenance and web use the
   same private data directory. Resolve the diagnosed filesystem/permission
   failure with the service owner.
2. Let the next maintenance pass retry the purge. In a prepared local/staging
   copy, run a one-shot only with the recurring maintenance service stopped.
   This performs all due maintenance tasks, including deadline processing.

   ```bash
   backend/.venvs/py3.15/bin/python -m backend.services.runner \
     --config "$BIO_SERVICE_CONFIG" maintenance --once
   ```

3. Verify the vault purge is `done` and the tournament folder contains no
   replay binaries. Verify match/bracket history separately. Check that the
   private live board is refused after archive. Keep worker output and restored
   copies private. Match logs expire 90 days after attempt completion (CN-181).
   Maintenance checks archived folders even when a purge is marked `done`.
   If a restore brought a file back, verify that the next purge removes it.
   If archive starts during replay collection, maintenance skips that
   bracket and continues the remaining work in the same pass. A failure to
   load engine maps still lets maintenance retry archive cleanup before it
   reports the catalogue error (CN-105).

## Match, validation trial and service log retention

The maintenance pass reports `expired_match_logs_removed` and
`match_log_purge_failures`. If the latter is nonzero, inspect the private
worker directory's ownership and permissions before the next pass. Check a
scoped match-log response for `410 EXPIRED` after the cutoff. Verify that the
official result and audit history are still available under their own access
rules. After a restore, the same cutoff applies to retained attempt files in
the restored directory. Under `out/checks/`, the worker's trial logs use the
file modification time. Use `expired_trial_logs_removed` and
`trial_log_purge_failures` to confirm the trial pass.

For an approved systemd deployment, install
[`50-retention.conf`](../backend/services/journald@battle-it-out.conf.d/50-retention.conf)
at `/etc/systemd/journald@battle-it-out.conf.d/50-retention.conf` before
starting the service templates. The four service instances and the
account deletion service send stdout and stderr to the `battle-it-out`
journal namespace. The drop-in uses persistent storage, rotates files after
one day and sets a 90-day retention limit. Journald expires archived files
and can remove them earlier under its disk limits. [journald.conf reference](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html)

Use `systemd-analyze cat-config systemd/journald@battle-it-out.conf` to check
the effective configuration. After startup, confirm each used unit appears
with `journalctl --namespace=battle-it-out -u UNIT`. On an existing
installation, check the default journal for pre-migration records. Apply
the approved policy to proxy and separately hosted web process logs as part
of deployment. Check permanent audit records separately in the console.

## Backup and restore rehearsal

Use a disposable, isolated staging target and the same application source and
schema version as the snapshot. Leave worker, maintenance, email and alert
services stopped during verification. Give staging its own database, state
directory and secrets. Leave `adapter_factory` null. CN-169 sets a 30-day
retention window, a recovery point objective of 24 hours (1 hour during a
live tournament), and a recovery time objective of 4 hours. Measure these
on the target host before a reviewed cutover.

1. At the source rehearsal fixture, stop request writers and gracefully drain
   all four services before recording the snapshot time. Keep them quiescent
   through both captures. Choose an existing private `BIO_BACKUP_ROOT`
   (mode `0700`, owned by the backup operator) outside the state tree.
   Set `BIO_BACKUP_DIR` to a new direct child directory under that root
   with a name that starts with a letter or digit.
   Configure `pg_dump` and `pg_restore` connection settings for the
   appropriate environment via the approved PostgreSQL client configuration.
2. Capture PostgreSQL and all shared service state, including registry,
   submissions, queue, roster, tournaments, matches, notifications, email-alert
   receipts and the replay vault/index. The archive also holds any private
   worker output present at capture. PostgreSQL modes keep work queue, notification
   state and email-alert handoff receipts in the application database dump
   (CN-121/122/123). They also preserve tournament and registration state
   when those stores are configured (CN-126/127). With PostgreSQL registry
   storage (CN-130), capture its metadata and the private submission folders
   together. With PostgreSQL replay indexing (CN-131), retain the private
   vault artifacts and check archived replay markers and the purge history
   in the restored index. With PostgreSQL match storage (CN-132),
   compare official match, attempt, series and bracket records alongside
   the private files. Restore the same storage settings in staging. This
   two-artifact rehearsal uses one database for all eight stores (CN-134). If configured stores use
   separate databases, include each one in the same quiescent capture and
   restore the corresponding database before starting its writers.
   Keep backups and output restricted.

   ```bash
   umask 077
   (
     flock --shared 9 &&
       mkdir -m 0700 "$BIO_BACKUP_DIR" &&
       pg_dump --format=custom --file "$BIO_BACKUP_DIR/web.pgdump" \
         --dbname "$BIO_PGDATABASE" &&
       tar --exclude='./host.lock' --exclude='./service-*.lock' --exclude='./*.json.lock' \
         -C "$BIO_DATA_DIR" -cpf "$BIO_BACKUP_DIR/service-state.tar" . &&
       cd "$BIO_BACKUP_DIR" &&
       sha256sum web.pgdump service-state.tar > SHA256SUMS
   ) 9<"$BIO_BACKUP_ROOT"
   ```

3. Run the backup preflight (CN-114) before restoring into a new empty
   PostgreSQL database and a new empty private directory using the staging
   credentials. It requires matching digests for both files, decodes the
   PostgreSQL dump and checks that tar can read the service archive.
   The preflight emits a short failure message and makes no database
   connection. Keep the application stopped during verification and restore.

   ```bash
   (
     flock --shared 9 &&
       backend/.venvs/py3.15/bin/python -m backend.services.backup "$BIO_BACKUP_DIR" &&
       pg_restore --exit-on-error --no-owner --no-privileges \
         --dbname "$BIO_RESTORE_DATABASE" "$BIO_BACKUP_DIR/web.pgdump" &&
       tar -C "$BIO_RESTORE_DATA_DIR" -xpf "$BIO_BACKUP_DIR/service-state.tar"
   ) 9<"$BIO_BACKUP_ROOT"
   ```

4. Point staging Django and the service config to the restored database and
   directory. Validate account scope, schema, queue counts, pinned submission
   hashes, match and bracket references, notification preferences and the
   vault index. With PostgreSQL storage enabled, compare the full queue,
   inbox and delivery history, and failed-email alert receipts against the
   source. Compare the Admin Operations response after restoring the same
   storage settings. Keep the older private JSON files in the backup for
   the documented migration and recovery history (CN-125). With tournament
   storage enabled, compare lifecycle records, deadline versions and pending
   notice receipts after restore (CN-126). With all PostgreSQL stores enabled,
   verify readiness, the complete Admin Operations response, a scoped
   submission and replay checksum, official bracket and attempt history,
   and the restored official log (CN-134). Compare roster history,
   invitation status and verified membership when registration uses
   PostgreSQL (CN-127). Open a retained attempt log at the restored root and compare its scoped response with the
   original. The reader uses the restored
   attempt directory and verifies the saved digest (CN-102). Compare
   archive/deletion records recorded after the snapshot. Confirm that a
   replay present in `out/matches` at backup time can still be indexed after
   relocation. The configured maintenance pass reads the restored attempt
   directory and verifies the recorded replay digest (CN-106).
   Once the archive records are reconciled, run the purge reconciliation
   against staging. For a replay-only check without advancing deadlines,
   use the following command with `BIO_RESTORE_DATA_DIR` pointing to the new
   private state directory.

   ```bash
   BIO_DATA_DIR="$BIO_RESTORE_DATA_DIR" backend/.venvs/py3.15/bin/python - <<'PY'
   import os
   from pathlib import Path
   from backend.match_orchestrator.replays import ReplayIndex, Vault, purge_pending

   root = Path(os.environ['BIO_DATA_DIR'])
   print(purge_pending(Vault(root / 'replays', ReplayIndex(root / 'replays.json'))))
   PY
   ```

   Verify that archived vault folders are absent and authorized replay requests
   return `410`. An empty list can also mean a purge failed. Check for open
   `purge_failed` incidents and compare archived folders against the restored
   index. Keep artifact access disabled until state and retention reconcile.
   Reconcile deliveries already handed off since the snapshot before enabling
   a sender.
5. Reapply what happened after the snapshot before opening the restored system:
   account deletions, permanent tournament deletions, team deletions or
   restores, role changes, Organizer revocations and invitation revocations. A restore brings deleted personal data back. From the
   newer system or its protected audit export, collect the `account_deleted`
   user IDs, then queue and execute each one on the restored copy (CN-149).

   ```bash
   backend/.venvs/web/bin/python backend/webapp/manage.py reapply_account_deletion \
     USER_ID --reason 'Deleted after the restored snapshot'
   backend/.venvs/web/bin/python backend/webapp/manage.py process_account_deletions
   ```

   If no newer record exists, treat the list of deletions as lost and escalate.
6. Record elapsed recovery time, snapshot age, what was lost and the results
   of the checks. Preserve failed staging state for diagnosis. Rehearse from
   a fresh isolated target after a failure.

### Expire completed backups

CN-209 removes completed two-artifact backups at 30 days from the last
write to `SHA256SUMS`, which is created at the end of capture. Preserve
that timestamp when copying a backup. Set the retention of every stored
copy to the same deadline. Remove incomplete captures from failed runs
once they have been reviewed.

```bash
backend/.venvs/py3.15/bin/python -m backend.services.backup_retention --dry-run "$BIO_BACKUP_ROOT"
backend/.venvs/py3.15/bin/python -m backend.services.backup_retention "$BIO_BACKUP_ROOT"
```

The scan counts direct child directories containing the two regular artifact
files and manifest. Expiry waits for capture and restore to release their
shared locks, then moves each eligible backup to a temporary hidden directory
before removing its files. A later run finishes an interrupted expiry.
Confirm the newest retained snapshot passes preflight and record the expired
count. Target-host automation and recovery measurements remain open.

## Key rotation rehearsal

- **Web signing key.** Change `BIO_WEB_SECRET_KEY` in the protected web-process
  configuration and coordinate restart of all web processes with the new value.
  Expect existing signed-in sessions to require fresh login. Check web liveness,
  exercise fresh login with CSRF and confirm an old session cannot read a
  protected view. Record the rotation time and affected processes. Keep the
  former secret out of logs, commits and backup notes. Use a second fresh secret
  if the replacement must be changed during incident recovery.
- **Adapter credentials.** The authorized provider owner provisions and tests
  a replacement credential. Update the affected process environment and
  restart the email/alert role with its normal supervision. Confirm acceptance
  with a disposable destination, record the handoff, and revoke the old
  credential using the provider's process. Reconcile pending deliveries and
  avoid repeating handoffs. The current local fixture has no real provider.

Rehearsal evidence belongs in the test record. The local procedures leave
target-host restart, production backup/restore, approved provider drills and
runbook sign-off open.
