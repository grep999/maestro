"""Agent adapter protocol for Maestro."""

from .protocol import (
    AdapterCapability,
    AdapterError,
    AgentAdapter,
    AgentEvent,
    AgentResult,
    AssignmentPacket,
    EventKind,
    Registry,
    get_registry,
    register_adapter,
)
from .subprocess_adapter import EchoAdapter, SubprocessAdapter

import json as _json
import os as _os


def register_configured_adapters(spec: str | None = None) -> list[str]:
    """Register per-command CLI adapters from MAESTRO_ADAPTERS (JSON list).

    Boundary: the engine records dispatch packets; adapters execute. This is the
    only place a concrete CLI agent becomes dispatchable.
    Example: MAESTRO_ADAPTERS='[{"name":"claude","command":["claude","-p"]}]'
    """
    raw = spec if spec is not None else _os.environ.get("MAESTRO_ADAPTERS", "")
    if not raw.strip():
        return []
    try:
        entries = _json.loads(raw)
    except _json.JSONDecodeError as e:
        raise AdapterError(f"MAESTRO_ADAPTERS is not valid JSON: {e.msg}") from None
    if not isinstance(entries, list):
        raise AdapterError("MAESTRO_ADAPTERS must be a JSON list")
    reg = get_registry()
    names: list[str] = []
    for entry in entries:
        if (not isinstance(entry, dict) or not entry.get("name")
                or not isinstance(entry.get("command"), list) or not entry["command"]
                or not all(isinstance(a, str) and a for a in entry["command"])):
            raise AdapterError('each adapter needs "name" and a non-empty "command" list of strings')
        name = entry["name"].strip()
        reg.register(name, lambda e=entry: SubprocessAdapter(
            e["name"], list(e["command"]), e.get("model_identity", e["name"])))
        names.append(name)
    return names

__all__ = [
    "AdapterCapability",
    "AdapterError",
    "AgentAdapter",
    "AgentEvent",
    "AgentResult",
    "AssignmentPacket",
    "EchoAdapter",
    "EventKind",
    "Registry",
    "SubprocessAdapter",
    "get_registry",
    "register_adapter",
    "register_configured_adapters",
]
