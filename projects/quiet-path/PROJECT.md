# The Quiet Path — Maestro project adapter

Adapter version: 1.0  
Project identifier: quiet-path  
Last grounded: 2026-12-24 (Europe/Warsaw)  
Status: ACTIVE

> This adapter binds The Quiet Path to Maestro without moving game-specific rules into Maestro core. The Quiet Path Agent Build Handbook v2 remains the project constitution; Maestro governs workflow state, task dependencies, evidence and independent review.

## Purpose and desired whole

Build a quiet, beautiful Roblox mountain journey in which the player experiences stillness, devotion, selfless service and release through the changing world. The world—not a score or reward interface—expresses the player's journey.

Success means a coherent, playable, accessible and technically reliable experience that respects the project's spiritual and safety boundaries. It does not mean maximizing session time or conventional simulator retention.

## Sources of truth

| Concern | Canonical source |
|---|---|
| Product intent, safety, tradition and human approval | The Quiet Path: Agent Build Handbook v2 |
| Current source candidate | Latest local source package: `the-quiet-path-progression-build.zip` |
| Current implementation evidence | Project tests, static checks and explicitly recorded runtime evidence |
| Workflow state, tasks, dependencies, assignments and stage gates | Maestro workflow for project `quiet-path` |
| External runtime truth | Roblox Studio, private development place, DataStore and device test evidence |

The current source is a local Rojo-compatible package, not yet a verified GitHub source repository. Do not invent a remote commit or treat the ZIP as a Git commit.

## Constraints

- No XP, coins, rarity, leaderboard, streak, FOMO, visible spiritual score or paid powers.
- No conventional combat/boss progression.
- No deity names, mantras, mudras, scripture or sacred objects as decoration, loot or puzzle keys.
- Never present invented game concepts as tradition or promise supernatural/health outcomes.
- Server-authoritative progression; fail-closed persistence; never overwrite after failed load.
- No publishing, spending, contacting outsiders, production data changes or permission changes without human approval.
- Never claim tests, runtime, independent review or completion without evidence.
- Never approve one's own work. If no independent agent is actually connected, record reviewer independence as BLOCKED rather than role-playing it.

## Current grounded state

- The project has a Roblox/Luau modular source package and a place XML.
- The opening Valley–Ashram–Forest route is one continuous walkable landscape; Ashram and Forest no longer use teleport rooms. Later portal rooms begin at Waterfall, gated by Ashram practice and Forest seva.
- Five Python regression/source-contract checks, Python test syntax compilation, RBXLX XML parse and ZIP integrity passed for the current candidate.
- Luau compilation, Rojo build, Roblox Studio runtime, DataStore fault injection, two-client, mobile/gamepad, streaming and performance checks have NOT been run.
- The first three areas are primitive-part greybox; Waterfall/Lake/Cave/Summit remain isolated later-stage chamber prototypes. This is not content complete.
- Current local candidate SHA-256: `1174aaf682e40196090bbd1bfdd8866d286a72aa548144fbf1f886f72181a47c`. The Maestro repository tracks the adapter and evidence, not the game source.

## Workflow rule

Use the single Maestro lifecycle:

GROUNDING → MOMENTUM → MASTERY → REPETITION → GROUNDING

Project phase gates are additional acceptance constraints, not a second workflow. Do not advance to Phase 1 or add new regions/content until the Phase 0 remediation gate in `GROUNDING.md` is satisfied. Work items are bounded and dependency-linked; each candidate is reviewed against its exact source/artifact identity.

## Permissions

May inspect, research, draft, edit the local project workspace, run safe tests, and prepare branches/packets. Human approval remains mandatory for publication, spending, external outreach, production Roblox changes, access/security changes, destructive data operations and release.
