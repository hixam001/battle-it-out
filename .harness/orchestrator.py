#!/usr/bin/env python3
"""Battle It Out agent harness: shared memory, ticket queue, workers and the merge gate.

    python3 .harness/orchestrator.py init
    python3 .harness/orchestrator.py state summary
    python3 .harness/orchestrator.py run --profile multi_hybrid --dry-run
    python3 .harness/orchestrator.py worker --backend claude --poll 10
    python3 .harness/orchestrator.py merge-daemon --poll 5
    python3 .harness/orchestrator.py autopilot --backends antigravity,claude,local_qwen
    python3 .harness/orchestrator.py autopilot --backends local_qwen --solo
    python3 .harness/orchestrator.py selftest-concurrency

See .harness/README.md.
"""
from __future__ import annotations

import os
import sys

if os.environ.get("BIO_HARNESS_PATH"):            # restore the caller's PATH after the uv re-exec
    os.environ["PATH"] = os.environ.pop("BIO_HARNESS_PATH")

try:
    import yaml  # the harness depends on PyYAML only
    del yaml
except ImportError:                      # re-run under uv with PyYAML when the system Python lacks it
    import shutil
    if os.environ.get("BIO_HARNESS_REEXEC") != "1" and shutil.which("uv"):
        os.environ["BIO_HARNESS_REEXEC"] = "1"
        os.environ["BIO_HARNESS_PATH"] = os.environ.get("PATH", "")   # uv run reorders PATH
        os.execvp("uv", ["uv", "run", "--quiet", "--no-project", "--with", "pyyaml>=6", "python3",
                         os.path.abspath(__file__), *sys.argv[1:]])
    raise SystemExit("PyYAML is required: `pip install pyyaml` or install uv")

import argparse
import json
import subprocess
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from harnesslib import board, config, db, runner  # after sys.path is set
from harnesslib.util import build_context

TEMPLATE = """# <TICKET_ID> — <title>

Written by the harness from the coder's structured result (`.harness/schemas/code.schema.json`),
then extended by the reviewer, the live auditor and the merge gate. The merge gate turns it into
the CHANGELOG, handoff, change notice, project memory, coverage and Jira updates, and uses it as
the pull request body.

## Summary
## Files changed
## Tests added (acceptance criteria → test)
## Checks
## Review
## Live product audit
## Risks
## Decisions
"""

LINKS = {  # link -> target, relative to the repository root
    "AGENTS.md": ".harness/AGENTS.md",
    "CLAUDE.md": ".harness/AGENTS.md",
    ".agent/rules/harness.md": "../../.harness/AGENTS.md",
}


def open_db(cfg):
    conn = db.connect(cfg.db_path)
    db.init_schema(conn)
    return conn


# ---------------------------------------------------------------- init / sync / state

def cmd_init(cfg, args):
    for key in ("handoffs", "artifacts", "logs"):
        cfg.path(key).mkdir(parents=True, exist_ok=True)
    template = cfg.path("handoffs") / "TEMPLATE.md"
    if not template.exists():
        template.write_text(TEMPLATE)
    for link, target in LINKS.items():
        path = cfg.root / link
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink() or not path.exists():
            if path.is_symlink() and os.readlink(path) == target:
                continue
            path.unlink(missing_ok=True)
            path.symlink_to(target)
            print(f"linked {link} -> {target}")
        else:
            print(f"kept existing file {link} (not a symlink; not replaced)")
    conn = open_db(cfg)
    result = board.sync_queue(conn, cfg, force=True)
    print(f"state.db: {cfg.db_path.relative_to(cfg.root)}; board: {cfg.path('board').relative_to(cfg.root)}; "
          f"{result.get('total', 0)} tickets, {len(result['inserted'])} new")
    summary(conn, cfg)


def cmd_sync(cfg, args):
    conn = open_db(cfg)
    print(json.dumps(board.sync_queue(conn, cfg, force=True)))


