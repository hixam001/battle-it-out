"""Per-ticket handoff files and the status-document updates the merge gate makes from them.

Formats follow the repository as it is:
- CHANGELOG.md: Keep a Changelog, "## [Unreleased]" then "### Added|Changed|Fixed|Security",
  entries "- **Title (BIO-NNN, CN-NNN):** text" wrapped with a two-space indent.
- handoff.md: "### YYYY-MM-DD — BIO-NNN / CN-NNN: title" then bullets, appended at the end.
- docs/CHANGE_NOTICES.md: "## CN-NNN (YYYY-MM-DD): title" then body, appended at the end.
- docs/PROJECT_MEMORY.md: a bullet in "## Verified checkpoint and where Claude stopped", after the
  standing workflow bullet; front matter "updated:" set to today.
- docs/REQUIREMENTS_COVERAGE.md: the Status cell of "| ID | ... |" rows, then the summary counts.
- docs/JIRA_BREAKDOWN.md: the "State today" cell of the ticket's row.
"""
from __future__ import annotations

import json
import re
import textwrap
from datetime import date
from pathlib import Path

SECTIONS = ("Added", "Changed", "Fixed", "Security", "Removed", "Deprecated")


# ---------------------------------------------------------------- handoff files

def handoff_paths(cfg, ticket_id: str) -> tuple[Path, Path]:
    d = cfg.path("handoffs")
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{ticket_id}.json", d / f"{ticket_id}.md"


def load_handoff(cfg, ticket_id: str) -> dict:
    path, _ = handoff_paths(cfg, ticket_id)
    return json.loads(path.read_text()) if path.exists() else {}


def save_handoff(cfg, ticket_id: str, title: str, **sections) -> Path:
    path, md = handoff_paths(cfg, ticket_id)
    data = load_handoff(cfg, ticket_id)
    data.update({"ticket": ticket_id, "title": title}, **sections)
    path.write_text(json.dumps(data, indent=2))
    md.write_text(render(data))
    return md


def render(d: dict) -> str:
    c = d.get("coder") or {}
    lines = [f"# {d.get('ticket')} — {d.get('title', '')}", ""]
    if d.get("blocked"):
        b = d["blocked"]
        lines += ["## BLOCKED_NEEDS_HUMAN", "", f"- Stage: {b.get('stage')}", f"- Reason: {b.get('reason')}", ""]
        if b.get("diagnostics"):
            lines += ["```text", b["diagnostics"][-6000:], "```", ""]
    if c.get("summary"):
        lines += ["## Summary", "", c["summary"], ""]
    if c.get("files_changed"):
        lines += ["## Files changed", ""] + [f"- `{f}`" for f in c["files_changed"]] + [""]
    if c.get("tests_added"):
        lines += ["## Tests added (acceptance criteria → test)", ""]
        lines += [f"- `{t.get('name')}` — {', '.join(t.get('ac_ids', []))}" for t in c["tests_added"]] + [""]
    checks = (d.get("verify") or {}).get("summary")
    if c.get("tests_run") or checks:
        lines += ["## Checks", ""]
        lines += [f"- `{t.get('command')}`: {t.get('result')}" for t in c.get("tests_run", [])]
        if checks:
            lines.append(f"- `.harness/verify.sh`: {checks}")
        lines.append("")
    if d.get("review"):
        r = d["review"]
        lines += ["## Review", "", f"- Backend: {r.get('backend')}; verdict: {r.get('verdict')}"]
        lines += [f"- {f.get('severity')}: `{f.get('file')}:{f.get('line')}` {f.get('title')}" for f in r.get("findings", [])]
        lines.append("")
    if d.get("audit"):
        a = d["audit"]
        lines += ["## Live product audit", "", f"- Backend: {a.get('backend')}; verdict: {a.get('verdict')}"]
        lines += [f"- {x.get('severity')}: {x.get('title')}" for x in a.get("defects", [])]
        lines.append("")
    for key, head in (("risks", "Risks"), ("decisions", "Decisions")):
        if c.get(key):
            lines += [f"## {head}", ""] + [f"- {x}" for x in c[key]] + [""]
    lines += ["Ticket handled by the battle-it-out harness (`.harness/`)."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- status documents

def next_cn(root: Path) -> int:
    text = (root / "docs/CHANGE_NOTICES.md").read_text()
    return max((int(n) for n in re.findall(r"^## CN-(\d+)", text, re.M)), default=0) + 1


def _wrap(text: str, first: str, rest: str = "  ", width: int = 80) -> str:
    return textwrap.fill(" ".join(text.split()), width=width, initial_indent=first, subsequent_indent=rest)


def apply(root: Path, ticket_id: str, title: str, coder: dict, cn: int, today: str | None = None) -> list[str]:
    today = today or date.today().isoformat()
    cn_id = f"CN-{cn:03d}"
    sub = lambda s: str(s).replace("CN-XXX", cn_id)
    touched = []

    log = coder.get("changelog") or {}
    if log.get("text"):
        _changelog(root / "CHANGELOG.md", log.get("section", "Changed"),
                   _wrap(sub(log["text"]), f"- **{log.get('title', title)} ({ticket_id}, {cn_id}):** "))
        touched.append("CHANGELOG.md")

    bullets = [sub(b) for b in coder.get("task_log") or [coder.get("summary", title)]]
    entry = f"\n### {today} — {ticket_id} / {cn_id}: {title}\n\n" + "\n".join(_wrap(b, "- ") for b in bullets) + "\n"
    _append(root / "handoff.md", entry)
    touched.append("handoff.md")

    body = sub(coder.get("change_notice") or coder.get("summary", ""))
    _append(root / "docs/CHANGE_NOTICES.md", f"\n## {cn_id} ({today}): {title}\n\n{body.strip()}\n")
    touched.append("docs/CHANGE_NOTICES.md")

    memory = coder.get("memory_bullet")
    if memory:
        _memory(root / "docs/PROJECT_MEMORY.md", _wrap(f"{ticket_id} / {cn_id} " + sub(memory), "- "), today)
        touched.append("docs/PROJECT_MEMORY.md")

    updates = coder.get("coverage_updates") or []
    if updates:
        _coverage(root / "docs/REQUIREMENTS_COVERAGE.md", updates, sub)
        touched.append("docs/REQUIREMENTS_COVERAGE.md")

    if coder.get("jira_state_today"):
        if _jira(root / "docs/JIRA_BREAKDOWN.md", ticket_id, sub(coder["jira_state_today"])):
            touched.append("docs/JIRA_BREAKDOWN.md")
    return touched


def _append(path: Path, text: str) -> None:
    current = path.read_text()
    path.write_text(current.rstrip("\n") + "\n" + text)


def _changelog(path: Path, section: str, entry: str) -> None:
    section = section if section in SECTIONS else "Changed"
    lines = path.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("## [Unreleased]"))
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    head = next((i for i in range(start, end) if lines[i].strip() == f"### {section}"), None)
    if head is None:
        lines[start + 1:start + 1] = ["", f"### {section}"]
        head = start + 2
    lines[head + 1:head + 1] = ["", entry]
    path.write_text("\n".join(lines) + "\n")


