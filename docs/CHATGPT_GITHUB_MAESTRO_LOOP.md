# ChatGPT ↔ GitHub ↔ Maestro operating loop

This document defines the end-to-end protocol for a ChatGPT session using the GitHub
connector and Maestro MCP connector together. The three systems have distinct authority.

## System responsibilities

| System | Owns | Does not own |
|---|---|---|
| ChatGPT | Intent, research, planning, code authoring, review and orchestration | Durable workflow state or proof an external action succeeded |
| Maestro | Workflow state, revisions, assignments, dependencies, approvals, event history and evidence references | GitHub repository contents, CI execution or agent execution |
| GitHub | Source branches, commits, pull requests, Actions runs, checks, logs and artifacts | Canonical project workflow state |

Maestro's SQLite database remains the single workflow ledger. GitHub is not a second
Maestro database. ChatGPT orchestrates between both tool surfaces.

## Required connections

1. **Maestro MCP**: configure ChatGPT (or another MCP-capable host) with the local
   maestro-mcp stdio process, or an owner-operated remote deployment behind an
   authenticated HTTPS gateway. Use the same database as the Maestro CLI:
   maestro-mcp --db /absolute/path/to/.maestro/state.sqlite3 --transport stdio.
2. **GitHub**: connect the GitHub integration to the target repository, with only the
   permissions needed for reading code, creating branches/commits/PRs and reading
   Actions results. Keep administrative, secrets and deployment permissions out of
   routine agent access.
3. **Project workspace**: the coding agent needs a checked-out project workspace for
   local edits, builds or tests. GitHub API file edits are suitable for small bounded
   changes; use a real workspace for multi-file changes and local verification.

A GitHub connection does not automatically connect ChatGPT to the user's local SQLite
database. A configured Maestro MCP connection is required for live workflow state.
Likewise, a local MCP server is not automatically exposed to ChatGPT merely because it
exists on disk.

## The closed loop

### 1. Ground in Maestro before acting

ChatGPT calls:

- workflow_snapshot(workflow_id)
- workflow_verify(workflow_id)
- workflow_work_items(workflow_id)
- workflow_assignments(workflow_id)

It records the current workflow revision, event sequence, active item/assignment,
dependencies, acceptance criteria and approval gates. It does not invent missing
workflow IDs, owners, revisions or acceptance criteria. If blocked, it resolves the
blocker or reports it before editing code.

### 2. Execute against GitHub

For the selected work item, ChatGPT uses the GitHub connector to:

1. inspect the target repository and current branch/commit;
2. create a dedicated branch for the bounded task;
3. modify code and tests (or use an available workspace/agent);
4. commit the candidate and open a PR;
5. capture the exact head SHA and PR URL.

Never write directly to the default branch for substantive project changes unless
explicitly authorized. Never claim a test passed unless an Actions run or local test
actually completed and its result was inspected.

### 3. Let GitHub Actions produce execution evidence

ChatGPT waits for the relevant workflow run, then reads its jobs and step results.
When a check fails, it inspects logs, fixes the candidate on the same branch where
appropriate, and waits for a new run. A green check applies only to the exact commit
GitHub tested.

Record at minimum:

- repository and PR URL;
- branch and exact candidate commit SHA;
- workflow run URL/ID;
- conclusion and relevant job/step results;
- artifact or log references where available;
- checks not run and known limitations.

A queued run is not a successful run. A successful CI run is not an independent
design/security review.

### 4. Return the result to Maestro

ChatGPT reads the current Maestro snapshot again before writing. It uses the current
revision, not a stale revision from step 1.

For a work-item transition, call work_item_transition with the exact workflow_id,
item_id, current expected_revision, requested status and non-empty evidence references.
For an assignment, use assignment_transition with the legal status and structured
result. Evidence must include the GitHub URLs and exact SHA above.

Maestro's existing state machine remains authoritative: stale revisions, unmet
dependencies, illegal transitions or missing completion evidence must fail closed.
If a transition is rejected, refresh the snapshot and resolve the conflict; do not
retry blindly or bypass the engine.

### 5. GPT resumes from the new state

After a successful transition, ChatGPT reads the new snapshot and event feed. It
summarizes what changed, what remains blocked, and which work item is now eligible.
The next action is selected from Maestro's current state, not from an old plan.

## Evidence contract

Use stable, inspectable evidence references, for example:

- github:grep999/maestro:commit:<sha>
- github:grep999/maestro:pull:<number>
- github:grep999/maestro:actions-run:<run-id>
- github:grep999/maestro:artifact:<artifact-id>

These are references, not proof by themselves. The agent must inspect the corresponding
GitHub resource and record the actual result. Never use PASS, verified or complete as
evidence without a reproducible source.

## Authority and safety boundaries

- ChatGPT may read and propose; it must respect Maestro's state machine and approval
  gates before consequential transitions.
- GitHub Actions executes only workflows committed to the repository. Never pass
  untrusted task text into shell commands or evaluate arbitrary workflow_dispatch
  inputs as code.
- Do not put PATs, model API keys, database files or credentials in prompts, commits,
  workflow outputs or artifacts.
- Do not expose Maestro's unauthenticated Streamable HTTP listener publicly. Use
  stdio locally, or an authenticated HTTPS gateway for a remote MCP deployment.
- Merge, release, deploy, publish, spend, change permissions or perform destructive
  actions only after explicit human authorization.
- The independent reviewer must review the exact candidate SHA and must not silently
  author or repair the candidate under review.
- If either connector is unavailable, state which side is unavailable and stop short
  of claiming a closed loop. A GitHub-only action is not a Maestro transition.

## Operational definition of connected

The loop is connected only when all of the following are true in the same session:

1. ChatGPT reads a live Maestro workflow snapshot through MCP.
2. ChatGPT reads and acts on the intended GitHub repository through GitHub.
3. A real GitHub change or check is tied to a Maestro work item by exact SHA/URL.
4. ChatGPT writes the inspected result back through a guarded Maestro transition.
5. A subsequent Maestro read shows the resulting event and updated workflow state.

Merged MCP server code, or a connected GitHub integration, is not by itself proof that
this end-to-end connection is active.
