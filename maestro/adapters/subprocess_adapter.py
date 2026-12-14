"""Concrete adapter: run any local CLI agent as a subprocess (no auth involved).

Identity/auth is delegated to the dispatch layer (9router) — this adapter only
wraps process lifecycle so assignments can be launched, polled and cancelled
with an evidence log per run.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import time
from pathlib import Path

from .protocol import (
    AdapterCapability,
    AdapterError,
    AgentAdapter,
    AgentResult,
    AssignmentPacket,
    register_adapter,
)

# ponytail: module-level dict; swap for a registry-managed store if two adapters coexist.
_RUNNING: dict[str, subprocess.Popen] = {}
_LOGS: dict[str, Path] = {}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class SubprocessAdapter(AgentAdapter):
    @classmethod
    def capabilities(cls) -> AdapterCapability:
        return AdapterCapability("subprocess", "1.0", ["execute"], sandboxed=False,
                                 requires_credentials=False)

    def launch(self, assignment: AssignmentPacket) -> str:
        cmd = assignment.expected_output.get("cmd")
        if not (isinstance(cmd, list) and cmd and all(isinstance(a, str) for a in cmd)):
            raise AdapterError("missing_cmd", "expected_output.cmd must be a list of argv strings")
        if shutil.which(cmd[0]) is None:
            raise AdapterError("command_not_found", f"{cmd[0]!r} not on PATH")
        cwd = assignment.expected_output.get("cwd") or assignment.expected_output.get("workdir", ".")
        log = Path(".maestro/logs") / f"assign-{assignment.assignment_id or int(time.time())}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        fh = log.open("wb")
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT)
        fh.close()  # child holds its own descriptor; parent must not leak the handle
        task_id = str(proc.pid)
        _RUNNING[task_id] = proc
        _LOGS[task_id] = log
        return task_id

    def poll_result(self, task_id: str, timeout: float | None = None) -> AgentResult:
        proc = _RUNNING.get(task_id)
        if proc is None:
            raise AdapterError("unknown_task", f"no running task {task_id}")
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return AgentResult("RUNNING", "still running", [], exit_code=None)
        log = _LOGS[task_id]
        return AgentResult(
            "SUCCESS" if code == 0 else "FAILURE",
            f"exit {code}",
            [str(log)],
            exit_code=code,
            log_hash=_sha256(log),
        )

    def cancel(self, task_id: str) -> bool:
        proc = _RUNNING.get(task_id)
        if proc is None or proc.poll() is not None:
            return False
        proc.terminate()
        proc.wait(timeout=5)
        return True


# Register into the global protocol registry on import.
register_adapter("subprocess", SubprocessAdapter)