def summary(conn, cfg, limit=20):
    rows = conn.execute("SELECT stage, COUNT(*) n FROM ticket_state GROUP BY stage").fetchall()
    counts = {r["stage"]: r["n"] for r in rows}
    order = db.ACTIVE_STAGES + db.TERMINAL_STAGES
    lines = [f"profile={cfg.profile_name} base={cfg.repo['pr_base_branch']} db={cfg.db_path.name}",
             "stages: " + " ".join(f"{s}={counts.get(s, 0)}" for s in order if counts.get(s))]
    live = conn.execute("SELECT worker_id, backend, status, last_seen FROM workers WHERE last_seen > ?",
                        (time.time() - 300,)).fetchall()
    lines.append("workers: " + (", ".join(f"{w['worker_id'].split('@')[0]}({w['status']})" for w in live) or "none"))
    active = conn.execute(
        f"SELECT * FROM ticket_state WHERE stage IN ({','.join('?' * len(db.ACTIVE_STAGES))})"
        " ORDER BY claimed_by IS NULL, priority, doc_order", db.ACTIVE_STAGES).fetchall()
    stuck_now = db.stuck_tickets(conn)
    active = [r for r in active if r["ticket_id"] not in stuck_now]
    for r in active[: limit - 7]:
        owner = f" by {r['claimed_by'].split('@')[0]}" if r["claimed_by"] else ""
        wait = "" if db.deps_satisfied(conn, r) else " waits:" + ",".join(db.jload(r["depends_on"], []))
        lines.append(f"  {r['ticket_id']:8} {r['stage']:15}{owner}{wait} retries={r['coder_retries']} {r['title'][:40]}")
    locks = conn.execute("SELECT ticket_id, COUNT(*) n FROM file_locks GROUP BY ticket_id").fetchall()
    lines.append("locks: " + (", ".join(f"{l['ticket_id']}:{l['n']}" for l in locks) or "none"))
    stuck = db.stuck_tickets(conn)
    if stuck:
        lines.append(f"stuck behind blocked tickets ({len(stuck)}): " + " ".join(sorted(stuck)[:12]))
    blocked = conn.execute("SELECT ticket_id FROM ticket_state WHERE stage=? ORDER BY doc_order", (db.BLOCKED,)).fetchall()
    lines.append(f"blocked ({len(blocked)}): " + " ".join(r["ticket_id"] for r in blocked[:14])
                 + (" …" if len(blocked) > 14 else ""))
    print("\n".join(lines[:limit]))


def cmd_state(cfg, args):
    conn = open_db(cfg)
    if args.action == "summary":
        board.sync_queue(conn, cfg)
        summary(conn, cfg)
    elif args.action == "lock":
        with db.immediate(conn):
            clash = db.lock_conflicts(conn, args.ticket, args.paths)
            if clash:
                raise SystemExit(f"locked by another ticket: {clash}")
            db.acquire_locks(conn, args.ticket, args.paths)
        print(f"locked {args.paths} for {args.ticket}")
    elif args.action == "unlock":
        with db.immediate(conn):
            db.release_locks(conn, args.ticket)
        print(f"released every lock of {args.ticket}")
    elif args.action == "fact":
        if args.value is None:
            row = conn.execute("SELECT value FROM runtime_facts WHERE key=?", (args.key,)).fetchone()
            print(row["value"] if row else "")
        else:
            db.set_fact(conn, args.key, args.value, args.ticket)
            print(f"{args.key} = {args.value}")
    elif args.action == "set-stage":
        if args.stage not in db.ACTIVE_STAGES + db.TERMINAL_STAGES:
            raise SystemExit(f"unknown stage {args.stage}")
        with db.immediate(conn):
            db.update(conn, args.ticket, stage=args.stage, claimed_by=None, claim_backend=None,
                      lease_expires_at=None, blocked_reason=args.reason)
            if args.stage in db.TERMINAL_STAGES:
                db.release_locks(conn, args.ticket)
            db.log(conn, "manual_stage", args.ticket, args.stage, detail={"reason": args.reason})
        print(f"{args.ticket} -> {args.stage}")
    elif args.action == "show":
        row = db.get(conn, args.ticket)
        if not row:
            raise SystemExit(f"no ticket {args.ticket}")
        print(json.dumps({k: row[k] for k in row.keys()}, indent=1, default=str))
        for log in conn.execute("SELECT * FROM run_logs WHERE ticket_id=? ORDER BY id DESC LIMIT 15", (args.ticket,)):
            print(time.strftime("%m-%d %H:%M:%S", time.localtime(log["ts"])), log["event"], log["stage"] or "",
                  log["backend"] or "", (log["detail"] or "")[:160])


