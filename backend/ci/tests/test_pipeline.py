# SPDX-License-Identifier: AGPL-3.0-only
"""The pipeline's own checks, on disposable repositories."""
from __future__ import annotations

import re
import subprocess
import tarfile
import tempfile
import unittest
from datetime import date
from pathlib import Path

from backend.ci import advisories, promotion_check, release_bundle, secret_scan
from backend.ci.repository import ROOT

# Built from parts, so this file does not match its own rules.
PLANTED = {
    "private-key": "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
    "aws-access-key": "AKIA" + "Q" * 16,
    "github-token": "ghp_" + "a1" * 18,
    "slack-token": "xoxb-" + "1234567890-abcdefghijkl",
    "google-api-key": "AIza" + "b" * 35,
    "model-api-key": "sk-ant-" + "c" * 40,
    "payment-live-key": "sk_live_" + "d" * 24,
    "url-password": "postgresql://bio:" + "hunter2hunter2" + "@db.internal/bio",
}


class Repository(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q")

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *identity, *args], cwd=self.root, check=True, capture_output=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message="c"):
        self.git("add", "-A", "-f")
        self.git("commit", "-q", "-m", message)


class SecretScan(Repository):
    def test_every_rule_catches_a_planted_secret(self):
        self.assertEqual(set(PLANTED), set(secret_scan.RULES))
        for rule, value in PLANTED.items():
            with self.subTest(rule):
                self.assertIn(rule, list(secret_scan.scan_text(f'value = "{value}"')))

    def test_placeholders_are_not_secrets(self):
        for line in ("postgresql://bio:${BIO_PGPASSWORD}@db/bio", "postgresql://bio:<password>@db/bio",
                     "https://example.org/path", "sk-" + "short"):
            with self.subTest(line):
                self.assertEqual(list(secret_scan.scan_text(line)), [])

    def test_tree_finding_names_the_line_without_the_secret(self):
        self.write("a/settings.py", f"x = 1\nkey = '{PLANTED['aws-access-key']}'\n")
        self.commit()
        findings = secret_scan.scan_tree(self.root)
        self.assertEqual(findings, [("a/settings.py:2", "aws-access-key")])
        self.assertNotIn(PLANTED["aws-access-key"], repr(findings))

    def test_a_deleted_secret_stays_in_history(self):
        self.write("note.txt", PLANTED["github-token"] + "\n")
        self.commit()
        (self.root / "note.txt").unlink()
        self.commit()
        self.assertEqual(secret_scan.scan_tree(self.root), [])
        self.assertEqual([f.rule for f in secret_scan.scan_history(self.root)], ["github-token"])

    def test_environment_files_fail_except_the_example(self):
        for name in (".env", "deploy/.env.production", ".env.example"):
            self.write(name, "A=\n")
        self.commit()
        found = sorted(f.where for f in secret_scan.scan_tree(self.root))
        self.assertEqual(found, [".env", "deploy/.env.production"])
        self.assertEqual(len(secret_scan.scan_history(self.root)), 2)

    @unittest.skipUnless((ROOT / ".git").exists(), "needs the Git checkout")
    def test_this_repository_passes(self):
        self.assertEqual(secret_scan.scan_tree(ROOT), [])


class Advisories(unittest.TestCase):
    ENTRY = {"id": "GHSA-x", "package": "Some_Pkg", "version": "1.0", "reason": "why", "until": "2027-01-31"}
    FOUND = [("some-pkg", "1.0", "GHSA-x")]

    def test_an_unlisted_advisory_fails(self):
        self.assertEqual(advisories.check(self.FOUND, [], date(2027, 1, 1)), ["GHSA-x: some-pkg 1.0"])

    def test_an_accepted_advisory_passes_until_its_date(self):
        self.assertEqual(advisories.check(self.FOUND, [self.ENTRY], date(2027, 1, 31)), [])
        self.assertIn("expired", advisories.check(self.FOUND, [self.ENTRY], date(2027, 2, 1))[0])

    def test_acceptance_is_for_one_version(self):
        problems = advisories.check([("some-pkg", "1.1", "GHSA-x")], [self.ENTRY], date(2027, 1, 1))
        self.assertEqual(len(problems), 2)  # new version unaccepted, old entry unused

    def test_acceptance_needs_a_reason(self):
        entry = {**self.ENTRY, "reason": ""}
        self.assertIn("without a reason", advisories.check(self.FOUND, [entry], date(2027, 1, 1))[0])

    def test_an_incomplete_answer_is_refused(self):
        packages = [("a", "1"), ("b", "2")]
        for answer in ({}, {"results": [{}]}, {"results": [{}, {"next_page_token": "t"}]}):
            with self.subTest(answer), self.assertRaises(ValueError):
                advisories.published(packages, lambda body, answer=answer: answer)

    def test_pins_cover_both_locks(self):
        names = {name for name, _ in advisories.pinned_packages(ROOT)}
        self.assertLessEqual({"django", "psycopg-binary", "restrictedpython", "flatbuffers"}, names)
        listed = re.findall(r"^[A-Za-z0-9]\S*==", (ROOT / "backend/webapp/requirements.lock.txt").read_text(), re.M)
        self.assertGreaterEqual(len(names), len(listed))


