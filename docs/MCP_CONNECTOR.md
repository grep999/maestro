# Maestro MCP Connector

The connector keeps an agent's input/output loop attached to the live SQLite workflow engine. It exposes the existing engine through MCP tools; it does not mirror state into GitHub files or create a second database.

## Install

From the checked-out Maestro repository:

```bash
python3 -m pip install -e '.[mcp]'
```

The optional MCP SDK is isolated from Maestro's zero-dependency core.

## Start a local connector

```bash
maestro-mcp --db /absolute/path/to/.maestro/state.sqlite3 --transport stdio
```

Configure the MCP client to launch that command in the Maestro checkout. The process opens the specified existing database. It does not initialize, migrate, or replace it.

For a local Streamable HTTP client:

```bash
maestro-mcp --db /absolute/path/to/.maestro/state.sqlite3 --transport streamable-http --host 127.0.0.1 --port 8765
```

The HTTP listener binds to loopback by default. Do not bind it to a public interface or expose it through a tunnel/reverse proxy until an authenticated HTTPS gateway is configured. The current connector intentionally does not implement remote authentication.

## Tools exposed

| Tool | Direction | Purpose |
|---|---|---|
| `workflow_snapshot` | Maestro → agent | Current workflow, work items, assignments and event-chain verification |
| `workflow_events` | Maestro → agent | Long-poll append-only events after a sequence cursor |
| `workflow_work_items` | Maestro → agent | Current task/dependency/evidence state |
| `workflow_assignments` | Maestro → agent | Assignment state and returned agent output |
| `workflow_verify` | Maestro → agent | Recompute event-chain integrity |
| `work_item_transition` | agent → Maestro | Start/complete a task through the engine's revision and dependency checks |
| `assignment_transition` | agent → Maestro | Accept, run, return or cancel an assignment through the engine |

## Live loop

1. Agent calls `workflow_snapshot` and stores the workflow revision and last event sequence.
2. Agent calls `workflow_events(workflow_id, after_seq, wait_seconds=20)`.
3. New events are processed in sequence; the agent advances its cursor to `next_after_seq`.
4. Agent reads the relevant work item/assignment and performs work in its isolated workspace.
5. Agent calls a transition tool with the expected workflow revision and evidence.
6. Maestro applies its existing state-machine guards and appends the event to the durable hash chain.
7. Agent resumes from the returned event cursor and sees its own accepted transition alongside other actors' events.

A timeout with no events is a normal heartbeat, not a failure. Reconnect by reusing the last acknowledged sequence. The event feed is append-only; clients must tolerate duplicate reads and deduplicate by `seq`.

## Safety contract

- Reads are safe and never mutate workflow state.
- Writes call the existing `Maestro` methods; the connector has no direct SQL write path.
- Work-item completion requires non-empty evidence and the expected workflow revision.
- Assignment transitions are restricted to the engine's legal transition set.
- The connector uses the fixed actor `mcp_connector`; it does not let a caller impersonate another role.
- No merge, publish, deployment, production DataStore action, permission change or destructive operation is exposed.
- A tool response is not proof that code was built or tested. Evidence strings must point to real logs/artifacts.
- Use stdio for local clients. Streamable HTTP is loopback-only until a separately managed authenticated HTTPS gateway is installed.

## Current limitations

This connector supplies the live protocol and tool surface. It does not install itself into ChatGPT, configure a remote MCP endpoint, provision a public host, or grant access to the user's local database. A local MCP-capable client must launch the process, or an owner-managed authenticated remote deployment must be configured. Those are deployment/connection steps, not facts inferred from this source change.
