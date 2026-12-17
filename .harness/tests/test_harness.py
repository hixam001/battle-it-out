"""Harness tests. Run: python3 .harness/tests/run.py  (uses uv for PyYAML when needed)."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HARNESS))

from harnesslib import board, config, db, docsync, validators  # after sys.path is set
from harnesslib.util import extract_json, validate


def make_cfg(tmp: Path, profile="squad"):
    cfg = config.load(profile)
    cfg.data["paths"]["state_db"] = str(tmp / "state.db")
    cfg.data["paths"]["board"] = str(tmp / "BOARD.yaml")
    return cfg


def add(conn, tid, stage=db.NEEDS_PLAN, deps=(), scope=(), area="backend", migration=0, coder=None, order=0):
    with db.immediate(conn):
        conn.execute(
            "INSERT INTO ticket_state(ticket_id, title, stage, depends_on, file_scope, area, requires_db_migration,"
            " coder_backend, doc_order, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (tid, tid, stage, json.dumps(list(deps)), json.dumps(list(scope)), area, migration, coder, order,
             time.time(), time.time()))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cfg = make_cfg(self.tmp)
        self.conn = db.connect(self.cfg.db_path)
        db.init_schema(self.conn)

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


class BacklogParsing(unittest.TestCase):
    def test_every_ticket_row_is_parsed_with_dependencies(self):
        cfg = config.load()
        tickets = {t["ticket_id"]: t for t in board.parse(cfg.path("backlog"), cfg.data["queue"])}
        self.assertGreaterEqual(len(tickets), 60)
        self.assertIn("BIO-809", tickets["BIO-810"]["depends_on"])
        self.assertEqual(tickets["BIO-807"]["depends_on"], ["BIO-801", "BIO-802", "BIO-803", "BIO-804", "BIO-805"])
        self.assertTrue(all(t["title"] for t in tickets.values()))

    def test_classification(self):
        cfg = config.load()
        q, areas = cfg.data["queue"], cfg.data["areas"]
        tickets = {t["ticket_id"]: t for t in board.parse(cfg.path("backlog"), q)}
        self.assertEqual(board.classify(tickets["BIO-501"], q, areas)["stage"], db.DONE)
        self.assertEqual(board.classify(tickets["BIO-401"], q, areas)["stage"], db.BLOCKED)
        self.assertEqual(board.classify(tickets["BIO-810"], q, areas)["stage"], db.NEEDS_PLAN)
        self.assertEqual(board.classify(tickets["BIO-807"], q, areas)["stage"], db.BLOCKED)   # pilot = people
        self.assertEqual(board.classify(tickets["BIO-705"], q, areas)["area"], "frontend")


class Claims(Base):
    def test_concurrent_claims_never_duplicate(self):
        for i in range(40):
            add(self.conn, f"T-{i:02d}", order=i)
        claimed, errors = [], []

        def worker(n):
            conn = db.connect(self.cfg.db_path)
            backend = ["claude", "antigravity", "local_qwen"][n % 3]
            try:
                while True:
                    row = db.claim_next_job(conn, backend, f"w{n}", self.cfg)
                    if row is None:
                        if not conn.execute("SELECT 1 FROM ticket_state WHERE claimed_by IS NULL AND stage=?",
                                            (db.NEEDS_PLAN,)).fetchone():
                            return
                        time.sleep(0.01)
                        continue
                    claimed.append(row["ticket_id"])
                    db.finish(conn, row["ticket_id"], f"w{n}", db.MERGED, "merged")
            except Exception as exc:   # surfaced below
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(9)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(errors, [])
        self.assertEqual(sorted(claimed), sorted(set(claimed)))
        self.assertEqual(len(claimed), 40)

    def test_in_flight_work_first(self):
        add(self.conn, "PLAN", order=0)
        add(self.conn, "AUDIT", stage=db.NEEDS_AUDIT, order=5)
        self.assertEqual(db.claim_next_job(self.conn, "claude", "w", self.cfg)["ticket_id"], "AUDIT")

    def test_file_scope_locks_gate_code_claims(self):
        add(self.conn, "A", db.NEEDS_CODE, scope=["backend/webapp/views.py"])
        add(self.conn, "B", db.NEEDS_CODE, scope=["backend/webapp/"], order=1)
        first = db.claim_next_job(self.conn, "local_qwen", "w1", self.cfg)
        self.assertEqual(first["ticket_id"], "A")
        self.assertIsNone(db.claim_next_job(self.conn, "claude", "w2", self.cfg))   # B overlaps A's lock
        db.finish(self.conn, "A", "w1", db.MERGED, "merged")
        self.assertEqual(db.claim_next_job(self.conn, "claude", "w2", self.cfg)["ticket_id"], "B")

    def test_migrations_are_serialised(self):
        add(self.conn, "M1", db.NEEDS_CODE, scope=["a.py"], migration=1)
        add(self.conn, "M2", db.NEEDS_CODE, scope=["b.py"], migration=1, order=1)
        self.assertEqual(db.claim_next_job(self.conn, "claude", "w1", self.cfg)["ticket_id"], "M1")
        self.assertIsNone(db.claim_next_job(self.conn, "local_qwen", "w2", self.cfg))

    def test_cross_model_review(self):
        add(self.conn, "R", db.NEEDS_REVIEW, coder="claude")
        self.assertIsNone(db.claim_next_job(self.conn, "claude", "w1", self.cfg))
        self.assertEqual(db.claim_next_job(self.conn, "antigravity", "w2", self.cfg)["ticket_id"], "R")

    def test_solo_may_review_its_own_code(self):
        self.cfg.data["profiles"]["__solo__"] = {"solo": "claude"}
        self.cfg.profile_name = "__solo__"
        add(self.conn, "R", db.NEEDS_REVIEW, coder="claude")
        self.assertEqual(db.claim_next_job(self.conn, "claude", "w1", self.cfg)["ticket_id"], "R")

    def test_dependencies_gate_claims(self):
        add(self.conn, "DEP")
        add(self.conn, "CHILD", deps=["DEP"], order=1)
        row = db.claim_next_job(self.conn, "claude", "w1", self.cfg)
        self.assertEqual(row["ticket_id"], "DEP")
        self.assertIsNone(db.claim_next_job(self.conn, "local_qwen", "w2", self.cfg))

    def test_max_concurrent_per_backend(self):
        add(self.conn, "A")
        add(self.conn, "B", order=1)
        self.assertIsNotNone(db.claim_next_job(self.conn, "local_qwen", "w1", self.cfg))
        self.assertIsNone(db.claim_next_job(self.conn, "local_qwen", "w2", self.cfg))   # max_concurrent: 1

    def test_stale_lease_returns_to_pool(self):
        add(self.conn, "A")
        db.claim_next_job(self.conn, "claude", "dead", self.cfg, lease_seconds=-1)
        row = db.claim_next_job(self.conn, "antigravity", "alive", self.cfg)
        self.assertEqual(row["claimed_by"], "alive")
        events = [r["event"] for r in self.conn.execute("SELECT event FROM run_logs")]
        self.assertIn("lease_expired", events)
        self.assertFalse(db.finish(self.conn, "A", "dead", db.MERGED, "merged"))   # the dead worker lost it

    def test_drain_detection_handles_blocked_chains_and_cycles(self):
        add(self.conn, "BLK", db.BLOCKED)
        add(self.conn, "WAIT", deps=["BLK"])
        add(self.conn, "WAIT2", deps=["WAIT"])
        add(self.conn, "C1", deps=["C2"])
        add(self.conn, "C2", deps=["C1"])
        self.assertTrue(db.is_drained(self.conn))
        add(self.conn, "FREE")
        self.assertFalse(db.is_drained(self.conn))


class Validators(unittest.TestCase):
    DIFF = """diff --git a/backend/webapp/views.py b/backend/webapp/views.py
