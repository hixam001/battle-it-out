"""Shared memory: SQLite in WAL mode, safe for many worker processes.

Every state change that decides who owns what runs inside BEGIN IMMEDIATE, which takes the
database's single write lock before reading, so two workers can never claim the same job or
lock overlapping files.
"""
from __future__ import annotations

import json
import os
import socket
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

# Pipeline stages, in the order a ticket normally moves through them.
NEEDS_PLAN = "NEEDS_PLAN"
NEEDS_CODE = "NEEDS_CODE"
NEEDS_REVIEW = "NEEDS_REVIEW"
NEEDS_AUDIT = "NEEDS_AUDIT"
NEEDS_PR_AND_CI = "NEEDS_PR_AND_CI"
MERGED = "MERGED"
DONE = "DONE"                              # finished before the harness (per JIRA_BREAKDOWN)
BLOCKED = "BLOCKED_NEEDS_HUMAN"

WORKER_STAGES = [NEEDS_AUDIT, NEEDS_REVIEW, NEEDS_CODE, NEEDS_PLAN]   # finish in-flight work first
ACTIVE_STAGES = [NEEDS_PLAN, NEEDS_CODE, NEEDS_REVIEW, NEEDS_AUDIT, NEEDS_PR_AND_CI]
TERMINAL_STAGES = [MERGED, DONE, BLOCKED]
STAGE_ROLE = {NEEDS_PLAN: "planner", NEEDS_REVIEW: "reviewer", NEEDS_AUDIT: "live_auditor"}
MIGRATION_LOCK = "__db_migration__"

TICKET_COLUMNS = {
    "ticket_id": "TEXT PRIMARY KEY",
    "title": "TEXT NOT NULL DEFAULT ''",
    "epic": "TEXT NOT NULL DEFAULT ''",
    "doc_order": "INTEGER NOT NULL DEFAULT 0",
    "priority": "INTEGER NOT NULL DEFAULT 1",
    "stage": "TEXT NOT NULL DEFAULT 'NEEDS_PLAN'",
    "depends_on": "TEXT NOT NULL DEFAULT '[]'",
    "file_scope": "TEXT NOT NULL DEFAULT '[]'",
    "requires_db_migration": "INTEGER NOT NULL DEFAULT 0",
    "area": "TEXT NOT NULL DEFAULT 'backend'",
    "claimed_by": "TEXT",
    "claim_backend": "TEXT",
    "coder_backend": "TEXT",
    "lease_expires_at": "REAL",
    "branch_name": "TEXT",
    "pr_number": "INTEGER",
    "worktree": "TEXT",
    "coder_retries": "INTEGER NOT NULL DEFAULT 0",
    "audit_cycles": "INTEGER NOT NULL DEFAULT 0",
    "identical_diff_count": "INTEGER NOT NULL DEFAULT 0",
    "last_diff_hash": "TEXT",
    "cost_usd": "REAL NOT NULL DEFAULT 0",
    "blocked_reason": "TEXT",
    "feedback": "TEXT",
    "plan": "TEXT",
    "source_text": "TEXT",
    "merged_sha": "TEXT",
    "created_at": "REAL",
    "updated_at": "REAL",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS file_locks (
    path TEXT PRIMARY KEY, ticket_id TEXT NOT NULL, acquired_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS runtime_facts (
    key TEXT PRIMARY KEY, value TEXT NOT NULL, ticket_id TEXT, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS run_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, ticket_id TEXT, stage TEXT,
    backend TEXT, worker_id TEXT, event TEXT NOT NULL, detail TEXT, cost_usd REAL DEFAULT 0,
    duration_s REAL);
CREATE INDEX IF NOT EXISTS run_logs_ticket ON run_logs(ticket_id, ts);
CREATE TABLE IF NOT EXISTS workers (
    worker_id TEXT PRIMARY KEY, backend TEXT NOT NULL, pid INTEGER, host TEXT, mode TEXT,
    started_at REAL, last_seen REAL, status TEXT);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=60, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=60000")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    with immediate(conn):
        cols = ", ".join(f"{k} {v}" for k, v in TICKET_COLUMNS.items())
        conn.execute(f"CREATE TABLE IF NOT EXISTS ticket_state ({cols})")
        have = {r["name"] for r in conn.execute("PRAGMA table_info(ticket_state)")}
        for name, decl in TICKET_COLUMNS.items():       # forward migration of older databases
            if name not in have:
                conn.execute(f"ALTER TABLE ticket_state ADD COLUMN {name} {decl.replace('PRIMARY KEY', '')}")
        for statement in SCHEMA.split(";"):
            if statement.strip():
                conn.execute(statement)


@contextmanager
def immediate(conn: sqlite3.Connection):
    """BEGIN IMMEDIATE ... COMMIT, retrying only the BEGIN on a busy database."""
    for attempt in range(200):
        try:
            conn.execute("BEGIN IMMEDIATE")
            break
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc) and "busy" not in str(exc):
                raise
            time.sleep(0.05 + attempt * 0.01)
    else:
        raise sqlite3.OperationalError("could not take the state.db write lock")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def now() -> float:
    return time.time()


def log(conn, event, ticket=None, stage=None, backend=None, worker=None, detail=None,
        cost=0.0, duration=None) -> None:
    conn.execute(
        "INSERT INTO run_logs(ts, ticket_id, stage, backend, worker_id, event, detail, cost_usd, duration_s)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (now(), ticket, stage, backend, worker,
         event, json.dumps(detail, default=str) if detail is not None else None, cost, duration),
    )