class Delivery(Repository):
    def setUp(self):
        super().setUp()
        self.write("backend/app.py", "print(1)\n")
        self.write(".gitignore", "frontend/dist/\n")
        self.write("frontend/package.json", "{}\n")
        self.commit()
        self.write("frontend/dist/index.html", "<!doctype html>\n")
        self.out = self.root.parent / "out"

    def test_bundle_holds_the_commit_and_the_site_and_repeats_exactly(self):
        self.write("local-notes.txt", "untracked\n")
        manifest = release_bundle.build(self.root, self.out, "candidate")
        again = release_bundle.build(self.root, self.out / "again", "candidate")
        self.assertEqual(manifest["sha256"], again["sha256"])
        with tarfile.open(self.out / manifest["archive"]) as tar:
            names = sorted(name.split("/", 1)[1] for name in tar.getnames())
        self.assertEqual(names, [".gitignore", "backend/app.py", "frontend/dist/index.html",
                                 "frontend/package.json"])

    def test_dev_only_files_are_left_out_and_block_promotion(self):
        self.assertEqual(promotion_check.dev_only_files(self.root), [])
        self.write("run-dev.sh", "#!/bin/sh\n")
        self.commit()
        self.assertEqual(promotion_check.dev_only_files(self.root), ["run-dev.sh"])
        manifest = release_bundle.build(self.root, self.out, "release")
        with tarfile.open(self.out / manifest["archive"]) as tar:
            self.assertFalse([name for name in tar.getnames() if "run-dev" in name])

    def test_source_maps_unbuilt_site_and_local_edits_are_refused(self):
        self.write("frontend/dist/assets/app.js.map", "{}")
        with self.assertRaisesRegex(ValueError, "source maps"):
            release_bundle.build(self.root, self.out, "candidate")
        (self.root / "frontend/dist/assets/app.js.map").unlink()
        self.write("backend/app.py", "print(2)\n")
        with self.assertRaisesRegex(ValueError, "differ from the commit"):
            release_bundle.build(self.root, self.out, "candidate")
        (self.root / "frontend/dist/index.html").unlink()
        self.git("checkout", "--", "backend/app.py")
        with self.assertRaisesRegex(ValueError, "not built"):
            release_bundle.build(self.root, self.out, "candidate")


class Workflows(unittest.TestCase):
    """The pipeline covers both branches, and every external action is pinned to a commit."""

    def workflows(self):
        return {p.name: p.read_text(encoding="utf-8") for p in (ROOT / ".github/workflows").glob("*.yml")}

    def test_actions_are_pinned(self):
        for name, text in self.workflows().items():
            for used in re.findall(r"uses:\s*(\S+)", text):
                with self.subTest(name, action=used):
                    self.assertTrue(used.startswith("./") or re.search(r"@[0-9a-f]{40}$", used))

    def test_dev_changes_are_checked(self):
        workflows = self.workflows()
        for name in ("backend-units.yml", "web-tests.yml", "engine-smoke.yml", "frontend.yml",
                     "security.yml", "delivery.yml"):
            with self.subTest(name):
                self.assertEqual(workflows[name].count("branches: [dev, main]"), 2)  # pull_request and push


if __name__ == "__main__":
    unittest.main()
