# Quiet Path — mandatory Maestro operating protocol

Status: ENFORCEMENT POLICY. This file is not proof that the Maestro SQLite engine has been initialized or that an agent adapter is running.

## Non-negotiable rule

No Quiet Path source edit, feature, fix, review claim or phase transition is valid unless it is represented in the active Maestro workflow and reconciled against the exact candidate artifact. A task packet in GitHub is not itself a running Maestro workflow. The SQLite state machine must be initialized and its workflow ID/revision/event chain recorded before execution is described as Maestro-orchestrated.

## Required cycle

1. **GROUNDING**
   - Read the handbook and current source, not a summary.
   - Freeze an immutable source identity (Git SHA or ZIP SHA-256).
   - Record purpose, scope, exclusions, constraints, risks, dependencies and measurable acceptance.
   - Split work into dependency-linked items with named roles.
   - Run the grounding gate. If any prerequisite is unknown, record BLOCKED.
2. **MOMENTUM**
   - Only begin after Maestro accepts current-cycle grounding and all grounding work items are complete.
   - Builder edits an isolated candidate only.
   - Every work item carries acceptance criteria and evidence. No untracked patching.
   - Run deterministic checks and preserve raw logs. Distinguish source-contract, syntax, Luau execution, Studio runtime, device and human evidence.
   - Candidate identity changes after every edit; previous evidence is stale unless re-run against the new identity.
3. **MASTERY**
   - Submit the exact candidate identity.
   - A distinct reviewer who did not author the candidate performs adversarial review.
   - Review must cover the handbook, architecture, lifecycle, persistence, remotes, concurrency, accessibility, safety, tradition, performance and actual play experience.
   - Record findings with severity, location, impact, reproduction/evidence and disposition.
   - No self-review. If no independent reviewer is connected, Maestro verdict is BLOCKED.
4. **REPETITION**
   - Compare expected vs actual.
   - Record regressions, false assumptions, missed gates and lessons.
   - Update durable project state, risk register, evidence and next dependencies.
   - Only then begin a new GROUNDING cycle.

## Project phase gates

Maestro lifecycle stages and handbook product phases are separate axes. A workflow stage never implies a product phase passed. Phase 0 remains OPEN until its own owner, tooling, save/load, world-change and human playtest acceptance evidence exists.

## Candidate and evidence binding

- Each evidence record states candidate SHA-256/Git SHA, command, environment, exit code and log reference.
- Any source change invalidates prior candidate-bound evidence.
- A green Python source-contract test does not prove Luau compiles or executes.
- A passing Luau test does not prove Roblox Studio physics, DataStore behaviour, multi-client isolation or mobile performance.
- Missing evidence is BLOCKED, never inferred PASS.
- Do not use words "tested", "verified", "reviewed", "complete" or "approved" beyond the evidence class actually earned.

## Human approval boundaries

Publishing, production DataStore access/migration, public outreach, spending, permission/security changes, destructive data operations, human playtests and external tradition/safety approval remain owner-controlled.
