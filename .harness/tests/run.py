#!/usr/bin/env python3
"""Run the harness tests, under uv with PyYAML if the system Python lacks it."""
import os
import shutil
import sys
import unittest
from pathlib import Path

if os.environ.get("BIO_HARNESS_PATH"):            # restore the caller's PATH after the uv re-exec
    os.environ["PATH"] = os.environ.pop("BIO_HARNESS_PATH")

try:
    import yaml
    del yaml
except ImportError:
    if os.environ.get("BIO_HARNESS_REEXEC") != "1" and shutil.which("uv"):
        os.environ["BIO_HARNESS_REEXEC"] = "1"
        os.environ["BIO_HARNESS_PATH"] = os.environ.get("PATH", "")   # uv run reorders PATH
        os.execvp("uv", ["uv", "run", "--quiet", "--no-project", "--with", "pyyaml>=6", "python3", __file__, *sys.argv[1:]])
    raise SystemExit("PyYAML is required")

suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent), pattern="test_*.py")
sys.exit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
