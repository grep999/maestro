"""Bidirectional, revision-aware connector facade for Maestro.

The facade deliberately delegates all writes to the workflow engine so its
transition guards and append-only event chain remain authoritative.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .engine import Maestro, WorkflowError


class Connector:
    """Small API surface for MCP/agent clients; no direct SQL writes."""

    def __init__(self, database: str):
        path = Path(database).expanduser()
        if not path.is_file():
            raise WorkflowError(f"Maestro database does not exist: {path}")
        self.engine = Maestro(str(path))

    def snapshot(self, workflow_id: str) -> dict[str, Any]:
        workflow = self.engine.get(workflow_id)
        return {
            "workflow": workflow,
            "work_items": self.engine.work_items(workflow_id),
            "assignments": self.engine.assignments(workflow_id),
            "event_chain": self.engine.verify(workflow_id),
        }

    def events(
        self, workflow_id: str, after_seq: int = 0, wait_seconds: float = 0
    ) -> dict[str, Any]:
        if not isinstance(after_seq, int) or isinstance(after_seq, bool) or after_seq < 0:
            raise WorkflowError("after_seq must be a non-negative integer")
        if not isinstance(wait_seconds, (int, float)) or isinstance(wait_seconds, bool):
            raise WorkflowError("wait_seconds must be numeric")
        if not 0 <= wait_seconds <= 25:
            raise WorkflowError("wait_seconds must be between 0 and 25")
        self.engine.get(workflow_id)  # fail closed for unknown workflow IDs
        deadline = time.monotonic() + wait_seconds
        rows = []
        while True:
            # Re-read the authoritative append-only log on each poll. The caller
            # resumes from the returned cursor, so reconnects do not lose events.
            rows = self.engine.events_after(workflow_id, after_seq, limit=500)
            if rows or time.monotonic() >= deadline:
                break
            time.sleep(min(0.25, max(0, deadline - time.monotonic())))
        return {
            "workflow_id": workflow_id,
            "events": rows,
            "next_after_seq": rows[-1]["seq"] if rows else after_seq,
            "timed_out": not bool(rows) and wait_seconds > 0,
        }

    def work_items(self, workflow_id: str) -> list[dict[str, Any]]:
        return self.engine.work_items(workflow_id)

    def assignments(self, workflow_id: str) -> list[dict[str, Any]]:
        return self.engine.assignments(workflow_id)

    def verify(self, workflow_id: str) -> dict[str, Any]:
        return self.engine.verify(workflow_id)

    def transition_work_item(
        self,
        workflow_id: str,
        item_id: str,
        expected_revision: int,
        status: str,
        evidence: list[str] | None = None,
    ) -> dict[str, Any]:
        if status not in {"IN_PROGRESS", "COMPLETED"}:
            raise WorkflowError("status must be IN_PROGRESS or COMPLETED")
        return self.engine.change_work_item(
            workflow_id,
            item_id,
            expected_revision,
            status,
            evidence=evidence or [],
            actor="mcp_connector",
        )

    def transition_assignment(
        self, assignment_id: str, status: str, result: dict | None = None
    ) -> dict[str, Any]:
        if status not in {"ACCEPTED", "RUNNING", "RETURNED", "CANCELLED"}:
            raise WorkflowError("unsupported assignment status")
        return self.engine.assignment_transition(
            assignment_id, status, result=result, actor="mcp_connector"
        )
