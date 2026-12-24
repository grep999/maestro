# GitHub Actions runtime bridge

Maestro can run without a permanently hosted MCP server by using GitHub Issues as a
command inbox and GitHub Actions as the worker. Each run restores the most recent
Maestro SQLite artifact, executes one allow-listed CLI command, checkpoints the
database, uploads the new state and posts the result back to the requesting issue.

This is an asynchronous request/result bridge, not a permanently connected MCP
session. ChatGPT submits a command by creating a trusted issue whose title begins
with `[maestro]`, then reads the Actions run, issue comment and artifact.

## Dispatch

Create an issue with title such as `[maestro] inspect workflows`. Its body must be
a JSON object containing only `command` and `args`:

```json
{"command":"list","args":[]}
```

Examples:

```json
{"command":"show","args":["WORKFLOW_ID"]}
{"command":"verify","args":["WORKFLOW_ID"]}
{"command":"work-items","args":["WORKFLOW_ID"]}
{"command":"events","args":["WORKFLOW_ID"]}
{"command":"begin-momentum","args":["WORKFLOW_ID"]}
```

Only repository owners, members and collaborators can dispatch. The worker uses
an explicit command allow-list and passes arguments as an argv array (never through
a shell). Do not put secrets in issue bodies.

## State and result hand-back

- GitHub Actions serializes runs with a single concurrency group to avoid concurrent
  writers to the SQLite ledger.
- The worker restores the newest unexpired `maestro-state` artifact, or initializes
  an empty database on the first invocation.
- After the command, it checkpoints SQLite WAL and uploads the database plus
  `maestro-result.json` as the next `maestro-state` artifact.
- It posts the structured command result and Actions run URL to the originating issue.
- ChatGPT reads the issue comment and/or downloads the run artifact, then uses the
  returned workflow revision and evidence to decide the next command.

Artifacts are retained for 30 days by default. This is a practical lightweight
ledger transport, not a substitute for backing up the database. Export and retain
the artifacts needed for your audit policy. If the artifact expires or is deleted,
the next run starts a new empty database; it must not be mistaken for continuity.

## Important boundaries

- This bridge does not start a coding agent, build a project, or run a code review
  merely because a workflow command was submitted. It executes Maestro's own CLI
  state-machine operations.
- The ChatGPT orchestration step remains responsible for inspecting outputs and
  choosing the next operation. The workflow never treats an arbitrary command
  result as independent verification.
- Do not use this bridge for a production workflow until artifact retention,
  backup/recovery and repository access policy meet the project's requirements.
- GitHub Actions artifacts are accessible to repository actors with sufficient
  permissions. Do not store credentials, secrets or private external data in the
  Maestro database artifact.
