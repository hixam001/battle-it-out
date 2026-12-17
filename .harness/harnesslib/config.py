"""Configuration loading and repository paths."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import yaml

HARNESS_DIR = Path(__file__).resolve().parent.parent


def repo_root() -> Path:
    """The primary checkout (not a linked worktree), so every worker shares one state.db."""
    out = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=HARNESS_DIR, capture_output=True, text=True, check=True,
    ).stdout.strip()
    return Path(out).parent


@dataclass
class Config:
    root: Path
    data: dict
    profile_name: str = ""
    dry_run: bool = False
    extra: dict = field(default_factory=dict)

    def path(self, key: str) -> Path:
        return self.root / self.data["paths"][key]

    @property
    def repo(self) -> dict:
        return self.data["repo"]

    @property
    def breakers(self) -> dict:
        return self.data["circuit_breakers"]

    @property
    def profile(self) -> dict:
        return self.data["profiles"][self.profile_name]

    @property
    def solo_backend(self) -> str | None:
        return self.profile.get("solo")

    def backends_for_role(self, role: str) -> list[str]:
        if self.solo_backend:
            return [self.solo_backend]
        return list(self.profile.get(role, []))

    def backend(self, name: str) -> dict:
        try:
            return self.data["backends"][name]
        except KeyError:
            raise SystemExit(f"unknown backend {name!r}; known: {', '.join(self.data['backends'])}")

    @property
    def db_path(self) -> Path:
        return self.path("dryrun_db" if self.dry_run else "state_db")


def load(profile: str | None = None, dry_run: bool = False) -> Config:
    root = repo_root()
    data = yaml.safe_load((HARNESS_DIR / "harness.yaml").read_text())
    name = profile or data.get("active_profile", "squad")
    if name not in data["profiles"]:
        raise SystemExit(f"unknown profile {name!r}; known: {', '.join(data['profiles'])}")
    for branch in (data["repo"]["default_branch"], data["repo"]["pr_base_branch"]):
        if branch in data["repo"].get("protected_branches", []):
            raise SystemExit(f"harness.yaml targets protected branch {branch!r}")
    return Config(root=root, data=data, profile_name=name, dry_run=dry_run)
