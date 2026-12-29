# Manual actions

Work that the repository cannot do for you. "Blocking" means do it before real participants or real
credentials are involved. None of these has been performed.

## Blocking

### M-01 Rotate database credentials if the old worker ever ran with real ones (SEC-001)

Before this change, any uploaded bot could read the worker's environment. If a worker ran
participant bots while its environment held a real password, treat that password as disclosed.
Fixture passwords in CI and local development do not count.

1. Stop the worker: `systemctl stop battle-it-out@worker`.
2. Deploy the fixed code.
3. Change the database role's password in PostgreSQL (`\password <role>` in `psql`).
4. Update the private environment file used by every unit, then restart them.
5. Review database logs for connections you cannot explain. Match logs may contain whatever a bot
   printed; if one holds a credential, delete that log through the retention procedure.
6. Rotate anything else that was in that environment (SMTP, object storage, signing key). Changing
   `BIO_WEB_SECRET_KEY` signs out every user.

No committed secret was found in the tree or its history, so no history rewrite is needed.

### M-02 Keep the engine port private (SEC-004)

The Java engine listens on port 27185 on all interfaces while a match runs, and this cannot be
configured. On the worker host, drop inbound traffic to it from every interface except loopback, and
do not expose the port in any cloud security group. Verify from another machine that a connection to
27185 fails while a match is running.

### M-03 Put the worker on its own host

Run the worker where it holds only what it needs: no web signing key, no SMTP credentials, a
database role of its own if possible. Install
`backend/services/battle-it-out@worker.service.d/10-limits.conf`. Keep the kernel and bubblewrap
patched, and confirm `kernel.unprivileged_userns_clone` (or the distribution's equivalent) permits
the sandbox. Run `python -m backend.services.runner ... check-worker` there (SEC-002).

### M-04 Independent human security test of the bot sandbox

`docs/BOT_POLICY.md` already requires it. This audit and its reviewer are automated; they do not
replace a tester who tries to escape the sandbox on the target kernel.

### M-05 Configure HTTPS and the web front end (SEC-008, SEC-009)

Nothing in the repository serves the SPA or terminates TLS. Whatever does must:

- set `BIO_WEB_TRUSTED_PROXIES` to the proxy's address (otherwise every request redirects, and all
  users share one rate-limit source);
- overwrite `X-Forwarded-For` and `X-Forwarded-Proto` rather than pass a client's values through;
- limit request bodies to 2 MiB and set connection and read timeouts;
- send, for the SPA, `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: same-origin`, and
  `Content-Security-Policy: frame-ancestors 'none'` (the build's `<meta>` policy cannot set this);
- rate limit `/api/v1/ready/` and `/api/v1/auth/` (SEC-013);
- run Django with a WSGI server, never `runserver`, and never with `BIO_WEB_DEBUG=1`.

Set `BIO_WEB_HOSTS`, `BIO_WEB_ORIGINS`, a random `BIO_WEB_SECRET_KEY` of 50 or more characters, and
`BIO_PGSSLMODE=verify-full` when the database is on another host. The library stores take their own
connection strings: put `sslmode=verify-full` in each `BIO_*_DSN` too. After HTTPS works, raise
`BIO_WEB_HSTS_SECONDS` and decide on include-subdomains and preload (Django `check --deploy`
warnings W005 and W021).

### M-06 Database account and backups

Give the application role only its own database, with no superuser, `CREATEDB` or `CREATEROLE`.
Keep PostgreSQL off the public network. Choose a backup destination, encrypt backups, restrict who
can delete them, and run one restore drill (`backend/services/backup.py` verifies a backup is
readable; it does not prove a restore on the target).

### M-13 Check results recorded before this change (SEC-020, SEC-021)

If matches that count were played with the old code, review every `bot_crash` and every
`platform_failure`. A server log that shows a winner, yet records a forfeit for the other side, with
a `[server:error]` line straight after an `ERROR:` line, is the signature of a forged result.
Since CN-246, also replay any forfeit recorded as `runner_unresponsive` (SEC-035).

## Before the event

| ID | Action | Finding |
|---|---|---|
| M-07 | Measure limits on the target host and approve them (DEC-04). The sandbox limits, the 600-second thinking budget, the 6 GiB worker ceiling, the 8 MiB output budget, 20 uploads and 20 dispute actions per 15 minutes are all interim. | SEC-002, 003, 007, 022 |
| M-08 | Have every Admin and Organizer set up an authenticator app before the event and keep the backup codes. A lost phone with no codes: check who is asking, then `manage.py reset_second_factor <username>`. | SEC-012 |
| M-09 | When an email provider is chosen, check that a failed or lost message can be asked for again. | SEC-010 |
| M-10 | Set up monitoring and alerts: repeated 429s and 401s, worker OOM kills, `platform_failure` of kind `engine_client_not_ours`, disk use of `BIO_DATA_DIR`. | all |
| M-11 | **Done (BIO-813, CN-233):** CI runs `npm audit` and an OSV query over the Python pins. The RestrictedPython advisories are accepted there until 2027-03-08, pending D-01. | SEC-016 |
| M-14 | Send each invitation code only to its own address, then delete the downloaded invitation sheet. With an email sender, consider `BIO_WEB_EMAIL_VERIFICATION=1`. | CN-231 |
| M-15 | When importing form responses, read the notes and the replaced responses in the preview, and ask the captain before adding people to a team that is already on the roster. If the form allows it, let Google collect verified email addresses, so that a false captain can be noticed. | SEC-027 |
| M-12 | Confirm branch protection and secret scanning on the GitHub repository. Not visible from the code. | — |

## Owner decisions

| ID | Decision | Recommendation |
|---|---|---|
| D-01 | RestrictedPython 8.1 has two published sandbox escapes. The engine package pins that exact version. | Leave it. Bot code already escapes the engine's restrictions without them, so upgrading changes nothing an attacker can do. Revisit with the next engine release. |
| D-02 | Done (CN-230): the site serves its own fonts. | — |
| D-03 | A bot that reaches the output budget keeps playing with its output dropped, rather than forfeiting. | Keep, and publish the budget in the competition rules. |
| D-04 | Bots can no longer start processes, open network sockets or map shared memory. | Publish this in the competition rules. Threads still work. |
| D-05 | Done (CN-230): each team has a thinking-time budget per match, interim 600 seconds, and forfeits past it. | Confirm the number and publish it in the competition rules. |
| D-06 | Engine memory growth in a runner while no unit is active now forfeits that team; before, it charged nobody (SEC-021). | Keep: the runner holds one team's bot only, and the old rule let that bot void a match. |
