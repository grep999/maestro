# Maestro

**Agent-agnostic workflow control plane for verified coding outcomes.**

Maestro governs how work moves from intention → isolated candidate → independent
challenge → learned next cycle. It does not embed a coding agent. It orchestrates
whatever agents you already trust (Claude Code, Codex, OpenCode, Gemini CLI,
Copilot, local models, custom CLIs) under a strict lifecycle:

```text
GROUNDING → MOMENTUM → MASTERY → REPETITION → GROUNDING
```

- **Grounding** establishes reality, sources, constraints, and the next coherent increment
- **Momentum** is coordinated execution and integration (not a role or a score)
- **Mastery** independently challenges the *exact* candidate against acceptance + evidence
- **Repetition** compares intent vs outcome, updates durable state, and compounds learning

Stage ≠ role. Progress is monotonic. Evidence has classes. External actions stay
approval-gated. The engine is honest about what it does *not* do: it does not
launch agents by itself — adapters do.

## Why this exists

The market is full of agent *launchers*. Few are trustworthy *governors*.
Maestro’s niche is the neutral control plane that proves what an agent did and
whether an independent party verified it — suitable for real project coding work
out of the box.

## Install

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e .
```

Python 3.10+, zero runtime dependencies. Default DB: `.maestro/state.sqlite3` (override with `--db` or `MAESTRO_DB`).

## Lifecycle commands

```bash
maestro start my-app "Add /health" "Expose /health with unit tests"
maestro ground <ID> examples/grounding.example.json --revision 0
maestro begin-momentum <ID> --revision <N>
maestro deliver <ID> examples/momentum.example.json --revision <N>
maestro submit-mastery <ID> --revision <N>
maestro review <ID> PASS --revision <N> --evidence '["review:ok"]' --actor reviewer-bot
maestro learn <ID> examples/repetition.example.json --revision <N>
```

Every write takes the current `--revision` from `show <ID>`. `--actor` is optional and
defaults per command; the reviewer actor must differ from the delivering actor.

## Core guarantees (v0.3.1)

| Guarantee | Enforcement |
|-----------|-------------|
| Cycle isolation | Packets tagged by cycle; cleared on cycle advance |
| Reviewer independence | `review` rejects when actor equals builder |
| Candidate binding | Review must match submitted `candidate_ref`; a submitted candidate cannot be overwritten |
| Assignment stability | Work-item churn does not invalidate running assignments |
| Append-only audit | SQL triggers block update/delete on events |
| Optimistic concurrency | Stale revisions rejected; stage gates run inside the write transaction |
| Durability | WAL + `synchronous=FULL` |
| Gate trust | `maestro run-checks` executes commands and emits `evidence_class: VERIFIED` + `exit_code` + `log_hash`; `review --require-verified` rejects anything less |
| Duplicate dispatch | Partial UNIQUE index allows one open assignment per (workflow, stage, role) |

## Architecture surface

```text
maestro/
  engine.py          # durable state machine (SQLite, stdlib only)
  cli.py             # argparse shim over the engine
  checks.py          # deterministic gate runner (argv, log hash, exit code)
  adapters/
    protocol.py      # AgentAdapter contract + Registry
    subprocess_adapter.py  # runs any local CLI agent, logs + hashes output
```

Identity/auth is deliberately out of scope: actors are strings supplied by the dispatch
layer (9router). Not shipped, listed in `docs/IMPLEMENTATION_ROADMAP.md`: coding helpers,
sandboxed adapters, SSO identity, service layer.

## Adapter protocol (agent-agnostic)

```python
capabilities() → AdapterCapability
start(AssignmentPacket) → run_id
stream(run_id) → Iterator[AgentEvent]
result(run_id) → AgentResult
cancel(run_id)
```

Register with `register_adapter("name", factory)`. Prefer different
`model_identity` for builder vs independent reviewer.

## Runtime

```bash
maestro start sample-project "First workflow" "Deliver a verified outcome"
python -m maestro --help
```

One database can hold many unrelated workflows. State transitions are guarded,
revisioned, and recorded in an append-only event history.

## Repository map

- `docs/` — constitution, stage model, roles, roadmap, coding guide
- `schemas/` — portable task / handoff / workflow contracts
- `examples/` + `examples/coding/` — packets you can run today
- `tests/` — state machine + adapter + gate coverage
- `projects/` — optional adapters; core works with this directory empty

## Verify

```bash
python -m unittest discover -s tests -v
python scripts/validate_contracts.py
python -m compileall -q maestro scripts tests
```

## Safety stance

External publication, spending, merge, deploy, and destructive actions require
explicit authorization. Missing evidence is not PASS. Static checks are not
runtime tests. Events are triggers, not proof — reconcile against live state.

The engine persists workflow state and specialist dispatch packets; it does not
claim to launch independent AI agents by itself. Execution adapters must be
explicitly configured, permissioned, and observable.

## License

MIT
