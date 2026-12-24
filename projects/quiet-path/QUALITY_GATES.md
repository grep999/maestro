# The Quiet Path — Maestro quality gates

These gates are evaluated on the exact candidate, not on a previous ZIP or an unrelated branch.

## Grounding gate
- [ ] Baseline immutable identity recorded (Git SHA or SHA-256).
- [ ] Toolchain versions and reproducible commands recorded.
- [ ] Scope, exclusions, risks and dependencies accepted.
- [ ] Every new mechanic has purpose and acceptance criteria.
- [ ] Project handbook constraints preserved.

## Momentum gate
- [ ] Builder works on an isolated candidate.
- [ ] Server is authoritative for progression and persistence.
- [ ] Failed profile load cannot be overwritten.
- [ ] Leave/rejoin, interruption and second-player cases are designed.
- [ ] Unit and integration tests execute real Luau logic where possible.
- [ ] Static/source-contract checks are labelled accurately.
- [ ] No unlicensed assets or undocumented external dependencies.
- [ ] Changed paths, candidate identity and full command output recorded.

## Mastery gate
- [ ] Reviewer did not author the candidate and has a distinct identity.
- [ ] Reviewer checks the exact candidate identity.
- [ ] Adversarial review covers persistence, remotes, lifecycle, concurrency, accessibility, performance, safety, tradition and experience quality.
- [ ] Findings have severity, source location, impact, reproduction/evidence and disposition.
- [ ] No S1/S2 findings; no self-approval.
- [ ] Missing Studio/device/human evidence is BLOCKED, never silently waived.

## Repetition gate
- [ ] Intent vs outcome compared.
- [ ] Regressions and failed hypotheses recorded.
- [ ] Durable project state, risks and next dependencies updated.
- [ ] Phase gate decision cites evidence.
- [ ] Next cycle begins only after the current candidate is reconciled.

## Human-only gates
Roblox publishing, public release, production DataStore changes, payments, external outreach, permissions/security changes, human playtests, parental consent and tradition/safety reviewer approvals require the human owner.
