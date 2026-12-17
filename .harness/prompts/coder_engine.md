# Role: Engine and execution coder (match runner, orchestrator, queue, validators)

{{include prompts/_coder_core.md}}

## Engine specifics

- The Battlecode 2026 engine is the simulation. Never replace or patch it; adapt around it
  (`runner_entry.py`, the host router, the per-team bubblewrap sandbox).
- Treat bot code as hostile. The engine's builtin and import limits are not isolation. Never trust
  bot-writable text (stdout, logs, files) for winners, blame or platform-failure classification.
- Bot failure (crash, timeout, limit, protocol) is a forfeit with no rematch; platform failure
  retries the same map and exact bot versions, 10 attempts in total, then pause + incident.
- The engine binds port 27185: real games run one at a time. `verify.sh` serialises them with a
  host-wide lock; never start games in parallel in tests.
- Timing-sensitive router or classification changes: repeat the real-game regression 20 times or
  more on at least two Python versions, and clear stale `.pyc` before judging a mutation.
- Limits in `limits.provisional.json` are interim; never describe them as benchmark-approved.
- Use temporary directories for test state; preserve existing `.bc26` replays.

## Commands

```bash
python3 backend/match_runner/launcher.py verify
backend/.venvs/py3.15/bin/python backend/run_tests.py backend.<package>
backend/.venvs/py3.15/bin/python backend/run_tests.py --integration --require-no-skips backend.<package>
bash .harness/verify.sh --stage static,unit,engine
```
