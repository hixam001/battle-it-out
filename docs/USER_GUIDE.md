# Battle It Out --- User Guide

**Version:** 1.1\
**Date:** 2026-11-26\
**Audience:** Participants and tournament Organizers. See the [Admin guide](ADMIN_GUIDE.md)
for administrative procedures.

## 1. Sign in and find your tournament

Open **Sign in** from the landing page. Participants who registered sign in with
their official email. Organizers use the account provided to them. The
dashboard opens after you sign in.

New participants select **Register with an invitation** and enter the
tournament ID, official email, invitation code and a new password. Your
Organizer sends you the code and the tournament ID. When you see **You're in.**,
sign in. Do not share your code: it registers your address. Ask your Organizer
for a roster correction.

If your event also asks for email verification, the receipt says **One step
left.** or **Check your email.** Open the verification link and enter the same
password. A link lasts 48 hours. Use **Request a new verification link** if you
need another one.

If you forget your password, select **Forgot your password?** on the sign-in
page and enter your official email. The reset link works once and lasts one
hour; until email delivery is configured, your Organizer delivers it. Setting a
new password signs out your other sessions, and also finishes a registration
still waiting for verification. Organizer and Admin accounts are recovered by
the operator.

To change a password you know, open **Account settings** and fill in **Change
password** with the current one and the new one twice. This works for
participants, Organizers and Admins. You stay signed in on this device; other
sessions end and unused reset links stop working (CN-219).

Choose your tournament from **Tournament**. You can see only the tournaments
where your registration or assignment grants access. **Dashboard** shows the
tournament status, registration and submission deadlines in your browser's
timezone, and recent personal notices. If the expected tournament is missing,
ask the Organizer to confirm your account and current roster or assignment.

## 2. Submit and validate a bot

1. Open **My team** to see your verified roster and bracket standing for the
   selected tournament. Open **Bot submissions** to view your team's versions.
   The upload form appears for your team captain while submissions are open.
2. Choose a UTF-8 `bot.py` or a flat Python ZIP with `bot.py` as its entry point.
   Define a top-level `turn()` function taking no arguments. Keep any other
   modules at the archive root and use flat imports. The interim ceiling is
   256 KiB expanded and 32 input files for a bundle.
3. For dependencies, use an exact version shown under **Curated dependencies**
   in a root `requirements.json`. The standard engine-derived import policy
   includes `battlecode26`, `random`, `math` and `enum`. The tournament runtime
   uses the approved dependency catalogue. See the [bot policy](BOT_POLICY.md)
   and [bundle contract](../backend/submission_bundle/README.md).
4. Select **Upload for validation** before the deadline. The worker checks the
   exact uploaded version. Select **Refresh submissions** to load the latest
   deadline and verdicts. Expand a version's validation status in
   **Submission history** for specific findings.
5. Your latest valid upload becomes active. A newer rejected or inconclusive
   upload leaves your earlier valid version active. A completed draw pins the
   versions used by tournament games. A trial game stops after two minutes; a bot
   that used most of that time itself is rejected as too slow.

Registered team members can read their team's submission history and download its
files. Assigned Organizers and Admins have audited source access. Ask the
Organizer for help with a permission error. Other teams' source stays private.

## 3. Follow games and request review

Replays are shared within a tournament until archive. Any text your bot passes
to `set_indicator_string` or `set_timeline_marker` is visible to whoever
downloads them. Your source, `log()` output and tracebacks are not in a replay.

- **Match room** shows recorded matches and private live numeric boards when
  board data is available. It marks delays and retries a stalled request.
  Team cards show live kings and rats, cheese reserve, transfers and cat damage.
  Open **Read board as text** to inspect a snapshot of the engine round,
  board dimensions, robot positions and facing directions. Cyan outlines
  mark cheese mines. Dark ticks show which way robots face. Enter a column
  and row and select **Inspect tile** to read its terrain and occupants.
  Use **Update snapshot** when ready for the latest board. It also lists what
  changed since your last snapshot: team totals, robots that arrived, left,
  moved or took damage, traps and tiles. It compares the two moments, so
  something that happened and was undone in between is not listed.
  The live canvas animates single-tile moves between consecutive engine
  rounds. If your device prefers reduced motion, it shows each position
  immediately. Replays show the exact selected frame.
  The room clears the board and match list if a request fails or you switch
  away from the tab. Returning checks your current access before showing
  live data again. Live access ends when the tournament is archived.
- **Analytics** reports completed matches, team performance, byes, tie-break
  outcomes, version data and platform failures. Authorized users can download
  the team CSV.
- **Match disputes** lets members of a participating team select a recorded
  match, describe what staff should review and follow comments. The queue shows
  50 disputes per page, newest first; **Older** and **Newer** move between
  pages. An assigned
  Organizer or Admin reviews and records a resolution. A resolved dispute
  preserves the recorded game result.
- **Dispute notices** on the Dashboard shows the latest staff review activity
  for your team's disputes. Select **Open match disputes** to read the full
  review in the same tournament. Staff status changes also appear in
  **Notifications**. Turn on email notifications to receive an email
  directing you to the signed-in dispute view.
- A bot crash, timeout or resource violation forfeits the game. A platform
  failure retries with the same map and pinned bot versions. A retry cap can
  pause the match. Automatic new engine seeds are an open execution requirement.
- Tournament games run sequentially after the Organizer starts the round in the
  existing operations workflow. Normal ties use one tie-break map. Final ties
  use three, followed by a recorded 50/50 coin flip if the tie persists.