def get(conn, ticket_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM ticket_state WHERE ticket_id=?", (ticket_id,)).fetchone()


def update(conn, ticket_id: str, **fields) -> None:
    fields["updated_at"] = now()
    for key, value in list(fields.items()):
        if isinstance(value, (list, dict)):
            fields[key] = json.dumps(value)
    sets = ", ".join(f"{k}=?" for k in fields)
    conn.execute(f"UPDATE ticket_state SET {sets} WHERE ticket_id=?", (*fields.values(), ticket_id))


def jload(value, default=None):
    if value in (None, ""):
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- file locks

def _overlap(a: str, b: str) -> bool:
    """Paths overlap when equal or when one is a directory prefix of the other."""
    a, b = a.strip("/"), b.strip("/")
    return a == b or a.startswith(b + "/") or b.startswith(a + "/") or a == "" or b == ""


def lock_conflicts(conn, ticket_id: str, scope: list[str]) -> list[tuple[str, str]]:
    rows = conn.execute("SELECT path, ticket_id FROM file_locks WHERE ticket_id<>?", (ticket_id,)).fetchall()
    return [(p, r["ticket_id"]) for p in scope for r in rows if _overlap(p, r["path"])]


def acquire_locks(conn, ticket_id: str, scope: list[str]) -> None:
    for path in scope:
        conn.execute("INSERT OR REPLACE INTO file_locks(path, ticket_id, acquired_at) VALUES (?,?,?)",
                     (path, ticket_id, now()))
    log(conn, "locks_acquired", ticket_id, detail=scope)


def release_locks(conn, ticket_id: str) -> None:
    held = [r["path"] for r in conn.execute("SELECT path FROM file_locks WHERE ticket_id=?", (ticket_id,))]
    conn.execute("DELETE FROM file_locks WHERE ticket_id=?", (ticket_id,))
    if held:
        log(conn, "locks_released", ticket_id, detail=held)


# ---------------------------------------------------------------- leases and claims

def recover_stale_leases(conn) -> list[str]:
    """Release jobs whose worker stopped renewing its lease. Must run inside a transaction."""
    stale = conn.execute(
        "SELECT ticket_id, claimed_by, stage FROM ticket_state"
        " WHERE claimed_by IS NOT NULL AND lease_expires_at IS NOT NULL AND lease_expires_at < ?",
        (now(),),
    ).fetchall()
    for row in stale:
        update(conn, row["ticket_id"], claimed_by=None, claim_backend=None, lease_expires_at=None)
        log(conn, "lease_expired", row["ticket_id"], row["stage"], worker=row["claimed_by"],
            detail={"released_from": row["claimed_by"]})
    return [r["ticket_id"] for r in stale]


def deps_satisfied(conn, row) -> bool:
    for dep in jload(row["depends_on"], []):
        dep_row = get(conn, dep)
        if dep_row is not None and dep_row["stage"] not in (MERGED, DONE):
            return False
    return True


def role_for(row) -> str:
    if row["stage"] == NEEDS_CODE:
        return f"coder_{row['area'] or 'backend'}"
    return STAGE_ROLE[row["stage"]]


def claim_next_job(conn, backend: str, worker_id: str, cfg, stages=None, lease_seconds=300):
    """Atomically pick and claim the best eligible job for this backend, or return None."""
    stages = stages or WORKER_STAGES
    solo = bool(cfg.solo_backend)
    with immediate(conn):
        recover_stale_leases(conn)
        placeholders = ",".join("?" * len(stages))
        order = " ".join(f"WHEN '{s}' THEN {i}" for i, s in enumerate(stages))
        rows = conn.execute(
            f"SELECT * FROM ticket_state WHERE stage IN ({placeholders}) AND claimed_by IS NULL"
            f" ORDER BY CASE stage {order} END, priority, doc_order",
            stages,
        ).fetchall()
        busy = conn.execute(
            "SELECT COUNT(*) FROM ticket_state WHERE claim_backend=?", (backend,)).fetchone()[0]
        limit = cfg.data["backends"].get(backend, {}).get("max_concurrent")
        if limit is not None and busy >= int(limit):
            return None
        for row in rows:
            stage = row["stage"]
            if stage != NEEDS_PR_AND_CI:
                if backend not in cfg.backends_for_role(role_for(row)):
                    continue
                if stage == NEEDS_REVIEW and not solo and row["coder_backend"] == backend:
                    continue                       # cross-model review
            if not deps_satisfied(conn, row):
                continue
            scope = jload(row["file_scope"], [])
            holds = conn.execute("SELECT COUNT(*) FROM file_locks WHERE ticket_id=?",
                                 (row["ticket_id"],)).fetchone()[0]
            if stage == NEEDS_CODE and not holds:
                wanted = list(scope) + ([MIGRATION_LOCK] if row["requires_db_migration"] else [])
                if lock_conflicts(conn, row["ticket_id"], wanted):
                    continue
                if wanted:
                    acquire_locks(conn, row["ticket_id"], wanted)
            elif row["requires_db_migration"] and stage != NEEDS_PLAN:
                mine = conn.execute("SELECT ticket_id FROM file_locks WHERE path=?",
                                    (MIGRATION_LOCK,)).fetchone()
                if mine and mine["ticket_id"] != row["ticket_id"]:
                    continue
                if not mine:
                    acquire_locks(conn, row["ticket_id"], [MIGRATION_LOCK])
            update(conn, row["ticket_id"], claimed_by=worker_id, claim_backend=backend,
                   lease_expires_at=now() + lease_seconds)
            log(conn, "claim", row["ticket_id"], stage, backend, worker_id,
                detail={"attempt": row["coder_retries"], "audit_cycle": row["audit_cycles"]})
            return get(conn, row["ticket_id"])
    return None


def renew_lease(conn, ticket_id: str, worker_id: str, lease_seconds: int) -> bool:
    with immediate(conn):
        row = get(conn, ticket_id)
        if row is None or row["claimed_by"] != worker_id:
            return False
        update(conn, ticket_id, lease_expires_at=now() + lease_seconds)
        return True


def finish(conn, ticket_id: str, worker_id: str, new_stage: str, event: str, detail=None,
           backend=None, cost=0.0, duration=None, **fields) -> bool:
    """Move a claimed ticket to its next stage and release the claim, if we still own it."""
    with immediate(conn):
        row = get(conn, ticket_id)
        if row is None or row["claimed_by"] != worker_id:
            log(conn, "lost_claim", ticket_id, row["stage"] if row else None, backend, worker_id)
            return False
        update(conn, ticket_id, stage=new_stage, claimed_by=None, claim_backend=None,
               lease_expires_at=None, cost_usd=(row["cost_usd"] or 0) + cost, **fields)
        if new_stage in (MERGED, DONE, BLOCKED):
            release_locks(conn, ticket_id)
        log(conn, event, ticket_id, row["stage"], backend, worker_id,
            detail={"to": new_stage, **(detail or {})}, cost=cost, duration=duration)
        return True


def is_drained(conn) -> bool:
    """True when no ticket can move any more without a person."""
    return not (set(active_ids(conn)) - stuck_tickets(conn))


def active_ids(conn) -> list[str]:
    return [r["ticket_id"] for r in conn.execute(
        f"SELECT ticket_id FROM ticket_state WHERE stage IN ({','.join('?' * len(ACTIVE_STAGES))})",
        ACTIVE_STAGES)]


def stuck_tickets(conn) -> set[str]:
    """Active tickets that can never finish without a person: some dependency is blocked, waits
    on a blocked ticket, or sits in a dependency cycle."""
    stages = {r["ticket_id"]: r["stage"] for r in conn.execute("SELECT ticket_id, stage FROM ticket_state")}
    deps = {r["ticket_id"]: jload(r["depends_on"], []) for r in conn.execute(
        "SELECT ticket_id, depends_on FROM ticket_state")}
    active = set(active_ids(conn))
    can_finish: set[str] = set()
    changed = True
    while changed:                       # a ticket can finish once every dependency is done or can finish
        changed = False
        for tid in active - can_finish:
            if all(stages.get(d) in (MERGED, DONE, None) or d in can_finish for d in deps[tid]):
                can_finish.add(tid)
                changed = True
    return active - can_finish


def register_worker(conn, worker_id: str, backend: str, mode: str) -> None:
    with immediate(conn):
        conn.execute(
            "INSERT OR REPLACE INTO workers(worker_id, backend, pid, host, mode, started_at, last_seen, status)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (worker_id, backend, os.getpid(), socket.gethostname(), mode, now(), now(), "running"))


def heartbeat(conn, worker_id: str, status: str = "running") -> None:
    with immediate(conn):
        conn.execute("UPDATE workers SET last_seen=?, status=? WHERE worker_id=?", (now(), status, worker_id))


def set_fact(conn, key: str, value, ticket_id: str | None = None) -> None:
    with immediate(conn):
        conn.execute("INSERT OR REPLACE INTO runtime_facts(key, value, ticket_id, updated_at) VALUES (?,?,?,?)",
                     (key, json.dumps(value) if not isinstance(value, str) else value, ticket_id, now()))
