# Momentum evidence — Quiet Path vertical slice

Date: 2026-12-24  
Maestro stage: MOMENTUM  
Task: QP.GROUND.VERTICAL-SLICE  
Candidate: `the-quiet-path-continuous-opening-build.zip`  
Candidate SHA-256: `1174aaf682e40196090bbd1bfdd8866d286a72aa548144fbf1f886f72181a47c`

## Changes in this candidate

- Repaired `WorldBuilder.lua`, which had contained Python assertions rather than Luau and could not load as a Roblox module.
- Rebuilt the first journey as one continuous primitive landscape: Valley arrival → Ashram courtyard → Forest clearing.
- Removed Ashram and Forest from the portal-room/teleport system; those stages are reached on foot.
- Ashram practice is tied to the real courtyard seat. It waits through settling and requires 24 seconds of server-granted attentive presence; leaving the seat interrupts accumulation.
- Ashram completion persists as `milestones.ashramPractice` and restores `Done_ashram`.
- Forest watering persists the sapling change, `milestones.forestSeva`, bounded care and `Done_forest`, opening the Waterfall gate.
- Later portal rooms begin at Waterfall and remain greybox prototypes.
- `PlayerDataService.update` refuses writes when a session is not writable.
- Client portal presentation no longer waits for removed early portal models.

## Checks executed

- Python test syntax compilation — PASS
- bloom rules regression — PASS
- presence contract — PASS
- service regression — PASS
- progression contract — PASS
- forest service contract — PASS
- RBXLX XML parse — PASS
- ZIP integrity — PASS

These are source-contract and structural checks; they do not execute Luau.

## Blocked / not executed

- Luau compile/execution: Luau CLI unavailable.
- Rojo sourcemap/build: Rojo unavailable.
- Persistence simulation: requires Luau CLI; not run.
- Roblox Studio runtime, collision, physics and streaming.
- Real DataStore save/rejoin and injected failure scenarios.
- Two-client privacy/isolation and concurrency.
- Mobile/gamepad, accessibility and performance.
- One-hour soak and human playtest.
- Independent review by a distinct reviewer.

## Gate decision

**Momentum implementation increment produced; acceptance gate remains BLOCKED.** Source-contract tests do not establish runtime correctness. Phase 0 is not complete. Do not advance to Phase 1. Gameplay screenshots require the exact candidate running in Roblox Studio.
