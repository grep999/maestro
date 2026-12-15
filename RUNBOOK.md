# Maestro Engine Rebuild — Runbook v1

Durable rebuild of the Maestro workflow engine at a new location, adopting the
hardened 992-line engine, fixing the review findings, migrating the live DB,
and cutting over all entry points.

## Targets and defaults

- New build location: `/home/m/src/maestro` (git repo, branch `main`, tag `v0.3.1` at completion).
- Live DB: `/home/m/.maestro/state.sqlite3` (7 workflows, 300 events, 63 work items, 11 assignments).
- Backup dir: `/home/m/.maestro/backup/`.
- Source artifacts (provenance recorded, not vendored):
  - `~/Downloads/maestro-main-1.zip` (v0.3.0 tree, 60 entries) — docs/schemas/CLI base.
  - `~/Downloads/maestro-engine-full.py` (992 lines) — new engine.
  - Deployed `/tmp/maestro-main` (v0.2.0, engine sha `9b65b6…`) — reference only, never modified.
- Session skill docs updated: `maestro-workflow` (engine-invariants, cli-invocation), `hive-maestro-playbook` if it names `/tmp` paths.

## Behavior changes the new engine introduces (must be surfaced, not silent)

1. `PASS` requires ≥1 required check in the momentum packet (empty `checks: []` no longer passes).
2. A check carrying `evidence_class` must be `VERIFIED` to support `PASS`. `log_hash`/`exit_code`
   enforcement only if `require_verified_checks=1` (default off).
3. `CONDITIONAL` requires non-empty findings (tracked conditions).
4. Reviewer actor may not equal builder actor (case-insensitive), once builder_actor is set.
5. `deliver` cannot overwrite a submitted candidate until FAIL returns to MOMENTUM.
6. `add_work_item` / `change_work_item` no longer bump the workflow revision — live assignments
   survive work-item churn.
7. Legacy rows must be backfilled (`*_cycle` columns) or `begin_momentum` rejects old GROUNDING
   packets — see Phase 3.

## Phase 0 — Preflight (read-only)

0.1 Capture artifact hashes into `PROVENANCE.md`:
```bash
sha256sum ~/Downloads/maestro-main-1.zip ~/Downloads/maestro-main.zip ~/Downloads/maestro-engine-full.py /tmp/maestro-main/maestro/engine.py
```
0.2 Capture live DB state vector (per workflow: id, stage, status, cycle, revision, packet presence)
to `migration/pre_state.json`. Acceptance: matches the values read on 2026-12-14
(828514ae GROUNDING ACTIVE cyc13 rev140; 27f772f6 CANCELLED; 6cb222ea + 8b56b84f COMPLETED;
81dd1b41 / ba359787 / 3a6351c1 GROUNDING ACTIVE cyc1).
0.3 Hot backup:
```bash
mkdir -p /home/m/.maestro/backup
sqlite3 /home/m/.maestro/state.sqlite3 ".backup '/home/m/.maestro/backup/state-PRE.sql.bak'"
sha256sum /home/m/.maestro/backup/state-PRE.sql.bak
```
Acceptance: `PRAGMA integrity_check` on backup returns `ok`. Rollback anchor for the whole run.

## Phase 1 — New tree

1.1 `git init /home/m/src/maestro` (branch `main`), `.gitignore`: `__pycache__/`, `*.sqlite3*`, `.venv/`.
1.2 Extract `maestro-main-1.zip` into the tree (gives v0.3.0 docs, schemas, tests, adapters stub, pyproject).
1.3 Replace `maestro/engine.py` with `maestro-engine-full.py` (byte copy, hash recorded in PROVENANCE).
1.4 Commit: `base: v0.3.0 tree + full engine` (sha recorded).

## Phase 2 — Refactor work list (each item: edit + acceptance test)

- R1 Engine adoption checklist — verify full.py actually closes findings F1–F6
  (dup `_stage_clear`, TOCTOU gates, revision-driven staleness, CONDITIONAL, reviewer
  independence, learn/progress contradiction). Confirmed by source read; each gets a
  regression test in R7. Remaining gaps after adoption: none of F1–F6.
- R2 Indexes + duplicate guard (migration SQL, applied in Phase 3):
  ```sql
  CREATE INDEX IF NOT EXISTS idx_events_wf ON events(workflow_id, seq);
  CREATE INDEX IF NOT EXISTS idx_work_items_wf ON work_items(workflow_id, status);
  CREATE INDEX IF NOT EXISTS idx_assignments_wf ON assignments(workflow_id, status);
  CREATE UNIQUE INDEX IF NOT EXISTS uq_assignments_open
    ON assignments(workflow_id, stage, role)
    WHERE status IN ('PROPOSED','ACCEPTED','RUNNING');
  ```
  Precondition: dedupe existing open assignments first (Phase 3 step 3.3) — the live DB
  has 2 violating groups (ARCHITECT ×2, RESEARCHER ×9 on `81dd1b41`).
