# Security findings

Line numbers refer to the audited commit, `origin/main` `dc5e81f`. Status values follow
`SECURITY_AUDIT.md`. "Reproduced" means observed locally; "source" means established by reading the
code and then covered by a test.

| ID | Severity | Title | Status |
|---|---|---|---|
| SEC-001 | Critical | Bots can read the worker's environment, including database credentials | FIXED — VERIFIED |
| SEC-002 | High | A bot can exhaust the worker host's memory | FIXED — VERIFIED (target-host limits unverified) |
| SEC-003 | Medium | Bot output grows the engine log and replay without limit | FIXED — VERIFIED |
| SEC-004 | Medium | The engine accepts its one client from any network interface | FIXED — UNVERIFIED (detection tested; blocking needs a firewall) |
| SEC-005 | Medium | Sign-in limit per account bypassed with spacing variants | FIXED — VERIFIED |
| SEC-006 | Medium | No ceiling on request bodies | FIXED — VERIFIED |
| SEC-007 | Medium | One captain can delay official rounds by uploading | FIXED — VERIFIED |
| SEC-008 | Medium | Behind a proxy, rate limits lock everybody out together | FIXED — VERIFIED (real proxy unverified) |
| SEC-009 | Low | Transport and browser protections not set for production | FIXED — VERIFIED in settings and build; deployment unverified |
| SEC-010 | Low | Response time can reveal whether an account exists | FIXED — VERIFIED (real provider unverified) |
| SEC-011 | Low | Rate limits can be used to block a known account | FIXED — VERIFIED for browsers that have signed in before |
| SEC-012 | Low | No second factor for staff; long sessions | FIXED — VERIFIED |
| SEC-013 | Low | Unauthenticated readiness check does database work | FIXED — VERIFIED |
| SEC-014 | Informational | Account deletion request does not ask for the password again | FIXED — VERIFIED |
| SEC-015 | Low | Python dependencies are installed without hashes | FIXED — VERIFIED |
| SEC-016 | Informational | Published advisories against pinned dependencies | FAIL — OPEN (not exploitable as used) |
| SEC-017 | Informational | Fonts load from a third party | FIXED — VERIFIED |
| SEC-018 | Informational | Roster import tells staff a team key exists elsewhere | FIXED — VERIFIED |
| SEC-019 | Informational | Bots can see host file paths | FAIL — OPEN |
| SEC-020 | Critical | A losing bot can have the match awarded to itself | FIXED — VERIFIED |
| SEC-021 | High | A losing bot can void a match instead of losing it | FIXED — VERIFIED |
| SEC-022 | Medium | Two further ways for a losing bot to force a replay | FIXED — VERIFIED for the slow bot; the engine-crash case is kept by an earlier owner decision |

SEC-020 and SEC-021 were found by the independent review of the first fixes, not by the first audit
pass. The same review found that the first fixes for SEC-002 and SEC-003 could be bypassed, and that
the SEC-003 fix broke honest bots; their entries describe the corrected fixes.

---

## SEC-001 — Bots can read the worker's environment

- **Severity / confidence:** Critical / confirmed, reproduced end to end
- **CWE / OWASP:** CWE-526, CWE-214; A01 Broken Access Control
- **Components:** match launcher, sandbox
- **Location:** `backend/match_runner/launcher.py:478`, `backend/match_runner/sandbox.py:173`
- **Root cause:** `bwrap --clearenv` clears the environment passed to Python, but bwrap stays in the
  sandbox as PID 1 with the environment it was started with. The launcher started it with the
  worker's own.
- **Preconditions:** a team uploads a bot. Nothing else.
- **Impact:** the bot reads `/proc/1/environ`, which holds every `BIO_*_DSN` with its password, and
  prints it into its own match log, which its team can read. With database credentials and any
  network path to the database, an attacker controls accounts, rosters and results.
- **Existing mitigations:** no network inside the sandbox, so the credentials had to be taken out
  through the log and used from outside.
