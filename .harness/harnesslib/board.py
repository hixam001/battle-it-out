"""Parse docs/JIRA_BREAKDOWN.md into tickets and keep ticket_state in step with it."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import yaml

from . import db

KEY = re.compile(r"\bBIO-(\d{3})\b")
RANGE = re.compile(r"\bBIO-(\d{3})\s+to\s+BIO-(\d{3})\b")
PRIORITY = re.compile(r"\((P\d)")


def _cells(line: str) -> list[str]:
    # Split on pipes that are not escaped; table cells in this file never contain "|".
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"[*`]", "", text).strip()


def parse(path: Path, cfg_queue: dict) -> list[dict]:
    """Every BIO-NNN table row, in document order, with its section, columns and derived fields."""
    tickets: list[dict] = []
    seen: set[str] = set()
    epic, epic_priority, header = "", 1, []
    prio_map = cfg_queue.get("epic_priority", {"P0": 0, "P1": 1, "P2": 2})
    for line in path.read_text().splitlines():
        if line.startswith("## "):
            epic = line[3:].strip()
            m = PRIORITY.search(epic)
            epic_priority = prio_map.get(m.group(1), 1) if m else 1
            header = []
            continue
        if not line.startswith("|"):
            continue
        cells = _cells(line)
        if cells and cells[0] == "Key":
            header = [c.lower() for c in cells]
            continue
        m = re.fullmatch(r"BIO-\d{3}", cells[0]) if cells else None
        if not m or not header or cells[0] in seen:
            continue
        seen.add(cells[0])
        row = dict(zip(header, cells))
        state = row.get("state today") or row.get("active scope / implementation") or ""
        needs = row.get("needs") or row.get("remaining work") or ""
        title = row.get("task") or row.get("open part") or row.get("active scope / implementation") or ""
        tickets.append({
            "ticket_id": cells[0],
            "epic": epic,
            "priority": epic_priority,
            "doc_order": len(tickets),
            "title": _short_title(_plain(title)),
            "task": _plain(title),
            "covers": _plain(row.get("covers", "")),
            "state_today": _plain(state),
            "needs": _plain(needs),
            "raw": line,
        })
    _resolve_dependencies(tickets)
    return tickets


def _short_title(text: str) -> str:
    first = re.split(r"(?<=[a-z\)])[:;.]\s", text, maxsplit=1)[0]
    return first[:90].rstrip(" ,;:")


def _resolve_dependencies(tickets: list[dict]) -> None:
    keys = [t["ticket_id"] for t in tickets]
    for index, ticket in enumerate(tickets):
        text = ticket["needs"]
        deps: list[str] = []
        for lo, hi in RANGE.findall(text):
            deps += [f"BIO-{n}" for n in range(int(lo), int(hi) + 1)]
        deps += [f"BIO-{n}" for n in KEY.findall(text)]
        if "all of the above" in text.lower():
            deps += [k for k in keys[:index] if tickets[keys.index(k)]["epic"] == ticket["epic"]]
        ticket["depends_on"] = sorted({d for d in deps if d != ticket["ticket_id"] and d in keys})


def classify(ticket: dict, cfg_queue: dict, areas: dict) -> dict:
    """Initial stage, area and migration flag of a ticket that is not yet in state.db."""
    state, needs = ticket["state_today"].lower(), ticket["needs"]
    override = (cfg_queue.get("overrides") or {}).get(ticket["ticket_id"], {})
    if any(re.search(p, state, re.I) for p in cfg_queue.get("done_patterns", [])):
        stage, reason = db.DONE, None
    elif any(re.search(p, needs, re.I) for p in cfg_queue.get("human_patterns", [])):
        stage, reason = db.BLOCKED, f"Needs a person: {needs}"
    elif any(re.search(p, ticket["task"], re.I) for p in cfg_queue.get("human_task_patterns", [])):
        stage, reason = db.BLOCKED, f"People's work by its nature: {ticket['task'][:120]}"
    else:
        stage, reason = db.NEEDS_PLAN, None
    include, exclude = cfg_queue.get("include") or [], cfg_queue.get("exclude") or []
    if stage == db.NEEDS_PLAN and ((include and ticket["ticket_id"] not in include)
                                   or ticket["ticket_id"] in exclude):
        stage, reason = db.BLOCKED, "Excluded by queue.include/exclude in harness.yaml"
    stage = override.get("stage", stage)
    text = " ".join((ticket["task"], ticket["state_today"]))
    migration = any(re.search(p, text, re.I) for p in cfg_queue.get("migration_patterns", []))
    number = int(ticket["ticket_id"][4:])
    area = "frontend" if 700 <= number < 800 else "engine" if 200 <= number < 400 else "backend"
    return {
        "stage": stage,
        "blocked_reason": reason,
        "area": override.get("area", area),
        "requires_db_migration": int(override.get("requires_db_migration", migration)),
        "priority": override.get("priority", ticket["priority"]),
        "file_scope": override.get("file_scope", []),
        "depends_on": override.get("depends_on", ticket["depends_on"]),
    }


def sync_queue(conn, cfg, force: bool = False) -> dict:
    """Insert new tickets; refresh descriptive fields; never reset a ticket the harness has touched."""
    path = cfg.path("backlog")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    last = conn.execute("SELECT value FROM meta WHERE key='backlog_sha256'").fetchone()
    if last and last["value"] == digest and not force:
        return {"changed": False, "inserted": []}
    queue_cfg, areas = cfg.data["queue"], cfg.data["areas"]
    tickets = parse(path, queue_cfg)
    inserted = []
    with db.immediate(conn):
        for t in tickets:
            existing = db.get(conn, t["ticket_id"])
            source = json.dumps({k: t[k] for k in ("task", "covers", "state_today", "needs", "epic")})
            if existing is None:
                c = classify(t, queue_cfg, areas)
                conn.execute(
                    "INSERT INTO ticket_state(ticket_id, title, epic, doc_order, priority, stage, depends_on,"
                    " file_scope, requires_db_migration, area, blocked_reason, source_text, created_at, updated_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (t["ticket_id"], t["title"], t["epic"], t["doc_order"], c["priority"], c["stage"],
                     json.dumps(c["depends_on"]), json.dumps(c["file_scope"]), c["requires_db_migration"],
                     c["area"], c["blocked_reason"], source, db.now(), db.now()))
                db.log(conn, "ingested", t["ticket_id"], c["stage"], detail={"reason": c["blocked_reason"]})
                inserted.append(t["ticket_id"])
            elif _untouched(conn, t["ticket_id"]):
                # Never claimed and never set by hand: follow the document and harness.yaml again.
                c = classify(t, queue_cfg, areas)
                db.update(conn, t["ticket_id"], title=t["title"], epic=t["epic"], doc_order=t["doc_order"],
                          source_text=source, stage=c["stage"], blocked_reason=c["blocked_reason"],
                          area=c["area"], priority=c["priority"], depends_on=c["depends_on"],
                          file_scope=c["file_scope"], requires_db_migration=c["requires_db_migration"])
            else:
                db.update(conn, t["ticket_id"], title=t["title"], epic=t["epic"], doc_order=t["doc_order"],
                          source_text=source)
        conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('backlog_sha256', ?)", (digest,))
    write_board(conn, cfg)
    return {"changed": True, "inserted": inserted, "total": len(tickets)}


def _untouched(conn, ticket_id: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM run_logs WHERE ticket_id=? AND event NOT IN ('ingested') LIMIT 1", (ticket_id,)
    ).fetchone() is None


def write_board(conn, cfg) -> Path:
    rows = conn.execute("SELECT * FROM ticket_state ORDER BY priority, doc_order").fetchall()
    board = {
        "generated_from": cfg.data["paths"]["backlog"],
        "note": "Generated by orchestrator.py; edit harness.yaml queue.overrides, not this file.",
        "tickets": [{
            "id": r["ticket_id"], "title": r["title"], "epic": r["epic"], "stage": r["stage"],
            "priority": r["priority"], "area": r["area"], "depends_on": db.jload(r["depends_on"], []),
            "file_scope": db.jload(r["file_scope"], []), "requires_db_migration": bool(r["requires_db_migration"]),
            **({"blocked_reason": r["blocked_reason"]} if r["blocked_reason"] else {}),
        } for r in rows],
    }
    path = cfg.path("board")
    if not cfg.dry_run:
        path.write_text(yaml.safe_dump(board, sort_keys=False, width=110, allow_unicode=True))
    return path