- R3 Durability: `PRAGMA synchronous=FULL` in `Maestro._db()` (one line, next to `busy_timeout`).
  Acceptance: `PRAGMA synchronous` returns 2 (FULL) on a fresh connection.
- R4 `maestro/adapters/protocol.py` — minimal stdlib implementation (`abc` + `dataclasses`:
  `AdapterCapability`, `AdapterError`, `AgentAdapter`, `AgentEvent`, `AgentResult`,
  `AssignmentPacket`, `EventKind`, `Registry`, `get_registry`, `register_adapter`),
  ~80 lines, no dependencies, so `adapters/__init__.py` imports stop being dead.
  ponytail: single-file protocol, no plugin discovery — add when a second adapter exists.
- R5 CLI (`maestro/cli.py`): add `--actor` to all write subcommands (default per command,
  same as engine defaults), `--candidate-ref` and `--require-verified` on `review`.
  Keep all existing flags/JSON shapes identical. Acceptance: every old invocation form
  from `cli-invocation.md` still parses (quoting suite from the skill reference).
- R6 Migration ledger: skip (full.py's idempotent `ALTER` map is enough for one deploy
  target). Add a `schema_migrations` table only when a second deployment target exists.
- R7 Test suite: port the 8 existing tests, then add one test per fixed invariant:
  `test_pass_requires_required_checks`, `test_conditional_requires_findings`,
  `test_reviewer_cannot_equal_builder`, `test_assignment_survives_work_item_churn`,
  `test_stale_cycle_grounding_rejected`, `test_candidate_not_overwritten_after_submit`,
  `test_completed_progress_must_be_explicit_100`, `test_failed_checks_block_pass`.
  Acceptance: `python3 -m unittest discover -s tests -v` — 16 tests, all green.
- R8 Docs consistency: README + `docs/PHASE0_HARDENING.md` claims matched to actual code
  (CONDITIONAL semantics = findings tracked, stage still advances; verified-check gate off
  by default). `STAGE_MODEL.md` CONDITIONAL row updated. `REPOSITORY_STATUS.md` refreshed.

## Phase 3 — Data migration (on a COPY first)

3.1 Copy backup → `state-MIG.sqlite3`; run `python3 -c "from maestro.engine import Maestro; Maestro('/path/state-MIG.sqlite3')"`
    to apply the 8-column ALTER map. Acceptance: `PRAGMA table_info(workflows)` shows all new columns.
3.2 Backfill cycle tags:
    ```sql
    UPDATE workflows SET grounding_cycle=cycle WHERE grounding<>'{}';
    UPDATE workflows SET momentum_cycle=cycle  WHERE momentum<>'{}';
    UPDATE workflows SET mastery_cycle=cycle   WHERE mastery<>'{}';
    UPDATE workflows SET candidate_submitted=1 WHERE stage IN ('MASTERY','REPETITION') AND momentum<>'{}';
    ```
    Assumption recorded: existing packets belong to the row's current cycle (4 live GROUNDING
    rows, no MASTERY rows). `builder_actor` stays NULL for legacy rows → independence check
    activates for future deliveries only. Documented in migration log.
3.3 Dedupe open assignments: for each (workflow, stage, role) group keep the newest
    (`max(created_at, id)`), `CANCELLED` the rest with reason `superseded duplicate`.
3.4 Apply R2 indexes to the copy. Acceptance: unique index creation succeeds.
3.5 Functional probe on the copy, all read/write via CLI against it:
    - `show` / `list` / `events` / `work-items` / `assignments` on every workflow.
    - `begin-momentum` on `81dd1b41` (backfilled row) — must NOT raise
      `Momentum requires current-cycle Grounding`.
    Acceptance: zero errors across all 7 workflows.
3.6 Atomic swap: `mv state-MIG.sqlite3 → /home/m/.maestro/state.sqlite3` after a fresh
    pre-swap backup. Rollback: restore Phase 0 backup.

## Phase 4 — Cutover

4.1 Entry point: all invocation switches to
    `PYTHONPATH=/home/m/src/maestro python3 -m maestro --db /home/m/.maestro/state.sqlite3`.
4.2 `session_start.sh` (ramshield profile): replace the `/tmp` unzip self-heal block with a
    check that `PYTHONPATH=/home/m/src/maestro python3 -c "import maestro"` succeeds and the
    git tree is clean; fail with the repo path otherwise. Keep a `.bak` of the old script.