# ---------------------------------------------------------------- routing preview (run --dry-run)

def cmd_run(cfg, args):
    conn = open_db(cfg)
    board.sync_queue(conn, cfg)
    if not args.dry_run:
        names = sorted({b for role, bs in cfg.profile.items() if role != "solo" for b in bs}) \
            or [cfg.solo_backend]
        names = names[: args.max_parallel] if args.max_parallel else names
        print(f"running {names} + merge-daemon for profile {cfg.profile_name}")
        return runner.autopilot(cfg, names, args.poll, 5, ticket=args.ticket)
    rows = conn.execute(
        f"SELECT * FROM ticket_state WHERE stage IN ({','.join('?' * len(db.ACTIVE_STAGES))})"
        " ORDER BY priority, doc_order", db.ACTIVE_STAGES).fetchall()
    if args.ticket:
        rows = [r for r in rows if r["ticket_id"] == args.ticket]
    stuck = db.stuck_tickets(conn)
    rows = sorted(rows, key=lambda r: (r["ticket_id"] in stuck, not db.deps_satisfied(conn, r)))
    print(f"profile {cfg.profile_name}{' (solo ' + cfg.solo_backend + ')' if cfg.solo_backend else ''}: "
          f"{len(rows)} actionable ticket(s); nothing is executed")
    sizes = {}
    shown = 0
    for r in rows:
        stage = r["stage"]
        role = "merge_gate" if stage == db.NEEDS_PR_AND_CI else db.role_for(r)
        cands = ["merge-daemon"] if role == "merge_gate" else cfg.backends_for_role(role)
        if role not in sizes and role != "merge_gate":
            sizes[role] = len(build_context(cfg, role, cfg.root))
        deps_ok = db.deps_satisfied(conn, r)
        scope = db.jload(r["file_scope"], [])
        clash = db.lock_conflicts(conn, r["ticket_id"], scope) if scope else []
        waiting = [d for d in db.jload(r["depends_on"], [])
                   if db.get(conn, d) is not None and db.get(conn, d)["stage"] not in (db.MERGED, db.DONE)]
        if r["ticket_id"] in stuck:
            gate = "stuck behind blocked work: waits on " + ",".join(waiting)
        elif not deps_ok:
            gate = "waits on " + ",".join(waiting)
        else:
            gate = f"lock clash {clash[:2]}" if clash else "READY"
        if shown < (args.max_parallel or 40):
            print(f"  {r['ticket_id']:8} {stage:15} role={role:15} backends={','.join(cands):30} "
                  f"context={sizes.get(role, 0):>6} chars  {gate}")
            shown += 1
    print("context slices per role:")
    for role in cfg.data["role_context"]:
        print(f"  {role:15} {len(build_context(cfg, role, cfg.root)):>7} chars from "
              f"{len(cfg.data['role_context'][role])} sources")
    return 0


# ---------------------------------------------------------------- loops

def cmd_worker(cfg, args):
    open_db(cfg)
    if args.solo:
        cfg = solo_cfg(cfg, args.backend)
    return runner.Loop(cfg, args.backend, args.poll, once=args.once, ticket=args.ticket).run()


def cmd_merge_daemon(cfg, args):
    open_db(cfg)
    return runner.Loop(cfg, "merge-daemon", args.poll, daemon=True, once=args.once).run()


def solo_cfg(cfg, backend):
    cfg.data["profiles"]["__solo__"] = {"solo": backend}
    cfg.profile_name = "__solo__"
    return cfg


def cmd_autopilot(cfg, args):
    names = [b.strip() for b in args.backends.split(",") if b.strip()]
    for name in names:
        cfg.backend(name)
    if args.solo:
        if len(names) != 1:
            raise SystemExit("--solo takes exactly one backend")
        cfg = solo_cfg(cfg, names[0])
    conn = open_db(cfg)
    if args.dry_run:
        reset_dryrun(cfg, conn)
    board.sync_queue(conn, cfg)
    return runner.autopilot(cfg, names, args.poll, args.merge_poll)


