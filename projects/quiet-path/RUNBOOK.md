# The Quiet Path — delivery runbook for Maestro

Version: 1.0
Project: `quiet-path`
Authority: The Quiet Path Agent Build Handbook v2
Maestro lifecycle: GROUNDING → MOMENTUM → MASTERY → REPETITION

This is the execution runbook. It is intentionally not a design essay or a progress report. Maestro must use it to select and govern the next concrete work item. The handbook remains the constitution; this file orders delivery and defines what counts as finished.

## Product outcome

Deliver a playable, beautiful, quiet mountain journey in Roblox. The player should experience a continuous place, not a collection of disconnected systems or greybox rooms. Stillness, devotion, selfless service and release are expressed through world, sound, movement and encounters—not scores, currencies, streaks, grind, conventional combat or pressure.

## Current baseline

- Source candidate: `the-quiet-path-deep-review-build.zip`
- SHA-256: `daef9e16694f316cab5fb95316dd7b56c91bd7f02107f4e24209d13ece63f181`
- Candidate is source-inspection only; no Luau compile, Rojo build or Studio runtime evidence.
- The separate world-art-pass archive is a derivative and MUST be hashed, inspected and grounded as a new candidate before any of its changes are treated as accepted.
- Product Phase 0 remains OPEN. Do not claim Phase 1 or release readiness.

## Execution order — do the work, do not produce status-only cycles

### 0. Ground the actual project and Maestro workflow

1. Inspect the user's existing Maestro installation/database. Never create a competing database if the existing one is reachable.
2. Run `maestro show`, `maestro events`, and `maestro verify` for the Quiet Path workflow; record workflow ID, stage, status, cycle, revision, event-chain verification and assignments.
3. If no Quiet Path workflow exists, create it from the actual checked-out project using Maestro's supported coding path:
   `maestro coding-start quiet-path "Build the first complete playable mountain journey" "A beautiful, continuous, persistent Roblox experience with verified core interactions"`
4. Ground the workflow with this runbook, Handbook v2, `GROUNDING.md`, `QUALITY_GATES.md`, the exact source candidate hash, risk register, toolchain facts and task dependencies.
5. Seed work items and assign builder/reviewer roles using Maestro. Do not mark tasks READY until dependencies and acceptance evidence are satisfied.
6. If the engine or DB is inaccessible, record that as an execution-environment blocker and request the actual workspace connection. Do not claim the engine has picked up tasks.

### 1. Repair the delivery toolchain first

Task: `QP.MOMENTUM.TEST-RUNNER`

- Make one canonical command execute all six source-contract scripts.
- Make Python test discovery reliable, or explicitly invoke the repository's naming convention.
- Make Luau-backed tests emit clear NOT RUN diagnostics when the interpreter is absent; never crash with IndexError.
- Toolchain checks must distinguish missing tools from test failures.
- Run the full command and preserve raw output, versions, exit status and candidate hash.
- Do not weaken, delete or silently skip tests.

Acceptance: clean checkout, documented single command, every available test executed, missing toolchains reported explicitly, nonzero overall result when required checks cannot run.

### 2. Fix transaction and lifecycle correctness

Task: `QP.MOMENTUM.BLOOM-TRANSACTION`

- Make bloom tending transactional: calculate proposed profile changes without consuming shared history; commit profile changes; only then commit interaction history.
- Serialize concurrent activations per shared flower or use an equivalent atomic ownership mechanism.
- Prove failed persistence can be retried and simultaneous activations cannot double-award or corrupt history.
- Then address meditation completion invalidation, presence eligibility ownership, session generations, failed-load/read-only behaviour and explicit schema migrations.
- Each fix gets a bounded task, regression tests and exact evidence.

### 3. Finish the first continuous playable journey

Do not polish isolated props while the route is broken. Deliver one coherent route:

Valley → Ashram → Forest → Waterfall → Lake → Cave → Summit.

- Continuous terrain, readable paths and natural landmarks; no portal-room feeling.
- Meditation: standing/sitting/settling/still/deep/rising states; input always exits; no idle farming.
- Seva: sweep courtyard, carry water, raise fallen tree. No counters, timers, punishment or failure screens.
- World changes are persistent, server-authoritative, stream-safe and per-player where appropriate.
- Narrative is sparse, original and never presented as scripture or divine instruction.
- Siddhi-like experiences are fictional, noncompetitive, optional and can be set down.
- All controls support touch, keyboard/mouse and gamepad; reduced motion and non-audio equivalents exist.

### 4. Verification and independent challenge

Run, in order, as available:
1. Python source-contract and regression suite.
2. Luau unit/integration tests.
3. Luau compile and Luau LSP.
4. Rojo sourcemap and build.
5. Roblox Studio server/client runtime.
6. DataStore failure, save/rejoin, shutdown and migration tests.
7. Two-client isolation/concurrency and forged/repeated remote tests.
8. Mobile/gamepad/accessibility, streaming, frame-rate and one-hour soak.
9. Human newcomer playtest with no coaching for ten minutes.

A missing environment means NOT RUN/BLOCKED, never PASS. Candidate changes invalidate prior candidate-bound evidence. Mastery requires a genuinely distinct reviewer who did not author the candidate.

### 5. Product gates

Phase 0 remains open until:
- owner/tooling/target-date facts are recorded;
- one seated meditation and one seva interaction produce a visible persistent world change;
- save/load survives rejoin without overwriting failed loads;
- five human testers have tried the slice and at least three notice the world change unprompted;
- owner accepts the gate.

Only then proceed to Phase 1. No public publishing, spending, external outreach, production DataStore changes or permission changes without owner approval.

## Maestro operating instruction

At each run:
1. Read this runbook and Handbook v2.
2. Read current workflow state and event chain.
3. Select the highest-priority dependency-ready task.
4. Execute the work in an isolated candidate.
5. Run its acceptance checks and preserve raw evidence.
6. Update the task, candidate identity and evidence.
7. Request distinct review when ready.
8. Continue to the next dependency-ready item; do not stop at a report.

Never invent agents, workflow transitions, runtime tests or approvals. Maestro governs work; it does not itself launch agents. Use only configured, observable adapters. If no builder adapter is available, make the assignment explicit and blocked rather than pretending execution occurred.