4.3 Skills: rewrite `maestro-workflow/references/engine-invariants.md` (gaps table → enforced
    table + the 7 behavior changes above), update `cli-invocation.md` paths/self-heal text,
    grep `hive-maestro-playbook` for `/tmp/maestro-main` and update.
4.4 Memory: update the maestro note (new path, new invariants, dedupe outcome).
4.5 `/tmp/maestro-main` left untouched until Phase 5 passes, then removed (volatile anyway).
4.6 ponytail: no `pip install -e`, no venv — PYTHONPATH is the deploy mechanism and it works.

## Phase 5 — Verification gate (all must pass before declaring done)

| # | Command | Expected |
|---|---------|----------|
| 5.1 | `python3 -m unittest discover -s tests -v` (in `/home/m/src/maestro`) | 16/16 PASS |
| 5.2 | `python3 scripts/validate_contracts.py` | PASS 3/3 |
| 5.3 | Full-cycle CLI smoke on a throwaway DB: start → ground → begin-momentum → deliver → submit-mastery → review PASS (reviewer ≠ builder) → learn | every step exit 0 |
| 5.4 | Same smoke with reviewer == builder | exit 2, `reviewer independence violated` |
| 5.5 | assign → add-work → assignment ACCEPTED (no revision bump) | exit 0 |
| 5.6 | Read-only pass over live DB: show/list/events/work-items/assignments ×7 workflows | exit 0 |
| 5.7 | `PRAGMA synchronous` on live connection | 2 |
| 5.8 | `git -C /home/m/src/maestro status` clean, tag `v0.3.1` | clean |

## Phase 6 — Report

Evidence table: artifact SHAs, git commit SHAs, test counts, live DB revision vector
before/after, backup path + hash, skill files changed. Any NOT RUN / BLOCKED item stated
explicitly with the exact command for manual rerun.

## Rollback (any phase)

1. Restore DB: `cp backup/state-PRE.sql.bak → /home/m/.maestro/state.sqlite3` (+ WAL/SHM removed).
2. Restore `session_start.sh.bak`.
3. PYTHONPATH back to `/tmp/maestro-main` (untouched during the run).
4. `~/src/maestro` stays as a git repo — history preserved, no cleanup needed.

## Open default (override by saying so)

- Build location defaults to `/home/m/src/maestro`.
- `require_verified_checks` stays 0 (log_hash gate off) — deterministic gate runner is
  explicitly listed as Phase 1+ in PHASE0_HARDENING.md.

---

## Completion record (2026-12-14)

- Phase 0: hashes in PROVENANCE.md; backup `/home/m/.maestro/backup/state-PRE.sql.bak`
  sha256 `ec035f86cc525e3b1a82ad45a0b929c13b084a7347e840f8870ae2a72d953b2c`, integrity ok.
- Phase 1: `ccf6f64` base v0.3.0 tree + engine sha `72a69642…`.
- Phase 2: `f218973` sync=FULL, adapters/protocol.py, CLI flags, 16/16 tests, docs grounded
  (README over-claims coding-start/run-checks/adapters subcommands — removed).
- Phase 3: migration on copy: ALTER map applied, `*_cycle` backfilled, 9 duplicate open
  assignments CANCELLED (2 legit PROPOSED kept), 4 indexes created, begin-momentum probe on
  legacy GROUNDING row passed. `state-PRESWAP.sql.bak` taken; swap done.
- Phase 4: `session_start.sh` no longer unzips anything — hard-fails if the checkout breaks.
  Skills maestro-workflow / hive-maestro-playbook / ramshield-code-audit-protocol updated.
- Phase 5: 16/16 unittest PASS, contracts 3/3 PASS, full-cycle smoke PASS (cycle 2,
  progress 50 persisted), independence rejection PASS, assignment-survives-churn PASS,
  duplicate-open-assignment rejected by partial UNIQUE index (CLI exit 2, named error),
  live DB read-only sweep 7/7 workflows, synchronous=2, all 4 indexes live.
- Phase 6: `671991d` index init fix; tag `v0.3.1`.
- Legacy DB caveat: `builder_actor` NULL on pre-cutover rows — independence gate activates
  for deliveries made after cutover only.

Rollback (unused): `cp backup/state-PRE.sql.bak /home/m/.maestro/state.sqlite3`, restore
session_start.sh from git history of the profile, PYTHONPATH back to /tmp/maestro-main.

## Phase 7 — v0.3.2 expansion to 9 (2026-12-14, same day)

