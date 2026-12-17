"""Headless adapters for each agent CLI. Each call is a brand-new, stateless session."""
from __future__ import annotations

import fcntl
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .util import StageError, tail


class BackendUnavailable(Exception):
    """The backend cannot run at all (missing CLI, not signed in, server down): stop loudly."""


@dataclass
class AgentResult:
    text: str
    cost_usd: float
    duration_s: float
    raw: str


class ProcessSlot:
    """A per-backend process lock so at most max_concurrent jobs run, across every process."""

    def __init__(self, lock_dir: Path, backend: str, slots: int):
        self.lock_dir, self.backend, self.slots, self.handle = lock_dir, backend, max(1, slots), None

    def try_acquire(self) -> bool:
        self.lock_dir.mkdir(parents=True, exist_ok=True)
        for n in range(self.slots):
            handle = open(self.lock_dir / f"{self.backend}.slot{n}.lock", "w")
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                handle.close()
                continue
            handle.write(str(os.getpid()))
            handle.flush()
            self.handle = handle
            return True
        return False

    def release(self) -> None:
        if self.handle:
            fcntl.flock(self.handle, fcntl.LOCK_UN)
            self.handle.close()
            self.handle = None


class Backend:
    def __init__(self, name: str, spec: dict):
        self.name, self.spec = name, spec
        self.timeout = int(spec.get("timeout_minutes", 60)) * 60

    def args_for(self, mode: str) -> list[str]:
        return list(self.spec.get(f"{mode}_args", []))

    def preflight(self) -> None:
        exe = self.spec["command"][0]
        if not shutil.which(exe):
            raise BackendUnavailable(f"{self.name}: `{exe}` is not on PATH")

    def healthy(self) -> bool:
        return True

    def invoke(self, prompt: str, cwd: Path, mode: str) -> AgentResult:
        raise NotImplementedError

    def _run(self, cmd, cwd, stdin=None) -> tuple[subprocess.CompletedProcess, float]:
        start = time.time()
        env = dict(os.environ, BIO_HARNESS_ROLE_MODE="1", NO_COLOR="1")
        try:
            proc = subprocess.run(cmd, cwd=cwd, input=stdin, capture_output=True, text=True,
                                  timeout=self.timeout, env=env)
        except subprocess.TimeoutExpired:
            raise StageError(f"{self.name} timed out after {self.timeout} s")
        self._check_auth(proc)
        if proc.returncode != 0:
            raise StageError(f"{self.name} exited {proc.returncode}:\n{tail(proc.stderr or proc.stdout, 60)}")
        return proc, time.time() - start

    def _check_auth(self, proc) -> None:
        if proc.returncode == 0:
            return
        text = (proc.stderr + "\n" + proc.stdout[-2000:]).lower()
        for pattern in self.spec.get("auth_error_patterns", []) + ["not logged in", "please run /login",
                                                                   "invalid api key", "authentication failed"]:
            if pattern.lower() in text:
                raise BackendUnavailable(f"{self.name} is not authenticated ({pattern!r}):\n{tail(text, 20)}")


class Claude(Backend):
    def invoke(self, prompt, cwd, mode):
        proc, dur = self._run(self.spec["command"] + self.args_for(mode), cwd, stdin=prompt)
        data = None
        for candidate in [proc.stdout] + proc.stdout.strip().splitlines()[::-1]:   # tolerate leading noise
            try:
                data = json.loads(candidate)
                break
            except ValueError:
                continue
        if not isinstance(data, dict):
            raise StageError(f"claude returned non-JSON output:\n{tail(proc.stdout, 30)}")
        if data.get("is_error"):
            raise StageError(f"claude reported an error: {data.get('result')}")
        return AgentResult(str(data.get("result", "")), float(data.get("total_cost_usd") or 0), dur, proc.stdout)


class Codex(Backend):
    def invoke(self, prompt, cwd, mode):
        with tempfile.NamedTemporaryFile("r", suffix=".txt", delete=False) as last:
            out = last.name
        try:
            cmd = self.spec["command"] + self.args_for(mode) + ["--output-last-message", out, "-"]
            proc, dur = self._run(cmd, cwd, stdin=prompt)
            text = Path(out).read_text() if Path(out).exists() else proc.stdout
        finally:
            Path(out).unlink(missing_ok=True)
        return AgentResult(text, 0.0, dur, proc.stdout)


class Antigravity(Backend):
    def invoke(self, prompt, cwd, mode):
        proc, dur = self._run(self.spec["command"] + self.args_for(mode), cwd, stdin=prompt)
        text, cost = proc.stdout, 0.0
        try:                                   # JSON envelope if the CLI emits one, else plain text
            data = json.loads(proc.stdout)
            if isinstance(data, dict):
                text = str(data.get("result") or data.get("response") or data.get("text") or proc.stdout)
                cost = float(data.get("total_cost_usd") or data.get("cost_usd") or 0)
        except ValueError:
            pass
        if not text.strip():
            raise StageError("antigravity returned no output")
        return AgentResult(text, cost, dur, proc.stdout)


class OpenCode(Backend):
    def healthy(self) -> bool:
        url = self.spec.get("health_url")
        if not url:
            return True
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                return response.status == 200 and b"data" in response.read(4096)
        except OSError:
            return False

    def invoke(self, prompt, cwd, mode):
        if not self.healthy():
            raise BackendUnavailable(f"{self.name}: {self.spec.get('health_url')} is down; "
                                     f"start it with `{self.spec.get('launcher', '')}`")
        # Prompts can exceed the 128 KiB single-argument limit, so attach them as a file.
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, dir=cwd if mode == "audit" else None) as f:
            f.write(prompt)
            prompt_file = f.name
        try:
            cmd = (self.spec["command"] + self.args_for(mode)
                   + ["--file", prompt_file, "Follow the attached instructions exactly. "
                      "End with the single JSON object they ask for."])
            proc, dur = self._run(cmd, cwd)
        finally:
            Path(prompt_file).unlink(missing_ok=True)
        texts = []
        for line in proc.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            part = event.get("part") if isinstance(event, dict) else None
            if isinstance(part, dict) and part.get("type") == "text" and part.get("text"):
                texts.append(part["text"])
            elif isinstance(event, dict) and event.get("type") == "text" and isinstance(event.get("text"), str):
                texts.append(event["text"])
        return AgentResult("\n".join(texts) or proc.stdout, 0.0, dur, proc.stdout)


KINDS = {"claude": Claude, "codex": Codex, "antigravity": Antigravity, "opencode": OpenCode}


def make(cfg, name: str) -> Backend:
    spec = cfg.backend(name)
    return KINDS[spec["kind"]](name, spec)