- **Remediation:** runners start with `PATH` only (`sandbox.runner_env`); on the cgroup path
  `env -i` removes the two variables `systemd-run` needs; the engine server loses `BIO_*`, `PG*` and
  `DJANGO_*`.
- **Verification:** before, a real match logged 4,993 bytes of environment into team A's participant
  view (dummy canary). After, 34 bytes: `PATH`. The regression test fails when `env=` is removed.
- **Remaining risk:** anything the worker puts in a file the sandbox can read, or leaves in an
  inherited descriptor, would leak the same way; none was found. Credentials already exposed must be
  rotated (M-01).

## SEC-002 — A bot can exhaust the worker host's memory

- **Severity / confidence:** High / confirmed, capability reproduced; exhaustion itself not run
- **CWE / OWASP:** CWE-400, CWE-770
- **Components:** sandbox, worker unit
- **Location:** `sandbox.py:182` (`--dev`), `sandbox.py:70` (denylist), `launcher.py:424`,
  `backend/services/battle-it-out@.service`
- **Root cause:** bwrap's `/dev` was a writable tmpfs (7,838 MiB here); `fork`, `memfd_create` and
  SysV shared memory were allowed; the memory watchdog measures only the runner process; and under
  the shipped system unit `systemd-run --user` has no bus, so cgroup limits were silently skipped.
- **Preconditions:** a team uploads a bot.
- **Impact:** the worker host runs out of memory during an event.
- **Existing mitigations:** per-process address-space and task limits, 64 MiB `/tmp`.
- **Remediation:** `/dev` read-only and `/dev/zero` covered; seccomp refuses new processes (`fork`,
  `vfork`, `clone` without `CLONE_THREAD`), `memfd_create`, `memfd_secret`, SysV IPC, shared
  anonymous mappings, enlarged socket buffers and every socket family but unix; the launcher measures
  each runner's resident plus swapped memory from outside the sandbox and forfeits a team above 1.5
  times the limit; a drop-in caps the whole worker (6 GiB, 2,048 tasks, interim).
- **Review bypasses, now closed:** a shared mapping released with `MADV_DONTNEED` held 800 MiB with
  17 MiB resident; socket buffers held 988 MiB; and bot code could stop the in-process watchdog, so a
  real match held 1.5 GiB and ended normally.