- `maestro/checks.py`: deterministic gate runner (`run-checks` CLI). argv-only, no shell;
  every check gets `exit_code` + `log_hash` + `evidence_class: VERIFIED`; non-zero exit
  or missing binary = `failed`, timeout = `failed` with `exit_code: null`. `review
  --require-verified` now has a real producer.
- `maestro/adapters/subprocess_adapter.py`: first shipped adapter (launch/poll/cancel,
  PATH discovery, per-run log + hash). No credentials involved; identity stays with 9router.
- `migration/002_backfill_builder_actor.sql`: backfills `builder_actor` from the append-only
  event log for rows delivered pre-cutover. Applied live after `state-PRE-BACKFILL.sql.bak`
  (sha `4706ebfa…`); 4 rows backfilled, 3 never-delivered rows correctly stay NULL.
- Tests: 27 total — +7 (gate runner ×4 incl. engine-integration with `require_verified=True`
  and a forged-check rejection, subprocess adapter ×3 incl. registry + missing-binary,
  concurrency "exactly one winner" ×1 across 4 processes, durability ×2 incl. sync=2 and
  rolled-back stale write).
- Docs: README gains Gate trust + Duplicate dispatch guarantee rows, auth explicitly
  delegated to 9router, architecture surface now matches reality.
- Version: 0.3.2 (pyproject + `__init__` in sync).

## Phase 8 — triple-model hive review (2026-12-14)

Round 1: 62 KB source pack inlined to 3 independent lanes — deepseek (freepi),
qwenf (freepi), nemosuper (openrouter, non-freepi). All three returned text.

| Finding | Source | Verified | Action |
|---|---|---|---|
| Stale RUNNING assignment wedges its (workflow,stage,role) slot permanently | deepseek | REAL — status check covered CANCELLED too | `assignment_transition`: CANCELLED now always escapes stale check |
| Gate-runner log filename collides within one second for same-named checks | deepseek | REAL | uuid8 suffix added |
| `require_verified` accepts arbitrary `log_hash` string, no file/hash binding | deepseek + nemosuper (independent) | REAL | engine recomputes sha256 of `log_path` and requires match |
| `add_work_item` INSERT supplies 10 values for 12 columns | qwenf | INVALID — 10 placeholders + 2 SQL literals = 12; 64 live work items disprove it | rebuttal in round-2 pack |
| Legacy MASTERY row with empty momentum is unwedgable except cancel | deepseek | edge case; no such live row | documented; `cancel` remains the escape hatch |

Round 1 verdicts: deepseek FIX-FIRST (wedge), nemosuper FIX-FIRST (evidence trust),
qwenf FIX-FIRST (INVALID claim). Fixes landed in this commit; 30 tests (3 new regressions).

Round 2: re-dispatch on the FINAL diff to fresh lanes; recorded below when complete.

Round 2 (diff 3569fe1..dbe4d15): deepseek + savant FIX-FIRST, nemlight SHIP.
Two lanes independently flagged: (a) CANCELLED escape also skipped the `not w`
missing-workflow reject; (b) proof hash read could throw OSError instead of a
WorkflowError. Both acted on. deepseek's "proof is self-forgeable" is accepted as a
documented ceiling (see below); response: `log_path` restricted to the engine DB's
`logs/` directory, hash read wrapped in OSError→False, missing-workflow reject restored.

Also accepted as documented ceilings (not blockers):
- `require_verified` proof cannot fully separate prover from verifier when one actor
  controls both the check files and the packet; hard binding needs the gate runner as a
  distinct principal or 9router-signed receipts. Tracked for Phase 1+.
- Legacy MASTERY rows with empty momentum can only exit via `cancel`.
- `required: false` on failing checks is reviewer-visible in the packet; the independent
  reviewer, not the engine, is the guard. `review` records all checks verbatim.

Round 3 (final diff): qwenf SHIP, nemosuper SHIP, glm53flash FIX-FIRST (unwrapped `_file_sha256` OSError race). Wrapped; 32 tests green. Three rounds, 9 lane verdicts, 6 real fixes, 1 rebutted false claim.

## Phase 9 — OBJECTIVES O1-O4 (2026-12-14)

- O1 evidence body: GateRunner persists raw logs (`log_path`); engine proof is single-path
  (file under DB `logs/` + sha256). Identity-string trust branch deleted. Tests:
  `test_gate_runner_produces_verified_check` (rehashes persisted log),
  `test_identity_strings_alone_are_not_proof`, `test_proof_outside_log_dir_rejected`.
- O3 clerical: `--revision` optional (read-then-write, stale still fails closed);
  `deliver --checks-from <run-checks output>` merges VERIFIED checks by construction.
