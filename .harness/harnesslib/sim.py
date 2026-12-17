"""--dry-run: the real queue, claims, leases, locks, routing, context slicing and breakers, with
simulated agents and no git, verify.sh, browser or GitHub side effects. Outcomes are deterministic
per ticket so concurrency runs are reproducible."""
from __future__ import annotations

import hashlib
import random
import time

from . import db
from .stages import Outcome, Stages
from .util import build_context

SHARED = {"backend": "backend/webapp/views.py", "frontend": "frontend/src/main.tsx",
          "engine": "backend/match_runner/launcher.py"}


def _roll(*parts) -> float:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def simulated_scope(row) -> list[str]:
    area = row["area"] or "backend"
    slug = row["ticket_id"].lower().replace("-", "_")
    unique = {"backend": f"backend/webapp/{slug}.py", "frontend": f"frontend/src/{slug}.tsx",
              "engine": f"backend/match_runner/{slug}.py"}[area]
    scope = [unique, f"backend/webapp/tests_{slug}.py"]
    if _roll(row["ticket_id"], "shared") < 0.5:
        scope.append(SHARED[area])               # contention: tickets sharing this must serialise
    return scope


class SimStages(Stages):
    def _pause(self):
        time.sleep(random.uniform(0.02, 0.12))

    def _context(self, role: str) -> int:
        return len(build_context(self.cfg, role, self.cfg.root))

    def run(self, row) -> Outcome:
        outcome = super().run(row)
        outcome.detail["simulated"] = True
        return outcome

    def plan(self, row):
        self._pause()
        if _roll(row["ticket_id"], "manual") < 0.06:
            return self.block(row, "BLOCKED_MANUAL_ACTION: simulated (needs an owner decision)")
        return Outcome(db.NEEDS_CODE, "planned", {"file_scope": simulated_scope(row),
                                                 "plan": {"simulated": True}},
                       {"context_chars": self._context("planner")})

    def code(self, row):
        self._pause()
        attempt = row["coder_retries"]
        if _roll(row["ticket_id"], "oscillate") < 0.08:          # same diff every time -> breaker
            same = row["identical_diff_count"] + 1 if row["last_diff_hash"] == "sim" else 0
            if same >= int(self.cfg.breakers["max_identical_diff_count"]):
                return self.block(row, f"oscillation breaker: identical diff {same + 1} times")
            return self.retry(row, "verify.sh failed (simulated)", "simulated failure",
                              last_diff_hash="sim", identical_diff_count=same)
        if attempt == 0 and _roll(row["ticket_id"], "verify") < 0.25:
            return self.retry(row, "verify.sh failed (simulated)", "simulated failing test",
                              last_diff_hash=f"sim-{attempt}")
        return Outcome(db.NEEDS_REVIEW, "coded",
                       {"coder_backend": self.backend_name, "feedback": None, "last_diff_hash": f"sim-{attempt}",
                        "branch_name": self.cfg.repo["branch_template"].format(ticket=row["ticket_id"])},
                       {"context_chars": self._context(f"coder_{row['area']}")})

    def review(self, row):
        self._pause()
        if row["coder_retries"] == 0 and _roll(row["ticket_id"], "review") < 0.3:
            return self.retry(row, "review found 1 blocking issue(s) (simulated)", {"findings": ["simulated"]})
        return Outcome(db.NEEDS_AUDIT, "reviewed", {}, {"reviewer": self.backend_name,
                                                        "coder": row["coder_backend"]})

    def audit(self, row):
        self._pause()
        if row["audit_cycles"] == 0 and _roll(row["ticket_id"], "audit") < 0.2:
            return self.retry(row, "live audit found 1 blocking defect(s) (simulated)", {"defects": ["simulated"]},
                              count_retry=False, audit_cycles=row["audit_cycles"] + 1)
        return Outcome(db.NEEDS_PR_AND_CI, "audited", {}, {"verdict": "VERIFIED_USABLE"})


class SimDelivery(Stages):
    def __init__(self, cfg, conn, worker_id):
        super().__init__(cfg, conn, "merge-daemon", worker_id)

    def run(self, row):
        time.sleep(random.uniform(0.02, 0.08))
        if row["coder_retries"] < 2 and _roll(row["ticket_id"], "ci") < 0.15:
            return self.retry(row, "GitHub Actions failed (simulated)", "simulated red check")
        return Outcome(db.MERGED, "merged", {"merged_sha": "sim", "pr_number": 0}, {"simulated": True})