- **Verification:** sandbox probe shows each call refused while threads, private memory, unix
  sockets, `/dev/null` and `/tmp` work; a bot that stops the watchdog forfeits on memory (the test
  fails without the launcher's check); all real-match tests pass. The drop-in's syntax was checked
  with `systemd-analyze verify`; its ceiling was not exercised.
- **Behaviour change:** bots can no longer start processes, open network sockets or map shared
  anonymous memory.
- **Remaining risk:** the launcher samples about every 0.1 seconds, so a fast allocation can overshoot
  up to the 4 GiB address-space limit before the team is stopped. Pipes and default socket buffers
  hold some tens of MiB that are not counted. There is no per-team kernel limit under a system unit.

## SEC-003 — Unbounded bot output

- **Severity / confidence:** Medium / confirmed, reproduced
- **CWE / OWASP:** CWE-770
- **Components:** router, engine log, replay
- **Location:** `sandbox.py:318`, `launcher.py:520`
- **Root cause:** `log`, indicator strings, timeline markers and exception text went to the engine
  unchanged and uncounted; the launcher then read the whole server log into memory.
- **Impact:** one robot logging 200 KB a turn for 100 rounds made a 20 MB log. Disk and memory
  exhaustion over a long match.
- **Existing mitigations:** 8 MiB per frame; 16 MiB cap on the runner's own stdout file.
- **Remediation:** `OutputBudget` per team: strings cut at 8,192 characters; after 8 MiB, output
  calls become a read-only query and exception reports lose their text; after 500,000 further
  exception reports the team forfeits. Cheese pick-ups with no positive amount, which only add replay
  records and have no cooldown, count as output. Values are interim.
- **Review findings, now closed:** the replacement for a dropped `log` was refused by the engine while
  a unit started up, so an honest chatty bot lost every new unit; and zero-amount pick-ups grew the
  replay to 7.7 MB in 40 turns without touching the budget.
- **Verification:** unit tests; a real match with a flooding bot stays within the bound; an honest bot
  over a 1,000-byte budget plays the same game as without one (fails with the first fix).
- **Remaining risk:** other engine calls that make the engine print or record are bounded only by the
  match timeout; none without a cooldown or a finite resource was found in the engine's actions.

## SEC-004 — Engine port open to the network

- **Severity / confidence:** Medium / listener observed; hijack not attempted
- **CWE / OWASP:** CWE-668, CWE-306
- **Components:** engine server (third-party), launcher
- **Location:** engine listens on `*:27185`; `launcher.py:294`
- **Root cause:** the Java engine binds every interface and accepts one unauthenticated client.
- **Preconditions:** network access to the worker during a match, connecting before the router.
- **Impact:** the outsider plays both teams and decides the result.
- **Remediation:** a finished game in which the router never passed work to a runner is now a
  `platform_failure` (`engine_client_not_ours`) and decides nothing.
- **Verification:** unit tests of the classification.
- **Remaining risk:** the outsider can still make matches fail repeatedly. A firewall is required
  (M-02).

## SEC-005 — Sign-in limit bypass

- **Severity / confidence:** Medium / source, test reproduces
- **CWE / OWASP:** CWE-307; A07
- **Location:** `backend/webapp/views.py:121` and `:129`, `attempts.py:23`
- **Root cause:** the limit key used the typed username; sign-in used it stripped and lower-cased.
- **Impact:** each added space gave a fresh ten guesses at the same account.
- **Existing mitigations:** the per-source limit and password validators.
- **Remediation:** the key strips and case-folds.
- **Verification:** `tests_security.LoginLimit`; fails without the change.
- **Remaining risk:** distributed guessing is slowed, not stopped (see SEC-011, SEC-012).

## SEC-006 — Unlimited request bodies

- **Severity / confidence:** Medium / source, test shows the old acceptance
- **CWE / OWASP:** CWE-770
- **Location:** `backend/webapp/settings.py:59`
- **Root cause:** `DATA_UPLOAD_MAX_MEMORY_SIZE` does not cover uploaded files, and DRF's JSON parser
  has no limit.
- **Preconditions:** none for files: a CSRF-protected sign-in view parses multipart before refusing.
- **Impact:** disk or memory exhaustion.
- **Remediation:** `BodyLimitMiddleware` answers 413 above 2 MiB before anything reads the body.
- **Verification:** `tests_security.RequestSize`.
- **Remaining risk:** the WSGI server may still receive the bytes; limit at the proxy (M-05).

## SEC-007 — Upload flooding delays rounds

- **Severity / confidence:** Medium / source
- **CWE / OWASP:** CWE-770; API4 Unrestricted Resource Consumption
- **Location:** `views.py:407`, `backend/work_queue/jobs.py:185`
- **Root cause:** no upload rate limit, and trial checks shared one first-in-first-out priority with
  official rounds.
- **Preconditions:** a team captain before the submission deadline.
- **Impact:** hundreds of trial matches queued ahead of a round.
- **Existing mitigations:** 500 versions per team, 256 KiB per upload.
- **Remediation:** 20 uploads per team per 15 minutes (retries with the same key are free); rounds
  queue at priority 10. Dispute creation and participant comments are limited to 20 per user per 15
  minutes.
- **Verification:** `tests_security.CostlyActions`; fails without each change.
- **Remaining risk:** a running check finishes first; many teams together can still queue many
  checks.

## SEC-008 — Rate limits behind a proxy

- **Severity / confidence:** Medium / source
- **CWE / OWASP:** CWE-348, CWE-645
- **Location:** `attempts.py:23` and `:51`, `accounts.py:197`
- **Root cause:** `REMOTE_ADDR` is the proxy's address, so every user is one source.
- **Impact:** ten bad passwords from anyone block all sign-ins.
- **Remediation:** opt-in `BIO_WEB_TRUSTED_PROXIES` takes the right-most untrusted forwarded address;
  forwarded headers from anyone else are ignored; IPv6 is counted per /64.
- **Verification:** `tests_security.ForwardedAddress` and the IPv6 test. No real proxy exists.
- **Remaining risk:** a mis-set list either trusts clients or merges them.

## SEC-009 — Production transport and browser protections

- **Severity / confidence:** Low / confirmed from configuration
- **CWE / OWASP:** CWE-319, CWE-1021; A05 Security Misconfiguration
- **Location:** `settings.py:10`, `:22`, `:53`; `frontend/index.html`
- **Root cause:** no HSTS, HTTPS redirect, content security policy, signing-key length check or
  database TLS option.
- **Remediation:** outside debug, HTTPS redirect and one-hour HSTS by default; closed CSP on the API;
  keys shorter than 32 characters refused; `BIO_PGSSLMODE`; a CSP `<meta>` in the built SPA.
- **Verification:** `tests_security.ProductionSettings`; `check --deploy` reports only W005 and W021;
  the built site loads public and signed-in pages with no violation and blocks an injected script.
- **Behaviour change:** a non-debug deployment behind a TLS proxy must list the proxy.
- **Remaining risk:** headers for the SPA depend on a web server that does not exist yet (M-05).

---

## SEC-020 — A losing bot can have the match awarded to itself

- **Severity / confidence:** Critical / reproduced end to end, independently
- **CWE / OWASP:** CWE-117, CWE-345; A08 Software and Data Integrity Failures
- **Components:** router, result classifier
- **Location:** `sandbox.py:286` (`sanitise_text`, first line unmarked), `launcher.py:294`-`:351`
- **Root cause:** the engine prints a bot's traceback on a line of its own. Only the later lines were
  marked as bot text, so the first could pose as an engine error. A finished game with an engine error
  counted as unfinished, and the runner that disconnected first was then charged. A bot controls both.
- **Preconditions:** a team uploads a bot.
- **Impact:** the engine log said team A won; the platform recorded a crash by A and a win by forfeit
  for B, and the orchestrator accepted it. Any match could be taken.
- **Remediation:** every string of a traceback frame is marked, from its first line; once the engine
  has told the runners the game is over, no runner is charged for how it leaves.
- **Verification:** `test_security_audit.EngineLines`, `AfterTheGame`, and a real match with the
  attacking bot, which now records the true winner (fails without the fix).
- **Remaining risk:** the result is still read from a text log. A structured result channel from the
  engine would remove this class of fault. Re-check `printException` on every engine upgrade.
- **Past results:** if any real match has been played, check it: a `bot_crash` whose server log shows
  a winner and a `[server:error]` line directly after `ERROR:` was probably forged.

## SEC-021 — A losing bot can void a match

- **Severity / confidence:** High / two routes reproduced, one source
- **CWE / OWASP:** CWE-345, CWE-807
- **Location:** `launcher.py:320` (exit status 71), `:348` (exit status after a finished game),
  `:524`-`:533` (guard record team taken from the bot's process)
- **Root cause:** the exit status and printed records of a process running bot code decided whether
  anyone was to blame.
- **Impact:** a bot about to lose exits with status 71, or delays its exit until it is killed, or
  prints a record blaming nobody. The match becomes a `platform_failure` and is replayed.
- **Existing mitigations:** the retry cap and Admin incident.
- **Remediation:** a record from a runner is always about that runner's team; exit status 71 means
  nothing on its own; exit statuses are ignored after a game that finished.
- **Verification:** `test_security_audit.AfterTheGame` and two real matches with attacking bots (fail
  without the fix).
- **Behaviour change:** engine memory growth inside a runner while no unit is active is now charged to
  that team instead of to the platform.

---

## Open findings and later fixes

The audit left SEC-010 to SEC-019 and SEC-022 open. CN-230 closed most of them; each entry says
what remains.

### SEC-010 — Account existence by timing (Low; source) — fixed
`recovery.py`, `accounts.py`. Reset and verification links were mailed inside the request, so
requests for existing accounts took longer. Outside debug they are now handed over after the
response (`delivery.later`). Remaining: a message still queued when the process stops is lost; no
email provider has been tried. CWE-208.

### SEC-011 — Blocking a known account (Low; source) — fixed with a limit
A browser that has signed in successfully now carries a signed mark and is limited on its own, so
neither guesses against the account nor a shared network address lock it out. A full registration
attempt list now forgets its oldest entries instead of refusing everybody. Remaining: a first
sign-in from a new browser can still be blocked for 15 minutes by ten failures against the same
account or from the same address. CWE-645.

### SEC-012 — Staff accounts (Low; configuration) — fixed
Admin and Organizer accounts need an authenticator code (RFC 6238) outside debug, with ten one-time
backup codes, and their sessions end after 12 hours. Remaining: the first set-up trusts the
password, so set up every staff account before the event; secrets are stored unencrypted in the
database; `BIO_WEB_STAFF_SECOND_FACTOR=0` turns the requirement off. CWE-308, CWE-613.

### SEC-013 — Readiness check cost (Low; source) — fixed
Each process reuses one probe's answer for five seconds outside debug. A proxy limit is still
worthwhile (M-05). CWE-400.

### SEC-014 — Deletion request without re-authentication (Informational; source) — fixed
The request now needs the password, rate limited. CWE-306.

### SEC-015 — Unhashed Python dependencies (Low; confirmed) — fixed
The web lock file and the engine's two dependencies are installed with SHA-256 checks. CWE-494.

### SEC-016 — Dependency advisories (Informational; OSV query 2026-12-08, 72 pins) — open
- RestrictedPython 8.1: GHSA-ffg3-p8fm-mjx2 (fixed 8.3), GHSA-hp3v-5vw7-fx9w (fixed 8.4). Pinned
  exactly by the engine package. It is not a security boundary here: bot code escapes it anyway and
  the operating-system sandbox contains it (D-01).
- log4j 2.17.1 and sbt `io` 1.9.1: five moderate and one low advisory. Present in the Gradle cache as
  build tooling; the engine's runtime classpath is only the engine jar and `scala-library`.
- `npm audit`: no vulnerabilities.
- The contents of the engine jar, the JDK and operating-system packages were not scanned.

### SEC-017 — Third-party fonts (Informational) — fixed
The three font families are served by the site itself, and the build's content security policy no
longer allows Google's hosts.

### SEC-018 — Team key disclosure to staff (Informational; source) — fixed
The refusal now says the key is not available, without saying why.

### SEC-019 — Host paths visible to bots (Informational; reproduced) — open
`/proc/1/cmdline` and mount information show repository and bot-folder paths. No secrets. CWE-200.

### SEC-022 — Remaining ways to force a replay (Medium; source) — one fixed
`launcher.py`, `docs/SECURITY_REVIEW.md` SR-07.
(a) Fixed: a bot could stay just under the per-turn limit until the 30-minute match timeout, which
charges nobody. The router now adds up each team's answering time, and a team that passes
`team_thinking_seconds` (interim 600) forfeits.
(b) Kept: a badly typed engine call crashes the engine server; if the other runner disconnects
first, nobody is charged. This is the default the owner already keeps (CN-153 D1, approved in
CN-154): an engine exception never selects a loser. It gives a losing bot a retry, limited by the
retry cap and an Admin incident, and never gives it the win. CWE-400, CWE-755.
