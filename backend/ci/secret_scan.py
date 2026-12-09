# SPDX-License-Identifier: AGPL-3.0-only
"""Fail the build when a credential is committed.

    python3 -m backend.ci.secret_scan             # tracked files
    python3 -m backend.ci.secret_scan --history   # also every line any commit added

The rules match credentials with a recognisable shape. A passing run does not prove that no secret
was committed: a plain password in a variable has no shape to match. Findings name the file, line and
rule, never the matched text, because CI logs of this repository are public.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path
from typing import Iterator, NamedTuple

from backend.ci.repository import ROOT, git, tracked_files

RULES: dict[str, re.Pattern[str]] = {
    "private-key": re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----"),
    "aws-access-key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "github-token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})"),
    "slack-token": re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{20,}"),
    "google-api-key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}"),
    "model-api-key": re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}"),
    "payment-live-key": re.compile(r"\b[rs]k_live_[A-Za-z0-9]{20,}"),
    # user:password@host in a connection address. Placeholders (${X}, <x>, {x}) do not match.
    "url-password": re.compile(
        r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqps?|smtps?|ftp|https?)://"
        r"[^\s:/@'\"]+:[^\s/@'\"${}<>]{8,}@[A-Za-z0-9.-]+"
    ),
}

ENVIRONMENT_EXAMPLE = ".env.example"

# SHA-256 of exact matched texts that are made-up test values.
FIXTURES = frozenset({
    "5852417bb34117639c7c80d4a8875711c6bf1ae8a9189a509bef4ea3af2e792d",  # sandbox environment canary
})


class Finding(NamedTuple):
    where: str
    rule: str


def scan_text(text: str) -> Iterator[str]:
    """Names of the rules that match somewhere in `text`."""
    for rule, pattern in RULES.items():
        if any(hashlib.sha256(match[0].encode()).hexdigest() not in FIXTURES for match in pattern.finditer(text)):
            yield rule


def is_environment_file(name: str) -> bool:
    base = name.rsplit("/", 1)[-1]
    return (base == ".env" or base.startswith(".env.")) and base != ENVIRONMENT_EXAMPLE


def scan_tree(root: Path) -> list[Finding]:
    findings = []
    for name in tracked_files(root):
        if is_environment_file(name):
            findings.append(Finding(name, "environment-file"))
        path = root / name
        if path.is_symlink() or not path.is_file():
            continue
        data = path.read_bytes()
        if b"\0" in data:  # binary
            continue
        for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            findings.extend(Finding(f"{name}:{number}", rule) for rule in scan_text(line))
    return findings


def scan_history(root: Path) -> list[Finding]:
    """Lines added by any commit of any branch: a secret stays leaked after it is deleted."""
    log = git(root, "log", "--all", "--no-color", "--no-ext-diff", "--no-textconv", "-p", "-m",
              "--format=%x01%H")
    findings: set[Finding] = set()
    commit = name = ""
    in_header = False
    for line in log.split("\n"):
        if line.startswith("\x01"):
            commit, name, in_header = line[1:13], "", False
        elif line.startswith("diff --git "):
            name, in_header = line.rsplit(" b/", 1)[-1], True
            if is_environment_file(name):
                findings.add(Finding(f"{commit}:{name}", "environment-file"))
        elif line.startswith("@@"):
            in_header = False
        elif not in_header and line.startswith("+"):
            findings.update(Finding(f"{commit}:{name}", rule) for rule in scan_text(line[1:]))
    return sorted(findings)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--history", action="store_true", help="also scan every added line of every commit")
    args = parser.parse_args(argv)

    findings = scan_tree(ROOT)
    if args.history:
        findings += scan_history(ROOT)
    for finding in findings:
        print(f"{finding.where}: {finding.rule}")
    if findings:
        print(f"{len(findings)} possible secrets. Revoke a real one first, then remove it.", file=sys.stderr)
        return 1
    print("no committed secret matched")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