def _memory(path: Path, bullet: str, today: str) -> None:
    lines = path.read_text().splitlines()
    lines = [re.sub(r"^updated: .*", f"updated: {today}", l) if i < 15 else l for i, l in enumerate(lines)]
    head = next(i for i, l in enumerate(lines) if l.startswith("## Verified checkpoint"))
    first = next(i for i in range(head + 1, len(lines)) if lines[i].startswith("- "))
    after = next(i for i in range(first + 1, len(lines)) if lines[i].startswith(("- ", "## ")) or not lines[i].strip())
    lines[after:after] = bullet.splitlines()
    path.write_text("\n".join(lines) + "\n")


def _coverage(path: Path, updates: list[dict], sub) -> None:
    lines = path.read_text().splitlines()
    for u in updates:
        rid = u["requirement_id"]
        for i, line in enumerate(lines):
            if line.startswith(f"| {rid} |"):
                cells = line.strip().strip("|").split("|")
                cells = [c.strip() for c in cells]
                cells[3] = f"**{u['status']}**"
                if u.get("gap"):
                    cells[-1] = sub(u["gap"])
                lines[i] = "| " + " | ".join(cells) + " |"
                break
    text = "\n".join(lines) + "\n"
    counts = {s: len(re.findall(rf"^\| (?:SRD|BIO-REQ|BIO-NFR)-[^|]+\|[^|]+\|[^|]+\| \*\*{s}\*\* \|", text, re.M))
              for s in ("DONE", "PARTIAL", "TODO", "DEFERRED")}
    for status, n in counts.items():
        text = re.sub(rf"^\| {status} \| \d+ \|", f"| {status} | {n} |", text, count=1, flags=re.M)
    path.write_text(text)


def _jira(path: Path, ticket_id: str, state: str) -> bool:
    lines = path.read_text().splitlines()
    header = None
    for i, line in enumerate(lines):
        if line.startswith("| Key |"):
            header = [c.strip().lower() for c in line.strip().strip("|").split("|")]
        if line.startswith(f"| {ticket_id} |") and header and "state today" in header:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            cells[header.index("state today")] = state
            lines[i] = "| " + " | ".join(cells) + " |"
            path.write_text("\n".join(lines) + "\n")
            return True
    return False
