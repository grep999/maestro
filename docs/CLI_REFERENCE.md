# Maestro CLI reference (v0.3.3)

Source of truth: `maestro/cli.py` (parser), `maestro/engine.py` (rules).
Invocation: `PYTHONPATH=/home/m/src/maestro python3 -m maestro [--db PATH] <cmd> ...`
Default DB: `.maestro/state.sqlite3`. Live DB: `/home/m/.maestro/state.sqlite3`.

Exit codes: `0` ok · `2` any error (WorkflowError, AdapterError, bad JSON/file;
message on stderr) · `3` `verify` found a broken chain (names first broken seq;
JSON `{ok:false, broken_seq, detail}` still printed).
Env: `MAESTRO_ADAPTERS` — JSON list registering CLI adapters at startup (see Adapters).

`--revision` on every mutating command defaults to *current revision read now*.
Pass an explicit number when you need stale-revision protection
(`stale revision` / `concurrent update; reload workflow`).

## Lifecycle

| command | args | effect |
|---|---|---|
| `start` | `project_id title objective [--baseline REF] [--actor A] [--require-verified]` | create workflow at GROUNDING |
| `coding-start` | `project_id title objective [--workspace DIR] [--risk R0..R3] [--actor A]` | start + ground in one go; risk R1+ ⇒ `require_verified_checks=true`; R2/R3 tighten acceptance (see `coding.py`) |
| `coding-seed-work` | `wid [--revision N] [--actor A]` | add the preset research/verify work items |
| `ground` | `wid <packet|@file> [--revision N] [--actor A]` | GROUNDING packet → stage MOMENTUM |
| `begin-momentum` | `wid [--revision N] [--actor A]` | re-enter MOMENTUM (after FAIL/unblock) |
| `deliver` | `wid <packet|@file> [--checks-from FILE] [--revision N] [--actor A]` | candidate for the current `momentum_cycle`; `--checks-from` merges a `run-checks` JSON |
| `submit-mastery` | `wid [--revision N] [--actor A]` | deliver → MASTERY |
| `learn` | `wid <packet|@file> [--revision N] [--actor A]` | MASTERY → REPETITION; packet is the learn record |
| `review` | `wid VERDICT [--findings JSON] [--evidence JSON] [--actor A] [--candidate-ref REF] [--require-verified|--no-require-verified]` | VERDICT ∈ `PASS FAIL BLOCKED CONDITIONAL` (from MASTERY/REPETITION); PASS requires ≥1 required check all `passed` and non-empty `--evidence`; CONDITIONAL requires `--findings`; `--require-verified` binds the check logs under `<db dir>/logs` and re-hashes them; `--candidate-ref`, if given, must equal the delivered ref; reviewer actor must differ from the builder actor |
| `unblock` | `wid [--revision N] [--actor A]` | BLOCKED → MOMENTUM |
| `cancel` | `wid reason [--revision N] [--actor A]` | terminal cancel |
| `show` | `wid` | workflow state JSON |
| `list` | `[--project ID]` | all workflows |
| `events` | `wid` | event log JSON |

Packet shapes (required keys validated in engine):
- **ground**: `purpose`, `sources` (non-empty list), `constraints`, `acceptance` (non-empty list), `next_increment`; optional `dependencies`, `risks`.
- **deliver**: `candidate_ref`, `outcome`, `changed_artifacts`, `checks` (list of `{name, outcome}` where outcome ∈ `passed|failed|skipped|not_run`), `risks`; checks may also be supplied via `--checks-from`. Required checks must be `passed` for PASS.
- **learn**: `expected_vs_actual`, `lessons`, `state_updates`, `next_decision`, `evidence` (non-empty); optional `objective_complete` (bool).

## Work items & assignments

| command | args |
|---|---|
| `add-work` | `wid title outcome role --acceptance JSON [--dependencies JSON] [--revision N] [--actor A]` |
| `work-items` | `wid` |
| `start-work` | `wid item [--revision N] [--actor A]` |
| `complete-work` | `wid item --evidence JSON [--revision N] [--actor A]` |
| `assign` | `wid role capability '<packet JSON>' [--actor A]` → returns `assignment_id` |
| `assignment` | `aid ACCEPTED\|RUNNING\|RETURNED\|CANCELLED [--result JSON] [--actor A]` |
| `assignments` | `wid` |

