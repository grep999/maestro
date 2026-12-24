# Project adapters

This directory is an optional extension point, not the home of Maestro itself.

Each adapter connects Maestro to one independently governed project. It records only the context needed to orchestrate that project: purpose, stakeholders, source-of-truth locations, domain-specific roles, current state, constraints, acceptance rules, risk and approval boundaries.

Project code, product identity, canonical backlog, domain documentation and evidence remain in their own source of truth. Maestro must work with this directory empty.

## Active adapters

- [The Quiet Path](quiet-path/PROJECT.md) — Roblox contemplative exploration game. Its mandatory lifecycle and evidence policy are in [FLOW_CONTROL.md](quiet-path/FLOW_CONTROL.md); current grounding and quality gates are in the adapter directory.

Start new adapters with [PROJECT_ADAPTER_TEMPLATE.md](PROJECT_ADAPTER_TEMPLATE.md).
