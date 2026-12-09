# SPDX-License-Identifier: AGPL-3.0-only
"""Fail the build when a pinned Python package has a published advisory.

    python3 -m backend.ci.advisories

Asks osv.dev about the pins of the web lock file and of the match launcher lock. Only package names
and versions are sent. An advisory passes only while `accepted_advisories.json` lists it, for that
exact version, with a reason and an unexpired date. The build also fails when osv.dev cannot be asked.
npm packages are covered by `npm audit` in the workflow.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

from backend.ci.repository import ROOT

QUERY_URL = "https://api.osv.dev/v1/querybatch"
ACCEPTED = Path(__file__).with_name("accepted_advisories.json")
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?==([^\s;\\]+)")


def normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def pinned_packages(root: Path) -> list[tuple[str, str]]:
    pins = set()
    for line in (root / "backend/webapp/requirements.lock.txt").read_text(encoding="utf-8").splitlines():
        match = PIN.match(line)
        if match:
            pins.add((normalise(match[1]), match[2]))
    lock = json.loads((root / "backend/match_runner/versions.lock.json").read_text(encoding="utf-8"))
    pins.update((normalise(name), version) for name, version in lock["dependencies"].items())
    return sorted(pins)


def ask_osv(body: dict) -> dict:
    request = urllib.request.Request(
        QUERY_URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if attempt == 3:
                raise
            time.sleep(attempt * 5)
    raise AssertionError("unreachable")


def published(packages: list[tuple[str, str]], ask: Callable[[dict], dict]) -> list[tuple[str, str, str]]:
    """(package, version, advisory id) for every advisory osv.dev knows."""
    queries = [{"package": {"name": name, "ecosystem": "PyPI"}, "version": version}
               for name, version in packages]
    results = ask({"queries": queries}).get("results")
    if not isinstance(results, list) or len(results) != len(packages):
        raise ValueError("osv.dev did not answer every package")
    found = []
    for (name, version), result in zip(packages, results):
        if result.get("next_page_token"):
            raise ValueError(f"osv.dev answer for {name} is incomplete")
        found.extend((name, version, vuln["id"]) for vuln in result.get("vulns", []))
    return found


def check(found: list[tuple[str, str, str]], accepted: list[dict], today: date) -> list[str]:
    """Reasons to fail; empty when every advisory is accepted and every acceptance still applies."""
    problems = []
    allowed = {}
    for entry in accepted:
        if not entry.get("reason"):
            problems.append(f"{entry['id']}: accepted without a reason")
        allowed[(normalise(entry["package"]), entry["version"], entry["id"])] = date.fromisoformat(entry["until"])
    for name, version, advisory in found:
        until = allowed.get((name, version, advisory))
        if until is None:
            problems.append(f"{advisory}: {name} {version}")
        elif today > until:
            problems.append(f"{advisory}: acceptance for {name} {version} expired on {until}")
    for key in sorted(set(allowed) - set(found)):
        problems.append(f"{key[2]}: accepted but no longer reported for {key[0]} {key[1]}; remove it")
    return problems


def main() -> int:
    packages = pinned_packages(ROOT)
    accepted = json.loads(ACCEPTED.read_text(encoding="utf-8"))
    found = published(packages, ask_osv)
    problems = check(found, accepted, date.today())
    print(f"{len(packages)} pinned Python packages, {len(found)} advisories")
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
