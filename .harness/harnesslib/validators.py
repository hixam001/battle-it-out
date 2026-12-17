"""Deterministic gates between stages. None of these trusts what an agent says about itself."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .util import git


def merge_base(cfg, wt: Path) -> str:
    return git("merge-base", "HEAD", f"{cfg.repo['remote']}/{cfg.repo['default_branch']}", cwd=wt)


def staged_diff(cfg, wt: Path) -> tuple[str, list[str]]:
    """Everything the ticket changed against origin/dev, committed or not (untracked included)."""
    git("add", "-A", cwd=wt)
    base = merge_base(cfg, wt)
    diff = git("diff", "--cached", "--no-color", "--no-ext-diff", base, cwd=wt, timeout=120)
    files = [f for f in git("diff", "--cached", "--name-only", base, cwd=wt).splitlines() if f]
    return diff, files


def diff_hash(diff: str) -> str:
    return hashlib.sha256(diff.encode()).hexdigest()


def _within(path: str, scope: str) -> bool:
    scope = scope.strip("/")
    return path == scope or path.startswith(scope + "/")


def scope_violations(cfg, files: list[str], scope: list[str]) -> list[str]:
    problems = []
    for f in files:
        if any(_within(f, p) for p in cfg.data.get("protected_docs", [])):
            problems.append(f"{f}: status documents are written only by the merge gate")
        elif any(_within(f, p) for p in cfg.data.get("forbidden_paths", [])):
            problems.append(f"{f}: agents may not edit this path")
        elif scope and not any(_within(f, p) for p in scope):
            problems.append(f"{f}: outside the planned file_scope {scope}")
    return problems


def added_lines(diff: str):
    current = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++"):
            yield current, line[1:]


def shortcut_violations(cfg, diff: str) -> list[str]:
    patterns = [re.compile(p) for p in cfg.data["validators"]["forbidden_added_patterns"]]
    found = []
    for file, line in added_lines(diff):
        for pattern in patterns:
            if pattern.search(line):
                found.append(f"{file}: added `{line.strip()[:140]}` matches forbidden shortcut /{pattern.pattern}/")
    return found


def touches_migrations(cfg, files: list[str]) -> bool:
    return any(_within(f, p) for f in files for p in cfg.data["areas"].get("migration", []))


# ---------------------------------------------------------------- reviewer grounding

def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def diff_by_file(diff: str) -> dict[str, str]:
    """Each file's diff body with the +/-/space prefixes removed, whitespace normalised."""
    out: dict[str, list[str]] = {}
    current = None
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            current = line.split(" b/", 1)[-1]
            out.setdefault(current, [])
        elif current and not line.startswith(("+++", "---", "@@", "index ", "new file", "deleted file")):
            out[current].append(line[1:] if line[:1] in "+- " else line)
    return {k: _norm("\n".join(v)) for k, v in out.items()}


def ground_findings(findings: list[dict], diff: str) -> tuple[list[dict], list[dict]]:
    """Keep only findings whose verbatim quote is really in that file's part of the diff."""
    by_file = diff_by_file(diff)
    kept, dropped = [], []
    for finding in findings:
        quote = _norm(finding.get("quote", ""))
        body = by_file.get(finding.get("file", ""), "")
        (kept if quote and quote in body else dropped).append(finding)
    return kept, dropped
