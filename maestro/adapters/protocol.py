"""Minimal agent adapter protocol for Maestro.

Stdlib only (abc + dataclasses). ponytail: single-file protocol; add registry
discovery, MCP/ACP subprocess transport when a second adapter lands.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any


class EventKind(Enum):
    TOOL_CALL = auto()
    TOKENS = auto()
    FILE_CHANGE = auto()
    QUESTION = auto()
    COMPLETION = auto()
    ERROR = auto()


@dataclass(frozen=True)
class AdapterCapability:
    """Declares what an adapter can do and prerequisites."""
    name: str
    version: str
    tools: list[str]  # e.g. ["execute", "read_file", "write_file"]
    sandboxed: bool = True
    requires_credentials: bool = False


@dataclass
class AgentEvent:
    kind: EventKind
    timestamp: str
    payload: dict[str, Any] | None = None
    workflow_id: str | None = None
    assignment_id: str | None = None


@dataclass
class AgentResult:
    status: str  # "SUCCESS" | "FAILURE" | "TIMEOUT" | "INTERRUPTED"
    summary: str
    evidence: list[str]
    exit_code: int | None = None
    log_hash: str | None = None


@dataclass
class AssignmentPacket:
    """Normalized dispatch packet from Maestro → adapter."""
    workflow_id: str
    project_id: str
    stage: str
    cycle: int
    workflow_revision: int
    role: str
    capability: str
    expected_output: dict[str, Any]
    permission_boundary: str = "least_privilege"
    timeout_seconds: int = 300
    assignment_id: str | None = None


@dataclass
class AdapterError(Exception):
    """Raised by an adapter on unrecoverable failure."""
    code: str
    message: str
    recoverable: bool = False


class AgentAdapter(abc.ABC):
    """Base class for concrete agent adapters (Claude Code, Codex, OpenCode, etc.).

    Subclass implements `discover_capabilities`, `launch`, `poll_result`,
    `cancel`, and optional `stream_events`.
    """

    @classmethod
    @abc.abstractmethod
    def capabilities(cls) -> AdapterCapability: ...

    @abc.abstractmethod
    def launch(self, assignment: AssignmentPacket) -> str:
        """Return task ID / PID for polling/cancellation."""
        ...

    @abc.abstractmethod
    def poll_result(self, task_id: str, timeout: float | None = None) -> AgentResult: ...

    @abc.abstractmethod
    def cancel(self, task_id: str) -> bool: ...

    def stream_events(self, task_id: str):
        """Yield AgentEvent(s). Override for streaming transports."""
        return iter(())


class Registry:
    """Registry mapping adapter names to constructor callables."""

    _adapters: dict[str, type[AgentAdapter]] = {}

    @classmethod
    def register(cls, name: str, adapter_cls: type[AgentAdapter]) -> None:
        cls._adapters[name] = adapter_cls

    @classmethod
    def get(cls, name: str) -> type[AgentAdapter]:
        return cls._adapters[name]

    @classmethod
    def list(cls) -> list[str]:
        return sorted(cls._adapters)


def register_adapter(name: str, adapter_cls: type[AgentAdapter]) -> type[AgentAdapter]:
    """Decorator: register a subclass into the global registry."""
    Registry.register(name, adapter_cls)
    return adapter_cls


def get_registry() -> Registry:
    return Registry
