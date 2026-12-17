"""What each worker stage does. Every agent call is a fresh, stateless session with only the
context its role needs; every agent answer is checked by code before the ticket moves on."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import backends, db, docsync, validators, worktree
from .util import StageError, build_context, extract_json, git, read_source, tail, validate

HARNESS = Path(__file__).resolve().parent.parent
BLOCKING_SEVERITIES = {"blocker", "critical", "major", "high"}


@dataclass
class Outcome:
    stage: str
    event: str
    fields: dict = field(default_factory=dict)
    detail: dict = field(default_factory=dict)
    cost: float = 0.0


class ManualAction(Exception):
    pass


def wipe(path: Path) -> None:
    """Delete a folder the live stack wrote: the website stores bot uploads read-only."""
    if not path.exists():
        return
    for item in [path, *path.rglob("*")]:
        if not item.is_symlink():
            item.chmod(item.stat().st_mode | 0o200)
    shutil.rmtree(path)


def load_prompt(name: str) -> str:
    """A role prompt; a line `{{include prompts/x.md}}` inserts a shared fragment."""
    text = (HARNESS / name).read_text()
    return re.sub(r"^\{\{include ([^}]+)\}\}$", lambda m: (HARNESS / m.group(1).strip()).read_text(), text, flags=re.M)


class Stages:
    def __init__(self, cfg, conn, backend_name: str, worker_id: str):
        self.cfg, self.conn, self.backend_name, self.worker_id = cfg, conn, backend_name, worker_id
        self.agent = backends.make(cfg, backend_name) if backend_name in cfg.data["backends"] else None
        self.cost = 0.0

    # ------------------------------------------------------------ dispatch

    def run(self, row) -> Outcome:
        self.cost = 0.0
        handler = {db.NEEDS_PLAN: self.plan, db.NEEDS_CODE: self.code,
                   db.NEEDS_REVIEW: self.review, db.NEEDS_AUDIT: self.audit}[row["stage"]]
        try:
            outcome = handler(row)
        except ManualAction as exc:
            outcome = self.block(row, f"BLOCKED_MANUAL_ACTION: {exc}")
        except StageError as exc:
            outcome = self.retry(row, f"{row['stage']} failed", str(exc))
        outcome.cost += self.cost
        spent = (row["cost_usd"] or 0) + outcome.cost
        if spent > float(self.cfg.breakers["max_cost_usd_per_ticket"]) and outcome.stage != db.BLOCKED:
            outcome = self.block(row, f"cost breaker: ${spent:.2f} spent", cost=outcome.cost)
        return outcome

    # ------------------------------------------------------------ helpers shared by stages

    def ticket_text(self, row) -> str:
        src = db.jload(row["source_text"], {}) or {}
        ids = set(re.findall(r"\b(?:SRD|BIO-REQ|BIO-NFR)-\d+\b", src.get("covers", "")))
        for lo, hi in re.findall(r"\bSRD-(\d+) to SRD-(\d+)\b", src.get("covers", "")):
            ids |= {f"SRD-{n:03d}" for n in range(int(lo), int(hi) + 1)}
        rows = [l for l in (self.cfg.root / "docs/REQUIREMENTS_COVERAGE.md").read_text().splitlines()
                if any(l.startswith(f"| {i} |") for i in ids)]
        return (f"Ticket {row['ticket_id']} ({src.get('epic', '')})\n"
                f"Task: {src.get('task', row['title'])}\nCovers: {src.get('covers', '-')}\n"
                f"State today: {src.get('state_today', '-')}\nNeeds: {src.get('needs', '-')}\n"
                + ("\nCoverage rows:\n" + "\n".join(rows) if rows else ""))

    def call(self, role: str, body: str, cwd: Path, root_for_context: Path | None = None) -> dict:
        spec = self.cfg.data["roles"][role]
        schema = json.loads((HARNESS / spec["schema"]).read_text())
        prompt = "\n\n".join([
            load_prompt(spec["prompt"]),
            "# Context documents (only these; read others only if the task requires it)",
            build_context(self.cfg, role, root_for_context or self.cfg.root),
            body,
            "# Required output\nEnd your answer with exactly one JSON object matching this JSON Schema. "
            "No prose after it.\n```json\n" + json.dumps(schema, indent=1) + "\n```",
        ])
        result = self.agent.invoke(prompt, cwd, spec["mode"])
        self.cost += result.cost_usd
        data = extract_json(result.text, schema.get("required", []))
        errors = validate(schema, data)
        if errors:
            raise StageError(f"{role} output failed its schema: {errors[:10]}")
        if data.get("status") == "BLOCKED_MANUAL_ACTION":
            raise ManualAction(data.get("manual_action") or data.get("summary") or "agent reported a manual action")
        return data

    def retry(self, row, reason: str, feedback, count_retry: bool = True, **fields) -> Outcome:
        retries = row["coder_retries"] + (1 if count_retry else 0)
        if retries > int(self.cfg.breakers["max_coder_retries"]):
            return self.block(row, f"retry breaker: {reason}", diagnostics=feedback)
        payload = feedback if isinstance(feedback, str) else json.dumps(feedback, indent=1)
        payload = tail(payload, int(self.cfg.breakers["feedback_tail_lines"]))
        return Outcome(db.NEEDS_CODE, "loop_back",
                       {"coder_retries": retries, "feedback": {"reason": reason, "from": row["stage"], "detail": payload},
                        **fields},
                       {"reason": reason, "excerpt": payload[-600:]})

    def block(self, row, reason: str, diagnostics=None, cost: float = 0.0) -> Outcome:
        diag = diagnostics if isinstance(diagnostics, str) or diagnostics is None else json.dumps(diagnostics, indent=1)
        docsync.save_handoff(self.cfg, row["ticket_id"], row["title"],
                             blocked={"stage": row["stage"], "reason": reason, "diagnostics": diag or ""})
        return Outcome(db.BLOCKED, "blocked", {"blocked_reason": reason}, {"reason": reason}, cost)

    def artifacts(self, ticket_id: str) -> Path:
        path = self.cfg.path("artifacts") / ticket_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def verify(self, row, wt: Path, label: str) -> tuple[bool, str, Path]:
        log = self.artifacts(row["ticket_id"]) / f"verify-{label}.log"
        env = dict(os.environ, HARNESS_TICKET=row["ticket_id"])
        with open(log, "w") as out:
            proc = subprocess.run(["bash", str(self.cfg.path("verify"))], cwd=wt, stdout=out,
                                  stderr=subprocess.STDOUT, env=env, timeout=3 * 3600)
        text = log.read_text(errors="replace")
        return proc.returncode == 0, text, log

    # ------------------------------------------------------------ NEEDS_PLAN

    def plan(self, row) -> Outcome:
        wt = worktree.ensure(self.cfg, row["ticket_id"])
        data = self.call("planner", "# Ticket\n" + self.ticket_text(row), wt, wt)
        scope = sorted({*data["files_to_modify"], *data.get("files_to_create", []),
                        *[t["file"] for t in data.get("test_plan", []) if t.get("file")]})
        area = data.get("area") or row["area"]
        migration = bool(row["requires_db_migration"] or data.get("requires_db_migration"))
        title = " ".join(data.get("title", "").split())[:90] or row["title"]
        docsync.save_handoff(self.cfg, row["ticket_id"], title, plan=data)
        return Outcome(db.NEEDS_CODE, "planned",
                       {"plan": data, "title": title, "file_scope": scope, "area": area, "requires_db_migration": int(migration),
                        "worktree": str(wt)},
                       {"files": len(scope), "acceptance_criteria": len(data["acceptance_criteria"])})

    # ------------------------------------------------------------ NEEDS_CODE

    def code(self, row) -> Outcome:
        wt = worktree.ensure(self.cfg, row["ticket_id"])
        branch = worktree.ensure_branch(self.cfg, row["ticket_id"], wt, row["branch_name"])
        worktree.install_node_modules(self.cfg, wt)
        plan = db.jload(row["plan"], {})
        feedback = db.jload(row["feedback"], None)
        scope = db.jload(row["file_scope"], [])
        body = ["# Ticket\n" + self.ticket_text(row),
                "# Plan (from the planner; follow it)\n```json\n" + json.dumps(plan, indent=1) + "\n```",
                f"# File scope\nYou may change only these paths: {json.dumps(scope)}.\n"
                f"Branch `{branch}` in this worktree. Do not commit, push, or edit status documents."]
        if feedback:
            body.append(f"# Retry {row['coder_retries']} — fix these defects first\n"
                        "Each defect below was caught by a gate. Fix it AND add a permanent regression test "
                        "that fails without your fix.\n```\n" + json.dumps(feedback, indent=1) + "\n```")
        role = f"coder_{row['area'] or 'backend'}"
        before = git("rev-parse", "HEAD", cwd=wt)
        data = self.call(role, "\n\n".join(body), wt, wt)
        if git("rev-parse", "HEAD", cwd=wt) != before:
            # The agent committed despite its instructions (agent CLIs may add co-author trailers):
            # keep its changes, drop its commits; only harness-authored commits are pushed.
            git("reset", "-q", "--soft", before, cwd=wt)
        common = {"worktree": str(wt), "branch_name": branch}

        diff, files = validators.staged_diff(self.cfg, wt)
        if not files:
            return self.retry(row, "the coder changed nothing", "No file changed. Implement the plan.", **common)
        problems = validators.scope_violations(self.cfg, files, scope) + validators.shortcut_violations(self.cfg, diff)
        if problems:
            git("reset", "-q", cwd=wt)
            return self.retry(row, "diff rejected by validators", "\n".join(problems), **common)
        digest = validators.diff_hash(diff)
        same = row["identical_diff_count"] + 1 if digest == row["last_diff_hash"] else 0
        common.update(last_diff_hash=digest, identical_diff_count=same)
        if same >= int(self.cfg.breakers["max_identical_diff_count"]):
            return self.block(row, f"oscillation breaker: identical diff {same + 1} times", diagnostics=feedback)
        if validators.touches_migrations(self.cfg, files) and not row["requires_db_migration"]:
            common["requires_db_migration"] = 1

        ok, log_text, log = self.verify(row, wt, f"code-{row['coder_retries']}")
        if not ok:
            git("reset", "-q", cwd=wt)
            return self.retry(row, f"verify.sh failed (log {log})", tail(log_text, 150), **common)

        git("add", "-A", cwd=wt)
        if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=wt).returncode != 0:   # new changes
            message = self.cfg.repo["commit_template"].format(ticket=row["ticket_id"], title=row["title"])
            git("commit", "-q", "-m", message, cwd=wt)
        docsync.save_handoff(self.cfg, row["ticket_id"], row["title"], coder={**data, "backend": self.backend_name},
                             verify={"summary": tail(log_text, 1), "log": str(log)})
        return Outcome(db.NEEDS_REVIEW, "coded", {**common, "coder_backend": self.backend_name, "feedback": None},
                       {"files": files})

    # ------------------------------------------------------------ NEEDS_REVIEW

    def review(self, row) -> Outcome:
        wt = Path(row["worktree"])
        base = validators.merge_base(self.cfg, wt)
        diff = git("diff", "--no-color", base, "HEAD", cwd=wt, timeout=120)
        body = ["# Ticket\n" + self.ticket_text(row),
                "# Plan\n```json\n" + json.dumps(db.jload(row["plan"], {}), indent=1) + "\n```",
                "# git diff (origin/dev...HEAD)\n```diff\n" + diff[:150000] + "\n```"]
        data = self.call("reviewer", "\n\n".join(body), wt, wt)
        kept, dropped = validators.ground_findings(data.get("findings", []), diff)
        blocking = [f for f in kept if f["severity"] in BLOCKING_SEVERITIES]
        docsync.save_handoff(self.cfg, row["ticket_id"], row["title"],
                             review={"backend": self.backend_name, "verdict": "CHANGES_REQUIRED" if blocking else "APPROVED",
                                     "findings": kept, "dropped_ungrounded": len(dropped)})
        if blocking:
            return self.retry(row, f"review found {len(blocking)} blocking issue(s)", {"findings": blocking})
        return Outcome(db.NEEDS_AUDIT, "reviewed", {}, {"kept": len(kept), "dropped_ungrounded": len(dropped)})

    # ------------------------------------------------------------ NEEDS_AUDIT (blind)

    def audit(self, row) -> Outcome:
        wt = Path(row["worktree"])
        cycle = row["audit_cycles"]
        state = self.artifacts(row["ticket_id"]) / f"stack-{cycle}"
        wipe(state)
        stack = str(self.cfg.path("stack"))
        up = subprocess.run(["bash", stack, "up", str(wt), str(state)], capture_output=True, text=True,
                            timeout=int(self.cfg.data["stack"]["boot_timeout_seconds"]) + 600)
        try:
            if up.returncode != 0:
                return self.retry(row, "the live stack did not boot", tail(up.stderr + up.stdout, 150),
                                  count_retry=True)
            urls = json.loads(up.stdout.strip().splitlines()[-1])
            workspace = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / \
                "battle-it-out-harness" / "audit" / f"{row['ticket_id']}-{cycle}"
            shutil.rmtree(workspace, ignore_errors=True)
            (workspace / "screens").mkdir(parents=True)
            shutil.copy(self.cfg.path("probe"), workspace / "probe.mjs")
            (workspace / "probe.config.json").write_text(json.dumps({
                "playwright": str(wt / "frontend/node_modules/@playwright/test/index.js"),
                "browser": os.environ.get("BIO_BROWSER_PATH", ""), "base_url": urls["web_url"]}))
            plan = db.jload(row["plan"], {})
            accounts = self.cfg.data["stack"]["fixture_accounts"]
            body = ["# Ticket and acceptance criteria (no source code, no diff)\n" + self.ticket_text(row)
                    + "\n\nAcceptance criteria:\n" + json.dumps(plan.get("acceptance_criteria", []), indent=1),
                    f"# Live product\nWebsite: {urls['web_url']}\nAPI: {urls['api_url']}\n"
                    f"Fixture accounts (local disposable data): {', '.join(accounts['users'])}; "
                    f"password `{accounts['password']}`.\n"
                    "Drive the browser with `node probe.mjs steps.json` in your working directory "
                    "(see the instructions above for the step format). Save screenshots under screens/."]
            data = self.call("live_auditor", "\n\n".join(body), workspace)
        finally:
            subprocess.run(["bash", stack, "down", str(wt), str(state)], capture_output=True, timeout=120)
            for heavy in ("pg", "data"):
                wipe(state / heavy)
        saved = self.artifacts(row["ticket_id"]) / f"audit-{cycle}"
        shutil.rmtree(saved, ignore_errors=True)
        shutil.copytree(workspace, saved, ignore=shutil.ignore_patterns("probe.mjs"))
        for defect in data.get("defects", []):
            defect["screenshots"] = [str(saved / Path(p).relative_to(workspace)) if Path(p).is_absolute()
                                     and str(p).startswith(str(workspace)) else str(saved / p)
                                     for p in defect.get("screenshots", [])]
            defect["evidence_found"] = all(Path(p).exists() for p in defect["screenshots"]) and bool(defect["screenshots"])
        docsync.save_handoff(self.cfg, row["ticket_id"], row["title"],
                             audit={"backend": self.backend_name, **data})
        blocking = [d for d in data.get("defects", []) if d["severity"] in BLOCKING_SEVERITIES]
        if data["verdict"] == "DEFECT_FOUND" and blocking:
            if cycle + 1 > int(self.cfg.breakers["max_live_audit_cycles"]):
                return self.block(row, f"live audit breaker after {cycle + 1} cycles", diagnostics={"defects": blocking})
            return self.retry(row, f"live audit found {len(blocking)} blocking defect(s)", {"defects": blocking},
                              count_retry=False, audit_cycles=cycle + 1)
        return Outcome(db.NEEDS_PR_AND_CI, "audited", {}, {"verdict": data["verdict"]})