def cmd_status(cfg, args):
    conn = open_db(cfg)
    while True:
        if args.watch:
            print("\033[2J\033[H", end="")
        summary(conn, cfg, limit=args.limit)
        if not args.watch:
            return 0
        time.sleep(args.watch)


# ---------------------------------------------------------------- concurrency self-test

def reset_dryrun(cfg, conn):
    """Fresh dry-run queue: every ticket that is not finished is planned from scratch."""
    with db.immediate(conn):
        for table in ("ticket_state", "file_locks", "run_logs", "workers", "meta", "runtime_facts"):
            conn.execute(f"DELETE FROM {table}")
    board.sync_queue(conn, cfg, force=True)
    with db.immediate(conn):
        conn.execute("UPDATE ticket_state SET stage=?, blocked_reason=NULL WHERE stage=?", (db.NEEDS_PLAN, db.BLOCKED))


def add_synthetic(conn, count: int) -> None:
    """Extra simulated tickets with random dependencies, areas and migration flags (stress test)."""
    import random
    rng = random.Random(814)
    with db.immediate(conn):
        for n in range(count):
            deps = [f"SIM-{d:03d}" for d in rng.sample(range(n), k=min(n, rng.choice([0, 0, 1, 2])))]
            conn.execute(
                "INSERT INTO ticket_state(ticket_id, title, epic, doc_order, priority, stage, depends_on, area,"
                " requires_db_migration, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (f"SIM-{n:03d}", f"Synthetic ticket {n}", "synthetic", 1000 + n, rng.choice([0, 1, 2]),
                 db.NEEDS_PLAN, json.dumps(deps), rng.choice(["backend", "engine", "frontend"]),
                 int(rng.random() < 0.15), time.time(), time.time()))


def cmd_dryrun_reset(cfg, args):
    cfg.dry_run = True
    conn = open_db(cfg)
    reset_dryrun(cfg, conn)
    print("dry-run queue rebuilt:", dict(conn.execute("SELECT stage, COUNT(*) FROM ticket_state GROUP BY stage").fetchall()))


def cmd_selftest(cfg, args):
    cfg.dry_run = True
    conn = open_db(cfg)
    reset_dryrun(cfg, conn)
    add_synthetic(conn, args.synthetic)
    total = conn.execute("SELECT COUNT(*) FROM ticket_state WHERE stage=?", (db.NEEDS_PLAN,)).fetchone()[0]
    print(f"dry-run queue: {total} tickets; spawning {args.backends} workers + merge-daemon as separate processes")
    me = [sys.executable, os.path.abspath(__file__)]
    logs = cfg.path("logs") / "selftest"
    logs.mkdir(parents=True, exist_ok=True)
    commands = [(b, me + ["--profile", args.profile, "worker", "--backend", b, "--poll", "0.2", "--dry-run"])
                for b in args.backends.split(",")]
    commands.append(("merge-daemon", me + ["merge-daemon", "--poll", "0.2", "--dry-run"]))
    procs = []
    for i, (name, command) in enumerate(commands):
        out = open(logs / f"{i}-{name}.log", "w")
        procs.append((f"{i}-{name}", subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT, text=True), out))
    deadline = time.time() + args.timeout
    outputs = []
    for name, proc, out in procs:
        try:
            proc.wait(timeout=max(1, deadline - time.time()))
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        out.close()
        text = (logs / f"{name}.log").read_text()
        outputs.append((name, proc.returncode, text + ("" if proc.returncode is not None and proc.returncode >= 0 else "\n(TIMED OUT)")))
    return report(conn, outputs)