--- a/backend/webapp/views.py
+++ b/backend/webapp/views.py
@@ -1,2 +1,3 @@
 def view(request):
+    team = Team.objects.get(id=request.GET["id"])  # TODO tighten
     return ok()
"""

    def setUp(self):
        self.cfg = config.load()

    def test_scope_and_protected_documents(self):
        problems = validators.scope_violations(self.cfg, ["backend/webapp/views.py", "handoff.md", "frontend/x.ts",
                                                          ".github/workflows/a.yml"], ["backend/webapp/"])
        self.assertEqual(len(problems), 3)

    def test_shortcuts_in_added_lines(self):
        found = validators.shortcut_violations(self.cfg, self.DIFF)
        self.assertEqual(len(found), 1)
        self.assertIn("TODO", found[0])

    def test_ungrounded_review_findings_are_dropped(self):
        real = {"file": "backend/webapp/views.py", "quote": 'Team.objects.get(id=request.GET["id"])'}
        fake = {"file": "backend/webapp/views.py", "quote": "Team.objects.filter(owner=user)"}
        kept, dropped = validators.ground_findings([real, fake], self.DIFF)
        self.assertEqual((kept, dropped), ([real], [fake]))


class Parsing(unittest.TestCase):
    def test_extract_last_matching_json(self):
        text = 'thinking {"a": 1}\n```json\n{"verdict": "APPROVED", "findings": []}\n```'
        self.assertEqual(extract_json(text, ["verdict"])["verdict"], "APPROVED")

    def test_schemas_validate(self):
        schema = json.loads((HARNESS / "schemas/review.schema.json").read_text())
        self.assertEqual(validate(schema, {"verdict": "APPROVED", "findings": [], "checked": ["a", "b", "c"]}), [])
        self.assertTrue(validate(schema, {"verdict": "MAYBE", "findings": [], "checked": []}))


class DocSync(unittest.TestCase):
    def test_status_documents_follow_repository_formats(self):
        root = config.repo_root()
        tmp = Path(tempfile.mkdtemp())
        try:
            for rel in ("CHANGELOG.md", "handoff.md", "docs/CHANGE_NOTICES.md", "docs/PROJECT_MEMORY.md",
                        "docs/REQUIREMENTS_COVERAGE.md", "docs/JIRA_BREAKDOWN.md"):
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(root / rel, tmp / rel)
            before = (tmp / "docs/REQUIREMENTS_COVERAGE.md").read_text()
            cn = docsync.next_cn(tmp)
            coder = {"summary": "Fixes SEC-023.", "changelog": {"section": "Security", "title": "Upload check",
                                                                  "text": "Uploads are checked again (CN-XXX)."},
                     "task_log": ["Changed: x.", "Checks: y."], "change_notice": "- Why: z.",
                     "memory_bullet": "fixes SEC-023.", "coverage_updates": [],
                     "jira_state_today": "**Implemented (CN-XXX):** done"}
            touched = docsync.apply(tmp, "BIO-810", "Fix the audit findings", coder, cn, "2026-12-17")
            log = (tmp / "CHANGELOG.md").read_text()
            self.assertIn(f"- **Upload check (BIO-810, CN-{cn}):** Uploads are checked again (CN-{cn}).", log)
            self.assertLess(log.index("### Security"), log.index("## [Unreleased]") + 400)
            self.assertTrue((tmp / "handoff.md").read_text().rstrip().split("\n### ")[-1]
                            .startswith(f"2026-12-17 — BIO-810 / CN-{cn}: Fix the audit findings"))
            self.assertIn(f"## CN-{cn} (2026-12-17): Fix the audit findings", (tmp / "docs/CHANGE_NOTICES.md").read_text())
            self.assertEqual(docsync.next_cn(tmp), cn + 1)
            self.assertIn(f"| BIO-810 |", (tmp / "docs/JIRA_BREAKDOWN.md").read_text())
            self.assertIn(f"**Implemented (CN-{cn}):** done", (tmp / "docs/JIRA_BREAKDOWN.md").read_text())
            self.assertIn("updated: 2026-12-17", (tmp / "docs/PROJECT_MEMORY.md").read_text())
            self.assertNotIn("docs/REQUIREMENTS_COVERAGE.md", touched)
            # A coverage update changes the row and the summary counts, nothing else.
            docsync._coverage(tmp / "docs/REQUIREMENTS_COVERAGE.md",
                              [{"requirement_id": "SRD-001", "status": "PARTIAL", "gap": "test gap"}], str)
            after = (tmp / "docs/REQUIREMENTS_COVERAGE.md").read_text()
            done_before = int(before.split("| DONE | ")[1].split(" ")[0])
            self.assertIn(f"| DONE | {done_before - 1} |", after)
            self.assertIn("| SRD-001 | Battlecode engine stays the game simulation | Provides | **PARTIAL** |", after)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class Wipe(unittest.TestCase):
    def test_removes_read_only_uploads(self):
        from harnesslib.stages import wipe
        root = Path(tempfile.mkdtemp())
        upload = root / "data/submissions/team-v1"
        upload.mkdir(parents=True)
        (upload / "bot.py").write_text("x")
        (upload / "bot.py").chmod(0o444)
        upload.chmod(0o555)
        wipe(root)
        self.assertFalse(root.exists())
        wipe(root)  # a missing folder is fine


if __name__ == "__main__":
    unittest.main()
