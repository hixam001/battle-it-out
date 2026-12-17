"""NEEDS_PR_AND_CI: the serialized delivery gate. One ticket at a time:
rebase on origin/dev -> re-verify if dev moved -> status documents -> push -> PR into dev ->
GitHub Actions -> squash merge -> clean up. A red check sends the ticket back to a fresh coder."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import db, docsync, validators, worktree
from .stages import Outcome, Stages
from .util import StageError, git, run, tail

DOCS_SUBJECT = "{ticket} Record the change in the status documents"


def preflight(cfg) -> None:
    problems = []
    if run(["gh", "auth", "status"], check=False).returncode != 0:
        problems.append("`gh auth status` failed: run `gh auth login`")
    if run(["git", "ls-remote", "--exit-code", "--heads", cfg.repo["remote"], cfg.repo["pr_base_branch"]],
           cwd=cfg.root, check=False, timeout=60).returncode != 0:
        problems.append(f"{cfg.repo['remote']}/{cfg.repo['pr_base_branch']} does not exist")
    if problems:
        raise SystemExit("merge preflight failed:\n- " + "\n- ".join(problems))


class Delivery(Stages):
    def __init__(self, cfg, conn, worker_id: str):
        super().__init__(cfg, conn, "merge-daemon", worker_id)

    def run(self, row) -> Outcome:
        try:
            return self.deliver(row)
        except StageError as exc:
            self._drop_docs_commit(row)
            return self.retry(row, "delivery failed", str(exc))

    # ------------------------------------------------------------

    def _drop_docs_commit(self, row) -> None:
        """The docs commit carries a CN number; drop it whenever the ticket goes back to a coder,
        so a later delivery allocates a fresh number on top of the newest dev."""
        wt = Path(row["worktree"] or worktree.path_for(self.cfg, row["ticket_id"]))
        if not (wt / ".git").exists():
            return
        subject = git("log", "-1", "--format=%s", cwd=wt, check=False)
        if subject == DOCS_SUBJECT.format(ticket=row["ticket_id"]):
            git("reset", "-q", "--hard", "HEAD~1", cwd=wt)

    def deliver(self, row) -> Outcome:
        cfg, tid = self.cfg, row["ticket_id"]
        base_branch = cfg.repo["pr_base_branch"]
        if base_branch in cfg.repo.get("protected_branches", []):
            raise SystemExit(f"refusing to deliver into protected branch {base_branch}")
        wt, branch = Path(row["worktree"]), row["branch_name"]
        self._drop_docs_commit(row)

        # 1. Rebase on the newest dev.
        before = validators.merge_base(cfg, wt)
        worktree.fetch_base(cfg)
        rebase = run(["git", "rebase", worktree.base_ref(cfg)], cwd=wt, check=False, timeout=600)
        if rebase.returncode != 0:
            conflicts = git("diff", "--name-only", "--diff-filter=U", cwd=wt, check=False)
            run(["git", "rebase", "--abort"], cwd=wt, check=False)
            return self.retry(row, "rebase onto origin/dev conflicted",
                              f"Conflicting files:\n{conflicts}\n\n{tail(rebase.stdout + rebase.stderr, 80)}")
        moved = validators.merge_base(cfg, wt) != before

        # 2. Re-verify when dev brought in new commits.
        if moved:
            ok, text, log = self.verify(row, wt, "rebase")
            if not ok:
                return self.retry(row, f"verify.sh failed after rebasing on new dev commits (log {log})", tail(text, 150))

        # 3. Status documents from the handoff, committed on the ticket branch.
        handoff = docsync.load_handoff(cfg, tid)
        cn = docsync.next_cn(wt)
        touched = docsync.apply(wt, tid, row["title"], handoff.get("coder") or {}, cn)
        git("add", *touched, cwd=wt)
        git("commit", "-q", "-m", DOCS_SUBJECT.format(ticket=tid), cwd=wt)
        md = docsync.save_handoff(cfg, tid, row["title"], change_notice=f"CN-{cn:03d}")

        # 4. Push. The lease is taken against the remote's current tip (only the harness pushes to
        # ticket branches), so a stale tracking ref left by an earlier run cannot block delivery.
        remote, tracking = cfg.repo["remote"], f"refs/remotes/{cfg.repo['remote']}/{branch}"
        if git("ls-remote", "--heads", remote, branch, cwd=wt, timeout=120):
            git("fetch", remote, f"+refs/heads/{branch}:{tracking}", cwd=wt, timeout=300)
        else:
            git("update-ref", "-d", tracking, cwd=wt, check=False)
        git("push", "-u", remote, f"{branch}:{branch}", "--force-with-lease", cwd=wt, timeout=300)
        head = git("rev-parse", "HEAD", cwd=wt)

        # 5. Pull request into dev.
        pr = row["pr_number"] or self._existing_pr(branch)
        if not pr:
            title = cfg.repo["pr_title_template"].format(ticket=tid, title=row["title"])
            out = run(["gh", "pr", "create", "--base", base_branch, "--head", branch, "--title", title,
                       "--body-file", str(md)], cwd=cfg.root, timeout=120).stdout
            pr = int(re.search(r"/pull/(\d+)", out).group(1))
        else:
            run(["gh", "pr", "edit", str(pr), "--body-file", str(md)], cwd=cfg.root, check=False, timeout=120)
        with db.immediate(self.conn):
            db.update(self.conn, tid, pr_number=pr)
            db.log(self.conn, "pr_ready", tid, db.NEEDS_PR_AND_CI, worker=self.worker_id,
                   detail={"pr": pr, "head": head, "cn": cn})

        # 6. GitHub Actions.
        passed, report = self._watch_checks(pr, head)
        if not passed:
            self._drop_docs_commit(row)
            return self.retry(row, f"GitHub Actions failed on PR #{pr}", report, pr_number=pr)

        # 7. Merge (or hand over a green PR).
        if not cfg.repo.get("auto_merge", True):
            return self.block(row, f"PR #{pr} is green and waits for the owner to merge it")
        worktree.remove(cfg, tid)
        subject = f"{cfg.repo['pr_title_template'].format(ticket=tid, title=row['title'])} (#{pr})"
        run(["gh", "pr", "merge", str(pr), f"--{cfg.repo['merge_method']}", "--delete-branch",
             "--subject", subject, "--body", ""], cwd=cfg.root, timeout=300)
        sha = run(["gh", "pr", "view", str(pr), "--json", "mergeCommit", "-q", ".mergeCommit.oid"],
                  cwd=cfg.root, timeout=60).stdout.strip()
        git("branch", "-D", branch, cwd=cfg.root, check=False)
        self._refresh_primary()
        return Outcome(db.MERGED, "merged", {"pr_number": pr, "merged_sha": sha, "worktree": None}, {"sha": sha, "pr": pr})

    # ------------------------------------------------------------

    def _existing_pr(self, branch: str) -> int | None:
        out = run(["gh", "pr", "list", "--head", branch, "--state", "open", "--json", "number"],
                  cwd=self.cfg.root, check=False, timeout=60).stdout
        found = json.loads(out or "[]")
        return found[0]["number"] if found else None

    def _watch_checks(self, pr: int, head: str) -> tuple[bool, str]:
        cfg = self.cfg.repo
        deadline = time.time() + int(cfg["ci_timeout_minutes"]) * 60
        grace = time.time() + int(cfg["ci_no_checks_grace_minutes"]) * 60
        while time.time() < deadline:
            self._renew()
            watch = run(["gh", "pr", "checks", str(pr), "--watch", "--fail-fast", "--interval", str(cfg["ci_poll_seconds"])],
                        cwd=self.cfg.root, check=False, timeout=int(cfg["ci_timeout_minutes"]) * 60)
            text = watch.stdout + watch.stderr
            if "no checks reported" in text.lower():
                if time.time() > grace:
                    return False, "No GitHub Actions check was reported for this PR."
                time.sleep(int(cfg["ci_poll_seconds"]))
                continue
            if watch.returncode == 0:
                return True, ""
            if watch.returncode == 8:              # still pending
                continue
            return False, self._failure_logs(pr, head, text)
        return False, f"GitHub Actions did not finish within {cfg['ci_timeout_minutes']} minutes."

    def _failure_logs(self, pr: int, head: str, summary: str) -> str:
        branch = run(["gh", "pr", "view", str(pr), "--json", "headRefName", "-q", ".headRefName"],
                     cwd=self.cfg.root, check=False).stdout.strip()
        runs = json.loads(run(["gh", "run", "list", "--branch", branch, "--limit", "20", "--json",
                               "databaseId,conclusion,headSha,name"], cwd=self.cfg.root, check=False).stdout or "[]")
        failed = [r for r in runs if r.get("headSha") == head and r.get("conclusion") in ("failure", "timed_out")] \
            or runs[:1]
        parts = [f"`gh pr checks` summary:\n{tail(summary, 30)}"]
        for r in failed[:3]:
            log = run(["gh", "run", "view", str(r["databaseId"]), "--log-failed"], cwd=self.cfg.root,
                      check=False, timeout=180).stdout
            parts.append(f"Workflow {r.get('name')} (run {r['databaseId']}):\n{tail(log, 150)}")
        return "\n\n".join(parts)

    def _renew(self) -> None:
        lease = int(self.cfg.data["leases"]["seconds"])
        for row in self.conn.execute("SELECT ticket_id FROM ticket_state WHERE claimed_by=?", (self.worker_id,)):
            db.renew_lease(self.conn, row["ticket_id"], self.worker_id, lease)

    def _refresh_primary(self) -> None:
        """Fetch dev; fast-forward the primary checkout only if it sits on dev and is clean."""
        root, base = self.cfg.root, self.cfg.repo["pr_base_branch"]
        git("fetch", self.cfg.repo["remote"], base, cwd=root, check=False)
        current = git("rev-parse", "--abbrev-ref", "HEAD", cwd=root, check=False)
        if current == base and not git("status", "--porcelain", "--untracked-files=no", cwd=root, check=False):
            git("pull", "--ff-only", self.cfg.repo["remote"], base, cwd=root, check=False)
