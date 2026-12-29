# Change notices

Decisions from the owner that change or narrow what the requirement documents (PRD, SRD, TEST_PLAN, APP_FLOW) say. The original text of those documents is left as written; each carries a pointer to this file. Remove a notice here only when the requirement documents themselves are revised.

## CN-001 — Python runtime: latest stable CPython (2026-11-24)

- **Owner instruction:** the platform must run on the latest Python version.
- **Replaces:** the "Python 3.13" target (PRD, SRD-003, TEST_PLAN TC-01, APP_FLOW FLOW-01). 3.13 stays in the tested matrix, so every statement of the form "Python 3.13 compatibility is verified" can still be satisfied.
- **What "latest" meant on 2026-11-24:** `uv python list` offered 3.15.2 as the newest stable release (3.16.0a2 is an alpha and was not used). Primary runtime: **3.15.2**. Also tested: 3.14.10, 3.13.18, 3.12.15.
- **Evidence:** `docs/TECHNICAL_DOCUMENTATION.md` section 3.5 (test matrix, 2026-11-24, Linux x86_64 only).
- **Caveat that matters:** the official engine package declares `Requires-Python >=3.12,<3.13` and its own entry point rejects every Python except 3.12. The project runs it on newer versions through its own entry point (`backend/match_runner/runner_entry.py`), without modifying the package. The engine authors do not support this; compatibility is only what our tests show. Re-run the matrix whenever the engine package or the Python version changes.
- **Still open:** DEC-03 (exact patch version and OS matrix) needs the owner's confirmation of 3.15.2 and of Linux x86_64 as the only tested platform.

## CN-002 — Java bots removed (2026-11-24)

- **Owner instruction:** remove Java support, as the requirements say participants submit Python only.
- **What was removed:** the Java example bot (`src/examplefuncsplayer/RobotPlayer.java`), the Java placeholder test, the Java defaults in `gradle.properties`, and every Java-bot option of the match launcher.
- **What stays:** the Java *engine server* (`battlecode.server.Main` from the official engine jar). The requirement is to use the existing Battlecode engine, and that engine is a Java program; Python bots are played through it. Java 21 and Gradle remain prerequisites for running matches.
- **Replaces:** "Run Java local baseline" in TEST_PLAN TC-01 and its checklist item "Java baseline still runs", and step 8 and an edge case in APP_FLOW FLOW-01. The baseline is now a Python-vs-Python match of the example bot: `examplefuncsplayer_py (A) wins (round 1290)`, replay SHA-256 `a08779089a8cc2b714bae4394502e4b4f34231c8ffd0fb4037b5ef6feaaac301`.
- **Consequence found while doing it:** without a Java class directory the engine server reports `Error while loading player ...` and the game runs to round 2000 with no bots. The launcher therefore gives the server an empty class directory. Running `./gradlew runLocal` by hand needs the same (`-PclassLocationA=<empty dir> -PclassLocationB=<empty dir>`).

## CN-003 — Project license: AGPL-3.0, same as the Battlecode scaffold (2026-11-24)

- **Owner instruction:** use the same license as Battlecode, to comply with the Battlecode licenses.
- **Decision implemented:** the project is licensed **AGPL-3.0-only** (root `LICENSE`, SPDX headers on our source files). Battlecode itself is mixed: the scaffold is AGPL-3.0, the Python engine package declares MIT, and the Java engine declares **no license** (see `LICENSING.md`). AGPL-3.0 is the only Battlecode license that governs code this project copies and modifies.
- **Resolves:** PROJECT_PLAN R5 and ARCHITECTURE A-05 / ADR-10 ("project license", previously open).
- **Obligations to carry:** modification notices for scaffold changes (section 5a), source offer to network users (section 13, for the future website). Details and open items (copyright holder, participant terms, **the unlicensed Java engine**) in `LICENSING.md`. Not legal advice.

## CN-004 — Bot policy: the engine's own rules (2026-11-24)

- **Owner instruction:** use the same policy as Battlecode.
- **Decision implemented:** bots may import only `random`, `math`, `enum` and `battlecode26`, and may use only the builtins and globals the engine gives them; single file `bot.py` with `turn()`. Written down in `BOT_POLICY.md`, generated into `backend/bot_validator/policy.json`, enforced early by the validator, and checked against the engine by tests.
- **Replaces:** PRD "Standard library and preinstalled third-party libraries may be used" and SRD-005. Those statements describe something the engine does not allow.
- **Not changed:** what the engine permits but the platform must contain (`open`, attribute walks, infinite loops) stays allowed by the *policy* and is reported as warnings. It is handled by isolation and limits (BIO-203/204, DEC-04), not by this policy. Making those rejections would need a new change notice.
- **Still open:** the numeric limits (DEC-04) and the upload size cap.

## CN-005 — Bot execution safety: decisions taken by the engineer under owner delegation (2026-11-24)

