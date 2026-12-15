# Maestro Objectives — beyond the roadmap (set 2026-12-14, after session)

Grounded by 5-lane first-principles research (`objectives-*.txt` in session scratch).
Mesh work excluded by operator. Auth questions deferred to 9router (existing boundary).

## The split (what we question)

- The product is marketed as a workflow governor. Its irreducible core is narrower:
  5 guards in one SQLite table (stale-revision reject, current-cycle preconditions,
  reviewer != builder, candidate binding, append-only events). Everything else is
  packaging. Question: does the packaging serve the guards, or the other way round?
- `VERIFIED` today is a string convention: the gate runner hashes in memory and
  writes no log file; `review`'s proof branch falls back to trusting two strings.
  Test fixtures even contain `"log_hash": "e3b0c44…"` — sha256 of the empty string —
  presented as evidence. That is proof theater, and every docs claim rides on it.
- `candidate_ref` is a name. Renamed artifacts break workflows; nothing is
  content-addressed. `log_hash` is the one content address that exists and it is
  presented as decoration in the examples.
- The operator types numbers all day (`--revision`, 64-hex hashes) that clerical
  errors surface as late as the review gate.
- Two modules ship dead weight: `maestro/_engine_src_0.py`, `_engine_src_6.py`
  (embedded SRC fragments, imported by nothing) and `coding.py`'s
  `worktree_add`/`worktree_remove` (defined, never called).

## Objectives (each verifiable, ordered by dependency)

### O1 Evidence has a body [verification axis]
GateRunner persists every run's raw log under the DB's `logs/` dir; `CheckResult`
gains `log_path`. Engine's proof path becomes single: file exists under the
allowed dir + sha256 matches. The `runner_identity`/`ran_on_sha` trust branch is
deleted — one code path, one forgery surface (documented honestly: without a
distinct signing principal, forging still costs "write a file, hash it").
Acceptance: `run-checks` → `deliver` → `review --require-verified` round-trips
with zero hand-copied hashes; forged log_path outside logs/ rejected (exists).

### O2 — Content-addressed artifacts [identity axis]
`candidate_ref` is a sha256 (accept legacy `artifact:` names with deprecation,
store both). Adapter runs persist `run_id` and their output artifact's hash into
assignments, so a candidate resolves by content, not by what someone called it.
Acceptance: rename the file, same candidate still reviews; two workflows can
deliver bit-identical candidates without colliding.

### O3 — Operator stops transcribing [clerical axis]
`--revision` optional (read-then-write; stale → clear exit 2 + hint). `deliver
--preset python` (and `--checks-from <file>`) runs GateRunner and merges VERIFIED
checks into the packet — checks present by construction.
Acceptance: full cycle scriptable with zero `show` lookups and zero hand-copied
hashes; test covers preset path end-to-end.

### O4 — Kill the dead weight [honesty axis]
Delete `_engine_src_0/6.py`; wire or delete `worktree_add/remove`; regenerate
`examples/coding/momentum.feature.json` from a real GateRunner run (no empty-hash
proof); rename the lying durability test or make it kill a writer.
Acceptance: grep shows zero orphan modules; examples contain real, recomputable
hashes.

## Out of scope this cycle
Signed receipts by a distinct principal (needs key custody decision); event-
sourced state derivation (larger; do not half-do it); policy engine; anything mesh.

### Shipped from this set (2026-12-15)
- O1 done: evidence body (log_path + rehash), trust branch deleted.
- O3 done: auto-revision + deliver --checks-from.
- O4 done: orphan SRC chunks deleted, fake example hashes removed, test renamed.
- O5 (added, from deepseek lane): hash-chained events + `maestro verify`.
  Limitation: proves tampering, not prevention. Tail anchor outside the DB is the
  next rung (decision needed on where to publish the tip).