def report(conn, outputs) -> int:
    logs = conn.execute("SELECT * FROM run_logs ORDER BY id").fetchall()
    failures = []
    # 1. no double claims: a ticket is never claimed again before the previous claim ended
    open_claim = {}
    ends = {"loop_back", "planned", "coded", "reviewed", "audited", "merged", "blocked", "released",
            "lease_expired", "lost_claim"}
    for log in logs:
        t = log["ticket_id"]
        if log["event"] == "claim":
            if t in open_claim:
                failures.append(f"double claim of {t}: {open_claim[t]} then {log['worker_id']}")
            open_claim[t] = log["worker_id"]
        elif log["event"] in ends:
            open_claim.pop(t, None)
    # 2. no overlapping file locks held by two tickets at once
    held = {}
    for log in logs:
        paths = json.loads(log["detail"] or "[]") if log["event"] in ("locks_acquired", "locks_released") else []
        if log["event"] == "locks_acquired":
            for p in paths:
                for q, owner in held.items():
                    if owner != log["ticket_id"] and db._overlap(p, q):
                        failures.append(f"lock overlap {p} ({log['ticket_id']}) with {q} ({owner})")
                held[p] = log["ticket_id"]
        elif log["event"] == "locks_released":
            for p in paths:
                held.pop(p, None)
    # 3. dependencies: no ticket claimed before every dependency merged
    merged_at = {l["ticket_id"]: l["ts"] for l in logs if l["event"] == "merged"}
    for row in conn.execute("SELECT * FROM ticket_state"):
        first = next((l["ts"] for l in logs if l["event"] == "claim" and l["ticket_id"] == row["ticket_id"]), None)
        for dep in db.jload(row["depends_on"], []):
            dep_row = db.get(conn, dep)
            if first and dep_row and dep_row["stage"] != db.DONE and not (dep in merged_at and merged_at[dep] < first):
                failures.append(f"{row['ticket_id']} claimed before dependency {dep} merged")
    # 4. cross-model review outside solo mode
    for log in logs:
        if log["event"] == "reviewed":
            d = json.loads(log["detail"] or "{}")
            if d.get("coder") and d.get("reviewer") == d.get("coder"):
                failures.append(f"{log['ticket_id']} reviewed by its own coder backend {d['coder']}")
    # 5. per-backend concurrency never exceeds max_concurrent (local_qwen: 1)
    limits = {name: spec.get("max_concurrent", 1) for name, spec in config.load().data["backends"].items()}
    running, peak = {}, {}
    owner = {}
    for log in logs:
        t, b = log["ticket_id"], log["backend"]
        if log["event"] == "claim":
            owner[t] = b
            running[b] = running.get(b, 0) + 1
            peak[b] = max(peak.get(b, 0), running[b])
        elif log["event"] in ends and t in owner:
            ob = owner.pop(t)
            running[ob] -= 1
    for b, n in peak.items():
        if b in limits and n > limits[b]:
            failures.append(f"{b} ran {n} jobs at once (max_concurrent {limits[b]})")
    print(f"peak concurrent jobs per backend: {peak}")
    errors = [l for l in logs if l["event"] == "error"]
    sqlite_errors = sum("database is locked" in out or "OperationalError" in out for _, _, out in outputs)
    stages = dict(conn.execute("SELECT stage, COUNT(*) FROM ticket_state GROUP BY stage").fetchall())
    stuck = db.stuck_tickets(conn)
    active = len(set(db.active_ids(conn)) - stuck)
    claims = sum(1 for l in logs if l["event"] == "claim")
    by_backend = {}
    for l in logs:
        if l["event"] == "claim":
            by_backend[l["backend"]] = by_backend.get(l["backend"], 0) + 1
    print(f"claims: {claims} {by_backend}")
    print(f"final stages: {stages}; waiting on a blocked dependency: {len(stuck)}")
    print(f"loop-backs: {sum(1 for l in logs if l['event'] == 'loop_back')}, "
          f"breakers tripped: {sum(1 for l in logs if l['event'] == 'blocked')}, "
          f"harness errors: {len(errors)}, sqlite lock errors: {sqlite_errors}")
    for name, code, out in outputs:
        print(f"process {name}: exit {code}; last line: {out.strip().splitlines()[-1] if out.strip() else ''}")
        if code not in (0, None):
            failures.append(f"{name} exited {code}")
    if active:
        failures.append(f"{active} ticket(s) still in active stages: queue not drained")
    if errors or sqlite_errors:
        failures.append("errors occurred: " + "; ".join(json.loads(e["detail"])["error"] for e in errors[:3]))
    print("RESULT:", "PASS" if not failures else "FAIL")
    for f in failures[:30]:
        print("  -", f)
    return 0 if not failures else 1


