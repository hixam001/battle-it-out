"""One git worktree per ticket under .worktrees/<TICKET_ID>, provisioned so builds work at once."""
from __future__ import annotations

import filecmp
import glob
import shutil
from pathlib import Path

from .util import StageError, git, run

# Large, slow-to-build dependency trees that every worktree can share with the primary checkout.
SHARED_DIRS = ["backend/.venvs", "backend/.cache", "backend/battlecode26-scaffold/.gradle",
               "backend/battlecode26-scaffold/build"]


def path_for(cfg, ticket_id: str) -> Path:
    return cfg.root / cfg.repo["worktree_root"] / ticket_id


def fetch_base(cfg) -> None:
    git("fetch", cfg.repo["remote"], cfg.repo["default_branch"], cwd=cfg.root, timeout=300)


def base_ref(cfg) -> str:
    return f"{cfg.repo['remote']}/{cfg.repo['default_branch']}"


def ensure(cfg, ticket_id: str) -> Path:
    """Create a detached worktree at the latest origin/dev if it does not exist yet."""
    wt = path_for(cfg, ticket_id)
    if (wt / ".git").exists():
        return wt
    fetch_base(cfg)
    wt.parent.mkdir(parents=True, exist_ok=True)
    git("worktree", "add", "--detach", str(wt), base_ref(cfg), cwd=cfg.root)
    provision(cfg, wt)
    return wt


def ensure_branch(cfg, ticket_id: str, wt: Path, branch: str | None) -> str:
    """Put the worktree on feat/<TICKET_ID>, cut from the latest origin/dev on first use."""
    name = cfg.repo["branch_template"].format(ticket=ticket_id)
    if branch:
        current = git("rev-parse", "--abbrev-ref", "HEAD", cwd=wt)
        if current != branch:
            git("switch", branch, cwd=wt)
        return branch
    if git("status", "--porcelain", cwd=wt):
        raise StageError("worktree has uncommitted changes before the branch exists")
    fetch_base(cfg)
    git("switch", "-C", name, base_ref(cfg), cwd=wt)
    git("branch", "--unset-upstream", cwd=wt, check=False)
    return name


def provision(cfg, wt: Path) -> list[str]:
    """Copy the ignored files .worktreeinclude lists, share heavy caches, install node_modules."""
    done = []
    include = cfg.root / ".worktreeinclude"
    if include.exists():
        for line in include.read_text().splitlines():
            pattern = line.split("#", 1)[0].strip()
            if not pattern:
                continue
            for src in glob.glob(str(cfg.root / pattern), recursive=True):
                rel = Path(src).relative_to(cfg.root)
                dst = wt / rel
                if Path(src).is_file() and not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    dst.chmod(Path(src).stat().st_mode & 0o777)
                    done.append(f"copied {rel}")
    for rel in SHARED_DIRS:
        src, dst = cfg.root / rel, wt / rel
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.symlink_to(src, target_is_directory=True)
            done.append(f"linked {rel}")
    done += install_node_modules(cfg, wt)
    return done


def install_node_modules(cfg, wt: Path) -> list[str]:
    out = []
    for lock in sorted(wt.glob("*/package-lock.json")):
        pkg = lock.parent
        modules = pkg / "node_modules"
        if modules.exists():
            continue
        rel = pkg.relative_to(wt)
        primary = cfg.root / rel
        if (primary / "node_modules").exists() and filecmp.cmp(primary / "package-lock.json", lock, shallow=False):
            run(["cp", "-al", str(primary / "node_modules"), str(modules)])     # hard links: fast, no copy
            out.append(f"hard-linked {rel}/node_modules")
        else:
            run(["npm", "ci", "--no-audit", "--no-fund", "--prefer-offline"], cwd=pkg, timeout=900)
            out.append(f"npm ci in {rel}")
    return out


def remove(cfg, ticket_id: str) -> None:
    wt = path_for(cfg, ticket_id)
    if wt.exists():
        git("worktree", "remove", "--force", str(wt), cwd=cfg.root, check=False)
        if wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
    git("worktree", "prune", cwd=cfg.root, check=False)
