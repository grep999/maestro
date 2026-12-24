# coooolbro — Project Work module

Module ID: `coooolbro`
Version: 1.0.0
Runtime: Maestro on GitHub Actions
Primary project: `quiet-path` (The Quiet Path Roblox experience)

## Purpose

A reusable ChatGPT ↔ GitHub Actions ↔ Maestro operating module for real project
delivery. ChatGPT submits one bounded Maestro command, GitHub Actions executes it
against the persistent Maestro SQLite artifact, and ChatGPT retrieves the exact
result and chooses the next command. The module must continue work, not generate
status-only reports.

## System contract

- ChatGPT: project owner-side orchestrator; grounds intent, inspects source, authors
  or reviews changes, submits commands, reads outputs and decides next action.
- Maestro: authoritative workflow ledger; owns stages, revisions, tasks, dependencies,
  assignments, evidence and guarded transitions.
- GitHub Actions: worker runtime; restores the previous SQLite artifact, executes
  one allow-listed CLI command, uploads the updated database and returns output.
- Project repository/artifacts: source of truth for code and candidate identity.
- Never infer success from a queued run, a green unrelated CI run, an issue comment
  without matching run evidence, or a stale candidate SHA.

## Dispatch and pickup

1. Read the project module and mandatory project RUNBOOK.
2. Read current Maestro state through the latest `maestro-state` artifact or worker
   output. Record workflow ID, stage, revision, candidate identity and event-chain
   verification.
3. Choose exactly the highest-priority dependency-ready item in the RUNBOOK.
4. Create a GitHub issue titled `[maestro] <project>/<operation>`. Body must be a
   JSON object with only `command` and `args`, e.g.
   `{"command":"list","args":["--project","quiet-path"]}`.
5. Wait for the `Maestro issue command` Actions run triggered by that issue.
   Retrieve the run, inspect its job conclusion and step output, then retrieve the
   `maestro-state` artifact and structured result.
6. Verify that result's workflow ID/revision/candidate and evidence match the task.
   Read the updated state before issuing the next command.
7. For source work, create an isolated branch/PR in the actual project source repo.
   Run the project's acceptance checks on the exact candidate SHA. Submit result
   and evidence back to Maestro; do not mark work complete from a report alone.
8. Repeat until blocked by a real dependency, missing execution capability, or
   human approval boundary. Record blockers explicitly; never fabricate progress.

## Quiet Path binding

Mandatory inputs, in order:
- `projects/quiet-path/PROJECT.md`
- `projects/quiet-path/FLOW_CONTROL.md`
- `projects/quiet-path/RUNBOOK.md`
- `projects/quiet-path/GROUNDING.md`
- `projects/quiet-path/QUALITY_GATES.md`
- `projects/quiet-path/MOMENTUM_EVIDENCE.md`
- The Quiet Path Agent Build Handbook v2 (project constitution)

Mandatory delivery sequence from RUNBOOK:
1. Ground actual Maestro workflow and candidate.
2. Repair canonical test runner (`QP.MOMENTUM.TEST-RUNNER`).
3. Fix Bloom transaction correctness (`QP.MOMENTUM.BLOOM-TRANSACTION`).
4. Finish meditation/Presence lifecycle and persistence correctness.
5. Deliver continuous Valley → Ashram → Forest → Waterfall → Lake → Cave → Summit.
6. Verify with Luau tests/compile, Rojo, Studio, persistence, two-client, accessibility,
   performance, soak and human newcomer tests as available.
7. Independent challenge, repetition and product gates.

Project constraints:
- No XP, coins, rarity, leaderboard, streak, FOMO, visible spiritual score or paid powers.
- No conventional combat/boss progression.
- No invented scripture, sacred objects as loot, or supernatural/health promises.
- Server-authoritative progression; failed profile loads must never overwrite saved data.
- No self-review. Missing runtime, device, human or independent-review evidence is
  BLOCKED, never PASS.
- Phase 0 remains OPEN until its explicit owner/tooling, persistent world-change,
  save/load and human-playtest gates are accepted.

## Current grounded project state

- No live Quiet Path Maestro workflow ID/revision/event chain was previously verified.
- Current candidate archive: `the-quiet-path-deep-review-build.zip`,
  SHA-256 `daef9e16694f316cab5fb95316dd7b56c91bd7f02107f4e24209d13ece63f181`.
- Derivative world-art archive SHA-256:
  `47ad4c0cc0d99a2381766f6d14b4436e0ed057f6f10fbed02d86293e1d074a00`.
- The archive has source-level evidence only; Luau compile, Rojo build, Studio runtime,
  DataStore, multi-client, device, performance, soak and human playtest evidence
  remain unverified.
- First required work item is the canonical test-runner repair. Do not patch source
  until the workflow is initialized, grounded and the candidate is registered.

## Current integration limitations

The initial GitHub Actions bridge is an asynchronous issue/Actions/artifact round trip,
not a permanently connected MCP service. Its state continuity currently depends on
GitHub Actions artifacts (30-day retention); artifact expiry/deletion breaks continuity.
The worker checks out the Maestro repository. It does not yet automatically check out
the private Quiet Path source repository or run Roblox Studio. Source execution must
not be claimed until a project source checkout and required toolchain are explicitly
wired into a worker.

The module is operational only when:
- the Actions worker workflow is merged into the default branch;
- a real first `[maestro]` issue dispatch completes;
- the returned state artifact is downloaded and parsed;
- the Quiet Path workflow ID, revision and verified event chain are recorded;
- subsequent commands restore and advance that same database.

## Stop conditions

Stop and report a concrete blocker if:
- the source repository or exact source candidate cannot be accessed;
- the previous state artifact cannot be restored;
- workflow verification fails;
- a revision is stale or a guarded transition rejects;
- required builder/reviewer adapters are absent;
- Studio/device/human evidence is required but unavailable;
- a human-only approval is required.

Do not create a competing database when a prior state artifact is available. Do not
silently initialize a fresh ledger after artifact loss; flag continuity break and
request owner decision.