# ---------------------------------------------------------------- argument parsing

def main(argv=None):
    p = argparse.ArgumentParser(prog="orchestrator.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--profile", help="routing profile from harness.yaml (default: active_profile)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create state.db, BOARD.yaml, handoff template and agent symlinks")
    sub.add_parser("sync", help="re-read docs/JIRA_BREAKDOWN.md into the queue")

    st = sub.add_parser("state", help="shared memory")
    st_sub = st.add_subparsers(dest="action", required=True)
    st_sub.add_parser("summary")
    lk = st_sub.add_parser("lock"); lk.add_argument("ticket"); lk.add_argument("paths", nargs="+")
    ul = st_sub.add_parser("unlock"); ul.add_argument("ticket")
    fa = st_sub.add_parser("fact"); fa.add_argument("key"); fa.add_argument("value", nargs="?")
    fa.add_argument("--ticket")
    ss = st_sub.add_parser("set-stage"); ss.add_argument("ticket"); ss.add_argument("stage")
    ss.add_argument("--reason")
    sh = st_sub.add_parser("show"); sh.add_argument("ticket")

    rn = sub.add_parser("run", help="route the queue for a profile (with --dry-run: preview only)")
    rn.add_argument("--ticket"); rn.add_argument("--max-parallel", type=int); rn.add_argument("--dry-run", action="store_true")
    rn.add_argument("--poll", type=float, default=10)

    wk = sub.add_parser("worker", help="claim and run stages continuously for one backend")
    wk.add_argument("--backend", required=True); wk.add_argument("--solo", action="store_true")
    wk.add_argument("--poll", type=float, default=8); wk.add_argument("--dry-run", action="store_true")
    wk.add_argument("--once", action="store_true"); wk.add_argument("--ticket")

    md = sub.add_parser("merge-daemon", help="serialized PR, CI and merge gate")
    md.add_argument("--poll", type=float, default=5); md.add_argument("--dry-run", action="store_true")
    md.add_argument("--once", action="store_true")

    ap = sub.add_parser("autopilot", help="workers for several backends plus the merge daemon, until drained")
    ap.add_argument("--backends", required=True); ap.add_argument("--solo", action="store_true")
    ap.add_argument("--poll", type=float, default=8); ap.add_argument("--merge-poll", type=float, default=5)
    ap.add_argument("--dry-run", action="store_true")

    stt = sub.add_parser("status", help="queue table (use --watch in tmux)")
    stt.add_argument("--watch", type=float, default=0); stt.add_argument("--limit", type=int, default=40)
    stt.add_argument("--dry-run", action="store_true", help="show the dry-run queue")

    sub.add_parser("dryrun-reset", help="rebuild the dry-run queue (every unfinished ticket planned afresh)")

    tst = sub.add_parser("selftest-concurrency", help="dry-run: separate worker processes on one state.db")
    tst.add_argument("--backends", default="antigravity,claude,local_qwen")
    tst.add_argument("--timeout", type=float, default=300)
    tst.add_argument("--synthetic", type=int, default=60, help="extra simulated tickets for load")

    for sp in (rn, wk, md, ap, stt, tst):
        sp.add_argument("--profile", dest="sub_profile", help="routing profile (same as the global --profile)")
    args = p.parse_args(argv)
    profile = getattr(args, "sub_profile", None) or args.profile
    if args.cmd == "selftest-concurrency" and not profile:
        profile = "squad"
    args.profile = profile or config.load().data.get("active_profile")
    # `run --dry-run` previews the real queue without changing it; the loops' --dry-run simulate
    # agents on a separate database.
    cfg = config.load(args.profile, dry_run=getattr(args, "dry_run", False) and args.cmd != "run")
    handler = {"init": cmd_init, "sync": cmd_sync, "state": cmd_state, "run": cmd_run, "worker": cmd_worker,
               "merge-daemon": cmd_merge_daemon, "autopilot": cmd_autopilot, "status": cmd_status,
               "selftest-concurrency": cmd_selftest, "dryrun-reset": cmd_dryrun_reset}[args.cmd]
    return handler(cfg, args) or 0


if __name__ == "__main__":
    sys.exit(main())
