"""Optional MCP server exposing the live Maestro workflow loop."""
from __future__ import annotations

import argparse
import os
import sys

from .connector import Connector


def create_server(
    database: str,
    host: str = "127.0.0.1",
    port: int = 8765,
):
    """Build the MCP server without starting its transport (also used by smoke tests)."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError(
            "MCP connector extra is missing; install with: pip install 'maestro-workflow[mcp]'"
        ) from exc

    api = Connector(database)
    server = FastMCP("Maestro Workflow Connector", host=host, port=port)

    @server.tool()
    def workflow_snapshot(workflow_id: str) -> dict:
        """Return current workflow, work items, assignments and verified event-chain tip."""
        return api.snapshot(workflow_id)

    @server.tool()
    def workflow_events(
        workflow_id: str, after_seq: int = 0, wait_seconds: float = 20
    ) -> dict:
        """Long-poll new append-only workflow events; resume with next_after_seq."""
        return api.events(workflow_id, after_seq, wait_seconds)

    @server.tool()
    def workflow_work_items(workflow_id: str) -> list[dict]:
        """Read current work items and their dependency/evidence state."""
        return api.work_items(workflow_id)

    @server.tool()
    def workflow_assignments(workflow_id: str) -> list[dict]:
        """Read current specialist assignments and returned outputs."""
        return api.assignments(workflow_id)

    @server.tool()
    def workflow_verify(workflow_id: str) -> dict:
        """Verify the append-only event hash chain."""
        return api.verify(workflow_id)

    @server.tool()
    def work_item_transition(
        workflow_id: str,
        item_id: str,
        expected_revision: int,
        status: str,
        evidence: list[str] | None = None,
    ) -> dict:
        """Start or complete a work item; completion requires non-empty evidence."""
        return api.transition_work_item(
            workflow_id, item_id, expected_revision, status, evidence
        )

    @server.tool()
    def assignment_transition(
        assignment_id: str, status: str, result: dict | None = None
    ) -> dict:
        """Accept, run, return or cancel an assignment through Maestro's state machine."""
        return api.transition_assignment(assignment_id, status, result)

    return server


def serve(
    database: str = ".maestro/state.sqlite3",
    transport: str = "stdio",
    host: str = "127.0.0.1",
    port: int = 8765,
) -> None:
    server = create_server(database, host, port)
    server.run(transport=transport)

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Maestro MCP workflow connector")
    parser.add_argument("--db", default=os.environ.get("MAESTRO_DB", ".maestro/state.sqlite3"))
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    try:
        serve(args.db, args.transport, args.host, args.port)
    except (RuntimeError, OSError) as exc:
        print(f"maestro-mcp: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
