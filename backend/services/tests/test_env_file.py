# SPDX-License-Identifier: AGPL-3.0-only
"""The `.env` loader and the committed example (BIO-811)."""
import os
import re
import tempfile
import unittest
from pathlib import Path

from backend.services import env_file as E

BACKEND = E.ROOT / "backend"


class Loader(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / ".env"

    def write(self, text, mode=0o600):
        self.path.write_text(text, encoding="utf-8")
        self.path.chmod(mode)

    def test_fills_only_what_is_not_set(self):
        self.write("# comment\n\nBIO_PGHOST=db\nexport BIO_PGUSER='bio user'\nBIO_PGPASSWORD=\"a=b # c\"\n"
                   "BIO_PGPORT=\nBIO_PGDATABASE=fromfile\n")
        environ = {"BIO_PGDATABASE": "already"}
        self.assertEqual(E.load(self.path, environ), ["BIO_PGHOST", "BIO_PGUSER", "BIO_PGPASSWORD"])
        self.assertEqual(environ, {"BIO_PGDATABASE": "already", "BIO_PGHOST": "db", "BIO_PGUSER": "bio user",
                                   "BIO_PGPASSWORD": "a=b # c"})

    def test_refuses_a_file_others_can_reach(self):
        for mode in (0o640, 0o604, 0o620, 0o602):
            with self.subTest(oct(mode)):
                self.write("BIO_PGHOST=db\n", mode)
                environ = {}
                with self.assertRaisesRegex(E.EnvFileError, "chmod 600"):
                    E.load(self.path, environ)
                self.assertEqual(environ, {})

    def test_refuses_other_names_without_repeating_values(self):
        for line in ("PATH=/tmp/hostile", "LD_PRELOAD=x.so", "BIO_PGHOST", "bio_pghost=hostile-value"):
            with self.subTest(line):
                self.write(f"BIO_PGUSER=bio\n{line}\n")
                environ = {}
                with self.assertRaises(E.EnvFileError) as caught:
                    E.load(self.path, environ)
                self.assertNotIn("hostile", str(caught.exception))
                self.assertEqual(environ, {})

    def test_refuses_a_directory(self):
        self.path.mkdir()
        with self.assertRaises((E.EnvFileError, IsADirectoryError)):
            E.load(self.path, {})

    def test_no_file_and_the_off_switch_add_nothing(self):
        self.assertEqual(E.load(self.path, {}), [])
        self.write("BIO_PGHOST=db\n")
        self.assertEqual(E.load(environ={"BIO_ENV_FILE": ""}), [])
        environ = {"BIO_ENV_FILE": str(self.path)}
        self.assertEqual(E.load(environ=environ), ["BIO_PGHOST"])


class Example(unittest.TestCase):
    """`.env.example` lists every setting the code reads from the environment, and holds no value."""

    # Set by tests and build scripts for themselves, not by an operator.
    INTERNAL = {"BIO_INTEGRATION", "BIO_WORKER_IMAGE_READY"}

    def read_by_code(self):
        names = set()
        patterns = [r"environ(?:\.get\(|\[)\s*'(BIO_[A-Z0-9_]+)'", r'environ(?:\.get\(|\[)\s*"(BIO_[A-Z0-9_]+)"',
                    r"^[A-Z_]*(?:DATABASE|ENV) = ['\"](BIO_[A-Z0-9_]+)['\"]", r"process\.env\.(BIO_[A-Z0-9_]+)",
                    r"loadEnv\([^)]*\)\.(BIO_[A-Z0-9_]+)"]
        files = [path for path in BACKEND.rglob("*.py") if not {".venvs", ".cache", "tests"} & set(path.parts)
                 and not path.name.startswith("tests")]
        files += [E.ROOT / "frontend/prerender.mjs", E.ROOT / "frontend/playwright.config.ts",
                  E.ROOT / "frontend/vite.config.ts"]
        for path in files:
            text = path.read_text(encoding="utf-8")
            for pattern in patterns:
                names.update(re.findall(pattern, text, re.M))
        return names - self.INTERNAL

    def listed(self):
        text = (E.ROOT / ".env.example").read_text(encoding="utf-8")
        return dict(re.findall(r"^#? ?(BIO_[A-Z0-9_]+)=(.*)$", text, re.M))

    def test_every_setting_is_listed(self):
        found = self.read_by_code()
        self.assertGreater(len(found), 30)
        self.assertEqual(found - set(self.listed()), set())

    def test_no_setting_is_listed_that_nothing_reads(self):
        self.assertEqual(set(self.listed()) - self.read_by_code() - {"BIO_ENV_FILE"}, set())

    def test_the_example_holds_no_secret(self):
        for name, value in self.listed().items():
            if re.search("SECRET|PASSWORD|DSN", name):
                with self.subTest(name):
                    self.assertEqual(value, "")

    def test_the_example_loads_as_written(self):
        values = E.parse((E.ROOT / ".env.example").read_text(encoding="utf-8"))
        self.assertNotIn("BIO_WEB_SECRET_KEY", values)


if __name__ == "__main__":
    unittest.main()
