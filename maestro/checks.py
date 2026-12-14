"""Deterministic gate runner: produce VERIFIED check records the engine can trust.

Why: agents must not self-report `{"outcome":"passed"}`. The engine's PASS gate
rejects checks whose `evidence_class` is not VERIFIED, and (with
require_verified_checks=1) demands exit_code==0 plus a log hash. This module is
the thing that produces those fields.

Skills: stdlib only, argv (no shell), every run leaves a log file on disk.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import time
from pathlib import Path

OUTCOMES = ("passed", "failed", "skipped", "not_run")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_check(name: str, argv: list[str], cwd: str = ".", timeout: int = 300,
              log_dir: str = ".maestro/logs") -> dict:
    """Execute one command; return a check record with VERIFIED proof or a failure."""
    if not (isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv)):
        raise ValueError(f"check {name!r}: argv must be a non-empty list of strings")
    logs = Path(log_dir)
    logs.mkdir(parents=True, exist_ok=True)
    # ponytail: int(time.time()) collides within one second for same-named checks; uuid suffix cannot.
    import uuid
    log = logs / f"{int(time.time())}-{uuid.uuid4().hex[:8]}-{name.replace('/', '_')[:48]}.log"
    started = time.time()
    with log.open("wb") as fh:
        fh.write(f"$ {' '.join(argv)}\ncwd={cwd}\n\n".encode())
        try:
            proc = subprocess.run(argv, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT,
                                  timeout=timeout, check=False)
            exit_code = proc.returncode
        except FileNotFoundError:
            fh.write(b"\n[gate-runner] command not found\n")
            exit_code = 127
        except subprocess.TimeoutExpired:
            fh.write(f"\n[gate-runner] timeout after {timeout}s\n".encode())
            exit_code = None
    return {
        "name": name,
        "outcome": "passed" if exit_code == 0 else "failed",
        "exit_code": exit_code,
        "log_hash": _sha256(log),
        "log_path": str(log),
        "duration_s": round(time.time() - started, 3),
        "evidence_class": "VERIFIED",
    }


def run_checks(specs, cwd: str = ".", log_dir: str = ".maestro/logs") -> list[dict]:
    """Run a list of {"name", "argv"?, "cmd"?, "cwd"?, "timeout"?} specs.

    `cmd` is accepted as an alias for `argv` for readability in packet files.
    """
    if not isinstance(specs, list) or not specs:
        raise ValueError("checks spec must be a non-empty list")
    out = []
    for spec in specs:
        if not isinstance(spec, dict) or not spec.get("name"):
            raise ValueError("each check needs a name")
        argv = spec.get("argv") or spec.get("cmd")
        out.append(run_check(spec["name"], argv, cwd=spec.get("cwd", cwd),
                             timeout=int(spec.get("timeout", 300)), log_dir=log_dir))
    return out


if __name__ == "__main__":
    # ponytail: self-check, no framework; replace with tests/test_checks.py as it grows.
    r = run_checks([{"name": "ok", "argv": ["true"]}, {"name": "no", "argv": ["false"]}], log_dir="/tmp/gatelogs")
    assert [c["outcome"] for c in r] == ["passed", "failed"], r
    assert all(c["evidence_class"] == "VERIFIED" and c["log_hash"] for c in r), r
    print(json.dumps(r, indent=2))
