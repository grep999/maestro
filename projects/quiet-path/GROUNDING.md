# The Quiet Path — Grounding packet

Project: `quiet-path`
Cycle: governance reset
Status: **BLOCKED — engine workflow not initialized**
Candidate under review: `the-quiet-path-deep-review-build.zip`
Candidate SHA-256: `daef9e16694f316cab5fb95316dd7b56c91bd7f02107f4e24209d13ece63f181`

## Purpose

Re-establish a truthful, controlled first vertical-slice workflow. The handbook, Maestro engine, task packets and candidate evidence must agree before further implementation is represented as governed work.

## Grounded facts

1. The Maestro repository contains a durable SQLite state machine with GROUNDING, MOMENTUM, MASTERY and REPETITION stages, revision checks, append-only hash-chained events, task/work-item and assignment support.
2. The Quiet Path branch contains a project adapter and task packets, but no verified SQLite workflow ID or event history has been recorded.
3. Therefore the project has not yet been proven to be running through Maestro. The adapter is documentation/configuration, not an engine execution.
4. The current review candidate is identified by the SHA-256 above. It has not been compiled or run in Roblox Studio.
5. The source review identifies blocking lifecycle, transaction, persistence and accessibility risks. Details are in `MOMENTUM_EVIDENCE.md`.

## Blocking dependencies

- Initialize Maestro against an explicit project-scoped SQLite database.
- Start the Quiet Path workflow and record its workflow ID, revision and event chain.
- Submit a complete grounding packet to the engine and satisfy all grounding work items.
- Confirm the source baseline, toolchain and exact private Studio environment.
- Create dependency-linked work items for the P1 mechanics and verification tasks.
- Ensure a genuinely distinct reviewer is available before MASTERY; otherwise leave it BLOCKED.

## Acceptance

- Maestro `show`, `events` and `verify` demonstrate a real workflow and intact event chain.
- Workflow stage and project adapter state agree.
- Current baseline identity is consistent across task, evidence and adapter.
- Every code change is bound to an active work item and candidate hash.
- Missing Studio, device, human or independent-review evidence remains BLOCKED.
- Phase 0 remains OPEN until its own handbook gates pass.

## Next increment

Initialize and ground the Maestro workflow. Do not start another code patch or expand gameplay until this grounding gate is accepted.