- O4 kills: orphan `_engine_src_*` + `engine.py.b64*` deleted; fake `e3b0c44…`
  example hashes removed; lying durability test renamed to what it asserts.
  REJECTED kill: `coding.py` worktree helpers — public API of a published package.
- E2E proofs (each): start->ground->begin-momentum->run-checks->deliver(--checks-from)
  ->submit->review PASS --require-verified, no `--revision` typed anywhere.
- 32/32 unittest PASS. Version stays 0.3.3 (same release line as merged remote main).

## Phase 10 — hash-chained events + `maestro verify` (2026-12-15)

- O5 (new, from the split): the audit trail must be provable outside the DB. Every
  event row now carries `prev_hash` + `hash` (per-workflow chain, genesis `0*64`,
  canonical line = seq|wid|rev|kind|old|new|actor|payload|stamp, bound under
  BEGIN IMMEDIATE so seq is authoritative).
- `maestro verify <wid>` recomputes the chain; exit 3 + broken seq on tamper.
  Tamper tests: payload edit, middle deletion, legacy backfill, seal-then-append.
- `backfill_hashchain()` seals legacy rows (temporarily drops the append-only
  triggers, reseals them). Live DB sealed: 339/339 events across 8 workflows,
  all verify ok. Pre-migration backup sha `301d52c9…`.
- Named limitation (printed in OBJECTIVES + here): the chain proves tampering,
  not prevention — a DB owner can drop triggers or rewrite the whole chain. A
  tail anchor published outside the DB closes that; needs a decision.

## Phase 11 — external tip anchors (2026-12-15)

- `verify` returns the chain tip per workflow; `maestro verify` (no wid) checks all.
- Caught in production on first run: another session appended 3 events (seq 340-342)
  with a stale engine — NULL hashes, prev_hash link broken. Resealed after inspection
  (legit WORK_ITEM_CREATED, not tamper). Lesson: seal only from current code; the
  chain found the gap the triggers never would.
- Tips published here (pushed to GitHub = outside the DB owner's reach); truncation
  of the live DB is detectable against these:

- `81dd1b41` tip `4ba3de3eb6d5d49b07880cc0…` events 88
- `72e663ec` tip `aab1de8c7cbfe90129b26dc9…` events 33
- `27f772f6` tip `3997e6a82c622b1053916ead…` events 5
- `3a6351c1` tip `17c54e85f5f8e9f7311abe01…` events 20
- `ba359787` tip `fba845544dcae4570272f3c9…` events 26
- `8b56b84f` tip `cafbc4d3aa5aa5e79cd50302…` events 10
- `6cb222ea` tip `35d4bb70241e0e54b7d82f8d…` events 22
- `828514ae` tip `57f8865ea530d607f8950938…` events 141

## Phase 12 — collaboration loop (2026-12-15): no lane works in limbo

| Piece | Contract |
|---|---|
| `maestro` | durable state, guards, hash-chained audit; does not launch agents |
| hive `dispatch` | one question -> one answer; `session` reuse = same-agent follow-up |
| hive `blackboard` | cross-agent chaining; empty lane retried then recorded, never silent |
| `scripts/consult.py` | governed dialogue: schema-validated rounds, replies chained forward, dead lanes recorded, transcript per round |
| consult `--broker` | bounded queue: agents in one round run concurrently; a hung lane times out and is recorded blocked, never stalls the round |
| `schemas/consult.schema.json` | hook governor: a dispatch without required fields cannot pass |
| `scripts/validate_contracts.py` | proves schema and validator agree (4/4) |
| context-mode MCP | indexes large inputs; retrieve cited chunks only — never dump whole repos to lanes |
| skills | load before dispatch (maestro-workflow, hive-agent-army, hive-maestro-playbook) |

Loop for closing a finding inside the framework:
1. finding -> `maestro add-work` (RESEARCHER, acceptance JSON list).
2. context-mode index -> retrieve cited chunks -> inline via `--context`; lanes quote, never guess.
3. `consult.py --goal ... --agents a,b --rounds N` — A asks B, B's reply feeds A; every round schema-validated before dispatch.
4. `blocked`/all-dead -> unblock path or add-work with evidence; `advance` -> `complete-work` with the transcript as evidence.
5. `maestro review` gates the stage; `verify` seals the audit; tips published.

Rules keeping dialogue organic:
- The next question carries the previous reply verbatim — agents extend, not restate.
- Empty lane -> retried by the runner, recorded blocked on failure. Limbo impossible by construction.
- Anything failing the schema gate never reaches a lane.