Open **Bracket & results** to see round progression, byes and game win counts.
Expand **Maps and tie-break order** for the recorded main-game maps, the
normal tie-break map and the three final tie-break maps in order.
Open a match for its pinned versions, game order, tie-break maps and recorded
coin flip. Each played game shows the engine round and what decided it, such as
more points or the other team's rat kings destroyed. A game decided by the
engine's own coin flip counts as tied. From **Replay**, select **Open browser
replay**. You can play, pause, step through rounds or enter a round number.
**Read board as text** opens a snapshot and tile inspector. You can also
download the native `.bc26` file for the Battlecode client. Archive closes
playback and removes the download. Match history remains available.

From a selected game, open **Structured match log** to view the latest
available attempt or enter an earlier attempt number. Expand events to
read match metadata or your team's output. Assigned Organizers can see
both teams' output. Authorized viewers can still read retained logs after
archive.

If staff delete your team after the tournament is archived, you can still read
the bracket and results, but not that team's roster, bot files or logs.

## 4. Notifications and account lifecycle

Open **Notifications** to read personal notices, filter to unread, mark a notice
read or unread, or update your email preference. Select **View match result**
from a result notice on the dashboard or in the inbox to open the recorded
series and its last game. The link follows your current team access.
**Account settings** shows
the same email control. The inbox is available to linked participant accounts
and includes past notices. Dashboard notices stay
available when email is disabled. Email delivery depends on the event's provider
configuration.

**Account settings** also lets you request account deletion and cancel it before
it runs. The request waits while your team is competing. If you captain a team,
the next registered member takes over; if nobody can, the team is left without
a captain, and the page says so before the deletion runs.
Deletion removes your roster place and notices; match results stay.

## 5. For Organizers

Open **Manage tournaments** to see **Recent approval decisions** for
tournaments you created and still manage. Rejection notices include the
recorded reason and link to the tournament settings. Select **Refresh
decisions** after a new review.

Open **Manage tournaments** to list assigned tournaments or create a draft.
Set the registration and submission deadlines in your browser's timezone.
If a clock change skips your selected time, choose a time that exists in
that timezone before saving.
Submit the draft for Admin review. If it is rejected, open the tournament
to read the reason, save revised settings and resubmit. Use **Refresh
tournament** to pick up a decision or reload after an edit conflict. After
approval, select **Open registration** while the deadline is still open.

Open **Post announcement** for a published, unarchived tournament. Review
the selected tournament, enter a headline and a plain-text message, then
publish to its verified roster. The dashboard and queued-email counts
appear after publication.

From an assigned tournament, open **Manage roster** to view registration
counts and the exclusion report. Import a UTF-8 CSV or a JSON file with a
`rows` array. The import receipt identifies rejected rows. Use **Correct**
on an unlocked entry while the tournament accepts roster changes.
For an approved tournament before registration closes, **Issue first
invitation codes** lists eligible roster entries. Select the recipients,
issue the codes and use the one-time receipt for private handoff.

Open **Manage rounds** to select a stored map pool before the submission
deadline and confirm the draw after it passes. If teams are tied for the last
places, use **Qualification draw** on the same page during open registration:
choose the tied teams and the free places, confirm, and the system picks at
random, once. Everyone in the tournament sees the result on **Bracket &
results**. Teams not picked are left out of the bracket, which is drawn
automatically at the submission deadline, so make this draw before then. The draw pins bot versions.
The draw waits for unfinished submission checks. If a check stopped without a
result, ask an Admin to run it again, or choose to draw without it: that team
plays with its last valid bot, or is left out if it has none.
Confirm **Start round** separately for a ready round. Refresh the controls
for current round state or open **Bracket & results** to review progression.

Use the account assigned to the tournament. **Match room** and **Analytics**
are scoped to that assignment. Open **View teams** from tournament
management to select an official team, review its verified roster and
submission findings, and download its bot. The server records staff
source reads. Captains upload and activate through validation.

Open **Tournament audit log** from management to browse staff activity and
recorded series events for the assigned tournament. Expand a record to see
its available details.

Use **Match disputes** to review comments and record resolutions for assigned
tournaments. **Dispute notices** on the Dashboard shows recent new filings
for the selected tournament. An Admin handles approvals, deadline extensions and emergency
overrides. To archive a completed tournament, open it under **Manage
tournaments**, confirm replay removal and select **Archive tournament**.
The receipt reports the replay vault purge state. Results, brackets,
standings and match history stay available to authorized accounts.
Follow the event's authorized
operator process for actions outside the current console.

## 6. Troubleshooting

| Problem | What to do |
| --- | --- |
| Sign-in failed or tournament missing | Confirm the provisioned account and current scope with your Organizer. |
| Upload rejected | Read the returned reason. Check the entry filename, syntax, imports and limits, then retry before the deadline. |
| Upload deadline passed | Ask the Organizer to raise a deadline request with the Admin. |
| Validation still pending | Refresh submission history. Ask your Organizer to check the worker if it stays pending. |
| A newer upload did not become active | Check its verdict and the current active version under **Submission history**. |
| Match or board unavailable | Confirm scope and tournament state. If the match has stalled, give the Organizer the match ID and time. |

## 7. Try a bot locally

The example bot is in [examplefuncsplayer_py](../backend/battlecode26-scaffold/src/examplefuncsplayer_py/bot.py).
It shows `turn()`, the `rc` controller, `Direction` and `log(...)`. Use the
[project match launcher](../backend/match_runner/README.md) for local Python
matches. It uses the project's pinned engine and sandbox. A local match and
static checks can help you debug before submitting. The tournament worker still
checks the exact uploaded version.

For game rules and the robot API, see the [Battlecode 2026 quick start](https://play.battlecode.org/bc26/quick_start).
