"""Small helpers: processes, JSON extraction, schema checks and role context slicing."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


class StageError(Exception):
    """A stage failed for a reason worth feeding back to the next attempt."""


def run(cmd, cwd=None, check=True, timeout=None, env=None, input=None) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env, input=input)
    if check and proc.returncode != 0:
        raise StageError(f"{' '.join(map(str, cmd))} exited {proc.returncode}:\n{tail(proc.stderr + proc.stdout, 60)}")
    return proc


def git(*args, cwd, check=True, timeout=600) -> str:
    return run(["git", *args], cwd=cwd, check=check, timeout=timeout).stdout.strip()


def tail(text: str, lines: int) -> str:
    return "\n".join((text or "").splitlines()[-lines:])


# ---------------------------------------------------------------- JSON out of model text

def extract_json(text: str, required: list[str] | None = None) -> dict:
    """The last JSON object in a model's answer (fenced or bare) that has the required keys."""
    required = required or []
    candidates = []
    for block in re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S):
        try:
            candidates.append(json.loads(block))
        except ValueError:
            pass
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text[match.start():])
        except ValueError:
            continue
        if isinstance(obj, dict):
            candidates.append(obj)
    for obj in reversed(candidates):
        if all(k in obj for k in required):
            return obj
    raise StageError(f"no JSON object with keys {required} in the agent's answer:\n{tail(text, 40)}")


# ---------------------------------------------------------------- minimal JSON Schema subset

_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float),
          "boolean": bool, "null": type(None)}


def validate(schema: dict, value, where: str = "$") -> list[str]:
    """Supports type, enum, required, properties, additionalProperties:false, items, minItems,
    minLength, minimum and pattern: what the harness schemas use."""
    errors: list[str] = []
    types = schema.get("type")
    if types:
        allowed = types if isinstance(types, list) else [types]
        ok = any(isinstance(value, _TYPES[t]) and not (t in ("integer", "number") and isinstance(value, bool))
                 for t in allowed)
        if not ok:
            return [f"{where}: expected {allowed}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{where}: {value!r} not in {schema['enum']}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{where}: shorter than {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{where}: does not match {schema['pattern']}")
    if isinstance(value, (int, float)) and "minimum" in schema and value < schema["minimum"]:
        errors.append(f"{where}: below {schema['minimum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{where}: missing {key!r}")
        props = schema.get("properties", {})
        for key, item in value.items():
            if key in props:
                errors += validate(props[key], item, f"{where}.{key}")
            elif schema.get("additionalProperties") is False:
                errors.append(f"{where}: unexpected key {key!r}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{where}: fewer than {schema['minItems']} items")
        if "items" in schema:
            for i, item in enumerate(value):
                errors += validate(schema["items"], item, f"{where}[{i}]")
    return errors


# ---------------------------------------------------------------- progressive disclosure

def _section(text: str, heading: str) -> str:
    lines, out, level = text.splitlines(), [], None
    for line in lines:
        m = re.match(r"^(#+)\s+(.*)", line)
        if m and level is None and m.group(2).strip() == heading:
            level = len(m.group(1))
            out.append(line)
            continue
        if level is not None:
            if m and len(m.group(1)) <= level:
                break
            out.append(line)
    return "\n".join(out)


def read_source(root: Path, spec: str) -> str:
    path, selector = spec, None
    if "#" in spec:
        path, selector = spec.split("#", 1)
    elif "@" in spec:
        path, selector = spec.split("@", 1)
    file = root / path
    if not file.exists():
        return f"(missing: {path})"
    text = file.read_text(errors="replace")
    if selector and "#" in spec:
        text = _section(text, selector) or f"(section {selector!r} not found in {path})"
    elif selector:
        kind, _, n = selector.partition(":")
        lines = text.splitlines()
        text = "\n".join(lines[: int(n)] if kind == "head" else lines[-int(n):])
    return text


def build_context(cfg, role: str, root: Path) -> str:
    budget = int(cfg.data.get("context_char_budget", 120000))
    parts = []
    for spec in cfg.data["role_context"].get(role, []):
        body = read_source(root, spec)
        parts.append(f"<document source=\"{spec}\">\n{body}\n</document>")
    text = "\n\n".join(parts)
    if len(text) > budget:
        text = text[:budget] + "\n(context truncated to the role budget)"
    return text