Assignment packet is free-form JSON recorded for dispatch; Maestro does not
launch agents (boundaries in README). `RETURNED`/`CANCELLED` free the slot.

## Verification & chain

- Every mutation appends an event sealed into a per-workflow hash chain (genesis `0*64`, `prev_hash` + `hash` per row).
- A DB trigger `events_require_seal` aborts any INSERT with `hash IS NULL` — stale writers fail at the edge; `events_no_update` / `events_no_delete` keep history append-only.
- `verify [wid]` — omit wid to check all workflows; exit 3 names the first broken seq.
- `FAIL` returns to MOMENTUM and invalidates the candidate (`momentum_cycle=0`); re-deliver required. Stage-clear gates only advance.
- Legacy NULL-hash rows: `Maestro.backfill_hashchain()` (verify first, refuses to reseal tampered chain; trigger restored in `try/finally`).

## Checks

`run-checks [--workspace DIR] [--preset python|smoke] [--log-dir DIR]`
Runs deterministic `CheckSpec`s (`maestro/checks.py`); logs persist under
`<log-dir>` (default `<db dir>/logs`, required for VERIFIED proof); prints a
JSON list of results usable with `deliver --checks-from`.

## Adapters

`adapters` — registry map. Built-in: `echo`.
`adapter-health --name N` — probe one adapter.
Register CLI agents: `MAESTRO_ADAPTERS='[{"name":"claude","command":["claude","-p"],"model_identity":"claude"}]'`
(bad JSON / bad entries → exit 2, nothing half-registered).

## Consult (dialogue, `scripts/consult.py`)

```
python3 scripts/consult.py --goal G --agents a,b --rounds N [--context f1,f2]
         [--broker] [--workers 2] [--timeout 120] [--out transcript.json]
python3 scripts/consult.py --validate packet.json
```
- Every round is a `schemas/consult.schema.json` packet, validated before dispatch (hook governor).
- Sequential mode: A asks B, reply carried forward verbatim. `--broker`: all agents of a round run concurrently on a bounded worker queue; a hung lane times out and is recorded `blocked`; `shutdown(wait=False, cancel_futures=True)` so nothing holds the process.
- Transcript written after each round; exit 3 if any lane blocked.

## Commit treatment (schemas/commit.schema.json, maestro/commits.py)

Every commit in the governed flow has one fixed shape, at all times:

```
<type>(<scope>): <3..72 chars>

What: <one or two lines>
Why: <one line>
Evidence: <links/hashes>        <- mandatory from MASTERY on

Maestro-Workflow: <wid>         <- required
Maestro-Phase: <stage>          <- must equal the workflow stage now
Maestro-Cycle: <n>              <- must equal workflow cycle
Maestro-Candidate: <sha>        <- MOMENTUM+; MASTERY/REPETITION must equal delivered sha
Reviewed-By: <actor>            <- MASTERY; must equal the recorded reviewer; commit-record
                                #   in MASTERY is refused until a review has been recorded
Evidence-Checks: <names>        <- MASTERY; same required checks that PASS needs
```

- `maestro commit-check <wid> <msg-file> [--sha SHA]` → `{"ok":bool,"errors":[...]}` (exit 2 if broken).
- `maestro commit-record <wid> <msg-file> <sha> [--lanes JSON]` → validates, seals
  `COMMIT_RECORDED` into the hash chain, and appends one line to
  `<db dir>/commits.jsonl` (the feed hive's dashboard `/api/commits` + UI
  "commits" tab read for transparent per-model history).
- Unvalidated commit = never recorded; the feed and the chain only contain
  invariants-clean commits.

## Contracts

`python3 scripts/validate_contracts.py` — validates task/handoff/workflow
schemas + example packets + consult schema/validator agreement (4/4).

## Tests

`python3 -m unittest discover -s tests` — 48 tests: engine lifecycle,
durability/hash chain, tooling, hashchain, consult (dialogue+broker), CLI
surface smoke (every subcommand), stale-writer seal trigger.
