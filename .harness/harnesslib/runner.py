"""Worker loops, the merge daemon and autopilot."""
from __future__ import annotations

import os
import socket
import threading
import time
import traceback
import uuid

from . import backends, board, db, merge, sim
from .stages import Stages


def _say(who: str, text: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} [{who}] {text}", flush=True)


class Loop:
    """Claim -> run one stage in a fresh agent session -> record -> next, until drained or stopped."""

    def __init__(self, cfg, backend: str, poll: float, stop: threading.Event | None = None,
                 daemon: bool = False, once: bool = False, ticket: str | None = None):
        self.cfg, self.backend, self.poll, self.daemon, self.once, self.ticket = cfg, backend, poll, daemon, once, ticket
        self.stop = stop or threading.Event()
        self.worker_id = f"{backend}@{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:6]}"
        self.conn = db.connect(cfg.db_path)
        self.lease = int(cfg.data["leases"]["seconds"])
        self.errors = 0
        slots = 1 if daemon else int(cfg.backend(backend).get("max_concurrent", 1))
        self.slot = backends.ProcessSlot(cfg.db_path.parent / "slots", "merge-daemon" if daemon else backend, slots)

    def stages(self):
        if self.daemon:
            return [db.NEEDS_PR_AND_CI]
        return db.WORKER_STAGES

    def runner(self):
        if self.cfg.dry_run:
            return sim.SimDelivery(self.cfg, self.conn, self.worker_id) if self.daemon \
                else sim.SimStages(self.cfg, self.conn, self.backend, self.worker_id)
        return merge.Delivery(self.cfg, self.conn, self.worker_id) if self.daemon \
            else Stages(self.cfg, self.conn, self.backend, self.worker_id)

    def preflight(self) -> None:
        if self.cfg.dry_run:
            return
        if self.daemon:
            merge.preflight(self.cfg)
        else:
            backends.make(self.cfg, self.backend).preflight()

    def healthy(self) -> bool:
        if self.cfg.dry_run or self.daemon:
            return True
        return backends.make(self.cfg, self.backend).healthy()

    def run(self) -> int:
        self.preflight()
        mode = "daemon" if self.daemon else ("solo" if self.cfg.solo_backend else self.cfg.profile_name)
        db.register_worker(self.conn, self.worker_id, self.backend, mode)
        _say(self.worker_id, f"started ({mode}{', dry-run' if self.cfg.dry_run else ''})")
        try:
            while not self.stop.is_set():
                board.sync_queue(self.conn, self.cfg)           # picks up edits to JIRA_BREAKDOWN.md
                db.heartbeat(self.conn, self.worker_id)
                if not self.healthy():
                    _say(self.worker_id, "backend unhealthy; not claiming")
                    self.stop.wait(self.poll)
                    continue
                if not self.slot.try_acquire():
                    self.stop.wait(self.poll)
                    continue
                try:
                    row = db.claim_next_job(self.conn, self.backend, self.worker_id, self.cfg,
                                            self.stages(), self.lease)
                    if row is not None and self.ticket and row["ticket_id"] != self.ticket:
                        self._release(row, "not the requested ticket")
                        row = None
                    if row is None:
                        if db.is_drained(self.conn):
                            _say(self.worker_id, "queue drained: every ticket is merged, done or waiting for a person")
                            return 0
                        self.slot.release()
                        self.stop.wait(self.poll)
                        continue
                    self._execute(row)
                finally:
                    self.slot.release()
                if self.once:
                    return 0
            return 0
        finally:
            db.heartbeat(self.conn, self.worker_id, "stopped")
            _say(self.worker_id, "stopped")

    def _release(self, row, why: str) -> None:
        with db.immediate(self.conn):
            current = db.get(self.conn, row["ticket_id"])
            if current and current["claimed_by"] == self.worker_id:
                db.update(self.conn, row["ticket_id"], claimed_by=None, claim_backend=None, lease_expires_at=None)
                db.log(self.conn, "released", row["ticket_id"], row["stage"], self.backend, self.worker_id,
                       detail={"why": why})

    def _execute(self, row) -> None:
        tid, stage = row["ticket_id"], row["stage"]
        _say(self.worker_id, f"{tid} {stage}")
        lost = threading.Event()
        done = threading.Event()

        def keep_lease():
            beat = int(self.cfg.data["leases"]["heartbeat_seconds"]) if not self.cfg.dry_run else 1
            conn = db.connect(self.cfg.db_path)
            while not done.wait(beat):
                if not db.renew_lease(conn, tid, self.worker_id, self.lease):
                    lost.set()
                    return

        heart = threading.Thread(target=keep_lease, daemon=True)
        heart.start()
        start = time.time()
        try:
            outcome = self.runner().run(row)
        except backends.BackendUnavailable as exc:
            done.set()
            self._release(row, str(exc))
            _say(self.worker_id, f"STOPPING: {exc}")
            self.stop.set()
            raise SystemExit(3)
        except KeyboardInterrupt:
            done.set()
            self._release(row, "interrupted")
            raise
        except Exception as exc:                          # a harness bug must not lose the ticket
            done.set()
            self.errors += 1
            with db.immediate(self.conn):
                db.log(self.conn, "error", tid, stage, self.backend, self.worker_id,
                       detail={"error": repr(exc), "trace": traceback.format_exc()[-4000:]})
            self._release(row, f"harness error: {exc!r}")
            _say(self.worker_id, f"{tid} harness error: {exc!r}")
            self.stop.wait(self.poll)
            return
        done.set()
        if lost.is_set():
            _say(self.worker_id, f"{tid} lease lost; result discarded")
            return
        ok = db.finish(self.conn, tid, self.worker_id, outcome.stage, outcome.event, outcome.detail,
                       backend=self.backend, cost=outcome.cost, duration=time.time() - start, **outcome.fields)
        _say(self.worker_id, f"{tid} {stage} -> {outcome.stage}" + ("" if ok else " (claim lost)"))


def autopilot(cfg, backend_names: list[str], poll: float, merge_poll: float, ticket: str | None = None) -> int:
    stop = threading.Event()
    loops = [Loop(cfg, name, poll, stop, ticket=ticket) for name in backend_names]
    loops.append(Loop(cfg, "merge-daemon", merge_poll, stop, daemon=True))
    for loop in loops:
        loop.preflight()
    results: dict[str, int] = {}

    def body(loop):
        try:
            results[loop.worker_id] = loop.run()
        except SystemExit as exc:
            results[loop.worker_id] = int(exc.code or 0)
        except Exception:
            traceback.print_exc()
            results[loop.worker_id] = 1

    threads = [threading.Thread(target=body, args=(l,), name=l.worker_id) for l in loops]
    for t in threads:
        t.start()
    try:
        for t in threads:
            while t.is_alive():
                t.join(0.5)
    except KeyboardInterrupt:
        stop.set()
        for t in threads:
            t.join()
    return max(results.values(), default=0)