- **Owner instruction:** "handle all of this according to yourself" (the open points after the first sandbox version). These are reversible engineering decisions, not benchmark results; the owner can overrule any of them.
- **D1. Numeric limits (DEC-04): an interim profile is in force.** `backend/match_runner/limits.provisional.json`: turn 1.0 s, start-up 2.0 s, resident memory 512 MiB per team process, address space 4096 MiB, CPU 900 s, 256 open files, 16 MiB output, 512 tasks. They are generous multiples of three small bots (longest turn 19 ms, 22 MiB). They are **not benchmark-approved**: the PRD wants benchmarked values, so re-benchmark with realistic bots before a tournament. The file says so inside itself.
- **D2. An uncaught exception in one robot does not forfeit the match.** Engine behaviour is kept: that robot dies, the team plays on. The guard counts exceptions per team in the match record (`usage.teams.X.exceptions`) so the policy can be tightened later without re-running matches. Wall-clock, start-up, memory and process-limit breaches are forfeits. (TEST_PLAN TC-04's "bot crash" is read as a crash of the bot process, not of one robot.)
- **D3. Isolation runtime: bubblewrap + seccomp + cgroups, one process per team.** No container image yet; a container (DEC-11) should wrap the worker, not replace these layers. Each team's runner has its own sandbox; a host-side router joins both to the engine server. Linux x86_64 with unprivileged user namespaces only.
- **D4. Behaviour that differs from the official runner, accepted:** with one process per team, bots no longer share Python module state or the global `random` stream (the official runner puts both teams in one process, so a bot that calls `random.seed()` changes the other team's random numbers). Replays of seeded bots therefore differ from earlier runs of this project.
- **Still open (cannot be decided from here):** the engine's tie-break ("coin flip") is not seeded from anything we control (no seed property was found among the server's `bc.*` settings), so two identical runs can have different winners; TC-04's "retry with a new random seed" needs an engine-side seed. Also: approval of the benchmark-based numbers, the upload size cap.


## CN-006 — Failure classification: who loses when a bot's process dies (2026-11-24)

- **Task:** BIO-205 (classify bot/platform failure). Engineer's decision under the owner's earlier delegation ("handle it yourself", see CN-005); reversible, not an owner ruling.
- **Gap closed:** before this, only a recorded limit breach counted as a bot failure. A bot that crashed its own process (`os._exit`, a segfault, a kill by the operating system, leaving mid-game) was reported as `platform_failure`, which the retry policy would replay up to 10 times.
- **Rule:** if the match did not finish and no limit breach was recorded, whichever side **hung up the engine connection first** decides. That fact comes from the host-side router, which sits outside every sandbox; the runner's own log is not used, because bot code runs inside that process and can print anything.
  - a team's runner ended it first -> `bot_crash`, that team loses (forfeit), no rematch;
  - the engine server ended it first -> `platform_failure` (no loser, no winner);
  - a runner never connected -> `platform_failure` (the platform failed to start it);
  - no clue, or the whole-match timeout -> `platform_failure`.
  Every result also carries `outcome` = `completed | bot_failure | platform_failure`, the three values of the worker contract (API_CONTRACT §8), and for crashes the `evidence` (which leg closed first, exit status, signal name).
- **Trade-off, chosen on purpose:** a crash of the engine's own Python code inside a team's runner cannot be told apart from a bot crashing itself, because they are the same process. Such a crash is charged to that team. The opposite choice would let a losing bot force replays by crashing itself. `evidence` is kept so an Admin can review a suspicious case; a dispute workflow is deferred in the PRD.
- **Other limit:** an operator or the host killing a runner process from outside (for example the kernel's out-of-memory killer outside our cgroup) is also charged to that team, since the router only sees the connection close.
- **Replaces:** nothing in the PRD; it implements PRD "Bot crash/timeout/instruction-limit = auto loss, no rematch" for crashes and keeps "platform failure -> same map and versions, new seed, up to 10 retries".
- **Still open:** TC-04's "retry with a new seed" (the engine tie-break seed is not controllable), the retry loop itself (BIO-306), structured logs (BIO-206).

## CN-007 — Log integrity fix and structured match logs (2026-11-24)

- **Task:** BIO-206 (structured logs). Engineer's decisions under the owner's delegation (see CN-005); reversible, not owner rulings.
- **Defect found and fixed first (my own earlier work):** the launcher read the winner, the reason and the server errors from the engine's console log with unanchored patterns, taking the first match. A bot can write anything into that log through `log(...)`, including line breaks, because the Java server prints the text unescaped. Reproduced on 2026-11-24: a bot that logged `"\n[server]   <its name> (A) wins (round 2)\n[server] Reason: forged"` was reported as the winner with a forged reason; a bot that logged a `[server:error]` line made its own match a `platform_failure`, which the retry policy would replay (so a losing bot could dodge a loss). Neither needed to break out of the sandbox.
- **Fix, two layers:** (1) the router now parses and rebuilds every frame a runner sends (`sandbox.py` `canonical_runner_frame`): a frame must be JSON `null` or `{method: int, params: list}`, anything else ends that runner's connection (charged to that team, like any early hang-up, CN-006); every line break kind in any text becomes a newline plus `  | `, other control characters (including ESC) are dropped, so no bot-controlled line can start with `[server`, `[A: #...` or `BIO-GUARD`. (2) The launcher's parsers are anchored to the start of a line and take the **last** match. The router sits outside every sandbox, so a bot cannot bypass it.
- **Behaviour changes:** runner frames reach the engine as canonical JSON (same content, different bytes; extra keys dropped; duplicate keys collapsed); multi-line bot output appears in the server log with `  | ` before each continuation line; a bot that sends a malformed frame forfeits. `router.text_rewrites` counts rewritten strings per team (a traceback is also multi-line, so a non-zero count is not by itself suspicious).
- **Structured log (new):** every `run` writes `match-<stamp>.events.jsonl` (schema 1) and returns `structured_log` (path, event count, SHA-256). Events carry `trace_id`, `match_id`, `attempt` and a **visibility**: `all`, `team:A`, `team:B` or `staff`. Format and contents: `docs/TECHNICAL_DOCUMENTATION.md` section 3.7.
- **Default for "who may read what"** (API_CONTRACT section 9 item 6 was open): a participant sees `all` plus their own team; an Organizer sees `all` plus both teams; only an Admin sees `staff` (platform diagnostics: exit statuses, router evidence, engine lines). `match_log.view()` is the single place this is decided. Changing it means changing that function and the tests.
- **Redaction** is best effort (host paths, home directories, e-mail and IP addresses, bearer/JWT/known tokens, `password=...` pairs, long mixed tokens), applied to bot text and engine lines before they are stored. It does not prove that nothing sensitive can appear (BIO-NFR-10).
- **Not changed:** the guard's own records still come from the runner log, which a bot can write to. The team in a record is taken from the writing process (CN-005), so a forged record can only blame its writer; its numbers are type-checked before they enter the log.
- **Still open:** the retry loop (BIO-306); where logs are stored (DB or object storage, DATA_MODEL); how long they are kept; whether Organizers should see staff diagnostics; an engine seed (`seed` is `null` in every log).

## CN-008 — Router turn checks, a host-side response deadline, hardened validator (2026-11-24)

- **Task:** self-review of `backend/match_runner` (`docs/SECURITY_REVIEW.md`, SR-01 to SR-06). Engineer's decisions under the owner's delegation (see CN-005).
- **Owner confirmation (2026-11-24):** the owner confirmed that these rules stay ("The rules stay"): the sender is charged for protocol violations and for a silent runner, and the router's response deadline stands. The deadline's numeric slack (2 s plus twice the limit) was not discussed and remains tied to the benchmark (DEC-04). Still reversible by a later change notice.
- **Defects found in my own earlier work and fixed** (each reproduced in a real sandboxed match first):
  - **SR-01 (High):** a bot could send engine calls during the other team's turn; the engine server read them as the other team's robot. Results could be manipulated (2 of 5 runs an A win in round 1, 2 of 5 a forfeit charged to the victim). The router now accepts a call only from the runner whose turn it is, and a null only as the answer to a notice it forwarded; a frame that breaks this is dropped and charged to the sender.
  - **SR-02 (Medium):** a bot could freeze its own process, and the in-process guard with it; the match then ended as a `platform_failure` after the whole-match timeout (a free replay). The router now has its own clock: a runner silent for more than `2 x max(turn, start-up limit) + 2 s` after being handed work is charged (`runner_unresponsive`).
  - **SR-03 (Medium):** an engine method number outside the engine's range crashed the Java server and was reported as a `platform_failure`. The router now refuses it and charges the sender.
  - **SR-04 (Medium, latent) and SR-05 (Low):** the validator reads only regular files (no symlinks, FIFOs, devices), at most 2 MiB, and reports unparseable or too-deep source as `E-SYNTAX`; team folder names must match `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`.
- **Behaviour changes:** new classification kinds under `bot_crash`: `protocol_violation` and `runner_unresponsive` (outcome `bot_failure`, the other team wins by forfeit, no rematch); public log wording per kind; `launcher.py` passes a deadline to the router whenever a limits profile is in force; validator results for hostile files change from a crash or hang to `E-FILES`, `E-SIZE` or `E-SYNTAX`; a normal match's `first_end` leg is no longer asserted by the tests (it is a race once `end_game` is sent; it never affected the result).
- **Trade-offs chosen on purpose:** the deadline slack (2 s plus twice the limit) is a guess and a heavily loaded host could charge a healthy runner; the 2 MiB validator ceiling is a safety limit for the validator itself, not the upload cap (`max_bytes` stays an owner decision); a frame with a valid method number and bad parameters is still attributed by which side closed the connection first.
- **Not fixed:** SR-06 (server-side Java exceptions are not counted as server errors) and the parameter-type residual in SR-03. A human or third-party review is still open.
- **Replaces:** nothing in the PRD. It makes CN-006's rule ("a bot cannot dodge a loss by breaking the match") true for three more ways of breaking it.

## CN-009 — Match jobs with platform retry and an Admin incident (2026-11-24)

- **Task:** BIO-306 and the core of BIO-301/302, in `backend/match_orchestrator/` (library only; no service, queue, API or database). Engineer's decisions under the owner's delegation (see CN-005); every item below is reversible by a later notice.
- **D1. Retry cap = 10 attempts in total** (the first plus nine retries), the DEC-05 recommendation. SRD-011 says "retry up to 10 times", which can also mean 11 attempts; the code takes `max_attempts` as a parameter (1 to 100). Only platform failures count; a bot failure ends the match.
- **D2. State after the cap is called `paused`** (DATA_MODEL left the name and the resume authority open). An incident `retry_cap_reached` is stored and the alert function is called. `resume_paused(match, actor, extra_attempts)` exists as a mechanism; **who may call it is not decided here**.
- **D3. A worker that disappears counts as a platform failure** (`worker_lost`) once its lease expires, and counts towards the cap, so a poison match cannot loop forever.
- **D4. A launcher answer is accepted only if it is consistent.** A winner without `ok: true` (non-zero exit, timeout) is retried instead of published, because the replay may be incomplete. Anything malformed is a platform failure; the platform never invents a winner.
- **D5. Configuration errors do not retry.** A missing bot folder or failed version check pauses the match at once (`configuration_error`). Port busy and host-lock timeout stay retryable.
- **D6. A match is played with the exact submission versions stored when it was created**; folders are `bots_dir/<submission reference>`, which an upload service must make immutable.
- **Behaviour change in `backend/match_runner`:** `launcher.PortBusyError` (a subclass of `LauncherError`) is raised for a busy loopback port; nothing else changed.
- **Not met, and why:** TC-04 requires "a new random seed" per retry. The engine's tie-break seed cannot be controlled (CN-005), so attempts record `seed: null` and a retry replays the same inputs. The orchestrator already passes a seed to the run function when one is supplied (`seed_fn`), so this needs only an engine-side change. The Admin alert has no real channel yet (notifications are a later epic): it is a function parameter, and an undelivered incident stays pending.
- **Still open:** DEC-11 (the JSON file store is a stand-in), BIO-303/304/305, who may resume a paused match, lease length versus match length (no heartbeat), and an independent review.
- **Replaces:** nothing in the PRD. It implements SRD-010/011, DATA_MODEL "Match" and the idempotency rule for worker jobs (API_CONTRACT section 8).

## CN-010 — Tie-break maps and the 50/50 coin flip (2026-11-24)

- **Task:** BIO-304 (PRD 6.4, SCN-03, TEST_PLAN TC-05), in `backend/match_orchestrator/tiebreak.py` (library only). Engineer's decisions under the owner's delegation (see CN-005); every item is reversible by a later notice.
- **Found in the engine source first:** the engine has no tie result. If points, robots alive and cheese are equal it calls an unseeded `Math.random()` inside the game and still names a winner, printing `The winning team won arbitrarily (coin flip).` (`battlecode.server.Server`, `DominationFactor.WON_BY_DUBIOUS_REASONS`). Its other tie-breakers (points, then robots alive, then cheese) are part of the game's own rules.
- **D1. A game is TIED when, and only when, the engine's reason line is that coin flip.** The engine's pick is stored (`engine_pick_ignored`) and never used. Games decided by points, robots alive, cheese, destroyed rat kings or resignation are decided. The line is an engine line that the launcher parses anchored (CN-007); bots cannot forge it. If the PRD means something else by "tie" (for example any game decided by a secondary tie-breaker), change `_absorb` only.
- **D2. A match is a series of games.** Game 0 is the scheduled map. If it is tied: normal stage = 1 predefined tie-break map, final = 3, played one after the other on the same teams and the same submission versions. The maps are fixed when the series is created. Each game is an ordinary match, so it has its own platform retry (cap per game), incident and exactly-once handling.
- **D3. Final stage: all three maps are always played** (PRD: "three maps automatically and sequentially"), even if two already decide it, so all three replays exist. The winner is the team with more tie-break map wins. A tie-break map that is tied again counts for nobody. Equal wins (including 0-0) go to the coin flip. The first game's result does not count once it is tied.
- **D4. A bot failure in any game ends the series at once** and the other team wins (`bot_forfeit`); remaining tie-break maps are not played (PRD: no rematch, opponent advances).
- **D5. The coin flip** is drawn once, by `secrets.randbelow(2)` (operating-system randomness), inside the same store transaction that records it, only when the series has no flip yet and is not finished. It is never redrawn: repeated jobs, second workers and restarts read the stored flip. A coin function that returns anything but `A` or `B` records nothing. The record (`id`, time, side, team, both tied teams, the games played, tie-break wins, `probability_each: 0.5`, `rerolls_allowed: false`) and the series `history` are the audit trail; `public_view` shows the flip without host paths, hashes or bot details.
- **D6. A game result needs the engine's reason line** to be accepted inside a series (otherwise the attempt is a platform failure, `missing_reason`, and is retried), because deciding "win or tie" without it would be a guess. Standalone matches are unchanged.
- **D7. Games of a series are never advanced on their own.** `take_advancement` returns nothing for them; `take_series_advancement` hands the series result to the bracket once.
- **Tested for real:** the example bot against itself on `DefaultSmall` ties by the engine's coin flip at round 1310 every time (symmetric position), so a real final-stage series plays four games and ends in one coin flip (3 of 3 probes, plus the integration test).
- **Not done:** where the tie-break maps are stored and chosen (TournamentMap, tournament setup), the qualification-cutoff draw (separate rule, needs the draw inputs, DEC-14), the screen and API that show the flip, the Admin audit log (the series `history` is only the source), who may resume a paused game, and the engine seed (TC-04). No independent review.
- **Replaces:** nothing in the PRD. It implements PRD 6.4 tie handling and SCN-03 on top of CN-009.

## CN-011 — Bracket, byes and the Organizer-started round runner (2026-11-24)

- **Task:** BIO-302 and BIO-303 without house bots, in `backend/match_orchestrator/bracket.py` (library only). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. The bracket is drawn once**, at creation, with the operating system's random source, and the draw (pairings, byes, time, method) is stored and never redrawn: creating the same bracket again returns the stored one. It is a fixed tree of size 2^k; later rounds pair the winners of neighbouring matches. PRD says "random pairings"; it does not say whether each round is redrawn. Redrawing every round is possible later without touching the rest.
- **D2. Byes:** `size - N` byes, all in round 1, each in a different pair, so no bye meets another bye and no later round has one. Which teams get them is random. A bye is recorded as already won (`result_type: bye`). Byes go to human teams (SRD-021).
- **D3. The last round is the final** (3 tie-break maps); every earlier round is normal (1 tie-break map). Each match is a series of CN-010. The play map of match `i` in round `r` is `play[(i + r - 1) % len(play)]`; where maps come from is a tournament-setup matter that does not exist yet.
- **D4. Organizer starts each round** (`start_round`, records the actor). A round can start only when the previous one is complete; starting twice changes nothing; `run_round` refuses an unstarted round. The matches of a round are played one after another.
- **D5. Advancement is read from the finished series and is idempotent** (`settle`). A match gets its winner once; the bracket marks the series' advancement as taken in the same transaction. A worker that dies between "series result recorded" and "winner advanced" loses nothing, which closes the gap CN-009 left open. Two workers on one round never play a match twice.
- **D6. A paused game pauses its round** (and keeps the next round locked) until an operator resumes the game and the round is run again. Who may resume is still undecided.
- **D7. House bots are refused with an error that names DEC-06.** The brief says only that they fill gaps and cannot advance or become champions; any algorithm for where they sit and what happens when one beats a human would be invented, and it would decide who can win. Implement it after the owner approves rules and examples (PRD: "needs approval and proof-of-concept testing").
- **Tested for real:** three example-bot teams play a 4-slot bracket with one bye to a champion (two series, each a coin-flip tie of four games). 23 tests in total, 22 unit and 1 real. Seven of eight deliberate breakages fail the suite; the eighth was an equivalent mutant (it kept byes in distinct pairs) and led to a test that bye places and pairings vary with the draw.
- **Not done:** house bots, the API and authorization for starting a round, a queue or service that runs `run_round`, storage of tournaments and maps, the qualification-cutoff draw, replay lifecycle, a champion/qualification hand-off, notifications. No independent review.
- **Replaces:** nothing in the PRD. It implements SRD-020, SRD-023 and part of SRD-021 on top of CN-009 and CN-010.

## CN-012 — Replay storage, access and purge at archive (2026-11-24)

- **Task:** BIO-305 in `backend/match_orchestrator/replays.py` (library only). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. Format = the engine's own `.bc26` file, one per game** (DEC-10 recommendation, still interim). A series of several games has several replays. Only the replay of the attempt that produced the recorded result is stored; replays of failed attempts are not. The file is checked on the way in: regular file, not a link, gzip magic and a complete gzip stream (a cut-off file is refused), SHA-256 equal to the one the launcher recorded. The size ceiling (512 MiB) is only a guard against a broken worker, not a product limit.
- **D2. Access rule** (PRD 6.4, API contract `GET /matches/{id}/replay`): Admin may see every tournament; an Organizer only assigned ones; a participant only tournaments where their team is registered, **any** match of that tournament, not only their own. The caller passes a `Viewer`; this module does not authenticate. No access and unknown game give the same `NotFound` (safe 404). After archive everyone with access gets `Gone` (410), **Admin and Organizer included**. A missing or damaged file gives `Unavailable` and a staff incident (FLOW-06). The stored hash is checked on every fetch.
- **D3. Archive = mark, then delete, then verify.** The tournament is marked archived first (from then on nothing is served and nothing new is stored: a worker that finishes late is refused, and the check and the file move happen under the same lock as the mark), then the folder is emptied and removed, then the records say `purged`. `replays_deleted` is `true` only after the folder is gone. A failed delete says `false`, raises a `purge_failed` incident and is retried by `purge_pending`; a crash between the steps is finished the same way. Every purge sweeps the whole folder again, so a file that reappears (restored backup, stray copy) is removed on the next run. A reader that already had the file open when the archive ran keeps reading until it closes it.
- **D4. Results, brackets, series and match records are not touched** by a purge (tested byte for byte on the match store). The index keeps who archived and when, the counts, and each replay's `deleted_at` and reason.
- **D5. Where files live:** `<vault>/<tournament>/<game>.bc26`, folders 0700 and files 0600, ids restricted to `[A-Za-z0-9._-]` with no `..`. A link in place of the tournament folder is never followed, for writes or for the purge. The index is a JSON file with the same lock and atomic-write rules as the match store (`JsonFileStore` gained two hooks for that); it is a stand-in for database tables (DEC-11), and the vault for private object storage.
- **Tested:** 39 tests (38 unit with real gzip files, 1 real engine match stored, served and purged), eight deliberate breakages (no access check, archived still served, late register allowed, unknown files not swept, purge claiming success on error, no hash check on fetch, no gzip completeness check, hash mismatch accepted) all fail the suite; one of them survived the first version, which led to a deterministic test of the register-versus-archive race.
- **Not done / not verified:** the HTTP endpoints, authentication and how a `Viewer` is built, notifications, backups of the vault, object storage and short-lived URLs, a browser player (DEC-10), whether a replay contains text a bot wrote (indicator strings, which the engine can put in replays) and so whether showing every replay to every participant leaks anything the owner cares about, space limits, retention if an archive is never run, and who may archive (the API says Admin or assigned Organizer). No independent review.
- **Replaces:** nothing in the PRD. It implements SRD-070 and the storage, access and purge parts of BIO-REQ-08 (TC-08 steps 1, 2, 4, 5 at library level).

## CN-013 — Upload check: static check and a trial match (2026-11-24)

- **Task:** BIO-202 (PRD BIO-REQ-04 "runtime compatibility before activation", SRD-050/051), in `backend/submission_check/` (library only). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. Runtime validity = a trial match.** After the static check passes, the exact validated bytes play two full games on `DefaultSmall` against the scaffold's example bot (pinned by SHA-256): the candidate on side A, then on side B. Both sides, because a bot can fail only on one side's start positions. Winning is not required.
- **D2. Three outcomes.** `valid`; `rejected` (static error, or the candidate crashed, hung, broke the protocol or breached a limit: participant must change something); `inconclusive` (platform failure, busy host, or the *reference* bot failed: nobody is blamed, the file does not become active, it is checked again). A participant fault outranks an inconclusive game.
- **D3. The verdict is bound to the file.** The file is read once; what was validated is what is staged, played and hashed. `may_activate(verdict, sha256)` is true only for `valid` with no reasons and that exact hash, so a file swapped after the check cannot ride on an old verdict.
- **D4. Reasons are fixed wording.** Bot-written text never becomes a reason; the bot's own output is attached separately as the participant view of the structured log (redacted, clipped).
- **D5. Same host lock as tournament matches** (one engine port per host); the trial uses the sandbox and the same limits profile, so what is rejected follows the interim limits (DEC-04).
- **Tested:** 21 tests (19 unit, 2 real games); ten deliberate breakages, eight caught at once and two (re-read of the file; static re-check of the read bytes) caught after two tests for a swap between validation and staging were added.
- **Not done:** upload endpoint, storage and activation state, history of verdicts (SRD-053), upload size limit (DEC unset), throttling and queueing of checks, which maps and how many trial games, independent review.
- **Replaces:** nothing in the PRD. It implements the "runtime" part of BIO-REQ-04 and the gate behind SRD-051.

## CN-014 — Map pools for tie-breaks (2026-11-24)

- **Task:** BIO-303/304 follow-up in `backend/match_orchestrator/maps.py` (library only). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. Engine maps only.** A pool may use only maps shipped in the pinned engine jar (43 in 1.2.6). Organizer-uploaded maps are hostile input (size, format, validation not designed) and are not supported.
- **D2. A pool is one immutable version.** Played maps (1 to 50), 1 tie-break map (normal tie), 3 tie-break maps (final tie), the engine version and each map file's SHA-256. A different set is a new pool id; the same content again returns the stored pool; different content under one id is a conflict (DATA_MODEL: map references are immutable by version, SRD-012).
- **D3. A tie-break map must not also be a played map; maps within a list do not repeat.** The PRD says "predefined tie-breaker map(s)" without saying more; a tie "broken" on a map the teams already played is not a new test. The normal and the final tie-break lists may share a map. Reading is mine; the owner may relax it.
- **D4. A bracket is drawn only on a pool that matches the running engine** (`create_bracket_from_pool`): a missing map, a changed file or another engine version refuses the draw. The pool id is stored on the bracket, and a second pool id for the same bracket conflicts. The check runs at draw time only, not before each round.
- **Tested:** 34 tests (32 unit with a built jar, 1 on the real pinned jar, 1 real two-team final on three real tie-break maps with `BIO_INTEGRATION=1`); twelve deliberate breakages: eleven caught, one equivalent (the declared-size check, the bounded read behind it catches the same file). One survivor became a test (a second pool with identical maps). All pass on Python 3.12 to 3.15.
- **Not done:** custom maps, who chooses a pool and where tournament settings are stored (EPIC-04), re-verification before each round, the map list shown to participants, no independent review.
- **Replaces:** nothing in the PRD. It supplies the "predefined tie-breaker maps" that SRD-024/025 and CN-010 assumed.

## CN-015 — Whole-tournament simulation on the real engine (2026-11-24)

- **Task:** `backend/match_orchestrator/tests/test_tournament_e2e.py` (test only, no product code changed). It plays the pieces built so far together: a map pool from the real engine jar, a drawn bracket for **five** human teams (so byes), rounds started one by one, real sandboxed matches, replays collected after each round, then archive.
- **What it checks:** the crashing team loses its first real match by `bot_forfeit` in a single game and never wins; the example bot against itself ties game 0 (the engine's own coin flip), so every normal match plays the one pool tie-break map and the final plays all three in order; a stored platform coin flip exists exactly when `result_type` says `coin_flip`, with no rerolls; every winner is advanced once (`advancement.taken_at` set) and a second worker re-running every round changes nothing; no alert is raised; replays are stored for finished games, a participant of the tournament can fetch one, a stranger gets `NotFound`, the files are on disk before the archive and gone after it, `Gone` for Admin, and the bracket and champion are untouched.
- **Result:** it passed on the first real run (about 48 s); it found no defect, so no code was changed. Four deliberate breakages (pool tie-break map ignored, advancement never taken, collect stores nothing, archive reports a purge without deleting) were each caught; the last one survived the first version of the test (a `Gone` answer does not prove the files were deleted) and the test now checks the folder on disk.
- **Not covered, so TC-05 is still open:** house-bot fillers (DEC-06), the qualification-cutoff draw (DEC-14), a tournament with more than five teams, API and authorization, a queue or service between the Organizer's click and the worker, Admin alert delivery, a bot-forced platform failure inside a tournament. Only the example bot and one crashing bot were played, so nothing here says the bracket is fair for stronger or stranger bots.


## CN-016 — Submission registry: versions, activation, history, deadline lock, access (2026-11-24)

- **Task:** BIO-EPIC-05 (follows BIO-202; PRD BIO-REQ-14, SRD-050 to SRD-058), `backend/submission_registry/` (library only: no endpoint, no authentication, no tournament storage). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. Who may do what (DEC-02 recommendation, adopted):** only the **captain** of a team uploads; every team member reads history and downloads; the assigned Organizer and Admin read and download but every write is refused (`Forbidden`). Admin does not upload on a team's behalf. Anybody else gets `NotFound`, the same answer as for a team that does not exist.
- **D2. Two stages.** `submit` runs the static check on the exact bytes at once (SRD-050) and stores every upload as an immutable version, `validating` or `invalid` with the reasons (invalid versions stay in the history and use a version number). The trial match (`submission_check`) is run by a worker: `claim_check` (one worker at a time, a lease of 30 minutes, then a dead worker's claim can be taken over), then `record_verdict`; `run_check` does both and gives the claim back if the check itself cannot run. A verdict is accepted only for the live claim and only if it names the exact stored file.
- **D3. Activation (SRD-051/052).** `valid` -> the highest valid version is active. `rejected` -> `invalid`; `inconclusive` -> may be checked again; neither displaces the active version. A late verdict for an older version does not replace a newer active one.
- **D4. Deadline (SRD-054).** The upload time counts: an upload before the deadline may still be checked and activated after it; a refused upload uses no version number. The registry does not store deadlines: the caller passes the current one, so an Admin extension is just a later deadline. A retry of an upload that already succeeded returns the same answer even after the deadline (idempotency key per team; the same key with other bytes is a conflict).
- **D5. Storage and immutability (SRD-055).** `<root>/<team>-v<N>/bot.py`, folder 0500 and file 0400, so `<root>` can be the match runner's `bots_dir` as it is. Before any worker, download or match uses a version, the folder is checked again (plain folder, only `bot.py`, SHA-256 equal); a mismatch is `Unavailable` plus a staff incident. `pin_tournament` records, once and after the deadline, which version each team plays with (write-once; refused while a team still has an unfinished check unless the caller allows it); `verify_pins` re-checks the pinned folders before a round.
- **D6. Interim limits, not product decisions:** 256 KiB per file, 500 versions per team (history is kept, so uploads must be bounded).
- **D7. Staff reads are audited.** A download by an Organizer or Admin writes an audit entry; team members' own reads do not.
- **D8. The bot's own output is not stored.** The trial verdict can carry the bot's redacted output (CN-013); the registry keeps only fixed-wording reasons, the per-game judgement and numbers, clipped. Showing the participant that output needs a separate decision.
- **Tested:** 55 unit tests (fake clock, hand-made verdicts, parallel uploads, tampered, replaced and orphaned folders) and 2 real ones with `BIO_INTEGRATION=1` (an example bot uploaded twice, really checked, activated, pinned and played through the match runner from the registry folders; a real crashing bot rejected while the active version stays). Passes on Python 3.12 to 3.15. 24 deliberate breakages: 23 caught at once; the survivor (verdict about another file for a non-valid status) became a test and is caught.
- **Not done:** upload endpoint and error format, authentication and how an `Actor` is built from a session, tournament and deadline storage, deadline extension and emergency override, registration link (is this person on this team in this tournament), notifications, rate limiting beyond the version cap, deletion and retention of source files (DEC-13), the database (DEC-11), calling `verify_pins` from the orchestrator, a queue that feeds `run_check`, no independent review.
- **Replaces:** nothing in the PRD. It implements the state and rules around `bot_validator` and `submission_check`.


## CN-017 — Worker and job queue outside the web process (2026-11-24)

- **Task:** BIO-EPIC-03 (SRD-007, BIO-REQ-05), `backend/work_queue/` (library plus a command-line worker; no API, no scheduler). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. Two job kinds, ids only.** `check_submission` (the CN-013 trial match through `submission_registry.run_check`) and `run_round` (`bracket.run_round`). A payload that carries anything else, a path or a different key, is refused, so a job cannot name code or a file. The queue is a JSON file with the same lock, atomic write and "damaged is never empty" rules as the match store; it is a stand-in until DEC-11.
- **D2. One live job per key; claim, lease and renewal.** Enqueueing the same work returns the live job. A claim has a token and a lease (120 s default) that a helper thread renews while the handler runs. A lost lease is taken over and counts as a failure of the job. An outcome from a worker that lost the claim is refused.
- **D3. Retry policy (interim numbers):** 5 failures (errors or lost leases) then `dead` with an incident and an alert; waits of 30 s doubling to 1 h. `Permanent` is dead at once. A deferral (someone else holds the work) is no failure but ends dead after 1000.
- **D4. An inconclusive upload check is a job failure, not a result.** The version stays not active, the participant is not blamed (CN-013 D2), the check is retried by the queue; at the cap staff get an incident. A rejected bot is a normal, finished job.
- **D5. A paused round finishes its job.** The orchestrator already holds the incident; an operator resumes the game and queues the round again. Who may resume is still open (CN-009).
- **D6. Shutdown.** First SIGTERM/SIGINT finishes the running job and stops; the second hands the job back without a failure.
- **D7. One engine match per host.** The worker passes the same `host.lock` to trial games and tournament games; the registry folder is the match runner's bots dir.
- **Tested:** 53 tests (52 unit, 1 real: the worker started as a separate process checks two uploaded example bots, then plays a started final round with real sandboxed games, 44 s; `BIO_INTEGRATION=1`). Unit tests pass on Python 3.12, 3.13, 3.14 and 3.15. 29 deliberate breakages (rule by rule: stealing live jobs, token not checked, no dedupe, no cap, no renewal, signal counted as failure, inconclusive treated as done, host lock not shared and others) were each caught; the last one needed a wiring test that the first version lacked.
- **Not done:** an API or scheduler that enqueues work (nothing yet queues a check at upload time, calls `purge_pending` or `verify_pins`, or sends notifications), several hosts, a worker container or image, a real Admin alert channel, renewal of the orchestrator's own per-attempt lease (2400 s), the database (DEC-11), independent review.
- **Replaces:** nothing in the PRD. It supplies the worker boundary that SRD-007 and the architecture's ADR-03 ask for.


## CN-018 — The flow between upload, queue, pins, bracket and round (2026-11-24)

- **Task:** BIO-EPIC-03 (SRD-007, SRD-023, SRD-054, SRD-055), `backend/tournament_flow/flow.py` (library; no API). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice. It adds no rule of its own about who wins or who may play: it joins the registry (CN-016), the queue (CN-017), the map pool and bracket (CN-014, CN-011) and the replay vault (CN-012) in the only order that is safe.
- **D1. An upload queues its own check.** `upload` = `registry.submit` + `enqueue_check` for a `validating` version. A statically invalid version needs no job. A retry with the same idempotency key returns the same version and the same live job, and creates the job if the first call died between the two steps.
- **D2. `sweep_checks` finds unchecked versions nobody will check** (`validating` or `inconclusive`, no live job) and queues them. A version whose job is **dead** is never requeued by the sweep: that is an incident for an operator (`revive`), or a version that can never be checked would cycle for ever.
- **D3. `open_bracket` pins first, then draws.** After the deadline `registry.pin_tournament` fixes the version per team (write-once; refused while a check is still pending), then the bracket is drawn from a verified map pool with exactly those versions. The bracket records its tournament. A repeated call returns the stored draw; a later upload cannot move it.
- **D4. A team with no active version is excluded and listed, not dropped silently.** Fewer than two playable teams is refused and nothing is drawn. **Owner decision needed:** whether such a team should lose by forfeit, be replaced by a house bot (DEC-06) or simply be left out as now; the PRD names byes and house bots, not this case. Registration status (SRD-044) is not known here either.
- **D5. `start_round` verifies before it starts.** Every team's pinned file is re-hashed (`pinned_folder`: a mismatch is `Unavailable` plus a staff incident), the pinned version must be the one the bracket was drawn with, and the bracket must have a tournament; only then does the Organizer's start happen and the round get queued. Starting twice queues one job; a completed round queues nothing. This closes the gap that the orchestrator did not call `verify_pins` itself (it is done here, once per round start).
- **D6. `housekeeping` is the timer's work:** `sweep_checks`; with a vault, store the replays of finished games (a tournament that is already archived is skipped and listed) and finish interrupted archive purges. Safe to repeat.
- **Tested:** 29 tests (28 unit on the real registry, queue, bracket and vault with fake checks, fake games and a fake clock; 1 real with `BIO_INTEGRATION=1`: two example bots uploaded, checked by a separate worker process (static check plus real trial matches), activated, pinned, drawn from the real engine maps, started, queued and played to a champion, 46 s). Unit tests pass on Python 3.12 and 3.14 and the default `python3`; the other versions were not on this machine's path. 19 deliberate breakages: 18 caught at once; the survivor (sorting teams before the draw) is equivalent because the stored pins already fix the order.
- **Not done:** the API that calls these functions and decides who may (upload, open, start); who triggers `open_bracket` at the deadline (a scheduler); a timer that runs `housekeeping`; tournament, deadline and registration storage (EPIC-04/05/06); notifications; house bots; no independent review.
- **Replaces:** nothing in the PRD.


## CN-019 — Tournament lifecycle, approval, deadlines and the deadline timer (2026-11-24)

- **Task:** BIO-EPIC-06 (SRD-030 to SRD-037, SRD-054, BIO-REQ-12), `backend/tournaments/` (`tournaments.py`, `scheduler.py`; library, no API). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice. Until now every library took "the tournament" and "the deadline" from a caller that did not exist; this is the record behind them.
- **D1. State machine as in DATA_MODEL:** `draft -> pending_approval -> approved -> registration_open -> running -> completed -> archived -> deleted`, plus `rejected` (edit, resubmit). An Organizer's draft must be submitted by its creator and approved by an Admin; an **Admin's own draft may be approved directly** by an Admin (the API contract says an Admin's draft is created as `draft` and only the Organizer's enters `pending_approval`). A rejection needs a reason, which is kept with every decision.
- **D2. Who may do what.** Admin: everything. Organizer: sees and edits the tournaments in `Actor.tournament_ids` **and the ones they created** (no assignment record exists yet; without this a creator could not edit their own draft). Participant: sees a tournament only when the API layer lists it in `tournament_ids` and it is published (`registration_open` or later); changes nothing. Anybody else gets `NotFound`, the same text as for an unknown id; a deleted tournament is known to Admin only.
- **D3. Deadlines.** Two, independent, both stored as a history (who, why, when, superseded). **Registration may not be later than submission** (teams must be able to upload after registering; my reading, the PRD says only "independent"). Both must be in the future when set. DEC-08 (a separate configuration-freeze deadline) is not built, as the recommendation says.
- **D4. Ordinary edit and the lock (SRD-033, SRD-036).** Editable: name, description, map pool, the two deadlines. **Each field is frozen by its own deadline** (registration deadline: itself; submission deadline: the rest), after that even an Admin gets `DeadlineLocked` and must extend first. Before approval nothing is locked. `expected_version` rejects a stale editor. Pending, running and later tournaments cannot be edited. The field-to-deadline mapping is my reading of "the relevant deadline".
- **D5. Extension (SRD-035).** Admin only, `confirm`, a reason, later than now and than the current value, also after the deadline has passed; registration cannot pass submission. **Refused once the bracket is drawn** (`running` or later): the pins are write-once, so reopening uploads would promise what the draw cannot keep. The answer carries the notice (old, new, reason, time, authorizer); sending it needs the notification module.
- **D6. Emergency override (SRD-037).** Admin only, `confirm`, a reason; only name, description and map pool (a deadline has its own extension). The map pool is closed once the bracket is drawn (the bracket stores its own maps). Audit entry and notice with setting, old and new value, reason, time and authorizer.
- **D7. Registration opening is manual** (Admin or the managing Organizer; the PRD leaves manual or scheduled open). Archive deletes the replays first (`replays.archive_tournament`) and only then marks the tournament archived; a crash in between is finished by repeating the call. **Delete** (Admin) erases name and description and keeps the id, the history and the audit; refused while running, and while completed but not archived (the replays would outlive the record).
- **D8. The timer (`scheduler.tick`).** Every pass: a `registration_open` tournament whose submission deadline passed is drawn (`flow.open_bracket`, bracket id = tournament id) and marked `running`; a `running` one whose bracket has a champion becomes `completed`; then `flow.housekeeping` and delivery of open incidents. Safe to repeat, to run twice and to resume after a crash between the draw and the status change. **It never starts a round** (the Organizer's control). Checks still running = `waiting`, no incident. A tournament that cannot be drawn (no map pool, no uploads, fewer than two active bots, a pool that no longer matches the engine, anything else) is reported as `blocked` with **one** staff incident per tournament and reason; one tournament's trouble never stops the others. A tournament whose registration was never opened is left alone.
- **Defect found in CN-018 and fixed here (D3 of CN-018):** `open_bracket` wrote the write-once pins before it checked that two teams could play. A tournament with fewer than two active bots would pin, fail, and could then **never** be drawn, even after an Admin extension and a new upload. It now previews the pins (`registry.preview_pins`, read only; `pin_tournament` shares its code) and refuses before pinning; pending checks still win over "too few teams". Regression tests in the flow, registry and scheduler suites.
- **Tested:** 71 new tests (53 lifecycle, 18 scheduler) plus 6 for the fix; unit tests on Python 3.12 and 3.14: 551 tests across the backend pass on both (48 skipped without `BIO_INTEGRATION`). 31 deliberate breakages (access, locks, versions, confirm, deadline rules, archive order, delete rules, the timer's guards, the pin guard): 30 caught at once; the survivor (the guard ignoring pending checks) became a test and is caught. **Python 3.13 and 3.15 were not on this machine's path, so not run here.** No real-engine run: the scheduler uses the flow's own fake checks and fake games (the real flow was proven in CN-018).
- **Not done:** the API and authentication (an `Actor` is passed in), real Organizer assignments (EPIC-04), registration and rosters (the default team list is "teams that uploaded"), notifications, who starts rounds on a schedule (deliberately nobody), a timer process or unit (`tick` is a function), deletion of the data other libraries hold for a deleted tournament, the database (DEC-11), independent review.
- **Decisions for the owner (default in force):** D1 (Admin drafts approve directly), D2 (a creating Organizer counts as assigned), D3 (registration not after submission), D4 (field-to-deadline mapping), D5 (no extension after the draw), D7 (manual opening; completed tournaments must be archived before deletion).
- **Replaces:** nothing in the PRD. It supplies the record and the rules of PRD 6.1 and API_CONTRACT section 3.

## CN-020 — Official roster, invitation codes and registration (2026-11-24)

- **Task:** BIO-EPIC-05 (SRD-038 to SRD-044, BIO-REQ-13), `backend/registration/` (`registration.py`; library, no API). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice. Until now a team was a string that an upload carried and nothing said who belonged to it or who could upload; this is where teams and members come from.
- **D1. Roster format and rules.** Rows are objects (or a CSV with the header `email, team_key, team_name, member_number, role`, columns in any order, 1 MiB, 2000 rows); the PRD leaves the format open. Each row is judged alone: created, updated (an unregistered entry with that email), unchanged or rejected with a reason that names the field and never the value (so the summary holds no personal data); importing the same file again changes nothing. Rules: email is trimmed, lower-cased, **ASCII only** (interim: look-alike addresses), one per tournament; `team_key` is a safe identifier and **is the team id**, unique across tournaments because the submission registry names folders after it; one team name per team; member number 1-99 unique in the team; role `captain` or `member`; at most one captain and ten members per team (interim, DEC-12). The original file is not kept; the import record keeps its counts.
- **D2. Codes (DEC-01 recommendation: one per participant).** 20 characters from a 32-letter alphabet without 0/O/1/I (100 bits), shown as `XXXXX-XXXXX-XXXXX-XXXXX`; the plaintext is returned **once**, to the issuer, and only its SHA-256 is stored (the secret is random and long, so a plain hash is enough). Admin and the assigned Organizer issue the **first** code of an entry; an entry that has ever had a code is skipped, so a lost or compromised code is an Admin's `replace_code` (SRD-043). Revoke and replace need `confirm`, a reason and leave an audit entry; the replaced code stays dead; a consumed code cannot be revoked or replaced.
- **D3. Expiry is computed, never stored (SRD-041).** `claim` needs the tournament in `registration_open` and `now` before its current registration deadline; `list_codes` shows an unused code as `expired` after it. An Admin extension therefore revives every unused code without touching them. Roster import, correction and first issuance follow the same deadline lock as other settings (`DeadlineLocked` until an Admin extends); before approval nothing is locked.
- **D4. Invalid attempts (SRD-040).** A wrong pair (unknown email, wrong code, someone else's code, malformed code) consumes nothing and always gets the same `Mismatch` text. Only a right pair gets a different answer (revoked: `CodeUnavailable`; used by another account: `AlreadyRegistered`), as the app flow asks. Failed attempts are recorded (email hash, source) and limited to **10 per email and 40 per source per 15 minutes** (interim); the limit only waits and expires with the window, so nobody is locked out for good. Cost of that choice: someone who spams a victim's email can make that participant wait up to 15 minutes. A full attempt list (20 000) fails closed for one window. Malformed input is `Invalid` and not counted. The caller passes the source address.
- **D5. Claim, lock and verification (SRD-042, SRD-039).** A right pair consumes the code, binds the caller's `user_id` and **locks** the entry (status `pending_verification`); `confirm_email` makes it `registered`. The same account repeating a claim gets the same answer; one account holds one place per tournament. After registration import, correction and team rename refuse the entry (`Locked`); an Admin exception for a locked entry is an open decision and is not built. **DEC-12 policy used:** team and member data come from the official roster, the captain is the roster's `captain` row; a team with no captain on the roster cannot upload and is named in `report`; a team name changes only while no member has claimed (and renames the whole team).
- **D6. Exclusion (SRD-044).** Only a verified member counts: `actor_for` gives a participant `Actor` (teams, captain-of, tournaments) from registered memberships only, `registered_teams` lists teams with at least one verified member (the list `scheduler.tick(teams_of=...)` should use), and `confirm_email` after the deadline is `Closed` until an Admin extends. After the deadline `report.excluded` names every entry that is not registered.
- **D7. Who sees what.** Roster (with emails), codes (never secret or hash) and the report: Admin and the managing Organizer only (an Organizer who does not manage the tournament is told it does not exist; a participant is `Forbidden`). `team_view`: members of the team and the staff; registered members only, no emails.
- **D8. Deletion.** `purge_tournament` (Admin, `confirm`, only after the tournament is `deleted`) removes the roster, codes and import records; the audit keeps only ids. Account deletion, captaincy transfer and removal from historical rosters (SRD-065..067) are not built.
- **Small change to existing code:** `tournaments.manages(actor, record)`, the public form of the existing managing rule, so this module guards staff actions with the same definition.
- **Tested:** 69 new tests (roster, CSV, correction, codes, claim, limiter, verification, views, purge, damaged store), including a two-account race for one code, a 32-bit hash-prefix collision, and the participant `Actor` used for a real captain upload and a refused member upload in the submission registry. Pass on Python 3.12 and 3.14 (**3.13 and 3.15 are not on this machine's path, so not run**); neighbouring suites (tournaments, registry, flow, queue: 232 tests) still pass. 44 deliberate breakages (attempt not recorded, wrong pair consumes, deadline, status, lock, revoked/used handling, limiter parts, plaintext stored, prefix compare, access, all roster rules, replace/revoke rules, expiry, privacy): 43 caught at once; the survivor (compare only a hash prefix) became a test. Sources restored from a scratchpad copy (diff clean).
- **Not done / not verified:** the HTTP API and error format, account creation, passwords and sessions, the verification email and delivery of codes, notifications of extension or exclusion, wiring `registered_teams` into `scheduler.tick`, a roster-less path for tournaments without registration, captain transfer and account deletion, an Admin correction of a locked entry, the database (DEC-11), no independent review. Interim numbers: the limits in D1 and D4.
- **Decisions for the owner (default in force):** D1 (CSV/JSON format, ASCII emails, team key = team id), D2 (first issuance by Organizer, replacement Admin only), D4 (temporary pause per email may delay a victim), D5 (captain comes from the roster; no Admin exception for locked entries), D6 (a team needs one verified member to be drawable).
- **Replaces:** nothing in the PRD. It supplies the rules of PRD 6.2 and API_CONTRACT section 4.

## CN-021 — The deadline timer draws the registered teams (2026-11-25)

- **Task:** BIO-EPIC-06 / BIO-EPIC-05 glue (SRD-044, SRD-054), `backend/tournaments/scheduler.py`. Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice. CN-019 drew "the teams that uploaded" because nothing knew the roster; CN-020 built the roster and left the timer unwired.
- **D1. The roster is the authority.** `scheduler.tick(..., registration=<Registration>)` draws `registered_teams` (teams with at least one verified member). A registered team with no active bot is pinned as `None` and named in the exclusion list, as SRD-044 and PRD 6.1 ask; a team that is **not** on the roster is never drawn, even if some code stored a version for it (the submission registry only accepts an upload from an `Actor` made by `actor_for`, so this guards a damaged or hand-edited store). Without `registration` and without `teams_of`, the old default (teams that uploaded) stays, so existing callers and tests are unchanged.
- **D2. Two sources are refused.** Giving both `teams_of` and `registration` is a `ValueError`; so is a `registration` built on another tournament record than the one passed to `tick` (its deadlines would not be the ones the tick reads). Both are caller mistakes, raised before anything is touched, not tournament incidents.
- **D3. Nobody registered is blocked, not silent.** The message is now "no team to draw (none registered or none uploaded)"; the tournament gets the usual single staff incident and stays `registration_open`, so an Admin extension and new registrations are picked up by the next tick. Fewer than two teams with an active bot still pins nothing (CN-019's regression fix applies).
- **Tested:** 9 new tests in `test_scheduler.py` (the whole way: roster import, codes, claim, verification, captain upload with the `Actor` from `actor_for`, deadline, draw, round, completion; excluded registered team; team off the roster; claimed-but-unverified captain cannot upload and is not drawn; nobody registered; one bot only; both sources; foreign record; unchanged default). 629 backend unit tests pass on Python 3.12 and 3.14 (**3.13 and 3.15 are not on this machine's path, so not run**). 5 deliberate breakages (registration ignored, both sources allowed, record check removed, registration overridden by the default, empty guard removed): all caught. Source restored from a scratchpad copy (diff clean).
- **Not done / not verified:** the timer is still not a running process; the API; notifications of exclusion; a tournament that has no registration at all (a roster-less path) must keep using the uploads default or `teams_of`; no real-engine run (the real flow was proven in CN-018, and nothing here plays games).
- **Decisions for the owner (default in force):** D1 (an unregistered team is never drawn), D3 (nobody registered blocks with an incident). Still open from before: CN-018 D4, CN-019 D1-D7, CN-020 D1, D2, D4, D5, D6.
- **Replaces:** the "not wired" notes in CN-019 and CN-020.

## CN-022 — Notifications: dashboard feed, email preference and outbox (2026-11-25)

- **Task:** BIO-EPIC-06 (SRD-060, SRD-061, BIO-REQ-16, BIO-NFR-07), `backend/notifications/` (`notifications.py`; library, no API). Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice. Until now `extend_deadline` and `emergency_override` returned a notice and nothing delivered it.
- **D1. Dashboard first, email separate.** Every event creates the dashboard copy for each recipient in all cases (SRD-060); the email is a second record (`deliveries`) created only when the recipient has email on. A provider failure never changes the dashboard copy. The preference is read again when an email is sent, so switching email off also stops mail already queued.
- **D2. Fixed templates, checked parameters.** Ten event types cover the events SRD-061 lists (tournament announcement, deadline change, emergency override, validation outcome, exclusion, match result, qualification, elimination). English only; wording is mine and not reviewed. Parameters are validated by kind and length and are never used as a format string. Which "security/account" emails are mandatory (PRD 6.5) stays open and nothing here sends them.
- **D3. Who is notified.** `notify_notice` and `notify_audience` go to every account that holds a place in the tournament, **including one that claimed a code but has not verified its email yet** (a deadline change concerns it too; `verified_only=True` narrows it); a team event goes to that team. Two small public helpers were added to `registration`: `account_ids` and `official_email`.
- **D4. Idempotency.** The notification id is derived from `event_key` and the recipient. The same event repeated creates nothing and does not reset the read state. Notices from `tournaments` get a key derived from the whole notice (so a second extension is a new event, a repeated call is not).
- **D5. Outbox.** At least once: claim with a 5-minute lease, send outside the store lock, record. A crash between send and record sends again after the lease; the provider receives `idempotency_key` (the notification id). Retry after 1, 4, 16, 64 minutes, 5 attempts, then `failed` with an audit entry and the id in the report (the caller alerts; no alert channel exists yet). `Permanent` and "no usable address" are not retried. Interim numbers, not benchmarked.
- **D6. Privacy.** The store keeps user ids, not addresses; the address is requested at send time (`registration.official_email` is a stand-in until the account layer owns the verified address). Provider error text is kept only after addresses and control characters are removed. A notification is visible only to its recipient (a foreign id and a missing id look the same); the delivery record (no address) is Admin-only. Notification text is stored in clear, so a notice must never carry a secret (templates take none).
- **D7. Retention.** No expiry or pruning of old notifications (a hard cap refuses new ones rather than dropping any). `purge_tournament` (Admin, `confirm`, deleted tournaments only) removes a tournament's notifications and deliveries. Per-user deletion (SRD-065..067) is not built.
- **Tested:** 71 new tests (templates, idempotency, feed and paging, access, preference, outbox retry, give-up, crash and lease, two workers, provider-never-under-lock, address stripping, purge, damaged store, real tournaments and roster for the audience). 32 deliberate breakages, all caught; one first survived (duplicate recipients) and became a stricter assertion. Whole backend: 700 unit tests pass on Python 3.12 and 3.14 (**3.13 and 3.15 are not on this machine's path, so not run**). No real email provider, database or API.
- **Not done / not verified:** the HTTP API; a real provider; calling `notify` from the sources of validation, match, qualification, elimination, exclusion and announcement events (only the two `tournaments` notices have an adapter); the TC-08 provider-outage drill; mandatory security emails; account deletion; no independent review.
- **Decisions for the owner (default in force):** D2 (wording and English only), D3 (unverified claimants are notified), D5 (retry numbers). Still open: CN-018 D4, CN-019 D1-D7, CN-020 D1/D2/D4/D5/D6, CN-021 D1/D3.
- **Replaces:** nothing in the PRD. It supplies the rules of PRD 6.5 and API_CONTRACT section 7 (notifications part).

## CN-023 — Notification sources: validation, round results, draw exclusions (2026-11-25)

- **Task:** BIO-EPIC-06 (SRD-061, BIO-REQ-16), `backend/notifications/sources.py` plus small hooks in `work_queue/handlers.py`, `work_queue/service.py` and `tournaments/scheduler.py`. CN-022 built `notify` but nothing called it for the events SRD-061 lists. Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. Adapters read the stores, callers pass ids.** `validation_result(submission_id)`, `round_results(bracket_id, round_no)` and `draw_exclusions(tournament_id, excluded_teams)` take no text; wording and parameters come from the stores and the CN-022 templates. Reasons of a rejection are the codes and messages the registry recorded, control characters replaced by a space, 500 characters at most.
- **D2. Who is told.** Team events (validation, match result, qualified, eliminated) go to the **verified** members of that team (`verified_only=True`); a member who only claimed a code has no place yet. This differs on purpose from CN-022 D3 (deadline notices include claimants). `team_excluded` goes to every account of the team (claimed or verified); `registration_excluded` goes to every account that claimed a place but never verified the email, computed from the roster. Unclaimed roster rows have no account and nobody is told.
- **D3. Which verdicts are news.** `valid` (only if the version is the active one; a valid version already replaced by a newer one says nothing, because "is now the active version" would be false) and `invalid`. `validating` and `inconclusive` are not announced: nobody is blamed for a platform failure, and the retry produces the real verdict. One event per version.
- **D4. Round events.** For every *decided* match of the round, also while the round is paused half way: both teams get `match_result`; the winner gets `qualified` unless it was the final; the loser gets `eliminated` (single elimination, the loser of the final too); a team with a bye gets `qualified` and no result; the champion gets only the `won` result. The tie-break coin flip is a decided match like any other; the notice does not say how it was decided.
- **D5. Idempotent and self-healing.** Event keys are derived from the event (`validation:<submission>`, `<event>:<bracket>:r<round>:m<index>:<team>`, `team_excluded:<tournament>:<team>`, `registration_excluded:<tournament>`). The check handler calls `on_decided` also when it finds the verdict already stored, and the round handler calls `on_round` after every pass, so a crash between the result and the notice is healed by the retry. If the hook raises, the job fails and is retried; the check is not run again and games are not replayed.
- **D6. Draw before notice before status.** `tick(notifications=..., registration=...)` notifies **before** `mark_running`. A notification failure leaves the tournament `registration_open`, blocked with one staff incident, and the next tick finishes (the notices are idempotent). Rationale: no silent loss; cost: a notification outage delays a start that an Organizer has to trigger round by round anyway. `notifications` without `registration` is a `ValueError` (the roster is the audience). The tick report gained `excluded: {tournament: [teams]}`, filled with or without notifications.
- **D7. The worker program.** `service build_worker(notify=True)` and `--notify` add the hooks; they need `tournaments.json`, `registration.json` and `notifications.json` in the data dir. Off by default, so a data dir without a roster works as before.
- **Tested:** 30 new tests in `backend/notifications/tests/test_sources.py` (valid, rejected with reasons, inconclusive then valid, repeated and healed hooks, a failing hook retried, a replaced version, each version its own event, unverified claimant not told, round results for 4 and 3 teams with byes, final and champion, a paused round, repeated round hook, bad round, draw exclusions both kinds, repeat tick, a failing store leaving the tournament open, notifications without registration, the program flag and the files, and the whole way from roster to champion with the email outbox). 21 deliberate breakages plus 4 on the worker program: all caught except one equivalent mutant (dropping the team from an event key changes nothing, the notification id already includes the recipient). Whole backend: 730 unit tests pass on Python 3.12 and 3.14 (**3.13 and 3.15 are not on this machine's path, so not run**). No real email provider, database, API or engine game.
- **Not done / not verified:** the announcement event (an Organizer writes it; needs the API); a source for the `deadline_extended` and `emergency_override` notices beyond `notify_notice` (the caller must still call it after `tournaments`); the timer and the worker as running services with `--notify`; mandatory security emails; account deletion; TC-08 provider-outage drill; no independent review.
- **Decisions for the owner (default in force):** D2 (who is told), D3 (what counts as news), D4 (what a round notice says), D6 (a notification failure blocks the draw). Still open: CN-018 D4, CN-019 D1-D7, CN-020 D1/D2/D4/D5/D6, CN-021 D1/D3, CN-022 D2/D3/D5.
- **Replaces:** nothing in the PRD. It supplies the event sources of SRD-061.


## CN-024 — Jira breakdown of BIO-EPIC-04 to BIO-EPIC-08 (2026-11-25)

- **Task:** BIO-EPIC-04 to BIO-EPIC-08 planning (documents only; no code). PRD §10 and PROJECT_PLAN §6 left these epics "to be broken down"; every status line and handoff since CN-005 listed it as undone. Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. Keys follow the existing scheme.** `BIO-NNN`, hundreds digit = epic: `BIO-401..410`, `BIO-501..508`, `BIO-601..611`, `BIO-701..709`, `BIO-801..808`. They are **proposed**: nothing has been opened in the tracker. Real keys are written beside them when they exist.
- **D2. Open parts of earlier epics keep their keys.** The benchmark of the limits (BIO-204), the sandbox review (BIO-203), house bots and the qualification draw (BIO-303), the retry seed and alert channel (BIO-306), the replay endpoint (BIO-305) and the Python 3.13/3.15 runs (BIO-102) are listed as carry-over, not as new tasks, so no key has two meanings.
- **D3. Library work is not repeated.** Where a library exists (CN-009 to CN-023) the task is the layer around it (endpoint, store, screen, service) and the **State today** column says "Library done" with the notice; nothing is claimed as finished that only exists as a library.
- **D4. Where each requirement goes.** The proposal keeps the PRD's mapping (BIO-REQ-11 to epic 04, 13 and 14 to 05, 12/15/16/18 to 06, 17 and 19 to 07) and adds the load, recovery, review, deployment, licensing and pilot work to epic 08. Deletion and retention (SRD-065..069) sit in epic 06 as BIO-608 and BIO-609. Dispute workflow (BIO-REQ-23) stays unscheduled.
- **D5. Gaps made visible, not filled.** The missing user, role and Organizer-assignment endpoints of `API_CONTRACT.md` are part of BIO-406. Which email events are mandatory, who may resume a paused match, and whether one user may hold several roles remain open and are named in the tasks that need them.
- **D6. Stale status text corrected.** PROJECT_PLAN §6.1 still said "Phase 0 is in progress; no later phase has started" and listed no pinned dependencies and no tests; §6.1 and §6.2 now state the position of the coverage matrix (DONE 17, PARTIAL 50, TODO 19, DEFERRED 5) and point to the breakdown. Nothing else in that file was changed except the §6 table rows.
- **Not done / not verified:** no issue was created in any tracker; no estimate or date (the PRD forbids dates before the benchmark); the order is a dependency order, not a schedule; no owner review of the task list.
- **Decisions for the owner (default in force):** D1 (the numbering) and D4 (the mapping of requirements to epics). Still open: CN-018 D4, CN-019 D1-D7, CN-020 D1/D2/D4/D5/D6, CN-021 D1/D3, CN-022 D2/D3/D5, CN-023 D2/D3/D4/D6.
- **Replaces:** the "to be broken down" rows of PROJECT_PLAN §6 and the "tasks receive keys when broken down" sentence of PRD §10.

## CN-025 — Python 3.13 and 3.15 verified on the whole backend; protocol-violation race fixed (2026-11-25)

- **Task:** BIO-102 carry-over (JIRA_BREAKDOWN: "Python 3.13 and 3.15 never run on the development machine"). Both interpreters are now available through `uv` (3.13.18, 3.15.2); every handoff since CN-018 had said they were not run. Engineer's decisions under the owner's delegation (see CN-005); each is reversible by a later notice.
- **D1. The whole suite, not a sample.** All 22 backend test modules were run on 3.12.15, 3.13.18, 3.14.10 and 3.15.2, first as unit tests and then with real games (`BIO_INTEGRATION=1`: real engine, sandbox, queue worker process, tournament flow). The three tests that need the engine package inside the interpreter were run in the matching `backend/.venvs/py<version>` environments.
- **D2. A real defect found and fixed (SR-01 residual).** In the first real-game run, one test failed on 3.15 and the same test on 3.14; a repeat on 3.13 failed once in 12 standalone runs, 3.12 never in those 12. It is a timing race, not a version difference: the router refused an out-of-turn frame from team A (`first_end` = `runner:A`, "protocol violation: frame sent out of turn"), but the engine had already logged the game as finished, so `classify` returned `normal` and **the sender won the match**. SR-01 (CN-008) had been verified with 3 of 3 runs, too few to see it. Rule now: a protocol violation recorded by the router charges the sender (`bot_crash`, `protocol_violation`, the other team wins by forfeit) whether or not the engine had logged a result; it comes after the guard's own limit breach and the match timeout, which keep their precedence. Other router endings (a runner that hangs up, a deadline) still never override a finished game, because the end of a game legitimately looks like that. `launcher.py`: `_router_protocol_violation`, `_runner_fault` (the existing verdict code moved into one function).
- **D3. A test runner that cannot forget a module.** `backend/run_tests.py` finds every `backend/<package>/tests/test_*.py` by name (`backend/` is not a package, so `unittest discover` cannot start there), runs on this interpreter or on the whole version matrix of `versions.lock.json` (`--matrix`, through `uv python find`; a missing version is an error, never a skip), with `--integration` for real games and name prefixes to filter. It fails when a module does not import, when no test ran or when any version failed. This is also the command a CI job (BIO-804) will call.
- **Tested:** 21 new tests (5 on the classification rules, 16 on the runner); the whole backend: **751 tests pass on Python 3.12, 3.13, 3.14 and 3.15** as unit tests (48 skipped without `BIO_INTEGRATION`) and **751 with real games on each of the four** (350 to 385 s each, 3 skipped without the engine package in the interpreter; those 3 pass in the `.venvs` environments). After the fix the race test (3 real matches per run) ran 20 times on 3.13 and 20 times on 3.15 with no failure (120 real matches). Deliberate breakages: 2 of the fix (disabling the new rule; making it fire on every runner ending) both caught; 8 of the runner, all caught (one first looked missed because Python reused a cached compiled file for an equally long replacement; checked again with the cache cleared). Sources restored from a scratchpad copy (diff clean).
- **Not done / not verified:** 3.16 and free-threaded builds; other operating systems; no CI (BIO-804); the race rate before the fix was seen only as 2 failures in 4 full runs and 1 in 12 standalone runs, so "fixed" rests on the rule being deterministic plus 120 clean matches, not on a measured rate; other timing races of the router (for example a runner that ends first at the very end of a game) were not searched for beyond this test suite.
- **Decisions for the owner (default in force):** none new. CN-001 / DEC-03 (patch version 3.15.2, Linux x86_64 only) is unchanged.
- **Replaces:** the sentence "3.13 and 3.15 not run" in PROJECT_PLAN §6 and the BIO-102 carry-over row of JIRA_BREAKDOWN; the "after the fix: 3 of 3 runs" figure of SECURITY_REVIEW SR-01 (a note was added there).

## CN-026 — User, role and Organizer-assignment API proposal (2026-11-26)

- **Task:** BIO-406, documentation slice identified by CN-024 and the latest handoff. `API_CONTRACT.md` §2.1–2.3 adds seven routes for users, the fixed role catalogue, role replacement and tournament Organizer assignments; `/me` names its safe membership/access fields. The logical model, access matrix, Jira state and planned TC-07 cases are aligned. **All new policy choices below are proposals for owner review, not approved requirements or running interim behavior.** The rest of BIO-406 remains unimplemented.
- **D1 (proposed). Administration boundary.** Admin alone lists global users, reads another account summary, replaces platform roles and assigns/revokes Organizers. Assigned Organizers may list active assignment IDs/metadata in their tournament; they cannot expand account profiles or manage access. Public registration cannot request staff authority. Platform roles do not change locked roster/captain roles or grant participant membership.
- **D2 (proposed). Revocation and creator access.** One trusted server-side adapter builds `Actor` from authentication, current grants, active assignments and verified membership. Check current authorization before file/idempotent responses and at mutation commit. Draft creation atomically records the creator's assignment; `created_by` is not a permanent access grant. Role removal revokes all Organizer assignments, restoring the role never revives them, and reassignment makes a new record. The current `tournaments._manages` creator fallback would bypass revocation and must be replaced during implementation; no library change is made by this notice.
- **D3 (proposed). Concurrency and history.** User role revisions and tournament assignment revisions use separate `access_version` fields and required `expected_version`; role/assignment writes serialize together. Idempotency keys bind actor, operation/target and payload, with no duplicate transition/event. Audit/outbox persistence and state change are atomic; audit is redacted and permanent. Concurrent changes cannot remove the last active Admin. Repeated active/revoked assignments with a current revision are no-ops; old revoked rows are not resurrected.
- **D4 (unresolved). Role policy and provisioning.** List-shaped role payloads do not select single versus multiple roles, staff/participant combinations or permission composition. Existing `Actor.role` stays singular. These choices and initial Admin/staff provisioning/recovery need owner decisions before role mutation is implemented. DEC-11 still gates the backend stack/auth/API; no framework, database, session model or role union was selected.
- **Checks:** documentation validation covers JSON examples, unique method/path pairs, local links, the seven new routes, 14 unique planned acceptance cases, unchanged 91 requirement rows/statuses, whitespace and privacy. No backend tests or real games are needed for this documentation-only slice; no HTTP authorization or revocation behavior has been executed or proven. See the task log for actual validation results.
- **Not done:** accounts/sessions, schema/migrations, real role/assignment stores, shared policies/Actor adapter, creator-fallback replacement, permanent audit/outbox, endpoints, HTTP permission/concurrency tests, production services or website. Existing execution gates and the complete backlog remain open in `PROJECT_MEMORY.md`.
- **Replaces:** CN-024's missing endpoint-contract gap with a reviewable proposal. It does not replace the PRD/SRD rules, close BIO-406, approve the stack, or change requirement status counts (17 DONE / 50 PARTIAL / 19 TODO / 5 DEFERRED).


## CN-027 — Interim single-host service processes (2026-11-26)

- **Task/scope:** BIO-409's stack-neutral service slice, `backend/services/`, from merged `origin/main` `a74e699` (PR #34). Existing JSON stores and Battlecode engine remain. This does not complete BIO-409's production scope or approve DEC-11.
- **D1 (interim engineering default). Separate processes.** Configured `worker`, `maintenance`, `emails` and `alerts` commands run independently; `--once` supports operator/test passes. Worker always enables notification hooks and the existing sandbox, verifies the runtime at startup, and uses the shared trial/tournament host lock. Maintenance always supplies the official registration store, notifications and vault to `scheduler.tick`; it draws/completes tournaments, recovers checks, collects replays and retries interrupted purges. It never starts rounds.
- **D2 (interim). Configuration and supervision.** Strict operator-owned JSON contains data/JAR paths, a tested bot Python minor, a polling interval (default 60 seconds, not a service-level target) and an optional trusted adapter factory. Relative paths resolve against the config file. One role lock per data directory excludes overlapping invocations; different roles remain independent. A systemd template supplies restart on failure and graceful main-process shutdown, with unlimited drain time for a possibly long round. It is reviewable configuration, not an installed/deployed service. New state uses umask `0077`.
- **D3 (interim). External delivery stays explicit.** Installed operator code supplies email send/address lookup together and/or an Admin-alert callback. No provider, account-address database or real Admin destination is selected. Missing adapters neither claim email attempts nor acknowledge incidents. The CLI reports unconfigured delivery; it never calls a pretend provider that marks mail sent.
- **D4 (interim). Alerts recover stored failures.** The alert process checks match, queue and replay incidents, including ones left after a worker crash, plus failed/no-address email deliveries. Successful failed-email handoffs get durable receipts in `email-alerts.json`; failed calls are retried on later passes. Handoff is at least once, so adapters must deduplicate by incident/notification ID. Summaries contain IDs, type and attempt count, with no free-form provider/incident text. The wrapper removes adapter exception messages from logs and persisted alert errors. Source incident receipts still mean successful adapter handoff, not proof an Admin read it.
- **D5 (interim). Shutdown and limits.** First SIGTERM/SIGINT drains the current pass/job and interrupts idle waits; a second interrupts, allowing the existing worker to defer its job. Recurring email/alert work cannot hold up the timer. This remains one host, fixed engine port, existing retry/lease defaults and a nonrenewed 2400-second match-attempt lease. Forced interruption, provider timeouts, production restarts and multi-host coordination need further work. Do not mix legacy/manual callers with the new service owners.
- **Checks/results:** 18 new service tests: 17 unit cases pass on Python 3.12.15, 3.13.18, 3.14.10 and 3.15.2; the real-engine subprocess lifecycle also passes on project Python 3.15.2 (all 18). It checks two uploads through real sandboxed games, roster exclusion of a third team, an Organizer-started final, repeat passes without replaying completed games, real replay collection and disk deletion on archive. Full backend unit mode: 769 discovered, 723 passed, 46 skipped. A temporary local-path copy of the systemd template passes `systemd-analyze verify`; no unit is installed or started. Restricted uv/systemd checks were rerun outside the restricted sandbox; real games/full backend checks also need that environment. Current evidence is separate from Claude's CN-025 four-version whole-backend/integration matrix.
- **Still open:** BIO-403 production persistence, DEC-11 provider/channel and hosting approval, actual email/Admin adapters and outage drills, target-host supervision/restarts, worker image/runtime digest, CI, independent sandbox review and all other execution gates. No requirement status advanced (17 DONE / 50 PARTIAL / 19 TODO / 5 DEFERRED). Complete backlog remains in `PROJECT_MEMORY.md`.
- **Replaces:** earlier claims that no entry point runs the timer, housekeeping or email/alert adapter hooks. Deployed production services remain unimplemented. All interim defaults above remain reviewable; no product `[DECIDE]` item is silently finalized.

## CN-028 — Activate the five deferred feature groups (2026-11-26)

- **Owner decisions (confirmed in this session):** BIO-REQ-19–23 are active work. The owner selected Django/DRF + PostgreSQL and React/TypeScript; selected Python multi-file bots and curated dependencies first, with additional languages after engine compatibility work; and selected live viewing for signed-in tournament members, assigned Organizers and Admins. This supersedes blanket P2 deferral and the one-file-only restriction for the explicit bundle path. Hosting/email/object storage, arbitrary participant package installs/custom runtimes and public spectators were not approved. Local web work is now authorized; existing execution gates remain open.
- **D1 (implemented engineering choice). Native Python bundles.** Bounded flat-module ZIPs use the existing engine module loader, with bot.py/turn() unchanged as entry. Every module is validated; reserved names, nested/relative/cyclic imports, unsafe ZIP members and unknown dependency versions are refused. Platform-generated metadata plus exact source files determine the aggregate digest, bound through trials, verdicts, activation, pins and authorized download. Legacy one-file APIs/hashes stay compatible. Initial curated source dependency is project-maintained biohelpers 1.0.0; no arbitrary third-party package support is claimed. Caps of 32 input files/256 KiB expanded remain interim.
- **D2 (implemented choice). Private event transport.** A small optional NetServer transport adapter uses the pinned Java engine's schema and leaves its simulation/GameMaker/rules unchanged. It emits atomic private numeric board snapshots, with no listener and no raw indicator/label/log/source fields. The native unauthenticated WebSocket is disabled. Current membership/assignment is checked on every HTTP poll; archive returns 410 and maintenance purges retained boards. The React board includes robots/terrain/cheese/team counters; full upstream overlays/animations/replay seeking are not claimed.
- **D3 (interim). Session/scope foundation.** Native Django accounts/password hashing/sessions, CSRF and PostgreSQL-backed independent source/account login limits (10 attempts/15 minutes) support the feature routes. A trusted operator links an existing account to its matching verified official roster identity or grants/revokes explicit Organizer assignments; scope is reread per request and before idempotent dispute mutation/response. No public role or membership grant is accepted. Separate staff/participant accounts are the initial provisioning boundary; global multi-role policy and CN-026's full administration/revision/last-Admin API remain open.
- **D4 (implemented choice). Analytics and reviews.** Team/version/map/round/failure/latency views derive from authoritative results/attempts; byes do not inflate played wins and engine coin-flip picks remain ties. CSV is private and formula-escaped. Team-private match disputes support comments, staff review/reason, optimistic versions and idempotency; state/event/audit/receipt share one PostgreSQL transaction and triggers reject audit/history update/delete. Workflow states and the read-only Admin operations scope are reversible initial defaults. Reviews never automatically alter a result, redraw randomness or replay a game; appeals/reopening/result-correction policy remains open.
- **D5 (implemented choice). Local website.** React/TypeScript provides a public explanatory landing page with a labeled illustrative arena, real session login, private live/analytics/submission/dispute views and Admin operations. DESIGN.md records the initial visual direction without asserting approved branding. No external Site/hosting deployment or production data is created. Legacy core libraries remain JSON-backed; new PostgreSQL feature tables are not a claim that BIO-402/403 or every core endpoint/screen is finished.
- **Jira mapping:** existing BIO-709 landing work plus proposed BIO-509/510 (bundles/catalogue), BIO-612/613 (reviews/operations), BIO-710/711 (private live/analytics); umbrella branch BIO-EPIC-06-deferred-feature-suite from merged main 2e06a4b (PR #35). No actual tracker issues were created or key reused.
- **Current verification:** full backend on project Python 3.15.2: 779 discovered, 731 passed/48 skipped in unit mode; all 779 passed in real-engine mode (332.531 s). Targeted new bundle/live/service integration: 28 pass; all 18 service tests separately pass with archive deletion of live snapshots. Bundle/validator checks pass on Python 3.12.15/3.13.18/3.14.10 (22 discovered, 19 passed/3 expected skips each). The web suite exercises 20 PostgreSQL HTTP/permission/CSRF/rollback/history/provisioning cases; frontend production build/type check and three desktop/mobile browser flows pass on labeled disposable local fixtures. Browser installer extraction was repaired under /tmp; no real competition/account was exercised. No current four-version full-engine matrix or independent security audit is claimed.
- **Coverage and remaining scope:** 17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED across 91 rows. All five formerly deferred groups are PARTIAL, with explicit implementation/deployment/policy gaps. Complete nine-category backlog remains in PROJECT_MEMORY.md, including execution gates, full core API/store/account migration, remaining screens, providers/hosting/image/CI, deletion/retention, full replay/accessibility, later languages and owner/legal work. Existing interim decisions remain interim unless explicitly confirmed above.

## CN-029 — Shared HTTP errors, request IDs and process liveness (2026-11-26)

- **Task/scope:** BIO-404 HTTP-foundation slice from merged `origin/main` `7f25963` (PR #36), branch `BIO-404-api-errors-health`. The feature API and legacy libraries keep their existing authorization and persistence. This does not finish BIO-404 or approve production monitoring/hosting.
- **D1 (implemented engineering choice). One HTTP error boundary.** An outer Django response middleware normalizes application/DRF errors, direct refusals, Django CSRF/method/unknown-route responses and unexpected failures to the contract's JSON envelope. Stable uppercase status codes and object-shaped `details` replace inconsistent login/DRF/framework bodies. HTTP statuses, cookies, `Allow` and `Retry-After` survive. Known registry refusals keep their documented mappings; actionable validation messages/field details survive. Login explicitly requires JSON and rejects other request media types with `415`.
- **D2 (implemented choice). Request correlation and privacy.** Every API response receives a fresh server-generated `req_` + UUID-hex `X-Request-ID`; errors repeat it in the body. Incoming IDs are ignored; idempotent conflict replays receive new IDs without modifying stored receipts. All API responses use `private, no-store`. Hidden/missing resources share generic `404` text, server failures use fixed wording/empty details even in debug mode, and CSRF text omits origin/configuration diagnostics. Unexpected exceptions, including ordinary `ValueError`, remain `500` and reach Django logging. The completion logger records ID/status only; existing Django exception-log retention/access still needs operations review.
- **D3 (implemented choice). Minimal liveness.** Public GET/HEAD `/api/v1/health/` returns `200 {"status":"ok"}` without accounts, database, JSON stores or engine work. It proves only that this web process can respond. Dependency readiness, worker/engine checks and deployed production monitoring remain open.
- **Checks/results:** project Python 3.15.2, Django 6.1.3/DRF 3.18.3/psycopg 3.3.9; 40 web tests pass (23 PostgreSQL feature cases and 17 boundary cases). Boundary tests also pass independently with database queries forbidden. Covers framework/application errors, malformed input/media, method/retry headers, content negotiation, view/downstream-middleware failures, debug redaction, login and both CSRF paths, hidden-resource equality and fresh IDs on stored `409` replay. Django checks and migration-drift check pass. Full backend unit mode: 779 discovered, 731 passed, 48 integration skips (11.470 s). No new browser, real-engine or four-version matrix was run because execution/frontend code is unchanged. PostgreSQL uses disposable private Unix-socket clusters under `/tmp`, stopped after checks; user data/replays are preserved.
- **Workflow correction:** Django tests need explicit `backend.webapp.tests backend.webapp.tests_http` labels; directory discovery loses package context in this namespace layout. The standalone boundary suite needs no database. The new production helper is named `api_errors.py` to avoid shadowing Python's `http` package when manage.py is executed by path.
- **Remaining scope/decisions:** pagination remains undecided; global idempotency/concurrency, full core routes, public accounts/recovery, legacy database migration and production readiness are still open. Existing execution/security/production gates and all nine backlog categories in PROJECT_MEMORY.md remain. Coverage evidence changes for BIO-NFR-10, with statuses unchanged: 17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED. These are routine local engineering choices, not new product/provider/hosting approvals.

## CN-030 — Recipient notification HTTP adapter (2026-11-26)

- **Task/scope:** BIO-607 recipient API slice from merged `origin/main` `f551850`
  (PR #37), branch `BIO-607-notification-api`. Uses the existing notification
  library/service store; this does not finish BIO-607, migrate the store or
  select a provider/hosting service.
- **D1 (implemented engineering choice). Explicit recipient identity.** GET
  feed, PATCH read/unread and GET/PATCH email preferences use the operator-linked
  participant roster identity, reread per request. Numeric Django IDs are a
  different namespace and never substitute for legacy recipient IDs. Client
  ownership/role fields are refused; staff privileges never grant inbox access.
  Anonymous requests return `401`, unlinked/staff accounts `403`, and another
  recipient's notice (including a teammate's) matches missing-ID `404` wording.
  Staff/global recipient provisioning remains open. Personal historical notices
  do not require current tournament scope, preserving exclusion/deadline news.
- **D2 (interim adapter). Feed and setters.** Existing library offset pagination
  is exposed with limit 1–200/default 50, offset 0–2147483647/default 0, optional
  tournament and strict boolean unread filter. Unknown/duplicate/malformed query
  parameters are `400`. Counts precede paging; unread count precedes unread-only
  filtering. Newest-first ordering uses ID for equal timestamps; concurrent
  inserts may shift offsets. This does not decide global pagination. JSON/CSRF
  absolute-state setters need no receipt/idempotency key; repeating read state
  preserves its timestamp and repeating preference adds no audit. Shared
  errors/request IDs/no-store behavior applies; notification library refusals
  map to `400`/`403`/`404`/`409`. Unexpected failures remain redacted `500`.
- **D3 (implemented choice). Shared outbox, mandatory dashboard.** HTTP uses the
  same private notification store as service workers. Email-off is rechecked
  before queued delivery; new dashboard notices are still created. Only safe
  notification projections are returned, without recipient IDs/event keys or
  provider/error metadata. Preference plus audit are one legacy-store
  transaction and capacity refusal rolls back the write. No cross-store SQL/JSON
  atomicity is claimed.
- **Verification:** project Python 3.15.2, Django 6.1.3/DRF 3.18.3/psycopg 3.3.9:
  all **57 web tests pass** (23 existing feature + 17 boundary + 17 notification),
  5.228 s; Django system and migration-drift checks pass, with no migration.
  New cases cover real sessions/CSRF/deactivation, recipient and numeric-ID
  collision privacy, current links, historical notices, projections,
  filters/paging/order/query refusal, idempotent setters, preference rollback,
  shared-worker email-off and injected provider outage. Full backend unit mode:
  **779 discovered, 731 passed / 48 skipped**, 11.576 s. Private disposable
  PostgreSQL clusters are stopped after checks; state stays under `/tmp`.
  No new engine/browser/four-version run, real email provider or independent
  security review. Existing data/replays are preserved.
- **Remaining:** notification UI and staff recipients; announcements and
  automatic extension/override/approval/dispute notices; affected-user counts,
  owner wording/retry/security-email policy; real provider, deployment,
  outage/backup drill and PostgreSQL migration. All nine backlog categories and
  execution/production gates remain. Coverage evidence updates for SRD-060/061/
  064, BIO-REQ-16 and BIO-NFR-07; statuses stay 17 DONE / 61 PARTIAL / 13 TODO /
  0 DEFERRED. No new product/provider/hosting approval is inferred.

## CN-031 — Participant dashboard and inbox (2026-11-26)

- **BIO-703:** implemented `/dashboard` and `/notifications` in the existing React
  console. The tournament dashboard shows status, both deadlines in the
  browser's timezone, and the latest three personal notices for the selection.
  The inbox includes historical notices, an unread filter, 20-item pages,
  refresh, read/unread actions and optional email. The dashboard channel stays on.
- **Behavior:** CN-030 endpoints authorize each request. The browser keeps the
  email control at its confirmed value until the API saves it. Private feed
  state is cleared on access refusal or sign-out. The unread filter reloads
  after a notice is marked read. Offset pages can shift as new notices arrive.
- **Verification:** TypeScript and Vite production build passed. All five
  Playwright tests passed in 10 seconds with disposable PostgreSQL, Django and
  local fixture state. The two new flows cover desktop deadlines and preview,
  mobile private inbox/paging, keyboard filtering, persisted read and email
  changes, another account's empty feed and unlinked-account refusal.
- **Remaining:** staff recipient provisioning, event/announcement authoring,
  final pagination, real providers/deployment and formal accessibility checks.
  Requirement evidence advances for SRD-060, BIO-REQ-16/17 and BIO-NFR-07/12.
  Status counts remain 17 DONE / 61 PARTIAL / 13 TODO / 0 DEFERRED.

## CN-032 — Private native replay download (2026-11-26)

- **BIO-605:** `GET /api/v1/matches/{match_id}/replay/` streams the registered
  engine-native `.bc26` as a private attachment from the existing replay vault.
  Current verified roster scope, explicit Organizer assignments or Admin scope
  authorize the request. The live list supplies the game match ID.
- **Behavior:** the opened descriptor is verified against the stored replay
  digest and size. Files and vault directories must be regular files and real
  directories respectively. Archive is rechecked before handing off the stream.
  Missing/out-of-scope/deleted entries return the same `404`. Visible archived
  entries return `410` to all roles. A missing/damaged indexed file returns
  `503` and records one incident.
- **Verification:** 66 Django tests passed with disposable PostgreSQL, including
  nine new replay cases. Django checks and migration-drift checks passed. Full
  backend unit mode found 779 tests, with 731 passing and 48 expected skips.
  All 39 targeted replay cases passed in integration mode, including a real
  native engine replay stored and purged in a temporary vault.
- **Remaining:** new requests are refused after archive. Transfers that already
  received an open stream may be in progress. Archive of worker-side copies,
  retention/restore, native indicator-text review, match-log HTTP delivery,
  browser playback and object storage remain open.

## CN-033 — Interim operator runbook and console guides (2026-11-26)

- **BIO-805:** document incident triage, paused matches, dead jobs, email
  failures, deadline requests, replay purge, backup/restore and key rotation
  against the existing console and service commands. Update Admin and User
  guides for provisioned accounts, Python bundles, submissions, private live
  boards, analytics and dispute review.
- **Rehearsal:** backed up and restored disposable PostgreSQL and shared service
  state, checked both backup digests and validated restored session scope,
  submission digest, match/dispute references, notification preferences and
  vault/archive state. Rotated a test signing key, confirmed an old session
  receives `401` and verified a fresh CSRF login.
- **Checks:** 18 service integration cases passed, including sandboxed real
  games and archive, 34 queue tests passed and 53 tournament tests passed.
  No production services, real provider, target-host recovery objectives or
  operational action authority was selected.

## CN-034 — Scoped bracket and game results (2026-11-26)

- **BIO-603:** added current-scope, read-only tournament bracket and
  per-game result endpoints. Read the persisted draw, pairings, byes,
  current game states, advancement, pinned version IDs, ordered tie-break
  games and recorded coin flip. A visible tournament with no draw returns
  a null bracket. Archived results remain readable; hidden, deleted and
  missing records share a generic `404`.
- **Verification:** 64 Django tests passed with disposable PostgreSQL,
  including seven new result cases for scope, revocation, archived history,
  byes, paused games, serialized decisions and stable repeated reads. All
  51 selected bracket/series unit cases passed, with four expected real-engine
  skips in unit mode. Django system and migration-drift checks passed.
- **Coverage:** SRD-028 advances to PARTIAL. Counts are 17 DONE / 62 PARTIAL /
  12 TODO / 0 DEFERRED. Bracket/round mutations, map-pool selection,
  raw engine scores, full results UI and production acceptance remain open.

## CN-035 — Confirmed tournament archive API (2026-11-26)

- **BIO-606:** implemented the archive endpoint for an Admin or explicitly
  assigned Organizer with session CSRF and exact JSON confirmation. The archive
  records the transition once, retains match history and returns
  whether the shared replay vault was purged. An incomplete purge is retried
  by maintenance while the archive boundary stays in force.
- **Consistency:** the current Organizer grant uses the same account lock as
  operator provisioning. Archive checks lifecycle and audit capacity before
  mutating the vault, holding the tournament store lock through its transition.
  A per-tournament filesystem lock serializes purge with maintenance. A
  confirmed retry can finish the legacy lifecycle update after interruption.
- **Checks:** 63 Django cases passed with disposable PostgreSQL, including six
  archive regressions. Django system and migration checks passed. All 111
  targeted replay/tournament/service tests passed in real-game mode, including
  real runner/vault handling. Test artifacts stayed temporary.
- **Remaining:** matched worker-output and backup policy, production purge
  supervision, staging restore after real archive and permanent-delete workflow.
  Coverage evidence advances without changing the requirement statuses.

## CN-036 — Complete submission read endpoints (2026-11-26)

- **BIO-505:** added per-version validation details, official game IDs on team
  history, and auditable staff history and validation reads. Existing
  single-file and bundle downloads retain their audit and integrity checks.
  Requested tournament scope and current team/Organizer access apply on
  every read. A visible roster team can have an empty history.
- **Decisions:** use the existing tournament-scoped route and current
  automatic latest-valid activation. Staff metadata reads record ID-only
  PostgreSQL audit events. Production retention remains BIO-408/609 work.
- **Verification:** 85 Django tests passed with disposable PostgreSQL,
  including six new submission-read cases. System and migration-drift checks
  passed. Registry and bundle unit mode ran 70 tests, with 67 passed and three
  real-game skips. SRD-057 advances to DONE.

## CN-037 — Frontend routing and error foundation (2026-11-26)

- **BIO-701:** completed the current console foundation. The shared API client
  preserves the HTTP status, error code, details and server request ID. A valid
  request ID appears with the actionable error message. JSON/CSRF and multipart
  uploads share the same request path.
- Direct Operations and inbox links respect the current Admin/participant
  guard, retain their address during sign-in and provide a way back to Dashboard
  when refused. The API checks authorization on its own requests. Public and
  private pages offer a keyboard skip link and retain visible active navigation.
- TypeScript/Vite production build and eight Playwright tests passed against
  disposable PostgreSQL with real Django sessions. Three new browser cases
  exercise direct-link refusal, keyboard focus and the exact request ID in a
  failed login. Product-wide usability and accessibility acceptance remain
  BIO-708. Coverage statuses stay 17 DONE / 62 PARTIAL / 12 TODO on this base.

## CN-038 — Complete bracket and round APIs (2026-11-26)

- **BIO-603:** adds staff map-pool selection, confirmed single-tournament
  draw, and idempotent sequential round start. Bracket and match read
  projections include wins by side from recorded outcomes. Raw engine point
  totals and complete results UI remain separate.
- Manual draw shares the scheduler's deadline, verified roster, map catalogue,
  pinning and exclusion-notice workflow. The tournament lock keeps deadline
  changes out of the draw and reserves the lifecycle audit entry. Invalid map
  hashes are checked before pinning. Only an explicit start queues a round.
- The API uses the existing current Admin/explicit Organizer scope and CSRF.
  Paused rounds require their operator workflow, and repeat starts share one
  queue job. The web process reads maps from the configured engine JAR;
  execution stays with the existing worker.
- All 85 Django tests and system/migration-drift checks passed. The 164 selected
  scheduler, flow, map and service integration cases passed with temporary
  output and real engine games. SRD-023 advances to DONE.

## CN-039 — Exact curated dependency releases (2026-11-27)

- **BIO-510:** the catalogue records the reviewed SHA-256 for each approved
  exact release. A source mismatch stops publication and new uploads of the
  affected release. Snapshot validation checks the declared release's digest
  against stored bytes. The existing biohelpers 1.0.0 pin, manifest and
  aggregate bundle hash remain compatible with CN-028.
- **Verification:** all 73 selected bundle/registry tests passed in real-engine
  mode, including adding a test release alongside an old pin, same-version
  source drift, duplicate requirements and version syntax. All 80 Django
  tests passed with disposable PostgreSQL, alongside system and migration
  checks. The React production build passed.
- **Scope:** biohelpers 1.0.0 is the only approved release. Catalogue additions
  need source review and a module collision check. BIO-REQ-21 remains PARTIAL
  for later languages and wider dependencies.

## CN-040 — Submission upload contract (2026-11-27)

- **BIO-504:** the tournament upload route checks current captain and team
  scope, takes exactly one multipart bot.py or bounded Python bundle, and
  uses the current official deadline. It calls the shared immutable
  store-and-queue flow. Success keeps the existing 201 and version shape.
- **Refusals:** malformed form or key returns 400, wrong request media type
  returns 415, size/member ceilings return 413, and invalid filename, ZIP or
  static bot check returns 422. A rejected single-file static check retains
  its submission ID and findings in private history. A rejected version
  never displaces the active version and never queues a trial.
- **Verification:** 84 Django cases passed against disposable PostgreSQL with
  system and migration checks. All 102 selected bundle/registry/tournament
  flow integration tests passed with the real engine. The production
  frontend build and all five Playwright cases passed.
- **Coverage:** SRD-050 and SRD-054 are DONE for the upload contract. Totals
  are 19 DONE / 60 PARTIAL / 12 TODO. The size limits remain interim.

## CN-041 — Admin deadline actions and participant notices (2026-11-27)

- **BIO-602:** current Admins can extend either deadline and override a locked
  name, description or map pool. The requests require CSRF, confirmation,
  a reason and an idempotency key. Extensions and map changes refuse pinned
  entries. The scheduler checks the current deadline inside the tournament
  lock before drawing, closing a race with deadline changes.
- **Persistence:** the state change, audit entry, response receipt and
  pending notice share the tournament store transaction. The receipt
  captures an affected-account count for the official roster audience,
  including pending verification. Publication uses the existing idempotent
  notification store and email preferences. Maintenance retries pending
  notices, including interruptions after publication.
- **Checks:** all 87 Django cases passed with disposable PostgreSQL; system
  and migration checks passed. All 200 targeted tournament, notification
  and service integration cases passed with real-engine coverage.
- **Coverage:** evidence advances for SRD-034/035/037. The 91 statuses are
  unchanged. Provider delivery, production deployment, Admin controls and
  the separate configuration-freeze decision remain open.

## CN-042 — Scoped and global audit feeds (2026-11-27)

- **BIO-610:** role-scoped tournament and Admin global read endpoints with
  newest-first pages. The feeds combine audit entries from PostgreSQL
  features and the tournament, registration, submission and notification
  stores. They project allowlisted metadata and omit free-form text.
- **Access:** verified participants see public lifecycle and own-team
  submission/dispute activity. Current explicit Organizer assignment
  grants tournament staff audit. The Admin feed can filter retained
  history by a deleted tournament ID.
- **Checks:** 85 Django cases passed with disposable PostgreSQL, including
  six audit cases. System and migration checks passed. Coverage statuses
  stay unchanged. Permanent consolidated storage, series/incident audit
  integration and a dedicated Admin screen remain open.

## CN-043 — Reproducible native Python bundle export (2026-11-27)

- **BIO-509:** bundle exports use sorted members and fixed timestamps and
  regular-file permissions. They include the pinned dependency manifest only
  when needed. A bundle containing 32 Python files with no dependencies can
  round-trip without exceeding the upload file count or changing its hash.
- **Checks:** all 72 bundle/registry tests passed with real-engine coverage.
  Unit mode found 72 tests on each of Python 3.12–3.15 and passed 69 with
  three expected real-engine skips per version.
- **Coverage:** SRD-004 and BIO-REQ-21 stay PARTIAL for the final caps,
  production acceptance and later languages. The local BIO-509 bundle
  implementation and export are complete.

## CN-044 — Official roster API (2026-11-27)

- **BIO-501:** Admins and currently assigned Organizers can read the roster
  and report, import bounded UTF-8 CSV or JSON, and correct unclaimed
  entries with an expected version. The existing CN-020 roster defaults
  apply. Claim and deadline locks are enforced by the roster library.
- **Persistence:** same-key retries return the original import summary.
  A different payload under the same key conflicts. The roster changes,
  receipt and audit commit together. Rejections identify rows without
  echoing their data.
- **Checks:** 84 Django cases passed with disposable PostgreSQL and system
  and migration checks. All 149 targeted registration and tournament cases
  passed. SRD-038 moves to DONE for the local roster contract.

## CN-045 — Private team profile (2026-11-27)

- **BIO-503:** a team profile reports the official team name and verified
  member slots, including which member is captain. The response omits contact
  data and invitations. Current team membership or explicit Organizer/Admin
  scope applies to each request, including archived tournaments.
- **Policy:** the existing CN-020 rules govern roster size, names and
  captaincy. The profile is read-only. Deletion and the final DEC-12 policy
  remain separate.
- **Checks:** all 83 Django cases passed with disposable PostgreSQL, and
  system and migration checks passed. All 69 registration tests passed.
  Requirement statuses remain unchanged.

## CN-046 — Scoped structured match logs (2026-11-27)

- **BIO-605:** authorized users can read an official game's structured attempt
  log. Participants see shared events and their own side. Assigned Organizers
  see both sides. Admins also see allowlisted platform diagnostic metadata.
- **Integrity:** the endpoint opens the recorded file under the worker's
  private attempt directory, refuses symbolic links, verifies size and SHA-256
  and matches the game, attempt and trace. It returns no host location or
  raw diagnostics. Archive leaves retained logs readable within current scope.
- **Checks:** 86 Django cases passed with disposable PostgreSQL and system
  and migration checks. All 54 targeted structured-log and service tests
  passed with real engine coverage. Requirement statuses remain unchanged.
  Browser playback and production retention remain separate.

## CN-047 — Tournament administration API (2026-11-27)

- **BIO-601:** staff create drafts, read and edit settings, and manually open
  approved registration. A currently assigned creator submits or resubmits
  their draft. Admins confirm approval or reject with a recorded reason.
  Ordinary edits and lifecycle actions check the current version under the
  same store lock as the audit write.
- **Creation:** server-generated IDs are stable for an account and
  `Idempotency-Key`. The creating Organizer gets an explicit audited
  assignment. An identical retry can repair an assignment after an interrupted
  PostgreSQL commit. Existing revocations block re-creation on retry.
- **Scope:** the console's list shape is preserved. Scoped detail adds version
  and UTC deadlines. Map selection uses the existing dedicated endpoint.
  Approval notifications and frontend management screens are tracked separately.
- **Checks:** all 132 Django cases passed against disposable PostgreSQL with
  system and migration checks. Backend unit mode found 786 tests and passed
  738 with 48 expected integration skips. SRD-030 through SRD-033 are DONE for
  the local contract.

## CN-048 — Official series and match incident audit (2026-11-27)

- **BIO-407:** the existing audit feeds read official series events, including
  stored coin flips. Participants see their own teams' series, and assigned
  Organizers see the tournament's series. Admins see incident openings and
  resolutions from the match-worker store. Game scope comes from the stored
  bracket, with detached incidents shown only in the unfiltered Admin feed.
- Opening and resolution have separate IDs. Reads preserve the authoritative
  history and omit internal notes, raw diagnostics and replay paths. Permanent
  legacy storage and queue/replay incident ingestion remain open.
- All 129 Django tests passed against disposable PostgreSQL. System and
  migration-drift checks passed. Requirement status counts are unchanged.

## CN-049 — Staff invitation code API (2026-11-27)

- **BIO-502:** current Admins and assigned Organizers can list code metadata
  and issue first codes to selected official roster entries. Only Admins can
  revoke or replace a code, with session CSRF, confirmation and a reason.
  Listing uses the current deadline to show expiry, including extensions.
- Only a successful issuance or replacement response carries the plaintext
  code. The registration store keeps hashes and writes the existing audited
  changes. A repeated initial issue skips existing entries, and replacement
  retries against the same old code conflict without rotating again.
- All 130 Django tests passed with disposable PostgreSQL, system and migration
  checks. Public claims, verification and code delivery remain open. Requirement
  status counts are unchanged.

## CN-050 — Queue and replay incident audit (2026-11-27)

- **BIO-407:** Admin audit includes openings and resolutions from the queue
  and replay vault, alongside match incidents. Queue events use the stored
  job's version or bracket for tournament scope. Replay events use the vault
  index. Unassigned incidents stay in the unfiltered global feed.
- The projection exposes source and stable incident and job/game references.
  Internal worker notes, provider errors and file paths remain private.
  Permanent migration, deletion retention and restore remain open.
- All 138 Django tests passed on disposable PostgreSQL, with system and
  migration checks. Requirement status counts are unchanged.

## CN-051 — PostgreSQL readiness probe (2026-11-27)

- **BIO-404:** public `GET`/`HEAD /api/v1/ready/` uses the web application's
  PostgreSQL credentials for one read-only query on a dedicated connection.
  The connection timeout is three seconds and the statement timeout is two
  seconds. Success returns `ready`; operational failures return the redacted
  `503` envelope. `/health/` continues to check process liveness.
- All 139 Django tests passed on disposable PostgreSQL, with system and
  migration checks. The probe recovered after a real connection refusal at
  an unreachable Unix socket. The 18 HTTP boundary cases also pass without
  PostgreSQL. Worker and production readiness remain open.

## CN-052 — Scoped tournament announcements (2026-11-27)

- **BIO-607:** Admins and assigned Organizers can submit a headline and
  message for a published, unarchived tournament. The API chooses the
  verified roster audience, uses the existing inbox and honors email
  preferences. The author and counts appear in staff audit.
- Creation stores the receipt, audit, inbox entries and outbox atomically
  in the existing notification store. Retries use a key scoped to the
  author and tournament and preserve the original audience. Tournament
  purge removes announcement content and receipts and keeps safe audit.
- All 145 Django tests passed with disposable PostgreSQL plus system and
  migration checks. All 101 notification library tests passed. Authoring UI,
  additional notice sources, PostgreSQL migration and delivery remain open.

## CN-053 — Participant team and submission screens (2026-11-27)

- **BIO-704:** Direct console routes show verified roster slots, bracket
  standing, active bot, submission history, check findings and private
  downloads. The scoped tournament list supplies captaincy and refresh picks
  up current deadlines and verdicts.
- The captain may upload before the deadline. Repeated requests for the same
  file selection use one key. The API remains authoritative for current
  permissions, deadline and activation.
- The production build, all 10 Playwright tests and all 145 Django tests
  passed. Formal accessibility and full flow acceptance remain open.

## CN-054 — Bracket, game results and replay pages (2026-11-27)

- **BIO-705:** The console publishes scoped bracket progression, game win
  counts, pinned bot versions, tie-break maps and recorded tournament coin
  flips using the existing result APIs.
- A game's replay page reads current state and vault availability from
  the new status route. Available replays use the verified native download.
  Archive removes the download and retains result history.
- The production build, all 12 Playwright tests and all 147 Django tests
  passed. The orchestrator unit selection had 153 passes and 11 integration
  skips. Raw engine scores, browser playback and production acceptance remain
  open.

## CN-055 — Admin tournament approval queue (2026-11-27)

- **BIO-707:** The Admin console lists pending Organizer tournaments with
  dates and map-pool selection. It submits approval confirmation or a
  rejection reason with the reviewed version.
- A stale decision requires reloading the tournament. Successful reviews
  leave the queue. Registration opening stays a separate action.
- The production build and all 14 Playwright tests passed, including
  approval, rejection, concurrent review and participant refusal.

## CN-056 — Organizer tournament management (2026-11-27)

- **BIO-706:** Assigned Organizers can list and open their tournaments,
  create and edit drafts, submit or resubmit for approval, and open
  registration after approval.
- The form uses browser-local deadline entry, version-checked mutations,
  idempotent creation and the server's deadline locks. The management
  screen displays the rejection reason for revision.
- The production build and all 16 Playwright cases passed, including the
  Organizer/Admin lifecycle and role and assignment refusals.

## CN-057 — Staff announcement screen (2026-11-27)

- **BIO-607:** Admins and assigned Organizers select a tournament and
  publish a plain-text announcement to its verified roster. The form
  reports notices posted and optional emails queued.
- An unchanged retry after a lost response uses the same idempotency
  key and returns the original counts. The production build and all 17
  Playwright tests passed on disposable state.

## CN-058 — Admin global audit screen (2026-11-27)

- **BIO-707:** The Admin console displays the existing global audit feed
  with pagination, exact tournament ID filtering and expandable projected
  details. The filter accepts IDs of deleted tournaments.
- The production build and all 18 Playwright tests passed. The browser
  verifies retained deletion history, role refusal and exclusion of the
  stored free-form reason.

## CN-059 — Admin deadline controls (2026-11-27)

- **BIO-707:** Admins select a tournament and submit an extension or locked
  name, description or map-pool override through the existing deadline API.
  Requests require confirmation and a reason. The console reports the
  affected-account count and notice state.
- The production build, all 19 Playwright tests and all 147 Django tests
  passed. Backend unit mode passed 738 of 786 tests, with 48 expected skips.
  Browser tests verify both mutations and their participant notices.

## CN-060 — Admin invitation controls (2026-11-27)

- **BIO-707:** Admins can list existing invitation metadata and confirm
  revoke or replace actions with a reason. A replacement value appears
  only in the successful response and can be dismissed.
- The production build and 20 Playwright tests passed on disposable
  services. The browser checks both actions, metadata redaction and an
  Organizer's refusal from the Admin route.

## CN-061 — Organizer roster screen (2026-11-27)

- **BIO-706:** The tournament console shows registration status, missing
  captains and excluded entries. Organizers can import the supported CSV or
  JSON format, see rejected row numbers and correct an unlocked entry.
- The production build and all 21 Playwright tests passed. Browser
  coverage checks both formats, correction and assignment scope.

## CN-062 — Organizer round controls (2026-11-27)

- **BIO-706:** The Organizer console selects a version-checked map pool,
  confirms the bracket draw after the submission deadline and confirms each
  ready round separately. Round receipts report queueing and link to results.
- The production build and 22 Playwright cases passed on disposable state.
  The round browser case uses a synthetic map catalogue and leaves execution
  to the existing worker path.

## CN-063 — Organizer teams and source downloads (2026-11-27)

- **BIO-706:** The assigned Organizer team directory reuses the verified
  team profile, bracket standing and submission history. Private source
  downloads use the existing integrity and audit checks.
- The production build and all 23 Playwright tests passed. The browser
  compares fixture source bytes and confirms the staff audit event. The
  local BIO-706 screen scope is complete.

## CN-064 — Staff first invitation issuance (2026-11-27)

- **BIO-502:** Admins and assigned Organizers can select eligible roster
  entries and issue first codes. The receipt shows the roster email
  alongside the new code and can be dismissed.
- The production build and all 24 Playwright tests passed. The browser
  covers both staff roles, exclusion of already-issued entries and no
  plaintext in the subsequent metadata list.

## CN-065 — Admin tournament management (2026-11-27)

- **BIO-707:** Admins can list tournaments, create and edit drafts, confirm
  direct approval of an Admin-created draft and open registration separately.
  Settings use the existing version check and link to deadline controls.
- Staff tournament detail includes the stored creator role so the console
  can show the direct approval control only for an eligible draft. The
  backend still checks the transition against the current record.
- The production build, Playwright and Django suites, Django system and
  migration checks, and Python 3.15 backend unit mode passed.

## CN-066 — Staff archive controls (2026-11-28)

- **BIO-606:** Admins and assigned Organizers can confirm archive from
  completed tournament settings. The console reports replay vault purge
  status, offers a check after archive and links to retained results.
- The production build and all 26 Playwright tests passed. The Admin
  test uses a disposable replay. The Organizer test covers scope and
  the pending-purge receipt with successful verification after reload.

## CN-067 — Admin roster and teams (2026-11-28)

- **BIO-707:** Admin tournament settings link to the official roster and
  team directory. The shared staff views support import, correction,
  verified profiles, validation history and audited source delivery.
- The production build and all 27 Playwright tests passed on disposable
  services. The browser verified import and source bytes, the Admin audit
  event and the guard on the new Admin routes.

## CN-068 — Admin Operations triage (2026-11-28)

- **BIO-604:** The Admin Operations console at `/admin` shows open
  incidents with attempt and alert details, dead jobs and recent audit.
  Staff can refresh the read-only snapshot.
- The production build and 27 Playwright tests passed with a disposable
  paused match and dead job. Participants are refused on both addresses.

## CN-069 — Participant account settings (2026-11-28)

- **BIO-702:** Linked participants can open `/account/settings` and change
  the email preference shared with the inbox. Dashboard delivery remains
  enabled. The existing API applies recipient scope and session CSRF.
- The production build and all 28 Playwright tests passed, including
  keyboard use, cross-view persistence and the linked-participant guard.

## CN-070 — Dedicated sign-in (2026-11-28)

- **BIO-702:** `/login` uses the existing session form for provisioned
  accounts. The landing guide links to it. Successful sign-in opens the
  dashboard, while protected links preserve their destination.
- The production build and all 28 Playwright tests passed. The browser
  checks the public link, the redirect and the request ID for a failed login.

## CN-071 — Structured match log view (2026-11-28)

- **BIO-705:** The selected game links to the latest verified attempt log.
  Readers can request a numbered attempt and expand the event details and
  team output supplied by the existing authorized API.
- The production build and all 29 Playwright tests passed. Browser coverage
  checks attempt selection and the participant, Organizer and Admin projections.

## CN-072 — Console navigation accessibility (2026-11-28)

- **BIO-708:** Console navigation marks the current section and keeps its
  link visible inside the scrolling area. Keyboard activation moves focus
  to the page, and inset focus rings remain visible at the strip edges.
- The production build and all 30 Playwright tests passed, including a
  narrow nested route and short desktop after resize.

## CN-073 — Staff tournament audit view (2026-11-28)

- **BIO-610:** Tournament settings link to the scoped audit feed for
  Admins and assigned Organizers. Both audit views share pagination and
  event details. The global Admin view retains its tournament-ID filter.
- The production build and all 31 Playwright tests passed, including
  both staff consoles and an unassigned Organizer refusal.

## CN-074 — Local web lifecycle acceptance (2026-11-28)

- **BIO-611:** Expanded browser checks verify new deadline and override
  notices with participant email off, exact fixture replay content,
  replay refusal after archive and unchanged official result data.
- The production build, 31 Playwright cases, 147 Django cases and the
  four-version backend unit matrix passed. The targeted real-engine run
  passed all 235 cases. Full TC-07/08 acceptance depends on deletion
  workflows, a production provider and restore drills.

## CN-075 — Frontend build CI (2026-11-28)

- **BIO-804:** GitHub Actions checks a clean install, TypeScript and Vite
  build for frontend and workflow changes to `main`. The workflow uses
  Ubuntu 24.04, Node.js 26.13.1 and commit-pinned actions.
- A clean local export passed the same install and build commands. The PR
  records the hosted build check. Backend, browser and engine CI remain open.

## CN-076 — Backend unit matrix CI (2026-11-28)

- **BIO-804:** GitHub Actions runs the existing backend unit matrix on
  Ubuntu 24.04. The execution lock supplies the supported Python families
  and pinned primary runner environment. The job reports installed patch
  versions and verifies each family with `backend/run_tests.py --matrix`.
- Hosted evidence is recorded by the PR check. Web, browser and real-engine
  CI are separate verification work.

## CN-077 — Web and browser CI (2026-11-28)

- **BIO-804:** A GitHub Actions workflow runs Django checks and the
  Playwright suite with disposable PostgreSQL 18.7 and loopback services.
  It uses the existing fixture, locked Python and Node dependencies and
  the runner's installed Chromium. The job reports its browser version.
- Shell validation passed locally. The hosted run appears on the PR.
  Real-engine CI remains separate.

## CN-078 — Battlecode engine smoke test (2026-11-28)

- **BIO-804:** Adds an Ubuntu 26.04 workflow for the replay integration
  module using the primary launcher environment, JDK 21 and the pinned
  Battlecode release. The preflight loads the existing sandbox configuration
  before the match. The smoke workflow covers the primary Python runtime.
- All 40 replay cases passed locally on Python 3.15.2. The GitHub pull
  request records the hosted result. Wider hosted engine
  integration and target-host deployment remain open.

## CN-079 — Archived replay restore reconciliation (2026-11-28)

- **BIO-803:** Maintenance detects restored replay folders for archived
  tournaments with a completed purge. It reuses the serialized vault purge,
  reports inaccessible or invalid folders and leaves match history intact.
- A disposable PostgreSQL 18.7 and service-state restore removed a stale
  archived replay, returned `410` before and after the sweep and kept bracket
  and game responses equal. Target-host backup and restore remain open.

## CN-080 — Round map verification (2026-11-28)

- **BIO-304:** The round-start route and configured worker recheck the stored
  pool against the local engine catalogue. A changed or missing map blocks
  a new game. The HTTP request can be retried with the same key after repair.
- Worker failures follow queue backoff before opening a match attempt. A
  completed round remains safe to redeliver. The configured JAR must match
  the launcher's runtime. Custom maps remain separate work.

## CN-081 — Bracket map order (2026-11-28)

- **BIO-705:** The scoped bracket API includes the recorded game and tie-break
  map names. The shared bracket page shows the configured final order before
  play and after archive. A keyboard-operable section keeps the map list
  accessible on mobile.

## CN-082 — Real-engine Python smoke matrix (2026-11-28)

- **BIO-804 / BIO-102:** The Ubuntu 26.04 smoke job installs every tested
  Python family from the execution lock. It runs the replay integration
  module sequentially to share the pinned Gradle runtime and fixed engine
  port. The fixture checks the Python family recorded by its match attempt.
- **BIO-606:** The first hosted matrix exposed a window where replay
  registration could recreate an archived folder or report a false missing
  replay incident. Temporary file creation now checks archive state under
  the index lock. If the archive removes a staged copy during validation,
  registration reports an archive refusal and records no missing replay.
- Hosted results are recorded in the PR. Wider integration and deployment
  remain open.

## CN-083 — Recover a round after worker loss (2026-11-28)

- **BIO-802:** A disposable worker process exits after acquiring both the
  queue job and a match attempt. Its replacement defers while the match
  lease is active, then records the interrupted attempt as `worker_lost`.
- The replacement uses the original map and submissions, advances both
  winners once and leaves official records identical after another delivery.
  The fixture simulates game results. Target-host process cleanup, capacity
  and outage drills remain open.

## CN-084 — Archive during replay maintenance (2026-11-28)

- **BIO-606:** Maintenance treats an archive refusal during replay
  collection the same as an archive detected before collection. It lists
  the bracket as skipped, visits later tournaments and finishes pending
  vault purges in the same pass.
- A deterministic fixture archives during source verification and keeps
  official match and bracket records unchanged.

## CN-085 — Stream private submission downloads (2026-11-28)

- **BIO-408:** The scoped source download route sends a streaming attachment
  after authorization, digest verification and any bundle export. The bounded
  source or ZIP is buffered for verification before the HTTP stream starts.
  Filenames, media types and audited staff access are retained.
- HTTP tests check exact source and ZIP members, attachment metadata, length
  and a private cache policy. Browser tests check existing Admin and Organizer
  downloads. Production object storage and retention remain open.

## CN-086 — PostgreSQL schema readiness (2026-11-28)

- **BIO-404:** The bounded, public readiness probe checks that the web
  connection can see the managed Django model tables. Missing tables return
  the same redacted `503` as an unavailable database. Liveness stays `200`.
- A disposable PostgreSQL test hides the tables on the probe's search path
  and verifies GET and HEAD failure followed by recovery. Worker, engine,
  migration consistency and production monitoring checks remain separate.

## CN-087 — Sandbox resource measurement controls (2026-11-28)

- **BIO-204:** The measurement command runs the reference and CPU-load
  fixture pairings against the pinned engine. It records the snapshot
  profile and fixture hashes, interpreter, host kernel and CPU availability,
  per-side usage and cgroup state. Match artifacts are disposable.
- A local Python 3.15.2 run completed all six games on `DefaultSmall`
  with engine 1.2.6. Median match time was 4.3 seconds for the reference
  pairing and 5.3 seconds with the CPU-load fixture. These are local control
  results. DEC-04 still requires a representative target-hardware benchmark.

## CN-088 — Organizer approval notices (2026-11-28)

- **BIO-607:** The Organizer console shows recent approval and rejection
  decisions from the saved review history. Only the creator with an active
  assignment receives the notice, including the rejection reason when recorded.
- The feed reads existing decision records and provides a link to the
  tournament. General staff inbox state, disputes and email delivery still
  need their documented work and decisions.

## CN-089 — Dispute dashboard notices (2026-11-28)

- **BIO-607 / BIO-612:** The dashboard reads up to three committed events for
  the selected tournament. Admins and assigned Organizers see newly opened
  disputes. Current verified team members see staff review activity for their
  own disputes. The notice includes the title, activity and time, with a link
  to the same tournament's dispute queue.
- The current review route holds reasons and comments. The dashboard notices
  use the existing event transaction. Inbox state, email, comment notices,
  appeals and changes to recorded outcomes remain open.

## CN-090 — Full hosted engine integration (2026-11-28)

- **BIO-804:** The full backend suite runs on demand on Ubuntu 26.04 and
  on PRs changing its workflow. The Python matrix comes from the existing
  execution lock. Each job reuses the smoke workflow's engine, JDK and
  sandbox setup and runs all cases with `--integration --require-no-skips`.
- Each job runs its games sequentially. The replay fixture checks its real
  interpreter. Tests of default launcher behavior use the lock's primary
  runtime. The regular PR smoke workflow remains available.

## CN-091 — Match result notice links (2026-11-28)

- **BIO-705:** Existing result notices can open the last recorded game in
  their series. The API uses the same stable participant notice identifier
  as the round publisher, verified roster membership and the official
  bracket history. The dashboard and the inbox share that link.
- The result path keeps the normal game access check and survives replay
  archive. Historical notice text stays visible when the link is unavailable.
  Browser replay playback and raw engine points remain open.

## CN-092 — Two-tournament service rehearsal (2026-11-28)

- **BIO-802:** The existing real-service integration test now queues two
  tournaments with four checked bots and distinct pinned map pools on one
  worker. Both complete and publish scoped result notices and game artifacts.
- Archiving one removes its replays and boards and preserves both official
  brackets and the other tournament's replay digests and boards. The test
  uses fixture bots, one engine host and disposable state. Production
  capacity and multi-host behavior remain open.

## CN-093 — Login failure limits (2026-11-28)

- **BIO-405:** The PostgreSQL login limiter records failed authentication
  under the existing source and account locks. Each successful sign-in leaves
  both counters intact. The interim ten-failure threshold and 15-minute
  window still apply.
- The test signs in two provisioned fixture accounts twelve times through
  one source. The existing failure test verifies the `401` and `429` paths,
  independent source and account blocking and absent failed sessions.

## CN-094 — Audit history readiness (2026-11-28)

- **BIO-407 / BIO-404:** PostgreSQL readiness checks for the active
  append-only triggers on the visible audit and dispute event tables.
  The existing bounded catalogue query returns unavailable if either guard
  is missing or disabled for the configured connection.
- A disposable schema fixture provides visible history tables without the
  guards. GET and HEAD return a redacted `503`; liveness stays `200`.
  Restoring the configured search path recovers readiness.

## CN-095 — Private live polling (2026-11-28)

- **BIO-710:** The match room keeps one live poll in flight and schedules
  the next a second after completion. A ten-second request timeout cancels
  stalled reads and enables retry. Leaving the view cancels pending work.
- Errors clear the board, match selector and match links. A fresh authorized
  response restores the view and preserves the selected match if available.
  A Chromium fixture steps through slow, denied, stalled and recovered reads.

## CN-096 — Current account profile (2026-11-28)

- **BIO-405:** `GET /api/v1/me/` returns the current account's identity,
  effective role, verified participant team memberships, active Organizer
  tournament assignments and applicable notice preferences. Pending claims,
  deleted tournaments and revoked assignments are excluded.
- The session-scoped response uses private/no-store. Role composition and
  access revisions remain part of the global role policy.

## CN-097 — Worker preflight (2026-11-28)

- **BIO-409:** `check-worker` verifies the configured Python family and
  pinned packages, the default trial map in the configured engine JAR and
  startup of the existing sandbox. It returns a JSON report and exits 2
  when a check fails.
- The preflight uses the existing launcher, map reader and seccomp setup
  with a fixed Python probe. It opens no service stores, starts no matches
  and imports no delivery adapters. Deployment and target capacity remain open.

## CN-098 — Java 21 live adapter compilation (2026-11-28)

- **BIO-710:** The optional live adapter compiles with `javac --release 21`
  to match the engine's JDK baseline. The cache digest includes the release
  alongside the adapter source and engine JAR.
- The verification uses `javac` 27 and an engine launched by JDK 21. It
  checks the class-file version and exercises live updates and the real
  service lifecycle. The Java engine and bot interface are unchanged.

## CN-099 — Admin Operations service counts (2026-11-28)

- **BIO-604:** The read-only Operations page shows worker queue and email
  delivery counts from the existing Admin snapshot. The service tables
  update with the same refresh as incidents and dead jobs.
- Chromium compares every displayed count with that response and checks the
  mobile layout. Recovery authority and production monitoring remain open.

## CN-100 — Hosted worker preflight (2026-11-28)

- **BIO-804:** The shared engine workflow resolves the pinned engine JAR
  using Gradle and runs `check-worker` on each locked Python family before
  either replay smoke or the full backend integration suite.
- The job uses disposable configuration and checks that the preflight
  leaves the service data directory absent. Engine games run through
  the existing sandbox and fixed-port runner.

## CN-101 — Live board text snapshot (2026-11-28)

- **BIO-708 / BIO-710:** The match room offers a keyboard-accessible text
  snapshot of the current engine round, board dimensions, terrain counts
  and robot positions, health and carried cheese.
- Readers refresh the snapshot on demand. Changing games or losing the
  board clears it. The view uses the existing scoped numeric API.

## CN-102 — Match log access after restore (2026-11-28)

- **BIO-803:** The match log reader finds the recorded file under the current
  service root using the official game and attempt directory. A backup can
  retain its original metadata while restoring to a different directory.
- The reader still verifies private file handling, size, SHA-256, event
  identity and current viewer scope.

## CN-103 — Validate local deadline input (2026-11-28)

- **BIO-708 / BIO-706 / BIO-707:** Staff tournament settings and deadline
  extension forms reject a local time skipped by a timezone transition.
  A valid local time is submitted as the corresponding UTC instant.
- Chromium verifies both forms in `America/New_York`, including zero
  writes for the skipped time and successful saves for a valid time.

## CN-104 — Report damaged engine map entries (2026-11-28)

- **BIO-304 / BIO-409:** A failed engine map read, including checksum or
  decompression errors, returns a catalogue error. Worker preflight reports
  `engine_catalogue: false` with exit 2 for this condition.
- The catalogue fails as a whole, so configured rounds require all their
  existing map pins to verify before games start.

## CN-105 — Archive cleanup during an engine catalogue outage (2026-11-28)

- **BIO-606:** An unavailable engine map catalogue stops scheduling and
  reports the catalogue error after maintenance retries pending replay
  purges and clears live boards for archived tournaments.
- The regression uses an interrupted archive of a completed tournament.
  It verifies the scoped purge and byte-equivalent official match state.

## CN-106 — Collect pending replays after restore (2026-11-28)

- **BIO-803:** The configured vault opens a saved replay under the current
  worker output directory using the recorded game, attempt and filename.
  The saved digest and replay format are verified during collection.
- A backup taken between game completion and vault collection can be
  restored to a different directory with its original official records.

## CN-107 — Decode live team counters (2026-11-28)

- **BIO-710:** The scoped HTTP board projection decodes the existing
  engine snapshot field into `alive_kings` and `cheese_reserve`. The
  match room displays both values on each team's card.
- The real engine fixture checks the packed counter and compares the
  decoded count with visible king robots.

## CN-108 — Use server time for live delay status (2026-11-29)

- **BIO-710:** The scoped live endpoint marks an unfinished board delayed
  once its snapshot is more than five seconds old. The match room uses
  that marker with the existing polling and timeout behavior.
- The browser regression advances the device clock by one minute and
  checks that the match room follows the server status.

## CN-109 — Verify the pinned Java engine artifact (2026-11-29)

- **BIO-804 / BIO-409:** The runtime lock records the SHA-256 and size of
  the published Battlecode 1.2.6 JAR. Worker preflight and startup verify
  the configured file. Optional live transport compilation uses the
  verified JAR, and Gradle checks the resolved runtime artifact before a
  launcher game.
- Project checks use the published bytes and a disposable digest refusal.
  The pinned engine version and game rules continue to apply.

## CN-110 — Recheck email delivery claims (2026-11-29)

- **BIO-607:** The email sender verifies the current preference and
  reservation after resolving the recipient address. An opt-out before
  handoff records a skipped email and retains the dashboard copy.
- A provider receipt applies only to the attempt that called the provider.
  The provider receives the same idempotency key after lease recovery.

## CN-111 — Recheck the registration deadline at write time (2026-11-29)

- **BIO-507 / BIO-502:** Invitation claims and email confirmations read
  the current tournament status and clock with both tournament and roster
  locks held. Requests waiting at cutoff preserve the unused code or
  pending claim and can retry after a valid extension.

## CN-112 — Inspect live board tiles by keyboard (2026-11-29)

- **BIO-708 / BIO-710:** The live board text snapshot accepts row and
  column coordinates and reports the selected tile's terrain and robot
  occupants. The tile contents follow the snapshot selected by the reader.

## CN-113 — Pin the hosted backend Python patches (2026-11-29)

- **BIO-804:** The backend unit matrix and reusable real-engine workflow
  install CPython 3.12.16, 3.13.18, 3.14.10 and 3.15.2 from the execution
  lock. The launcher retains its existing per-family environment paths.

## CN-114 — Verify staging backup inputs before restore (2026-11-29)

- **BIO-803:** The operator preflight requires both named backup files in the
  existing checksum manifest, verifies their bytes and checks readability with
  PostgreSQL and tar tools. It connects to no database and prints no contents.

## CN-115 — Show cheese mines on private live boards (2026-11-29)

- **BIO-710 / BIO-708:** The transport reads cheese mine coordinates from the
  engine match header. The scoped API shares numeric positions. The match
  room outlines mine tiles and identifies them in the text snapshot.

## CN-116 — Rehearse a live worker drain and restart (2026-11-29)

- **BIO-802 / BIO-409:** The two-tournament service rehearsal sends SIGTERM
  to a disposable worker during a native game, then starts a replacement.
  The first worker completes its round. The second claims and completes
  the remaining round. Existing notice, replay and archive checks apply.

## CN-117 — Keep match reads available when live snapshots are damaged (2026-11-29)

- **BIO-710:** The scoped match feed validates frame metadata before including
  a live board. It keeps match metadata available and drops malformed rows
  from otherwise readable boards. Older boards keep their existing schema.

## CN-118 — Verify private live boards in routine engine smoke (2026-11-29)

- **BIO-804 / BIO-710:** Routine GitHub engine smoke runs the native
  live-board and replay integrations on each exact locked CPython patch.
  A skipped case fails the job. The live fixture records the runtime family
  and verifies the engine baseline.

## CN-119 — Fix console accessibility findings (2026-11-29)

- **BIO-708:** Landing, console and table text use higher contrast. The
  mobile sign-out action has a larger target, and keyboard users can
  focus and scroll the Operations incidents table.

## CN-120 — Reconcile verified development backlog scopes (2026-11-29)

- **BIO-EPIC-00 / BIO-102 / BIO-304:** The local tracker identifies the
  verified clean Python setup and pinned-map round checks as implemented.
  The plan records current local and hosted coverage and links the open
  production gates to their active tasks.

## CN-121 — Persist email-alert receipts in PostgreSQL (2026-11-29)

- **BIO-403 / BIO-402:** An optional PostgreSQL store records handoffs of
  alerts about failed email deliveries. The migration command imports
  existing private receipt IDs and times, preserves the first receipt and
  prints counts. The file-backed development setting remains available.

## CN-122 — Persist the notification outbox and inbox in PostgreSQL (2026-11-29)

- **BIO-403 / BIO-607:** The private notification store can run in
  PostgreSQL and preserve existing inbox, read, preference, delivery,
  audit and announcement data. A quiescent legacy file can be imported
  or a new empty store initialized. Concurrent writes and rollback use
  the same domain operations.

## CN-123 — Persist work queue jobs and leases in PostgreSQL (2026-11-29)

- **BIO-403 / BIO-802:** An optional PostgreSQL queue preserves existing
  jobs, claims, results and incidents and enforces live-key uniqueness.
  The importer verifies equivalent snapshots and refuses to overwrite a
  queue that has changed. Queue and notification stores use the same
  PostgreSQL transaction logic.

## CN-124 — Report unavailable PostgreSQL stores in the API (2026-11-29)

- **BIO-404 / BIO-802:** PostgreSQL operational failures in the feature API
  use the shared redacted 503 response with a request ID. A local outage
  test exercises failure and retry for the migrated notification store.

## CN-125 — Rehearse backup recovery with the PostgreSQL service stores (2026-11-29)

- **BIO-803:** A disposable PostgreSQL dump and private state archive restore
  queue jobs and leases, notification state, alert receipts and file-backed
  brackets. The rehearsal compares Admin Operations and readiness at the
  new database and state root.

## CN-126 — PostgreSQL tournament lifecycle

- **BIO-403:** Tournament lifecycle data, deadline history, idempotency and
  pending notice receipts can share an optional PostgreSQL store. Import an
  existing private snapshot with migration `0006_tournament_store` before
  switching processes to the same `BIO_TOURNAMENT_STORE_DSN`.
- The default development configuration uses the existing file store.
  Remaining legacy adapters, relational normalization and production
  rollout stay open.

## CN-127 — PostgreSQL registration storage

- **BIO-403 / BIO-502:** Optional PostgreSQL registration storage preserves
  official rosters, code hashes, claim attempts, pending and verified
  memberships and their existing audit. An explicit import preserves
  legacy request receipts and never overwrites changed target state.
- Apply migration `0007_registration_store` and configure the same
  `BIO_REGISTRATION_STORE_DSN` for web and services when enabling the store.
  Public claim and verification routes and full relational normalization
  remain open.

## CN-128 — PostgreSQL service readiness

- **BIO-404 / BIO-802:** Readiness includes the configured optional
  queue, notification, tournament, roster and email-alert databases.
  The probe checks table access and required initial state without
  reading private payloads or locking service writes.
- Failed dependencies use the same redacted readiness envelope.
  Process liveness, worker checks and production monitoring stay scoped
  to their existing operations.

## CN-129 — Concurrent replay collection

- **BIO-606 / BIO-803:** Replay collection checks the committed record
  within the file replacement transaction. An identical concurrent
  copy returns the original record. A different copy leaves the
  recorded digest, bytes and timestamp intact.
- The earlier archive refusal and cleanup still apply when the archive
  starts during a copy.

## CN-130 — PostgreSQL submission registry

- **BIO-403 / BIO-505:** Optional PostgreSQL storage preserves historical
  versions, validation and claim state, upload receipts, team state, pins
  and audit. Private source files continue to use the existing folders.
- Apply migration `0008_submission_registry_store`, import the private
  registry and configure `BIO_SUBMISSION_REGISTRY_DSN` consistently across
  web and services. Readiness checks this database when enabled.

## CN-131 — PostgreSQL replay index

- **BIO-403 / BIO-606:** Optional PostgreSQL replay indexing preserves
  match artifact metadata, archived tournament markers and purge and
  incident history. Apply migration `0009_replay_index_store`, import
  the private index and share `BIO_REPLAY_INDEX_DSN` across services.
- Keep the existing replay vault and its local purge lock directory.
  Readiness checks the configured PostgreSQL index.

## CN-132 — PostgreSQL match orchestration

- **BIO-403 / BIO-802:** Apply migration `0010_match_orchestration_store`
  and use `BIO_MATCH_STORE_DSN` to share match attempts and leases,
  brackets, tie-break series, immutable map pools and incidents across
  the web and worker. Existing match history imports intact.
- Private attempt logs and replay bytes still follow the service root.
  Readiness checks the enabled database. PostgreSQL use remains opt-in.

## CN-133 — Hosted native worker with PostgreSQL storage

- **BIO-804 / BIO-802:** Routine engine smoke provisions disposable
  PostgreSQL, applies the Django migrations and initializes the eight
  optional service stores before running the real service lifecycle.
- The pinned primary Python runs the worker drain, restart and isolated
  archive fixture. The step fails on skips. On-demand full integration
  continues using its existing per-family configuration.

## CN-134 — Complete PostgreSQL staging restore rehearsal

- **BIO-803:** The backup preflight and restore preserved all eight
  PostgreSQL service stores and the shared private filesystem in a
  disposable separate database and directory.
- Verified readiness, Admin Operations, official bracket and attempt
  state, the hashes of the scoped submission and replay downloads and
  the official log. An archived replay copied back into the restored
  fixture remained inaccessible and housekeeping removed it.

## CN-135 — PostgreSQL worker-loss regression

- **BIO-802:** The existing worker-loss fixture now runs against
  configured PostgreSQL queue and match storage in Django integration
  checks, alongside its regular file-mode run in the backend matrix.
- A subprocess exits after both claims have committed. Its replacement
  waits for the match lease, records worker loss and completes the round.
  Replaying the queue job changes no official result or advancement.

## CN-136 — Worker PostgreSQL dependency preflight

- **BIO-409 / BIO-802:** `check-worker` reports the readability and
  initialization of configured PostgreSQL stores used by the worker.
  It shares the probe logic with web readiness.
- Email-alert receipt storage is checked by web readiness for
  Operations and belongs to the alert service. The worker preflight
  checks only the stores it needs to run jobs.

## CN-137 — PostgreSQL snapshot consistency under concurrent writes

- **BIO-403 / BIO-802:** Snapshot reads use a read-only repeatable-read
  transaction. The state row and records come from one committed version.
  Match, bracket and series lookups use those snapshots. Service writes and explicit imports serialize with the existing row lock.
- A PostgreSQL regression holds a writer's lock during a snapshot and
  commits a queue change between the reader's two queries.

## CN-138 — Admin incident recovery (2026-11-30)

- **BIO-604 / BIO-613 / BIO-707:** Only current Admins can confirm recovery
  of an official paused match or a dead job for active work. Actions bind to
  the currently open incident and record the reason with the actor and time.
- A match resume grants a fresh 10-attempt budget for the same game and
  queues the already-started round. Dead job revival reuses the job and its
  deduplication key. Both paths refuse overlapping live work.
- The owner will handle the Supabase migration and email integration later.
  Local backlog work uses the current stack.

## CN-139 — Current Organizer scope in the shared libraries (2026-11-30)

- **BIO-406:** Tournament and roster operations check current assignments
  for Organizers. An Organizer can create a draft. The web API loads their
  newly recorded assignment for the creation response and subsequent reads
  and retries. A revoked creator cannot recover access through that key.
- Approval submission still requires the currently assigned creator.
  Admin scope remains global. The user/role and assignment administration
  routes and access revisions remain open.

## CN-140 — Organizer assignment administration (2026-12-01)

- **BIO-406:** Admins can list, grant and revoke Organizer assignments over
  the API in API_CONTRACT §2.3. Assigned Organizers can read the active list.
  Writes need confirmation, a reason, an idempotency key and the tournament's
  current `access_version`.
- Web, creator and operator-command changes share one revision row and write
  their audit record in the same PostgreSQL transaction. Migration `0011`
  adds the revision table and assignment history columns; older rows keep
  empty history fields.
- Records add an `active` field. Eligibility is an active non-superuser account
  with the provisioned Organizer identity.
- The operator command no longer creates an identity or audit event when there
  is nothing to revoke.
- User and role administration, the role-removal cascade, assignment cleanup on
  tournament deletion, a console screen and last-Admin protection remain open.

## CN-141 — Public participant registration and email verification (2026-12-01)

- **BIO-405 / BIO-502:** `POST /api/v1/auth/register/` claims the official roster
  entry and creates an inactive account. `POST /api/v1/auth/verify-email/`
  completes it. Both need session CSRF. See API_CONTRACT §2.
- **D1:** registration takes `tournament_id` with the email, code and password.
  Codes and roster entries belong to one tournament.
- **D2:** verification takes the token **and the password chosen at
  registration**. A person who learns a code cannot have their password
  activated by the real owner opening the link.
- **D3:** the account name is the lower-case official email. A verified account
  joins a later tournament at once after its password is confirmed.
- **D4 (interim):** a link is valid for 48 hours and stops working after a
  password change. Registering again with the same password sends a new link.
- **D5:** no email provider is chosen. `BIO_VERIFICATION_SENDER` names an
  optional sender function. Without it the account stays pending, and an
  operator can run `verification_link` and deliver the result to the official
  address.
- Staff, suspended and ambiguous accounts are refused without using the code.
  Password checks during registration share the sign-in failure limit.
- Not built: password recovery (DEC-13), resetting a pending claim whose
  password is unknown, a real email provider, and removal of abandoned pending
  accounts.

## CN-142 — Registration and verification screens (2026-12-01)

- **BIO-702:** `/register` and `/verify-email` use the CN-141 endpoints.
  `/register?tournament={id}` fills in the tournament. Verification links use
  `/verify-email#token=…`, and the token leaves the address after success.
- Registration asks for the password twice, so a typing error cannot leave a
  pending claim with an unknown password.
- Sign-in labels its field “Email or username”. Error text on the dark sign-in
  card had inherited a light colour on the pink panel; it is dark red again.
- Public recovery and account deletion screens remain open.

## CN-143 — Route permission matrix (2026-12-01)

- **BIO-410:** `tests_permissions.py` classifies every API route as public,
  session, Admin, tournament Admin, staff, member, team, recipient or
  Organizer. A new unclassified route fails the suite.
- No permission behaviour changed. No refused request in the matrix altered a
  stored record, apart from the registration attempt counter it excludes.
- Not covered: restart and recovery of every store through this suite, duplicate
  job delivery (covered by CN-083/135), state-dependent refusals inside a
  permitted role, and an independent review.

## CN-144 — Whole-tournament web acceptance run (2026-12-01)

- **BIO-708 / BIO-802:** `tests_acceptance.py` walks one tournament through the
  HTTP API with the real worker, maintenance command and engine. It is run by
  hand. A CI step for engine smoke is written but not pushed, because the GitHub
  credential in use lacks the `workflow` scope.
- Covered: Organizer draft and approval, map pool selection, roster, codes,
  self-registration and verification, a rejected and three checked uploads, the
  upload deadline, an excluded team, two rounds with a bye, bracket, match
  detail, log, replay, live boards, notices, a dispute, analytics, archive and
  the Admin audit feed.
- Operator steps stay outside HTTP: staff account provisioning and creating the
  map pool. The Organizer account is created directly by the test.
- Not covered: browser screens in this run, bot forfeits, platform failures,
  tie-breaks by design, deadline extension, deletion, production services and a
  scripted human usability walk.

## CN-145 — Archived team deletion and restore (2026-12-01)

- **BIO-609 / SRD-068:** Admins and assigned Organizers delete a team of an
  archived tournament with confirmation and a reason; only an Admin restores it.
  `DELETE /tournaments/{id}/teams/{team}/` and `POST …/restore/` replace the
  proposed `/teams/{id}` paths, because team keys are tournament scoped.
- **D1:** deletion hides the team. Members lose its roster profile, bot history
  and downloads, own-team logs and disputes, and result links in notices. They
  keep the tournament bracket and results. Staff keep access, with a
  `deleted_at` field on the team profile.
- **D2:** roster entries, bot files, results and audit are retained, so restore
  is complete. Retention of bot files at team deletion stays `[DECIDE]`.
- **D3:** restore also takes confirmation and a reason for the audit record.
- Not built: permanent tournament deletion and account deletion.

## CN-146 — Participant account deletion (2026-12-01)

- **BIO-608 / SRD-065..067:** `GET`, `POST` and `DELETE`
  `/api/v1/me/deletion-request/` and the Account settings panel request, show
  and cancel deletion. `process_account_deletions` executes eligible requests.
- **D1 (interim): “competing”** is a verified place in an approved or open
  tournament, or in a running one while the team has lost no recorded match.
  Completed, archived and deleted tournaments, and deleted teams, do not block.
- **D2:** a captain with another verified member passes the captaincy to the
  lowest member number. With no such member the request is **held**; that case
  is still DEC-07 and nothing is removed.
- **D3:** execution removes the account's roster entries and their codes,
  unclaimed entries with the same email, the inbox, queued email and
  preference, the account link and request receipts. The account row is renamed
  `deleted-account-{id}`, loses its email, name and password and is disabled.
- **D4:** match results, brackets, bot files, disputes and append-only audit
  records stay and refer to pseudonymous identifiers. Free text a participant
  wrote in a dispute is retained with that history.
- No grace period is defined: an eligible request can be cancelled until the
  command runs. The response carries no `execute_after`.
- Not built: a deployed schedule for the command, an Admin screen for held
  requests, staff account deletion and permanent tournament deletion.

## CN-147 — Organizer assignment screen (2026-12-01)

- **BIO-406:** Admins manage a tournament's Organizers at
  `/admin/manage-tournaments/{id}/organizers`, with the CN-140 revision checks,
  reason and confirmation.
- `GET /api/v1/admin/organizers/` is a new Admin-only list of active
  provisioned Organizer accounts (ID and username). It exists so the screen can
  offer a choice. It is not the proposed CN-026 user directory and exposes no
  contact data.
- Revoked history, account provisioning and role changes are not on this screen.

## CN-148 — Automated accessibility checks for the new screens (2026-12-01)

- **BIO-708:** `frontend/tests/z-accessibility.spec.ts` runs axe-core 4.14.1
  (WCAG 2.0–2.2 A/AA tags) and a sideways-scroll check at 390 and 1280 pixels
  over the sign-in, registration, verification, Organizer assignment, team
  deletion and restore, and account deletion states. It is part of the browser
  suite, so the web workflow runs it. `axe-core` is a pinned development
  dependency.
- The checks found no violation. Reverting the CN-142 sign-in error colour made
  them fail on all three error states.
- Not covered: the other console screens (last scanned by hand in CN-119),
  screen reader use, zoom and a formal accessibility audit.

## CN-149 — Account and deletion operations (2026-12-01)

- **BIO-805:** the runbook covers registration refusals, verification links,
  deletion processing, held requests and reapplying changes after a restore.
- A restore from before a deletion brings that person's data back. The new
  operator command `reapply_account_deletion` queues it again with a reason and
  audit entry; the usual blocking checks still apply.
- Systemd service and daily timer templates are provided and pass
  `systemd-analyze verify` with local paths. Neither is installed. The interval
  is also the cancel window and needs the owner's choice.
- **Owner attention (DEC-07):** a captain with no successor in a tournament
  whose roster is locked, which includes every ended tournament and any
  one-person team, cannot be deleted until that decision is made.

## CN-150 — Permanent tournament deletion: findings and proposal (2026-12-01)

**Status: proposed. Nothing in this notice is implemented.** SRD-069 asks for an
Admin-only deletion that removes operational data and retains audit logs.
Deletion cannot be undone, so the choices below are for the owner.

### What the code does today

- `tournaments.delete` marks a record deleted and erases its name, description
  and map pool. It refuses running and completed tournaments. No HTTP route
  calls it.
- Registration and notifications have `purge_tournament`. The submission
  registry, matches and brackets, work queue and worker output have none.
  Archive already removes replays and live boards.
- **The audit feed reads operational records.** Series history (including coin
  flips and results) and match incidents live inside bracket and series
  records. Submission audit rows carry only a submission ID, and notification
  rows only a notification ID; the feed finds their tournament through those
  records. Queue incidents are scoped through jobs. Deleting these records as
  they are would lose retained audit entries or their tournament scope, which
  conflicts with SRD-062 and SRD-069.

### Proposal

1. Admin request with confirmation and reason: `DELETE /tournaments/{id}/`,
   allowed for the states the library already allows.
2. Before removing anything, copy every audit entry the feed shows for the
   tournament, with its source, time, actor and scope, into the append-only
   PostgreSQL audit table. The feed reads deleted tournaments from there and
   skips the same entries from the old stores.
3. Then remove, repeatably: roster and codes, notifications, submissions and
   source files, brackets, series and matches, queue jobs, worker output, live
   boards, and Organizer assignments (revoked, history kept).
4. Mark completion only after every step; an interrupted run resumes from the
   maintenance command.

### Decisions needed

| ID | Question | Recommendation |
|---|---|---|
| D1 | Delete bot source files? `DATA_MODEL.md` says delete unless legally or operationally required (`[DECIDE]`). | Delete. |
| D2 | Are dispute title, text and history audit records or operational data? They are append-only today and can contain participant text. | Retain as audit history. |
| D3 | How is retained audit stored: the copy in step 2, or reference-only records kept in each store? | The copy: one place, already append-only. |
| D4 | May a draft, approved or open tournament be deleted, removing registrations that exist? | Keep the library rule and show the counts before confirming. |
| D5 | Do backups holding deleted data need a retention limit? | Set one with the BIO-803 recovery objectives. |

## CN-151 — Optional invitation code sender (2026-12-01)

- **BIO-502:** `BIO_INVITATION_SENDER` names an optional function that receives
  `email`, `tournament_id`, `code` and `expires_at` after codes are stored by
  first issuance or replacement. Response items then carry `delivery`
  (`sent` or `failed`). Staff still receive the plaintext code once.
- Unset, behaviour is unchanged. No email provider is chosen.
- `sent` means the function returned, not that mail arrived. Calls run in the
  request, one per code, so a real sender should queue. Failed sends are not
  retried; staff share the code by hand.

## CN-152 — Deletion requests on Operations (2026-12-01)

- **BIO-604 / BIO-608:** `/api/v1/admin/operations/` adds `account_deletions`:
  counts of scheduled, queued, held and in-progress requests, and the held ones
  by account ID with the teams that lack a successor. The Operations screen
  shows them. At most the oldest 500 requests are counted (`truncated`).
- Read-only. No Admin action removes or overrides a held request.

## CN-153 — Engine exceptions and unfair forfeits (2026-12-01)

- **BIO-205 / SR-06 / SR-07:** uncaught Java exceptions in the server log are
  recorded as staff diagnostics, with their count in the Admin match log view,
  and no longer appear inside a team's output.
- **D1 (interim, owner review):** an exception never selects a loser. When the
  runner that ended first is not exactly the team whose robot thread threw, no
  team is charged and the match is retried as `platform_failure`
  (`engine_exception_conflict`). This changes the CN-006 rule that the first
  runner to end is always charged.
- Reason: a real run charged the opponent of the bot that sent the bad frame
  (SECURITY_REVIEW SR-07).
- Whether to charge the engine-named team instead is open.

## CN-154 — Owner approval of the recommended decisions (2026-12-01)

**Owner reply** to the numbered list of open decisions: keep the recommended
decisions and continue (typed “keef”, read as “keep”). Reading applied: every
item that carried a recommendation is approved as written, including those
marked as the assistant's own; the built defaults stay in force; items without a
recommendation stay open. The owner can correct any line.

### Approved, with work to build

| Item | Decision |
|---|---|
| 1 / DEC-07 | A deleted captain with no eligible successor leaves the team captainless, or inactive if empty. No successor is invented. Replaces the CN-146 hold |
| 2–5 / CN-150 D1–D4 | Permanent deletion removes bot source files; dispute text is audit history; retained audit is copied into the append-only table before removal; the library's state rule stays and counts are shown before confirmation |
| 9, 10, 11 | One role per account. CN-026 D1–D3 are approved. Admin and staff account creation and recovery stay operator-only (closes CN-026 D4) |
| 29 | Review what bot-written text replays carry before relying on participant access |

### Approved, recorded as settled

| Item | Decision |
|---|---|
| 14 | Verification and recovery emails are mandatory; the email preference does not stop them |
| 15 | Private object storage is the direction. Provider and the Supabase work stay with the owner |
| 18 / DEC-03 | Python 3.15.2 on Linux x86_64 is the supported production target |
| 21 / TC-04 | **Waiver:** a platform retry keeps the map and bot versions without choosing a new engine seed, which cannot be controlled |
| 26 | Accessibility target: WCAG 2.2 AA |
| 27 | API pagination is standardised on the existing `limit` and `offset` form (reading of “standardize on one”) |
| 28 / DEC-10 | Engine-native replay files first; browser playback is separate later work |
| 46–51 / DEC-01, 02, 05, 08 | Per-participant codes; captain-only upload; 10 total attempts with Admin resume; no configuration-freeze deadline; manual registration opening; latest valid bot active, and a pre-deadline upload may finish checking afterwards |
| 52–65 | The defaults listed there stay in force: CN-005 D2, CN-013, upload caps, CN-018 D4, CN-019, CN-020, CN-021, CN-022, CN-023, job retry numbers, CN-141, CN-145, CN-146 (except the hold), a daily deletion run and CN-153 D1 |

### House bots (item 7 / DEC-06): needs one confirmation

The approved direction is that humans receive byes first and house bots never
advance, with worked examples before building. With the smallest power-of-two
bracket there are always fewer gaps than teams, so every gap becomes a human bye:

| Human teams | Bracket size | Gaps | Human byes | House bots |
|---|---|---|---|---|
| 3 | 4 | 1 | 1 | 0 |
| 5 | 8 | 3 | 3 | 0 |
| 9 | 16 | 7 | 7 | 0 |
| 17 | 32 | 15 | 15 | 0 |

This holds for any team count of two or more. Under this rule no house bot is
ever placed, which SRD-022 allows (“may fill”). To close DEC-06 that way, or to
want house bots anyway (for example a larger fixed bracket), the owner needs to
say so. Nothing changes until then.

### Still open

Items 6, 8, 12, 13, 16, 17, 19, 20, 22–25 and 30–45: no value or choice was
recommended, or the action is the owner's.

## CN-155 — Captain deletion with no successor (2026-12-01)

- **BIO-608 / DEC-07, approved in CN-154:** removing a captain with no other
  verified member no longer waits. The team stays captainless; when its last
  roster entry goes it is recorded as inactive, with its name, and its key stays
  reserved. No successor is invented. This replaces the CN-146 D2 hold and the
  held counts and list of CN-152.
- Staff see `inactive_teams` in the roster report and `inactive_since` on the
  team profile. The participant sees which teams will lose their captain.
- A team becomes active again if staff add a member while the roster is
  editable.

## CN-156 — What replays disclose (2026-12-01)

- **BIO-305, review approved in CN-154 (item 29):** a replay recorded with
  engine 1.2.6 holds team names, the map, the game, and bot-supplied indicator
  strings and timeline markers. A probe match found no source text, comments,
  literals, `log()` output, exception text or host paths in it.
- Every verified participant of a tournament can download any of its replays
  until archive (PRD 6.4), so those two strings are readable by opponents.
- Replays are left as the engine writes them. The upload screen, bot policy and
  user guide now say so. A real-engine test fails if the disclosed set changes
  for the probed channels.
- Not checked: indicator dots and lines (numbers and positions only in the API),
  squeaks and shared-array values, other engine versions, and a binary
  field-by-field review of the replay format.
- Owner option: strip or withhold the two text fields. That would rewrite the
  engine artifact and is not built.

## CN-157 — User and role administration (2026-12-01)

- **BIO-406, CN-026 D1–D3 approved in CN-154:** Admins list accounts and replace
  the single role. Role changes serialise on one PostgreSQL advisory lock, check
  `access_version`, and write their audit event in the same transaction.
- Removing the Organizer role revokes every active assignment and advances each
  tournament's revision; restoring it restores nothing. The last active Admin
  cannot lose the role.
- The roster link of a participant account is kept across role changes; only a
  verified roster membership grants participant access.
- Accounts that are pending, suspended, deleted or awaiting deletion are
  refused. Summaries add `username` to the proposed fields.
- Not built: an account screen, account creation or suspension over the API,
  assignment cleanup on tournament deletion, and a last-Admin safeguard for
  operator commands.

## CN-158 — Permanent tournament deletion (2026-12-01)

- **BIO-609 / SRD-069**, following CN-150 with D1–D4 approved in CN-154: an
  Admin previews and then deletes with confirmation and reason.
- Order: refuse a running or unarchived completed tournament, or one whose job a
  worker holds; mark the record deleted; copy the submission, series, incident
  and notification audit entries into the append-only table with their original
  IDs, times and scope; remove jobs, match files, live boards, check output,
  brackets, series and matches, submissions and source files, roster and codes
  and notifications; revoke assignments; record completion.
- The audit feed shows each copied entry once, under its original source. Admin
  Operations omits copies from its recent-event list.
- Kept: the tournament's id-and-history shell, disputes and their history (D2),
  audit lists and incidents in each store, shared map pools and accounts.
- Check output is now filed under its submission. Output from earlier checks is
  unlabelled and is not removed.
- A pending deadline notice of a deleted tournament is settled without sending.
- Not built: the Admin screen (next), backup retention (CN-150 D5) and removal
  from backups.

## CN-159 — Permanent deletion screen (2026-12-01)

- **BIO-609 / FLOW-08:** an Admin's tournament settings page offers **Delete
  permanently**: counts first, then a reason and a confirmation naming the
  tournament. It reports completion or pending data and links to the audit log.
- Organizers do not see it. Blocked states show the reason.

## CN-160 — Automated accessibility checks on every console screen (2026-12-01)

- **BIO-708 / BIO-NFR-12**, towards the WCAG 2.2 AA target approved in CN-154:
  the browser suite opens 32 console routes, each as a role allowed to use it,
  and runs the automated checks and a sideways-scroll check at 390 and 1280
  pixels.
- Fixed: scrollable tables could not be reached by keyboard on the analytics and
  roster screens; the disputes empty message had low contrast; the roster page
  scrolled sideways on a phone because of a long field list.
- Every table wrapper is now a named, focusable region, so wider real data does
  not bring the fault back on other screens.
- Not covered: manual keyboard and screen-reader review, error and in-progress
  states of most screens, and formal acceptance.

## CN-161 — Account and role screen (2026-12-01)

- **BIO-707 follow-up to CN-157 / BIO-406:** Admins get **Accounts and roles**
  at `/admin/accounts`: accounts in pages of 25 with role and status, and one
  role change at a time with a reason and a confirmation naming the account and
  new role.
- The form states the effect first (Admin control, revoked assignments, loss of
  the Admin's own access). A refused change shows the server's reason and waits
  for a refresh. An Admin who gives up their own role is returned to the
  dashboard.
- Only active accounts offer a change. No server code changed.
- Not built: search or filtering, account creation, suspension and recovery.

## CN-162 — Reflow at 320 pixels (2026-12-01)

- **BIO-708 / BIO-NFR-12**, WCAG 2.2 AA (approved in CN-154), success criterion
  1.4.10: the automated screen checks now also run at 320 CSS pixels.
- Fixed: the sign-in, registration and email verification screens scrolled
  sideways once an error appeared, because the request ID in the message could
  not wrap. Error and success messages now wrap anywhere.
- The 32 console routes passed at the new width without changes.
- Not covered: text spacing, 200% text resize, focus obscuring and manual
  review.

## CN-163 — Paged dispute queue (2026-12-01)

- **BIO-404**, following the `limit` and `offset` standard decided in CN-154
  (item 27). The dispute list returned the newest 200 and silently left older
  ones out.
- `GET /tournaments/{id}/disputes/` now takes `limit` and `offset`, refuses
  other parameters and returns `next_offset`. The default page is 50, so a
  client that sends nothing gets 50 rather than 200.
- The Disputes screen shows **Older** and **Newer** when there is more than one
  page. A new dispute returns to the first page.
- The API contract no longer marks pagination as undecided.
- Not paged: tournament, roster, invitation code and submission history lists.
  Each returns everything. The three-item dashboard notice reads stay bounded.

## CN-164 — Text the stores cannot keep (2026-12-01)

- **BIO-801**, found by probing every write route with a NUL and with half of a
  surrogate pair, both of which JSON can spell.
- Found: sign-in returned `500` to anyone, signed in or not. With the file
  stores, an Organizer could save a tournament name or description that made
  `GET /tournaments/` return `500` afterwards (confirmed again on the unfixed
  code). Tournament creation, an override value and dispute titles,
  descriptions and comments returned `500`. An override or deletion reason with
  such text was accepted and stored.
- Fix: one JSON parser, used by every API view, and the plain sign-in,
  registration and verification views refuse such text with `400` before
  anything is stored. Deeply nested JSON is also `400`. Tournament and roster
  libraries reject lone surrogates for operator callers.
- Paired surrogates (for example emoji) are unchanged.
- Existing stored records are not rewritten. No deployment holds data.
- Not covered: this is a self-found robustness pass, not the independent
  security review.

## CN-165 — Text spacing (2026-12-01)

- **BIO-708 / BIO-NFR-12**, WCAG 2.2 AA success criterion 1.4.12: every state
  the screen checks reach is also checked with the wider line, letter, word and
  paragraph spacing a reader may apply, for cut-off text and sideways scrolling.
- Fixed: the Admin Operations screen scrolled sideways on a narrow phone because
  record identifiers in the recent-event rows did not wrap.
- Not covered: 200% text resize, focus obscuring and manual review.

## CN-166 — The match lease starts with the game (2026-12-01)

- **BIO-306:** an attempt's 2400-second lease began when the attempt was
  claimed, but the worker could then wait up to 3600 seconds for the one-match
  host before playing for up to 1800. A healthy attempt that waited more than
  600 seconds could be recorded as a lost worker and played twice.
- The lease now restarts once the host is free. A worker that was replaced while
  waiting does not start the game; its report is ignored as before.
- Found by reading the code; no occurrence was observed.
- Unchanged: a worker that really disappears is detected one lease after it
  claimed or started, there is no heartbeat during a game, and job leases are
  renewed as before.

## CN-167 — Keyboard walk (2026-12-01)

- **BIO-708 / BIO-NFR-12**, WCAG 2.2 AA success criteria 2.4.7 and 2.4.11: the
  browser suite tabs through the public, sign-in and console screens at phone
  and desktop widths and checks that every stop shows a focus indicator, is not
  covered or off screen, and that Tab does not stick.
- Fixed: in the phone menu, tabbing to **Bot submissions** left all but a thin
  edge of the focused link off screen. The menu now scrolls a focused link into
  view.
- Not covered: whether the order makes sense, screen-reader output, focus after
  actions on most screens, and manual review.

## CN-168 — No house bot is placed (2026-12-01)

- **DEC-06 / BIO-303, owner decision:** “close it that way”, answering the
  CN-154 question. Human teams receive byes first. The smallest power-of-two
  bracket always has fewer gaps than teams, so every gap is a human bye and no
  house bot is placed.
- SRD-022 says house bots “may fill” gaps, so SRD-021 and SRD-022 are met. A
  non-human entry stays refused, so one can never advance or win.
- Tests check the gap count for every bracket size up to the limit. The TC-05
  house-bot filler scenarios no longer apply.
- Reopening this needs a new decision, for example a larger fixed bracket.

## CN-169 — Remaining decisions taken on the assistant's recommendation (2026-12-01)

**Owner reply** to the list of still-open items: “go for ur recommended way”.
The recommendations below were first written out here, so the owner has not
reviewed their wording and can overrule any line. Numbers refer to the decision
list behind CN-154.

### Adopted, with work to build

| Item | Decision |
|---|---|
| 8 / DEC-14 | No qualification stage is added. Staff record the tied teams and the free slots before the bracket draw; the system draws once with the operating system's secure random source, stores the inputs, result, time and actor, shows them to tournament members and never redraws. Unselected tied teams are left out of the bracket |
| 23, 40 / DEC-13 | Password reset by a single-use link valid for one hour, sent through an optional sender like verification. The same answer for any email, rate limited, other sessions ended. For a claim still awaiting verification the link also verifies it, because it proves control of the official email, and replaces the unproven password. A new verification link can be requested the same way |
| 33 | Network users get a “Source code” link to the deployed source when its address is configured |

### Adopted, current behaviour or a recorded value

| Item | Decision |
|---|---|
| 6, 24 | Keep backups 30 days, so deleted data leaves them within 30 days; reapply deletions after any restore. Restore point at most 24 hours old, 1 hour during a live tournament; service restored within 4 hours. Not yet scheduled or measured |
| 19 | Launch with one match at a time per host |
| 20 | Pilot with at least 8 teams. Pass when at least 99% of matches finish without a platform failure and no team is wrongly blamed |
| 25 | Keep service logs and match attempt logs 90 days; audit history stays permanent. No automatic log removal is built |
| 34 | Keep the CN-146 anonymisation. Any legal retention period is the institution's to state |
| 37, 38 | Bot files stay after team deletion; roster import records and notifications stay until permanent tournament deletion, and a personal inbox goes with its account |
| 39 | A locked roster entry is not editable |
| 41 / DEC-12 | At most 10 members, captain from the official roster, names fixed after the first claim |
| 42, 43 | No dispute appeals or result correction at launch; platform diagnostics stay Admin only |
| 44, 45 | Proposed issue numbers stay; no further languages, packages, runtimes or public viewing |

### Recommended, but only the owner can do it

| Item | Recommendation |
|---|---|
| 12 | One Linux x86_64 machine with at least 4 cores and 8 GB for web, PostgreSQL and the single worker, with backups held elsewhere. Choose it first |
| 13, 15 | Email provider and storage, including the Supabase move (already the owner's) |
| 16, 17 | Keep the interim limits until representative bots are benchmarked on that machine |
| 22 | An independent security review by someone outside the project before public launch |
| 30, 31 | Written permission for the Battlecode engine, and a confirmed copyright holder, before public launch |
| 32 | Publish participant terms before registration opens |
| 35, 36 | Approve branding, runbook, pilot and go-live |

## CN-171 — Source code link for network users (2026-12-01)

- **BIO-701**, from CN-169 item 33: `BIO_SOURCE_URL` makes the public page and
  the console offer a “Source code” link. The session read carries the address.
- The address must be plain `http` or `https`; it is validated at start.
- Unset by default, so no link appears until the operator chooses the address.
  The operator must keep it pointing at the deployed version. The sign-in and
  registration screens have no link of their own; they lead back to the public
  page.

## CN-170 — Web acceptance runs in engine smoke (2026-12-01)

- **BIO-804 / BIO-708:** the CI step written with CN-144 is in place. The owner
  granted the GitHub credential the `workflow` scope.
- Engine smoke runs the whole-tournament web acceptance test with the real
  worker and engine on backend and workflow changes, and fails if it is skipped.
  Its first hosted run passed on pull request #182 (one test, 98 seconds).
- Not covered: the full-integration workflow does not run it, and the browser
  flows are not part of it.

## CN-172 — Participant password reset (2026-12-02)

- **BIO-508 / DEC-13**, from CN-169 items 23 and 40: roster-linked participants
  ask for a link with their official email and set a new password with it.
- The link lasts one hour and works once. A new password ends the account's
  sessions and lifts its sign-in lock. For a claim awaiting verification the
  link verifies it and replaces the unproven password; if registration has
  closed nothing changes.
- Admin and Organizer accounts, unlinked, suspended and deleted accounts get no
  link. Requests are answered alike for every address and limited to 3 per
  address and 10 per source in 15 minutes (interim values).
- `BIO_PASSWORD_RESET_SENDER` is the optional sender;
  `password_reset_link` is the operator fallback. Audit records hold no token.
- A separate resend of the verification link was not built: the reset link
  covers a claimant who needs a new one.
- Known limit: the sender runs in the request, so a slow sender could reveal by
  timing that an account exists. It must queue.

## CN-173 — Qualification draw (2026-12-02)

- **BIO-303 / SRD-027 / DEC-14**, the method adopted in CN-169 item 8. The
  tournament has no qualification stage, so staff supply the tie: they choose
  the tied registered teams and the free places on **Manage rounds**, once,
  during open registration and before bot versions are pinned.
- The system draws with the operating system's secure random source and stores
  the inputs, the teams through, the time and the actor in the tournament record
  and the audit. A repeated identical request returns the stored draw; nothing
  can redraw or change it.
- Tournament members see the result on **Bracket & results**; staff also see who
  made it.
- A tied team not drawn is left out of the bracket and its pins. The bracket is
  still drawn automatically at the submission deadline, so the draw has to be
  made before then. Teams left out are not sent a notice; they see the result.
- Not covered: a notification to left-out teams, and proof to an outsider that
  no earlier draw was discarded; the single stored record and its audit entry
  are the evidence.

## CN-174 — Tournament picker on the narrowest phones (2026-12-02)

- **BIO-708:** at 320 pixels the console's tournament list shrank to one
  letter beside the page label. Below 420 pixels it now has its own line and the
  full width.
- Found while reading a screenshot, not by an automated rule: the checks passed
  because nothing overflowed.

## CN-175 — Paged tournament, roster, code and submission lists (2026-12-02)

- **BIO-404**, finishing the `limit` and `offset` standard of CN-154 (item 27)
  that CN-163 began with disputes. Four lists still returned everything.
- `GET` of the tournament list, the roster, the invitation codes and a team's
  submission history now take `limit` (1–200, default 50) and `offset`, refuse
  other or repeated parameters, and return `next_offset`.
- Orders are now fixed, because pages need one: tournaments by creation time
  then ID (before, whatever order the store gave), roster by team and member
  number, codes by issue time then ID, submissions by version. Tournaments made
  in the same second sort by ID, not by the order they were made.
- Screens that need the whole list read every page (new `listAll`): the
  tournament picker, first-code issuing, team directory, qualification draw and
  a team's bot versions. The roster and invitation screens show one page with
  Previous and Next, only when there is more than one page.
- The roster screen no longer hands its page of entries to first-code issuing,
  which would have offered only those; issuing reads the whole roster itself.
- Not paged: the roster report, the dashboard's three-item notice reads, and
  every list not named here. A client that sent nothing before now gets 50, so
  one that needs all of a list must follow `next_offset`.
- Checks: 277 Django cases (3 new, 1 skipped acceptance) and 52 Playwright
  cases (1 new, with 55 roster entries and 52 codes). Reverting issuing to a
  single page makes the new browser test fail.

## CN-176 — Why the engine decided each game (2026-12-02)

- **BIO-306 / BIO-705**, the part of SRD-028 that the engine can supply today.
  Read in the engine source (1.2.6): its console prints the winner, the final
  round and one of six fixed reason lines, one per `DominationFactor`. It prints
  no point, robot or cheese totals; those exist only inside the replay.
- Each game in a series read (`GET /api/v1/matches/{id}/`) now has `decided_by`:
  `kill_all_rat_kings`, `more_points`, `more_robots_alive`, `more_cheese`,
  `coin_flip` or `resignation`, or `null`.
- **D1. A fixed table, never the engine's text.** The code comes from the exact
  engine line (the cheese line has no final full stop, so one is ignored). Any
  other text, and any forfeit or unplayed game, gives `null`. The raw line is
  still not in the response, so nothing a bot could imagine reaches a screen.
- **D2. `coin_flip` still means tied.** The game's outcome stays `tied` and its
  winner `null`; the screen says the engine's own coin flip was not used.
- The match screen shows "Decided by …" beside the engine round.
- **Not done:** numeric point, robot and cheese totals. They would need the
  replay file parsed, with the replay's schema pinned to the engine version, and
  would be unavailable once an archive removes the replay. SRD-028 stays PARTIAL.
- Checks: 4 new library cases and two new web assertions (277 Django cases, 1
  skipped acceptance) and one new browser assertion (52 Playwright cases);
  846 backend unit cases (50 skipped).

## CN-177 — Limit private data in service logs (2026-12-05)

- **BIO-206 / BIO-NFR-10:** Django request, security and development server
  warning/error output contains the logger, severity, time and available status,
  server request ID and exception type. It omits exception bodies, tracebacks,
  addresses, request paths and query strings. The app's stderr handler replaces
  Django's default exception email and development access logging.
- Email outbox retries and permanent failures keep the exception type for new
  failures, with the existing fixed diagnostics for missing addresses. The
  decision favors retaining correlation and failure categories while dropping
  free text from the framework and provider. Existing records are untouched.
- Checks: 19 Django HTTP contract tests and 103 notification library tests
  passed in a disposable, network-isolated Python 3.15.2 sandbox. The scope
  covers application-owned logs and the notification outbox. BIO-NFR-10 remains
  PARTIAL pending deployed logging and retention verification, including
  private worker artifacts and pre-existing delivery records.

## CN-178 — Run service library suites on PostgreSQL (2026-12-05)

- **BIO-403:** Web CI runs the existing service library suites against all eight
  PostgreSQL adapters. The test runner uses Django's disposable migrated database
  and seeds fresh state through the import commands for every case. Fixture
  constructors use the service's configured factories. Legacy JSON damage and
  file-restore tests stay in the regular file-backed run.
- The first PostgreSQL run exposed a test reading the receipt file directly.
  It now uses the shared `delivered()` interface. The subsequent PostgreSQL
  18.7 run on Python 3.15.2 passed 603 cases out of 628, with 16 engine or
  integration cases and nine legacy-file cases skipped. The 28 additional
  adapter tests for concurrent writes, interrupted operations and recovery passed.
- Production cutover and further schema normalization remain open. Requirement
  counts stay at 35 DONE, 55 PARTIAL and 1 TODO.

## CN-179 — Retain the engine's final team counters (2026-12-05)

- **BIO-306 / BIO-705:** The worker reads the final round from the pinned
  Battlecode 1.2.6 replay when the footer matches the reported round and
  winner. It decodes each team's cheese in reserve and adds the king and baby
  rat counts to obtain robots alive. The shared result stores both teams'
  numeric counters for scoped API and console display after replay archive.
- The reader caps compressed and decoded input at 64 MiB. Missing, damaged,
  unsupported or oversized replay data leaves the optional counts empty.
  Older rows lack these counters and retain their original results. The engine
  computes point totals internally and does not serialize them into the replay.
  No point formula is used at result publication.
- Tests compare the native replay counters with the live engine board, cover
  missing and damaged data, and verify API and browser display after archive.
  SRD-028 remains PARTIAL pending raw point support and formal acceptance.

## CN-180 — Retry rate-limited engine dependency resolution (2026-12-05)

- **BIO-804:** The hosted engine resolver retries Gradle after an explicit
  HTTP 429. It waits 15 seconds before the second attempt and 30 before the
  third. Other failures and exhausted attempts report the original error and
  exit status. Resolution uses the existing locked dependencies and artifact
  checks on both routine smoke and the reusable full-engine workflow.
- PR #190's push to `main` first ran into a Maven Central 429 when resolving
  Scala 2.13.11. The hosted rerun passed. The updated Bash step passed syntax
  validation and four isolated exit and retry scenarios. Coverage counts remain
  35 DONE, 55 PARTIAL and 1 TODO.

## CN-181 — Expire recorded match-attempt logs after 90 days (2026-12-05)

- **BIO-805 / BIO-NFR-10:** Implements CN-169 item 25 for records with a finished
  attempt timestamp. Authorized log requests return `410 EXPIRED` at 90 days.
  The maintenance pass removes the recorded attempt's raw and structured logs
  and counts removals and failures. It anchors the worker directory traversal
  to the configured private root, refuses directory links and removes only
  regular files named by the launcher.
- This applies to official worker attempt logs. Replay files, match data and
  permanent audit records have their own lifecycle. Service, proxy, standalone
  and trial log retention still requires deployment policy and verification.
- Python 3.15.2 ran 849 backend unit cases with 50 expected integration skips.
  35 Django log and HTTP cases passed on disposable PostgreSQL 18.7. Tests
  cover the exact cutoff, active and recent logs, repeat maintenance, link
  refusals, preserved replay bytes and current authorization.

## CN-182 — Purge private worker replay copies at archive (2026-12-05)

- **BIO-606 / SRD-070:** The archive response reports success after the purge
  has swept the shared vault and native replay files in every worker attempt
  owned by the tournament's official bracket. The sweeper resolves ownership
  from the match store, checks the worker path at each component and limits
  removal to `.bc26` files inside match attempt directories. Logs and result
  history remain available under their existing policies.
- Maintenance retries a failed sweep and checks for worker copies restored
  independently of the vault. Archive continues to deny replay downloads
  while cleanup is pending. Deployed scheduling and backup handling retain
  their existing ownership.
- SRD-070 is DONE. Coverage is 36 DONE, 54 PARTIAL and 1 TODO.

## CN-183 — Registration deadline acceptance (2026-12-05)

- **BIO-507 / TC-06:** A local HTTP scenario covers a wrong invitation pair,
  expiry of unused codes, refusal of ordinary late edits, a confirmed Admin
  extension, successful claim of the original code and completed verification.
  The registration extension preserves the independent submission deadline.
  The final cutoff leaves a pending account inactive and includes its roster
  entry in the staff exclusion report.
- Python 3.15.2 passed 35 Django registration, deadline and roster tests on
  disposable PostgreSQL and 174 registration and tournament library cases.
  The acceptance run uses synthetic timestamps and a fixture verification
  sender. It exercises the existing policy from CN-154 and adds no new policy.
- BIO-507 is complete locally. SRD-034, SRD-036, SRD-040 and SRD-044 are DONE.
  Coverage is 40 DONE, 50 PARTIAL and 1 TODO. Provider delivery and target-host
  scheduling remain tracked separately.

## CN-184 — Request a new verification link (2026-12-05)

- **BIO-508 / DEC-13:** A pending roster-linked participant can ask for a fresh
  verification link using only their official email. Completion still requires
  the registration password and an open registration deadline. Password reset
  remains available to replace a forgotten password.
- The public receipt depends on the configured sender, and the temporary
  per-address and source limits are counted independently from reset requests.
  The existing operator command covers installations awaiting email delivery.
- All 64 focused Django HTTP cases passed on PostgreSQL 18.7, alongside the
  frontend build and four Chromium cases for registration, reset, accessibility
  and keyboard navigation. Coverage remains 40 DONE, 50 PARTIAL and 1 TODO.

## CN-185 — Verify tournament lifecycle on PostgreSQL (2026-12-05)

- **BIO-611 / TC-07 and TC-08:** The real HTTP tournament uses the eight
  PostgreSQL service adapters in one disposable migrated database. The worker
  and maintenance run as real subprocesses with the pinned Battlecode engine.
  Participants get deadline and result notices with email off. Results appear
  to signed-in members and assigned staff before maintenance completes the
  tournament. The run also checks replay refusal outside scope, archive purge,
  confirmation and reason requirements, and retained deletion audit.
- A deterministic tied-round case verifies repeat execution plays no games,
  the coin flip remains visible through archive, and the audit entry survives
  permanent deletion with the same ID and fields.
- All 75 focused Django cases and the native tournament passed on PostgreSQL
  18.7. SRD-026, SRD-028 and BIO-REQ-07, 08, 10 and 12 are DONE. Coverage is
  46 DONE, 44 PARTIAL and 1 TODO. Production delivery and recovery are tracked
  in BIO-607 and BIO-803.

## CN-186 — Verify concurrent Organizer role and assignment changes (2026-12-05)

- **BIO-410 / TC-07 AC-11:** Two independent Admin sessions race a role
  removal and a tournament assignment. The test waits for PostgreSQL to
  report that the second request is blocked on the first. Both ordering cases
  check the resulting role, assignment, revisions, audit and the Organizer's
  existing session after the role is restored.
- All 88 focused Django cases passed on PostgreSQL 18.7, covering role and
  route permissions, assignments, scoped logs and source, and worker recovery.
  Together with the all-store restore and redelivery rehearsals (CN-134/135),
  this completes local BIO-410. SRD-063 and BIO-REQ-11 are DONE. Coverage is
  48 DONE, 42 PARTIAL and 1 TODO.

## CN-187 — Keep keyboard focus visible in audit and navigation (2026-12-05)

- **BIO-708:** Long audit identifiers wrap inside the table. Keyboard focus
  brings the current detail control into view in global and tournament audit.
  When the console navigation resizes, it keeps a focused link in view.
- A disposable fixture reproduced the horizontal clipping and now verifies
  the focused event details at 1280 and 390 pixels. The TypeScript/Vite build
  and focused Chromium cases passed, including the full route keyboard walk,
  scoped audit views and the navigation resize regression.
- Coverage remains 48 DONE, 42 PARTIAL and 1 TODO. Formal accessibility
  acceptance remains open.

## CN-188 — Verify private Python bundles in a native tournament (2026-12-06)

- **BIO-506 / TC-02 and TC-07:** The full PostgreSQL tournament uploads both
  standalone Python and a flat bundle with the reviewed biohelpers 1.0.0
  release. The worker validates both formats, every official series uses the
  exact accepted submission versions, and the games complete without forfeits.
- A participant's history includes the rejected version. The captain and
  assigned Organizer download the verified bundle digest. The peer-team
  captain receives `404` for both the history and the direct download, and
  the Organizer receives `403` for an upload.
- All 56 focused Django cases and the mixed native tournament passed on
  PostgreSQL 18.7. On the same product code, 108 bundle, registry and flow
  integration cases passed without skips. SRD-004, SRD-005, SRD-056, SRD-058
  and BIO-REQ-14 are DONE. Coverage is 53 DONE, 37 PARTIAL and 1 TODO.

## CN-189 — Expire worker validation trial logs after 90 days (2026-12-06)

- **BIO-805 / BIO-NFR-10:** Service maintenance removes raw and structured
  launcher logs from worker validation trials once their last modification is
  90 days old. The scan is confined to regular files with launcher log names
  inside the configured private trial output tree. It reports separate trial
  removal and failure counts for the operator.
- The service test covers the exact cutoff, a newer file, trial artifacts,
  directory and file links, a failed cleanup followed by retry, and a repeated
  pass. Python 3.15.2 ran 850 backend cases with 50 expected integration skips.
  All 54 focused Django match-log and archive cases passed on PostgreSQL 18.7.
- Coverage remains 53 DONE, 37 PARTIAL and 1 TODO. Target-host service and
  proxy log retention are separate deployment work.

## CN-190 — Rehearse notification outage and recovery on PostgreSQL (2026-12-06)

- **BIO-607 / TC-08:** A fixture provider times out while the signed-in
  participants' dashboard copies remain readable. An opted-out recipient
  has no email queued. The opted-in delivery keeps its idempotency key, waits
  for backoff and settles on retry after the service opens a new connection.
- A separate permanent failure leaves the dashboard item available, retries
  a failed Admin alert and records one durable alert receipt.
- All 68 focused Django cases passed on PostgreSQL 18.7. The notification
  and service libraries passed 129 of 130 cases, with the native fixture
  left opt-in. SRD-060 and BIO-NFR-07 are DONE. Coverage is 55 DONE, 35
  PARTIAL and 1 TODO. The target-host provider and channel remain open.

## CN-191 — Notify tied teams of the qualification draw outcome (2026-12-06)

- **BIO-607 / SRD-061:** Each new qualification draw records a pending notice
  alongside its immutable outcome. Verified members of the tied teams get the
  outcome for their team, with normal email preferences. The API publishes
  promptly and maintenance retries incomplete delivery using the same keys.
- The PostgreSQL fixtures verify partial delivery, an engine catalogue outage,
  repeat requests, email opt-out, correct recipients and permanent deletion.
  All 49 focused Django tests and 303 library tests passed, with one opt-in
  library skip. The frontend build and focused Chromium draw passed.
- SRD-061 is DONE. Coverage is 56 DONE, 34 PARTIAL and 1 TODO. The general
  staff inbox and target-host providers remain open.

## CN-192 — Add a scoped staff notices inbox (2026-12-06)

- **BIO-607 / BIO-REQ-16 / BIO-REQ-23:** Admins have a paged inbox for
  committed dispute filings. Organizers see filings under their active
  assignments and decisions for tournaments they created and still manage.
  The read-only inbox retains the scope of the existing dashboard notices
  and links to the original case and tournament screens.
- The real HTTP and PostgreSQL tests exercise interleaved dates, pagination,
  omitted private fields, assignment revocation and permanent deletion.
  The focused Django run passed 54 cases and the full web run passed 290
  with one native opt-in skip. The frontend build and focused Chromium
  checks passed. Coverage remains 56 DONE, 34 PARTIAL and 1 TODO. Provider
  integration and staff email behavior are separate from the read-only feed.

## CN-193 — Show traps on the private live board (2026-12-06)

- **BIO-710 / BIO-REQ-20:** The engine transport records current rat and
  cat traps in private numeric snapshots. Placement, removal and triggering
  are tracked per owner, including two traps on the same tile. React draws
  separate shapes and the keyboard tile inspector lists type and team.
- Both pinned Java transport tests passed with integration enabled. The
  Python run passed 800 cases with 51 native opt-in skips. The frontend
  build and four focused Django and four Chromium cases passed. Coverage
  remains 56 DONE, 34 PARTIAL and 1 TODO. Remaining overlays, animations and
  production load evidence remain open.

## CN-194 — Store tournament audit in append-only PostgreSQL rows (2026-12-06)

- **BIO-407 / SRD-062 / BIO-NFR-06:** Migration 0016 moves existing tournament
  audit entries into a protected table in their original order. The
  tournament store appends future events in the same transaction as the
  lifecycle change. The audit API keeps the original projections and IDs.
- All 53 focused Django cases passed and the backend suite passed 800 cases
  with 51 opt-in skips. A disposable migration rehearsal verified forward
  upgrade, new events, database dump/restore and reverse migration. Coverage
  remains 56 DONE, 34 PARTIAL and 1 TODO. Other library histories and
  target-host recovery remain open.

## CN-195 — Protect registration, submission and notification audit (2026-12-06)

- **BIO-407 / SRD-062 / BIO-NFR-06:** Migration 0017 moves these three audit
  lists into protected tables while preserving IDs and payloads. Each
  adapter writes history in the domain transaction. Readiness checks the
  new tables and their history triggers.
- All 44 focused Django cases and 605 PostgreSQL library cases passed,
  with 25 opt-in library skips. The native tournament passed. Forward
  and reverse migration preserved legacy escaped JSON and all events,
  including those added after upgrade. Coverage stays at 56 DONE,
  34 PARTIAL and 1 TODO. Series and incident history remain open.

## CN-196 — Preserve official series history after purge (2026-12-06)

- **BIO-407 / SRD-062 / BIO-NFR-06:** Migration 0018 keeps ordered series
  events in protected PostgreSQL rows. The match adapter appends events in
  the series transaction. Current scope and audit IDs use the
  existing projections.
- All 91 focused Django cases passed. A disposable upgrade, append and
  rollback preserved original and new events. Rollback after operational
  purge was refused with both historical rows intact. Coverage stays at
  56 DONE, 34 PARTIAL and 1 TODO. Incident history and target-host recovery
  remain open.

## CN-197 — Protect worker incident openings and resolutions (2026-12-06)

- **BIO-407 / SRD-062 / BIO-NFR-06:** PostgreSQL records worker incident
  openings and resolutions in a protected audit table. Scoped Admin reads
  retain the current event IDs and exclude worker and alert diagnostics.
- All 56 focused Django cases passed. The disposable migration rehearsal
  preserved legacy actions and rejected a rollback that would discard them.
  Coverage stays at 56 DONE, 34 PARTIAL and 1 TODO. Submission file incidents
  and target-host recovery remain open.

## CN-198 — Protect submission-file damage audit (2026-12-06)

- **BIO-407 / SRD-062 / BIO-NFR-06:** Admin audit keeps submission-file damage
  in protected PostgreSQL rows with the original IDs and scope when known.
  New audit entries commit with the incident. Scoped Admin reads omit raw
  diagnostics and work after source purge.
- All 94 focused Django cases passed. The migration rehearsal retained older
  records and refused a rollback that would remove them. BIO-407 is locally
  implemented and SRD-062 is DONE. Coverage is 57 DONE, 33 PARTIAL and 1 TODO.
  Target-host backups and recovery remain open.

## CN-199 — Confirm account recovery from pending signup (2026-12-06)

- **BIO-702 / FLOW-03:** Password recovery now tells a participant when the
  reset also verified the email used for their pending registration. The
  success screen directs them to sign in and open the tournament dashboard.
- All 38 focused Django cases passed. Chromium verified real signup,
  refusal of sign-in while pending, the operator reset link, verification,
  invalidation of the old verification link and dashboard access. The
  frontend build passed. BIO-702 is implemented locally. Coverage remains
  57 DONE, 33 PARTIAL and 1 TODO. Real email delivery remains BIO-405 work.

## CN-200 — Play a native replay in the private web console (2026-12-06)

- **BIO-705 / FLOW-06:** The browser decodes numeric boards from a completed
  Battlecode 1.2.6 replay. The player supports play, pause, step, exact round
  selection and keyboard-readable board snapshots. The existing scoped
  download stays available. The player stops when scope changes or the
  tournament is archived.
- All 73 focused Django cases, both native transport tests and the focused
  Chromium scenarios passed. A real 1,310-round replay matched the final
  engine robot positions and team counters after forward and backward seek.
  The build passed. BIO-705 is implemented locally. Coverage remains
  57 DONE, 33 PARTIAL and 1 TODO.

## CN-201 — Apply the approved service journal retention (2026-12-06)

- **BIO-805 / BIO-NFR-10:** The reviewable systemd service templates send
  output to a dedicated persistent journal. The drop-in rotates daily and
  applies the 90-day retention window from CN-169. The runbook covers
  installing and checking this configuration.
- All 27 service integration cases passed with the native engine enabled.
  Systemd verified temporary copies of all five units and read the correct
  drop-in. Vacuuming a disposable journal removed a 100-day file and kept a
  10-day file. BIO-805 is implemented locally. Coverage remains 57 DONE,
  33 PARTIAL and 1 TODO. Target-host adoption, proxy logs and provider
  drills remain open.

## CN-202 — Pin the Gradle bootstrap for clean worker environments (2026-12-06)

- **BIO-804 / SRD-002 / BIO-NFR-03:** The Gradle 8.10 wrapper JAR and
  launch scripts were regenerated using Gradle 8.10. The wrapper verifies
  the published SHA-256 before extracting a newly downloaded distribution.
- The generated JAR matched the published wrapper checksum. A clean
  cache downloaded and started Gradle 8.10. A separate disposable cache
  rejected a mismatched local ZIP. Both native live transport tests passed.
  Coverage stays at 57 DONE, 33 PARTIAL and 1 TODO. The worker image and
  production deployment remain open.

## CN-203 — Build a pinned local worker VM (2026-12-06)

- **BIO-804 / BIO-409 / SRD-002 / SRD-006 / SRD-007 / BIO-NFR-03:** The
  QEMU builder verifies the Ubuntu base and uses a fixed archive snapshot.
  It packages the locked Python runtime and dependencies, JDK and Gradle
  into a standalone local image with its source revision and SHA-256.
- The sealed image keeps the Java engine in a separate private provisioning
  step. The worker rehearsal and hosted smoke use the same Gradle resolution
  task. The existing preflight verifies the resolved release digest and
  starts the original per-team sandbox.
- The builder rejected an invalid base digest. The standalone image from
  source commit `2d26155343ab59ce61f1adc58265d4bc92d80ed0` had SHA-256
  `ed3533b09eff2cd12a7fa89b8a5485d70877d358481a42f8e17a71712501e169`
  and booted a disposable overlay with Ubuntu 26.04.1, CPython 3.15.2,
  JDK 21.0.13.1, Gradle 8.10, bubblewrap 0.11.1 and psycopg 3.3.9.
  All 27 service cases passed inside the overlay with the native engine.
  Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. Target-host adoption,
  deployment and independent review remain open.

## CN-204 — Keep keyboard focus while inbox controls update (2026-12-06)

- **BIO-708 / BIO-NFR-12:** The participant inbox keeps its paging and
  refresh controls through a request. Its status region announces the
  new page range. The email preference and staff inbox paging also
  retain keyboard focus through their updates. The focused paging control
  scrolls into view when the list changes height.
- The 57-case Chromium suite passed with the focus retention changes.
  The final focused cases also verify that the paging controls stay in
  the viewport and that Enter refreshes the participant inbox. The
  frontend build passed. Coverage remains 57 DONE, 33 PARTIAL and
  1 TODO. Manual accessibility review remains open.

## CN-205 — Complete the local scripted role walkthrough (2026-12-06)

- **BIO-708 / BIO-NFR-12:** The test plan maps FLOW-01 through FLOW-08
  to the developer, Participant, Organizer and Admin scenarios. Product
  and flow guidance reflect Python bundle uploads, private viewing,
  invitation issuance and the recorded retry rules.
- New deadline, registration exclusion, qualification and advancement
  notices use simpler wording. Deadline notices retain both times in UTC
  and the tournament identifier in the message.
- All 103 notification cases, both focused Chromium cases and the native
  HTTP tournament on CPython 3.15.2 and PostgreSQL 18.7 passed. Orca 50.3
  spoke selected controls, errors and replay updates in Chromium
  159.0.8154.6. BIO-708 is implemented locally. Coverage remains 57 DONE,
  33 PARTIAL and 1 TODO. Formal accessibility acceptance remains open.

## CN-206 — Recheck live match access when the tab returns (2026-12-06)

- **BIO-710 / BIO-REQ-20:** The match room drops the current private
  canvas, text snapshot and match links when the browser hides the tab.
  It cancels the current poll and makes a new scoped request on return.
- Chromium reproduced the old board remaining present while hidden.
  Three focused live-view cases and the frontend build passed after the
  change. The regression checks cancellation, no hidden polling, denied
  access on return and authorized recovery. Coverage remains 57 DONE,
  33 PARTIAL and 1 TODO.

## CN-207 — Show robot facing on private boards (2026-12-06)

- **BIO-710 / BIO-REQ-20:** Live and replay canvases use the Battlecode
  1.2.6 facing values to draw direction ticks. The text snapshot names
  each robot's direction in the table and tile inspector.
- A probe of the locked Java release verified all eight directions and
  the center value. Both focused Chromium cases, both native transport
  cases and the frontend build passed. Coverage remains 57 DONE,
  33 PARTIAL and 1 TODO.

## CN-208 — Animate single-tile moves on the live board (2026-12-06)

- **BIO-710 / BIO-REQ-20:** The private live canvas draws intermediate
  positions for a robot moving one tile between consecutive rounds.
  Reduced motion and gaps between frames show each position immediately.
  The keyboard-readable snapshot and replays use exact engine frames.
- The frontend build passed. The Chromium motion regression covers an
  intermediate position, reduced motion and a gap between engine rounds.
  BIO-710 is implemented locally. Production reconnect and load testing
  remain open. Coverage remains 57 DONE, 33 PARTIAL and 1 TODO.

## CN-209 — Expire private backups after 30 days (2026-12-06)

- **BIO-803 / BIO-NFR-09 / BIO-REQ-18:** The local retention command applies
  the CN-169 window to the paired PostgreSQL dump and private service
  archive. It coordinates with capture and restore and resumes an
  interrupted removal.
- The disposable PostgreSQL 18.7 rehearsal expired a 31-day copy, verified
  the remaining backup and restored eight configured stores, the private
  fixtures and the incident audit guard. Reapplying a newer account
  deletion anonymized the restored account and recorded its audit.
- BIO-803 is implemented locally. Scheduling and recovery measurements
  on the target host remain open. Coverage remains 57 DONE, 33 PARTIAL and
  1 TODO.

## CN-210 — Notify the filing team about dispute status changes (2026-12-06)

- **BIO-612 / BIO-REQ-23 / BIO-REQ-16:** A staff status change records
  a pending notice in the dispute transaction. The existing participant
  inbox and email outbox publish a generic update for current verified
  members of the filing team, respecting their email preference.
- The operator can retry publication after an outage. A stable event key
  deduplicates notices if acknowledgement fails. Case details stay in the
  authenticated dispute view.
- The 42-case Django feature suite, 103 notification tests, two focused
  Chromium cases and the native PostgreSQL tournament passed. BIO-612 is
  implemented locally. Production email delivery remains open. Coverage
  remains 57 DONE, 33 PARTIAL and 1 TODO.

## CN-211 — Rehearse abrupt native worker loss and restart (2026-12-07)

- **BIO-802 / BIO-NFR-11:** The opt-in test exercises the configured worker
  in a transient local systemd service. It kills the fixture worker during
  an unfinished native game, verifies engine and port cleanup, and checks
  the automatic restart against the two PostgreSQL leases.
- After the simulated lease expiries the worker records `worker_lost` as
  a platform failure, retries the pinned map and bots, and settles the round.
  Redelivery preserves the official result and one match notice per team.
- Both the new native rehearsal and the existing PostgreSQL recovery
  regression passed locally. Capacity and outage measurements on the target
  host remain open. Coverage remains 57 DONE, 33 PARTIAL and 1 TODO.

## CN-212 — Page through all Organizer assignments (2026-12-07)

- **BIO-404 / BIO-REQ-11:** The Admin assignment screen follows
  `next_offset` for both the Organizer directory and current assignments.
  Its table shows 50 grants per page. It requires a consistent access
  revision across the loaded assignment pages before showing action forms.
- Chromium reproduced the previous 200-record ceiling and now verifies
  refresh after a mixed revision and a real grant and revocation beyond
  the first API page. Three focused browser cases and the frontend build
  passed. Coverage remains 57 DONE, 33 PARTIAL and 1 TODO.

## CN-213 — Archived analytics CSV acceptance (2026-12-07)

- **BIO-711 / BIO-REQ-22:** No product code changed. Disposable PostgreSQL
  tests now pin the exact team CSV (header, rows, rates, `text/csv`,
  attachment name and `private, no-store`) before and after a confirmed archive.
  The archived bytes are identical for the assigned Organizer, a team
  member and an Admin, official history is unchanged, and the JSON analytics
  keep their recorded totals. A revoked Organizer assignment, an
  anonymous request and a deleted tournament still receive no export.
- A second case feeds every spreadsheet-formula prefix (`=`, `+`, `-`, `@`,
  tab and carriage return) plus a quoted multi-line name through the endpoint
  and checks the escaping and CSV quoting.
- The Chromium archive case now downloads the tied fixture's CSV before and
  after archive and compares it and the analytics JSON, including the
  recorded coin flip. The CSV is still the team table only; version, map,
  round and latency figures stay in the JSON and React view.
- The two new Django cases, the archive module and the focused Chromium case
  passed on CPython 3.15.2 and PostgreSQL 18.7. The frontend build passed.
  Coverage remains 57 DONE, 33 PARTIAL and 1 TODO. Owner acceptance of the
  analytics scope and production data and load evidence remain open.

## CN-214 — The match lease is renewed during the game (2026-12-08)

- **BIO-306 / BIO-802:** an attempt's lease was 2400 seconds and never renewed,
  so after a worker died its replacement waited up to 40 minutes before it
  could replay the game, however soon systemd restarted the worker.
- The lease is now 120 seconds, the same as the queue's, and a helper thread
  renews it every 40 seconds while the run function runs.
- **D1:** renewals end 2400 seconds after the claim, or after the game starts
  once the host is free. A live but stuck worker is replaced as before.
- **D2:** a worker that cannot reach the match store for a whole lease can now
  be taken over after two minutes instead of forty. Its late answer is dropped,
  but the game is played twice; the first recorded result stays the only one.
- The native supervision rehearsal no longer edits lease deadlines. On the
  development host it recovered 146 seconds after the kill. The 861 library
  tests, the PostgreSQL library suite and the match store cases passed.
  Target-host recovery remains unmeasured. Coverage is unchanged.

## CN-215 — Remove sign-ups that can no longer be verified (2026-12-08)

- **BIO-405 / BIO-NFR-10:** `expire_pending_accounts` anonymises a participant
  account that was never verified, as account deletion does, and records
  `pending_account_expired`. It closes the abandoned-account gap of CN-141.
- **D1 (default, reversible before it runs):** an account qualifies only when its
  last verification request is older than the 48-hour link lifetime and none of
  its claimed tournaments is still before its draw. Confirming an email requires
  an open tournament and a running one never reopens, so no such account could
  have been activated.
- **D2:** the official roster entry is not changed. It is the tournament's
  record, and its retention is the same as for a member who never signed up.
- **D3:** the command is run by an operator; no timer schedules it until the
  owner has reviewed D1.
- Five Django cases cover a still-registering claim, a recent link, a dry run,
  anonymisation, two tournaments, a later sign-up and verified accounts.
  Coverage is unchanged.

## CN-216 — Keep provider error text out of stored records (2026-12-08)

- **BIO-206 / BIO-NFR-10:** CN-177 kept only the exception type for new email
  failures. A failed Admin alert still stored the channel's whole message with
  the match, queue, replay and tournament incidents, and email records written
  before CN-177 could hold provider text.
- Alert failures now store the exception type. The next alert pass and the next
  email pass reduce older values to their type, or to `redacted` when there is
  none. The three fixed email diagnostics are unchanged.
- Incident openings, resolutions and the append-only history are not touched.
  Handler and engine diagnostics that we write ourselves are kept for the Admin.
- The library suite (863 tests) passed. Deployed logging and private worker
  artifacts remain open for BIO-NFR-10. Coverage is unchanged.

## CN-217 — Sweep every readable response for private data (2026-12-08)

- **BIO-410 / BIO-801 / SRD-064:** `tests_privacy.py` reads each GET route of
  the permission matrix as an anonymous visitor, an unrelated account, another
  Organizer, both captains, the assigned Organizer and an Admin, for both teams'
  records. It searches bodies and headers for password hashes, invitation code
  digests, host paths, official emails, bot source, dispute text and inbox
  notices outside the account's scope.
- A new route must be classified in the matrix, so it is swept as well. The
  owners of those values are checked to receive them, and a planted value made
  the sweep fail on every route that carries it.
- No leak was found and no product code changed. The fixture has no stored
  replay or attempt log, so those streams stay covered by their own suites.
  This is not the independent review. Coverage is unchanged.

## CN-218 — Say what changed between board snapshots (2026-12-08)

- **BIO-710 / BIO-NFR-12 / BIO-REQ-20:** the text view of the live and replay
  boards showed one moment. **Update snapshot** now also lists, in sentences,
  what differs from the snapshot read before it.
- **D1:** the account is on demand and compares the two snapshots the reader
  chose. Announcing every live round would flood a screen reader.
- Order: team totals, robots that left, robots that arrived, changed robots
  with rat kings first, traps and tiles. The list stops at 60 entries and says
  how many were left out.
- The frontend build and five board browser cases passed. A round-by-round
  event account and formal accessibility acceptance remain open. Coverage is
  unchanged.

## CN-219 — Signed-in password change (2026-12-08)

- **BIO-405 / BIO-REQ-11:** no account could change a password it knew.
  Participants had the emailed reset (CN-172) and staff had only the operator.
  `POST /api/v1/me/password/` and a **Change password** panel close this.
- **D1:** the current password is required and wrong guesses share the sign-in
  limit. The new password passes the same validators as registration.
- **D2:** the request's session stays signed in; every other session and any
  unused account link of the account stops working.
- **D3:** **Account settings** is now open to Organizers and Admins and shows
  them the password panel only. Email preference and deletion stay with
  participants, and recovery of a forgotten staff password stays with the
  operator (CN-154 item 11).
- Recovery, permission and privacy cases, the frontend build and all 61 browser
  tests passed locally. Coverage is unchanged.

## CN-220 — The public headline reflows without the web fonts (2026-12-08)

- **BIO-708 / BIO-NFR-12:** with Google Fonts slow or blocked, the fallback face
  made the landing and sign-in headline wider than a 320 or 390 pixel screen,
  and the hidden overflow clipped the whole hero with widened text spacing. The
  automated check failed only when it ran before the fonts arrived.
- The hero columns may now shrink, the headline wraps if a word cannot fit, and
  below 420 pixels it is sized to the screen width. The checks wait for fonts,
  and a new case scans the public screens with the font hosts blocked.
- The new case reproduced the clipping before the change and passes after it.
  Formal accessibility acceptance remains open. Coverage is unchanged.

## CN-221 — Suspend and reactivate accounts (2026-12-08)

- **BIO-406 / BIO-REQ-15:** the data model and account list had a `suspended`
  status that nothing could set (not built in CN-157/161). Admins now suspend
  and reactivate accounts through `PUT /api/v1/users/{id}/status/` and
  **Accounts and roles**.
- **D1:** suspension changes access only. Role, Organizer assignments, roster
  entries, submissions and history stay, so reactivation restores them. A
  suspended participant's team keeps competing.
- **D2:** the account's stored sessions are deleted, so an old cookie does not
  work again after reactivation.
- **D3:** an Admin cannot suspend their own account or the last active Admin,
  and unverified, deleted and deletion-pending accounts are refused. The change
  takes the role lock, a revision, a reason and a confirmation, and is audited.
- Role, permission, privacy and audit cases, the frontend build and the browser
  suite passed. Coverage is unchanged.

## CN-222 — Resolve a tournament block when it clears (2026-12-08)

- **BIO-607 / BIO-REQ-09:** the scheduler opened `tournament_blocked` and never
  resolved it. Because it also suppressed a new incident while one was open,
  every later block of that tournament, for any reason, raised no alert, and
  Operations kept listing the old one.
- A tick now resolves the incident, as `scheduler`, once it no longer finds the
  tournament blocked. A different reason closes the open incident and opens a
  new one, as the scheduler's own description already promised. Numbers in the
  message do not count as a new reason.
- Found by reading the code. Incidents already open are resolved by the next
  tick if their tournament is no longer blocked.
- The 865 library tests and the PostgreSQL library suite passed. Replay and
  submission file incidents still have no way to be closed by staff. Coverage
  is unchanged.

## CN-223 (2026-12-08): An Admin can close incidents that nothing else resolves

- **BIO-607 / BIO-REQ-09 / BIO-REQ-15:** replay incidents, and incidents for
  dead jobs whose work can no longer run, had no way to be resolved. They
  stayed in Operations and in the open incident counts for good.
- `POST /api/v1/admin/operations/incidents/{id}/close/` and **Close incident**
  record the Admin, time and reason. Closing changes no match, job or replay.
- Not closable: a failed purge (its retry resolves it), a job that can still
  be revived (revival needs the incident) and match incidents (resume and the
  scheduler resolve them).
- The Admin audit feed now shows the reason for replay resolutions too.
- The 865 library tests, 62 focused web tests, 64 browser tests and the
  frontend build passed. Submission file incidents are still audit records
  only. Coverage is unchanged.

## CN-224 (2026-12-08): Damaged submission files reach the Admin

- **BIO-409 / BIO-REQ-09:** a missing or changed submission file recorded a
  "staff incident" that no process alerted, Operations did not list and no
  count included. Each repeated read added another copy.
- These incidents are now delivered by the alerts process, counted, listed in
  Operations and closable with a reason. The alert carries identifiers only,
  now including `submission_id`.
- One incident stays open per version. A damaged read after closing opens a
  new one. Records written earlier gain the missing fields and are alerted on
  the next pass.
- The 866 library tests, the PostgreSQL library suite, 85 focused web tests
  and the frontend build passed. Coverage is unchanged.

## CN-225 (2026-12-08): Match attempts record the engine version

- **BIO-306 / SRD-012 / BIO-NFR-04:** an attempt kept its Python version but
  not the engine version. That was only in the structured log, which expires
  after 90 days, and indirectly in the tournament's map pool.
- The launcher now reports `engine_version` and the match record keeps it with
  each attempt. Attempts recorded earlier do not gain it.
- The 867 library tests and a real-engine match through the bracket passed.
  Coverage statuses are unchanged: the engine seed is still always null.

## CN-226 (2026-12-08): Local single-host match capacity is measured

- **BIO-802 / BIO-NFR-11:** the measurement command (CN-087) now reports
  completed matches per hour and that one host plays one match at a time,
  because the engine port is fixed.
- Local sample: 30 of 30 sandboxed control matches completed, at medians of
  4.5 to 5.6 s on DefaultSmall and 9.2 to 10.5 s on DefaultLarge. The table is
  in the match runner README. It is not a target-host capacity figure.
- BIO-NFR-11 moves from TODO to PARTIAL: 57 DONE, 34 PARTIAL, 0 TODO. Target
  measurements, representative bots, queue overhead and running matches on
  several hosts remain open.
- The 868 library tests passed.

## CN-227 (2026-12-08): Status documents match the recorded decisions

- **BIO-805:** the coverage table and project memory still listed choices that
  CN-154 and CN-169 had settled: the retry cap, the SR-07 default, the seed
  retry waiver, locked roster entries, team size and names, bot file retention,
  upload caps and activation.
- The coverage file's derived backlog still listed house bots, a replay player
  and upload endpoints as unbuilt. It is replaced by the current open items.
- Documentation only. No requirement status, code or decision changed.

## CN-228 (2026-12-08): A tournament overview has its own address

- **BIO-703 / BIO-REQ-17:** the app flow lists `/participant/tournaments/{id}`,
  but the console had no such route. The dashboard showed the overview only for
  whichever tournament was selected.
- The address now shows that tournament's status, deadlines and notices, or
  says it is unavailable. Choosing another tournament returns to the dashboard.
- The build and the 65 browser tests passed in two full runs. One earlier run
  failed once in the keyboard walk of the Admin account settings page at phone
  width, a page this change does not touch. Repeating that walk and delaying
  the tournament list did not reproduce it.

## CN-229 (2026-12-08): Security audit and hardening

- **BIO-EPIC-08:** a source audit of the whole repository found 22 issues. Detail,
  evidence and status are in `docs/security/`; the production verdict is NO-GO
  until the deployment controls and manual actions there are done.
- Fixed: bots could read the worker's environment, exhaust host memory, have a
  lost match awarded to themselves or voided, and fill logs without limit. Smaller
  fixes cover sign-in limits, request size, upload and dispute limits, proxy
  addresses and HTTPS defaults.
- Open: SEC-022 (two narrower ways to force a replay) and the Low and
  Informational findings.

For owner review, because behaviour changes:

- Bots can no longer start processes, open network sockets, map shared memory,
  write under `/dev` or resize socket buffers. Threads work.
- After 8 MiB of output per team per match, further output is dropped and the bot
  keeps playing. Traceback lines in match logs start with `  | `.
- A runner's exit status and records can no longer turn its team's failure into a
  platform failure. This includes engine memory growth while no unit is active,
  which now forfeits that team (D-06).
- A runner that leaves after the game has ended is not charged.
- 20 uploads per team and 20 dispute actions per user in 15 minutes.
- Outside debug mode the API redirects to HTTPS and refuses signing keys under 32
  characters. A TLS proxy must be listed in `BIO_WEB_TRUSTED_PROXIES`.
- Rounds are queued ahead of upload checks.

The numbers are interim. No dependency or database migration changed, and no
requirement status changed.

## CN-230 (2026-12-08): Staff authenticator codes and the open audit findings

- **BIO-406:** Admin and Organizer accounts sign in with a password and an
  authenticator code (RFC 6238), with ten backup codes. The owner approved this on
  2026-12-08. Required outside debug; participants are unaffected. Staff sessions
  end after 12 hours.
- The owner asked for the remaining findings to be fixed: account email is sent
  after the response, a browser that has signed in before has its own attempt
  limit, the readiness answer is reused for five seconds, an account deletion
  request needs the password, Python dependencies are hash-checked, fonts are
  served by the site, and the team key refusal no longer names another tournament.
- Each team now has a total thinking time per match (`team_thinking_seconds`,
  interim 600). Going over is a limit breach: that team loses.

For owner review:

- The 600-second budget is a competition rule and is not benchmarked.
- A new database migration (`0022_second_factor`) must be applied.
- The deletion request body is now `{"confirm": true, "password": "..."}`.
- Still open: SEC-016, SEC-019, the engine-crash part of SEC-022 (kept by
  CN-154), and the firewall for SEC-004. The verdict stays NO-GO.

## CN-231 (2026-12-08): Registration form import and one-step registration

- **BIO-501 / BIO-502 (owner request and decisions, 2026-12-08):** staff upload the
  response sheet of the registration Google Form (`.xlsx` or `.csv`), check the
  columns and the preview, then add the people and get one invitation code each.
  The app returns an invitation sheet (name, email, team, code, tournament ID,
  registration link) for the organizer to send by mail merge.
- The form has one response per team: team name, then each member's name and
  email, captain first. A later upload only adds people; nobody is changed or
  removed. A response with a problem is left out whole, with its row number.
- Only an Admin can make new codes for people who have not registered, which is
  the remedy for a lost sheet (SRD-043).
- Names are read for the invitation sheet and are not stored.
- **Behaviour change:** the invitation code now proves the email address, so a
  registration is active at once with no verification message (owner decision: no
  email service is available). This satisfies "verified" in SRD-039/044 by the
  code instead of a link. Set `BIO_WEB_EMAIL_VERIFICATION=1` to require the link
  again once an email sender is configured.

Risk to accept: anyone who holds a code and knows its address can register that
participant. This includes staff who download the sheet and anyone a code is
forwarded to. Send each code only to its address and delete the sheet after
sending. An Admin can revoke a code before it is used. If somebody else used it,
a password reset delivered to the official address returns the account to its
owner and ends every session on it.

Limits (interim): 1 MiB file, 5,000 rows, 100 columns, 10 members per team. No
dependency or database migration changed.

## CN-232 (2026-12-08): Security and SEO phase planned

- **BIO-EPIC-08 / BIO-EPIC-07:** the owner asked for a second complete security
  audit, security features, hardened endpoints, an ignored environment file and
  a semantic, search-friendly website. The plan is in
  `SECURITY_AND_SEO_PLAN.md` as BIO-809 to BIO-812 and BIO-712 to BIO-713.
- **Owner decisions:** keep normal HTTP methods instead of sending every request
  as POST, and keep sensitive data out of URLs; run the deeper audit with
  independent verification; let search engines index public pages only.

Planning only: no behaviour or requirement status changed.

## CN-233 (2026-12-08): CI/CD pipeline and merging into `dev`

- **BIO-813 / BIO-804 / BIO-811:** the owner asked for a complete CI/CD
  pipeline in which each task branch is merged into `dev`, and `main` changes
  only on their instruction.
- Every existing check now runs for `dev` as well as `main`. A secret scan, a
  dependency advisory check and a packaging step are new, and a pull request
  into `main` also runs the full engine integration suite and refuses the
  dev-only run scripts. See [CI/CD pipeline](CI_CD.md).
- The scans are small scripts in `backend/ci/` instead of third-party scanner
  binaries. They recognise fewer secret shapes than a dedicated scanner.
- The two RestrictedPython advisories of SEC-016 are accepted in CI until
  2027-03-08 so that new ones stand out. SEC-016 stays open.
- Delivery stops at a stored package. No deployment target has been chosen.

## CN-234 (2026-12-08): Semantic page structure

- **BIO-712 / BIO-NFR-12:** controls that only move between pages are links;
  the console sidebar is the page header instead of a complementary region;
  repeated items are lists, the analytics totals are a description list, tables
  have column and row headers and dates are `time` elements.
- A browser test checks the landmarks and the single top heading of every
  route. The landing and sign-in pages are pixel-identical to before at 1280
  and 390 pixels wide; other screens were checked by the automated suite only.
- One older browser test left the sign-in page before sign-in had finished and
  failed locally. It now waits for the dashboard.

No requirement status changed.

## CN-235 (2026-12-08): Search engine optimisation

- **BIO-713:** the build writes the landing page into `index.html`, so it reads
  without scripting, and an `app.html` shell marked `noindex` for every other
  address. Each page sets its own title, which names the kind of page and never
  a team, tournament or person. Only `/` may be indexed; unknown addresses are
  marked `noindex`.
- Adds a favicon drawn from the header mark, Open Graph and card tags,
  `robots.txt` blocking `/api/`, and `WebSite` structured data. With
  `BIO_SITE_URL` set, the build adds the canonical address and `sitemap.xml`.
- The illustration now reserves its space before the script draws it. With
  scripting, the landing page is pixel-identical to before at 1280 and 390
  pixels wide.
- **Not done:** a social preview image and event structured data need the
  owner's artwork, date and place. No Lighthouse run was made, because it
  means installing a third-party tool. Serving `app.html` for other addresses
  is a server rule that waits for hosting (BIO-804); until then those pages add
  `noindex` through the script.

No requirement status changed.

## CN-236 (2026-12-08): Rules for what addresses and responses may expose

- **BIO-812 / SRD-064:** `backend/webapp/tests_exposure.py` checks the seven
  rules of the security plan over every classified route: no sensitive data in
  paths or query strings, reads change nothing but their audit records, a
  foreign record answers like a missing one, no unlisted methods, no
  documentation or internal details, and a same-origin referrer policy.
- Two gaps were found and fixed. `OPTIONS` answered `200` with the name and
  description of the view on every route; it now answers `405`. The website set
  no referrer policy; `index.html` now carries one.
- The build also fails if it contains source maps.
- This was done ahead of BIO-810, which still waits for the second audit.

No requirement status changed.

## CN-237 (2026-12-09): Local environment file

- **BIO-811:** `.env.example` lists every setting the code reads, without secret
  values, and a test fails when one is missing. `manage.py`, the WSGI
  application and the service runner read an ignored `.env`.
- The loader fills only unset variables, accepts only `BIO_` names so a file
  cannot change `PATH` or similar, and refuses a file that other users can read,
  that another user owns, or that lies under `/usr`. Test runs read no `.env`.
- The hostile test bot now asserts that of the repository it sees only
  `backend`, so no file at the root is visible to bots.
- A fresh clone migrated and answered health and readiness from `.env` alone.
- The plan's CI scanning belongs to BIO-813, which is not yet pushed.

No requirement status changed.

## CN-238 (2026-12-09): Lighthouse run on the public page

- **BIO-713:** Lighthouse 13.7.0 with headless Chromium, on the built landing
  page served locally with a disposable API:

  | Category | Mobile | Desktop |
  |---|---:|---:|
  | SEO | 100 | 100 |
  | Accessibility | 100 | 100 |
  | Best practices | 100 | 100 |
  | Performance | 96 | 100 |

- The remaining performance suggestions are the single JavaScript file (about
  80 KiB unused on the landing page) and the render-blocking stylesheet. Not
  changed: both scores meet the aim of this task.
- The canonical address check does not apply while no domain is set, and a local
  run says nothing about the deployed server's speed or headers.
- Lighthouse's separate agent-browsing category asks for `llms.txt` and an agent
  directory file. Neither is part of this task.

No requirement status changed.

## CN-239 (2026-12-09): second security audit

- **BIO-809:** audit of `dev` at `ca03a8a` with the repository's audit method, standard profile, 40 agent calls
  as the owner approved. Result in `docs/security/SECOND_AUDIT.md`: one High, five Medium and five Low findings
  (SEC-023 to SEC-033) reproduced locally and verified by agents that did not find them, two leads that need
  validation (SEC-034, SEC-035), and the ASVS 5.0 level 2 checklist (103 pass, 51 fail, 76 not applicable,
  23 for the owner).
- The repository is public, so the page lists only identifiers, severity and area. The detailed report stays
  with the owner until BIO-810 fixes each item.
- Coverage is partial: eight units were deferred. OWASP ZAP was not run. See the page for the list.
- Decision: the budget is spent. Fixing the findings (BIO-810) follows, highest severity first.

No requirement status changed.

## CN-240 (2026-12-10): second security audit, extension

- **BIO-809 completed.** The owner approved 30 more agent calls ("use OWASP ZAP and all the things not done,
  complete them"); all 70 calls are used. The eight deferred units, two gaps named by the final critic, the
  OWASP API Security Top 10 (2023) and Top 10 (2025) checklists and the plan's injection test list were done.
  The sandbox gained a mode with the real Java engine. Result in `docs/security/SECOND_AUDIT.md`: two High (SEC-023 and
  SEC-035, now reproduced on the real engine), five Medium, ten Low and one informational finding, three leads.
- OWASP ZAP baseline (passive) against a disposable local stack: 0 failures; header warnings belong to the
  development servers and must be rechecked on the deployed site.
- The page still lists only identifiers, severity and area (public repository). The private report holds details.
- Coverage is now complete in the sense that no unit is deferred, but not clean: the last two units had no critic
  pass after them, SEC-043 has no verifier and SEC-040 to SEC-042 have no separate final-record check.
- Not done: browser checks, Excel (SEC-034), the deployed environment, active and authenticated ZAP scans.
- Decision: fixing (BIO-810) follows, SEC-023 and SEC-035 first.

No requirement status changed.

## CN-241 (2026-12-10): leftover branches merged into dev

- Owner asked to push all branches and merge everything into `dev` without conflicts. Six branches carried commits
  `dev` did not have; all are now merged, and every local branch is on `origin`.
- Three old stacked-PR branches (`BIO-205-failure-classification`, `BIO-206-structured-logs`,
  `BIO-EPIC-01-bot-execution-limits`): content was already in `dev`; merged for history only.
- `BIO-804-verify-browser-postgres-storage`: browser CI now also runs against PostgreSQL storage (a matrix in
  `web-tests.yml`). `BIO-606-sync-replay-files-before-index-commit`: replay files and folders are flushed before the
  index record is committed; one conflict in `replays.py` resolved by keeping both the worker-replay sweep and the
  directory sync; the new test and the 186 orchestrator tests pass.
- `BIO-EPIC-00-pr-44-54-reconciliation`: a local combination of PRs 44 to 54, all of which reached `dev` one by one.
  Merged with the `ours` strategy so `dev` keeps its content; its only unique commit (a dated record of local
  verification) is not carried over and stays readable on that branch.

No requirement status changed.

## CN-242 (2026-12-17): Multi-agent harness

- Owner request: run Claude Code, Antigravity and the local KVMem model (through OpenCode), and
  optionally Codex, together or one at a time on the open tickets of `JIRA_BREAKDOWN.md`, following
  the CI/CD pipeline of CN-233: a branch per ticket from `origin/dev`, a pull request into `dev`,
  automated checks, and a merge on GitHub after the Actions checks pass.
- Added `.harness/`: `orchestrator.py` with a SQLite (WAL) queue in `.harness/memory/state.db`,
  atomic claims (`BEGIN IMMEDIATE`), leases with stale-lease recovery, file-scope locks, a serialized
  migration lock, per-backend concurrency (one KVMem job at a time), worker loops, a serialized merge
  daemon, `autopilot`, a tmux launcher and a dry-run simulator. Role prompts and JSON schemas for
  planner, three coders, reviewer and blind live auditor; `verify.sh`, which mirrors CI on random
  ports; `tools/stack.sh` (disposable PostgreSQL, API and website); a browser probe for the auditor.
- Gates in code, not in agent claims: diffs outside the planned files, edits to status documents,
  workflows or `.harness/`, and skip/`TODO`/lint-disable shortcuts are rejected; reviewer findings
  whose quote is not in the diff are dropped; identical diffs, retries, audit cycles and cost trip
  breakers that hand the ticket to a person and let the queue continue.
- Status documents: agents never edit them. The merge daemon writes the changelog, handoff, change
  notice, project memory, coverage and Jira entries from the ticket's structured result on the
  ticket branch, one ticket at a time, and drops that commit when the ticket goes back to a coder,
  so change-notice numbers never collide.
- Also: `CLAUDE.md` and `.agent/rules/harness.md` link to `.harness/AGENTS.md` (root `AGENTS.md`
  stays ignored and is created by `init`); `opencode.json` points OpenCode at the KVMem server;
  `.worktreeinclude`; `frontend/tests/fixtures/runtime-sensor.ts` fails a browser test on page
  errors, console errors, HTTP 5xx and broken images (not yet used by the existing specs); the
  development website reads `BIO_WEB_API_URL` for its `/api` proxy (listed in `.env.example`).
- Decisions (reversible, recorded in `harness.yaml`): branches `feat/<TICKET_ID>` as the owner's
  request specified (the handoff rule asks for Jira notation; the key is kept); squash merges with
  the repository's "`BIO-NNN Title`" subjects; open rows that need the owner, a provider, a reviewer
  or people's work start as `BLOCKED_NEEDS_HUMAN`. `opencode.json` leaves `handoff.md` out of the
  instructions: it is about 80k tokens, most of the local model's context.
- Verified: 19 harness tests; the concurrency self-test (six worker processes and the merge daemon,
  about 390 claims over 82 tickets, no double claim, no overlapping lock, no SQLite error, KVMem at
  most one job); two end-to-end runs in a throwaway clone with a local bare `origin`, fake agent and
  `gh` CLIs: one ticket went from plan to a squash merge on `dev` with all six status documents; the
  second survived a grounded review finding, a red CI run with its log fed back, and `dev` moving
  mid-flight (rebase and re-verify). `verify.sh --stage web,build,e2e` (Brave as the browser): web
  375 (1 skipped), PostgreSQL library suite 669 (26 skipped), build, 70 browser tests, exit 0; the
  auditor's browser probe ran against a live `stack.sh` stack. Stages that need the engine did not
  run here (no JDK on this machine); `static` fails on new public Django 6.1.3 advisories that
  predate this change.
- Open: no ticket has been delivered by real agents; `agy` and `claude` are not installed on this
  machine and the KVMem server was down; the blind audit is enforced by prompt and working
  directory, not by a sandbox; branch protection on `dev` (owner).

## CN-243 (2026-12-17): Django 6.1.4

- Why: the scheduled and pull-request advisory scan (`python3 -m backend.ci.advisories`) failed on
  `dev` after BIO-814 merged. osv.dev lists seven published advisories for the pinned Django 6.1.3:
  GHSA-2q44-jvmf-fqjp, GHSA-6v66-qxmf-99r3, GHSA-863v-qwvv-xg3r, GHSA-c7wh-8726-4mmj,
  GHSA-fh3p-824r-m74q, GHSA-hp5x-9rj6-742r and GHSA-q4vj-h54x-h77f. Each is fixed in 6.1.4 (also
  6.0.11 and 5.2.20). These are public upstream advisories, not findings about this project.
- Changed: `backend/webapp/requirements.lock.txt` pins `django==6.1.4` with the wheel and source
  hashes PyPI publishes; `backend/webapp/README.md` names the new version. No code, migration or
  setting changed; DRF 3.18.3 and psycopg 3.3.9 stay.
- Verified: `uv pip install --require-hashes` into a fresh web environment (Python 3.15.2) installed
  6.1.4; the advisory scan passes with the four accepted RestrictedPython advisories left (SEC-016,
  listed in `accepted_advisories.json`); `verify.sh --stage static,web,build`: Django check,
  migration check, TypeScript, secret scan, web 375 (1 skipped), PostgreSQL library suite 669
  (26 skipped), build. Browser tests with Brave: 69 of 70 pass; the canvas pixel test in
  `browser.spec.ts` fails under Brave, which adds noise to canvas reads (it failed the same way on
  6.1.3 earlier the same day); the GitHub run with Playwright's Chromium is the evidence for it.
- Not run: engine stages (no JDK on this machine); GitHub's engine smoke test and unit matrix cover
  them.

## CN-244 (2026-12-17): tournament approval browser test race

- Why: the PostgreSQL browser job on PR #256 timed out in `frontend/tests/browser.spec.ts` "Organizer
  creates, revises and opens an approved tournament", waiting for the Admin's "Pending tournament"
  list; a re-run of the same commit passed. After "Resubmit for approval" the test waited for
  "Revised fixture description.", which was already on screen after the save, so the Admin could
  refresh the queue before the resubmission was stored. The queue was then empty, showed no list,
  and the test waited until its 30 second limit.
- Changed: the test now waits for "The Admin is reviewing this version.", shown only once the
  tournament is pending approval, before the Admin refreshes. Test only; the product is unchanged.
- Verified: with Brave, 69 of 70 browser tests pass, this test included; the canvas pixel test
  fails under Brave's canvas noise as in CN-243. `verify.sh --stage static` passes, advisory scan
  included.
- Open: `z-accessibility.spec.ts` "every console route can be walked with the keyboard" failed once
  on `dev` CI (2026-12-10) and has passed since; no cause found yet.

## CN-245 (2026-12-29): agent harness removed

- Why: the owner asked for it. The harness of CN-242 had delivered no ticket: its local model ran
  into the time limit on every coding attempt that started.
- Removed: `.harness/`, `opencode.json`, `.worktreeinclude`, `.agent/rules/harness.md`, the unused
  `frontend/tests/fixtures/runtime-sensor.ts`, and the related ignore rules and documentation.
- Kept: `CLAUDE.md`, now an ordinary file with the project rules (it was a link into `.harness/`),
  and the optional `BIO_WEB_API_URL` setting of the development website.
- Replaces CN-242. No product code, migration or CI workflow changed.

## CN-246 (2026-12-29): match result integrity (SEC-023, SEC-035)

- Why: the two High findings of the second audit. Its private report is no longer available, so the
  faults were worked out again from the code and reproduced on the real engine; see
  `docs/security/SECOND_AUDIT.md`.
- Router (`backend/match_runner/sandbox.py`): one engine message allows one runner frame; an early
  frame ends the match as a `protocol_violation` by its sender. A runner is timed only while it owes
  an answer, which now includes a unit's start-up code and excludes the opponent's turn.
- Launcher (`launcher.py`): guard records are reduced to checked fields before they are used or
  stored. A runner that leaves before the engine ends the game loses, whichever robot the engine
  reports. When the engine stops first, nobody is charged.
- Behaviour changes for the owner to know: a bot that leaves during its opponent's turn now loses;
  before, the match was replayed. CN-153 D1 (approved in CN-154) stays: an engine exception never
  selects a loser. The `violation` in a result no longer carries a copy of the usage record.
- Tests: new `test_result_integrity.py` and six hostile bots. Two older router tests spoke before the
  engine did, which the protocol never does; they now follow it. The classification tests of the
  replaced rule were rewritten for the new one.

## CN-247 (2026-12-29): upload checks and the draw (SEC-024, SEC-025, SEC-037)

- Why: two Medium findings of the second audit and one lead, worked out again from the code; see
  `docs/security/SECOND_AUDIT.md`.
- Source check: new `backend/bot_validator/bounded.py` runs the validator in a child process (512 MiB, 10 CPU
  seconds, two at a time; interim numbers). The registry, bundles and the trial use it. The upload view runs it before
  the tournament lock, the registry before its own. Reading a stored bundle compares its digest and no longer checks its
  sources again. The validator reports at most 100 errors and 100 warnings.
- Upload limit: an upload that is not already stored is always counted, also when it is refused.
- Trial: when a game reaches the trial's time limit and the candidate used more than half of it, the bot is rejected
  (`T-SLOW`) and the second game is not played. Before, it was `inconclusive` and tried again.
- Draw: every undecided version newer than the active one holds the draw. `skip_stopped_checks` (API) and a checkbox on
  **Manage rounds** let staff draw without checks whose job is dead. The scheduler never does this by itself.
- For the owner to know: a bot inside the official 600 second budget can still fail the 120 second trial. It could not
  become active before either, but now its team is told. Excluding a team without a valid bot is the existing rule.
- No migration and no new setting.

## CN-248 (2026-12-29): form import and authenticator codes (SEC-027, SEC-028)

- Why: two Medium findings of the second audit, worked out again from the code; see `docs/security/SECOND_AUDIT.md`.
- Form import (`backend/registration/spreadsheet.py`): a response for a team that is already on the roster is left out
  unless its first email is that team's captain. If it adds people, the preview has a note to check with the captain. This
  changes CN-231: before, the first email of such a response was added as a member. The old test expected that and was
  changed.
- Sign-in: wrong authenticator codes also count towards one limit per account (10 in 15 minutes), whichever browser
  or address they come from. Somebody who knows a staff password can therefore block that account's sign-in for up to
  15 minutes at a time; before, they could keep guessing.
- Submission registry: a purge with bad arguments now raises `ValueError`; it named an exception that does not exist.
- No migration and no new setting.
