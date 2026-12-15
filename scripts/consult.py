#!/usr/bin/env python3
"""consult.py — governed dialogue between agents, so lanes never work in limbo.

Loop per round: agent A asks agent B (context inlined, never assumed), B replies,
the reply becomes A's context for the next round. Every round is a
schemas/consult.schema.json packet, validated before dispatch (hook governor).
Transcript is written incrementally: a dead lane is recorded, never hidden.

stdlib only. No filesystem access is assumed on the agent side — context is
inlined into the prompt (context_files are read locally and pasted).

Usage:
  consult.py --goal "close finding X" --agents deepseek,nemosuper --rounds 2 \
             --context src/engine.py --out /tmp/consult.md
  consult.py --validate packet.json        # schema gate only
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HIVE = "http://127.0.0.1:8788"
REQUIRED = ("schema_version", "round", "from_agent", "to_agent", "question", "verdict", "created_at")
VERDICTS = ("advance", "revise", "blocked", "pending")


def validate(packet: dict) -> list[str]:
    """Hand-rolled schema gate (repo convention: no jsonschema dependency)."""
    errs = [f"missing {k}" for k in REQUIRED if k not in packet]
    if packet.get("schema_version") != 1:
        errs.append("schema_version must be 1")
    if not isinstance(packet.get("round"), int) or packet.get("round", 0) < 1:
        errs.append("round must be an integer >= 1")
    for k in ("from_agent", "to_agent", "question"):
        v = packet.get(k)
        if not isinstance(v, str) or not v.strip():
            errs.append(f"{k} must be a non-empty string")
    if packet.get("verdict") not in VERDICTS:
        errs.append(f"verdict must be one of {VERDICTS}")
    if "context_refs" in packet and not (isinstance(packet["context_refs"], list)
                                         and all(isinstance(x, str) for x in packet["context_refs"])):
        errs.append("context_refs must be a list of strings")
    return errs


def _http(path: str, payload: dict | None = None, timeout: int = 15):
    if payload is None:
        return json.load(urllib.request.urlopen(f"{HIVE}{path}", timeout=timeout))
    req = urllib.request.Request(f"{HIVE}{path}", data=json.dumps(payload).encode(),
                                 headers={"content-type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def hive_ask(agent: str, prompt: str, poll_timeout: int = 300, session: str | None = None) -> str:
    """Dispatch one question; return text or raise. No silent blank lanes."""
    body = {"task": prompt, "agent": agent}
    if session:
        body["session"] = session
    tid = _http("/api/dispatch", body)["id"]
    deadline = time.time() + poll_timeout
    while time.time() < deadline:
        tasks = _http("/api/tasks")
        task = next((t for t in tasks if str(t.get("id", "")).startswith(tid[:8])), None)
        if task and task.get("status") in ("done", "error"):
            text = (task.get("text") or "").strip()
            if not text:
                raise RuntimeError(f"lane {agent} returned empty text")
            return text
        time.sleep(2)
    raise RuntimeError(f"lane {agent} timed out after {poll_timeout}s")


def read_context(paths: list[str], limit_each: int = 40000) -> str:
    out = []
    for p in paths:
        try:
            out.append(f"===== FILE {p} =====\n{Path(p).read_text(errors='replace')[:limit_each]}")
        except OSError as e:
            out.append(f"===== FILE {p} (unreadable: {e}) =====")
    return "\n".join(out)


def dialogue(goal: str, agents: list[str], rounds: int, context: str = "",
             ask=hive_ask, out_path: str | None = None) -> list[dict]:
    """Chain agents: each reply is the next agent's context. Returns round packets."""
    transcript: list[dict] = []
    carry = goal
    for r in range(1, rounds + 1):
        for i, agent in enumerate(agents):
            question = (f"{carry}\n\nCONTEXT:\n{context}" if context else carry)[:20000]
            packet = {
                "schema_version": 1, "round": r, "from_agent": agents[i - 1] if i else "orchestrator",
                "to_agent": agent, "question": question, "verdict": "pending",
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
            }
            errs = validate(packet)
            if errs:
                raise ValueError(f"consult packet invalid: {errs}")  # hook governor
            try:
                reply = ask(agent, question)
                packet["reply"] = reply
                packet["verdict"] = "advance"
            except Exception as e:  # lane death is recorded, never silent
                packet["reply"] = f"(no contribution from {agent}: {e})"
                packet["verdict"] = "blocked"
            transcript.append(packet)
            carry = (f"GOAL: {goal}\n\nPREVIOUS REPLY ({packet['from_agent']} -> {agent}, round {r}):\n"
                     f"{packet['reply']}\n\nAdvance the goal. Cite file:line. Say CLEAN if nothing left.")
            if out_path:
                Path(out_path).write_text(json.dumps(transcript, indent=2))
    return transcript


def broker(goal: str, agents: list[str], rounds: int, context: str = "",
           ask=hive_ask, workers: int = 2, timeout: int = 120,
           out_path: str | None = None) -> list[dict]:
    """Round-based work queue: agents in one round run concurrently, bounded by
    `workers`; the next round starts only after all replies (or timeouts) land.

    Deadlock-free by construction: no task waits on another in-flight task, a
    dead lane is recorded after `timeout` seconds, and shutdown never waits on
    hung futures. ponytail: in-memory queue; add a durable spool only if the
    operator needs to survive a process kill mid-dialogue.
    """
    transcript: list[dict] = []
    carry = goal
    for r in range(1, rounds + 1):
        pool = ThreadPoolExecutor(max_workers=max(1, min(workers, len(agents))))
        pending = []
        for i, agent in enumerate(agents):
            question = (f"{carry}\n\nCONTEXT:\n{context}" if context else carry)[:20000]
            packet = {
                "schema_version": 1, "round": r,
                "from_agent": agents[i - 1] if i else "orchestrator",
                "to_agent": agent, "question": question, "verdict": "pending",
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
            }
            errs = validate(packet)
            if errs:
                pool.shutdown(wait=False, cancel_futures=True)
                raise ValueError(f"consult packet invalid: {errs}")
            pending.append((packet, pool.submit(ask, agent, question)))
        deadline = time.time() + timeout
        for packet, fut in pending:
            left = max(1, int(deadline - time.time()))
            try:
                packet["reply"] = fut.result(timeout=left)
                packet["verdict"] = "advance"
            except Exception as e:
                packet["reply"] = f"(no contribution from {packet['to_agent']}: {e})"
                packet["verdict"] = "blocked"
        pool.shutdown(wait=False, cancel_futures=True)
        for packet, _ in pending:
            transcript.append(packet)
        if out_path:
            Path(out_path).write_text(json.dumps(transcript, indent=2))
        replies = "\n\n".join(f"[{p['to_agent']}] {p['reply']}" for p in [x[0] for x in pending])
        carry = f"GOAL: {goal}\n\nPREVIOUS ROUND {r}:\n{replies}\n\nExtend the dialogue; cite file:line."
    return transcript


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="governed agent dialogue")
    p.add_argument("--validate", help="validate a consult packet JSON file and exit")
    p.add_argument("--goal")
    p.add_argument("--agents", default="deepseek")
    p.add_argument("--rounds", type=int, default=1)
    p.add_argument("--broker", action="store_true", help="bounded concurrent queue per round")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--context", default="", help="comma-separated file paths to inline")
    p.add_argument("--out", default=None)
    a = p.parse_args(argv)
    try:
        if a.validate:
            errs = validate(json.loads(Path(a.validate).read_text()))
            if errs:
                print(json.dumps({"ok": False, "errors": errs}))
                return 2
            print(json.dumps({"ok": True}))
            return 0
        if not a.goal:
            p.error("--goal required unless --validate is used")
        ctx = read_context([f for f in a.context.split(",") if f.strip()])
        agents = [x.strip() for x in a.agents.split(",") if x.strip()]
        if a.broker:
            transcript = broker(a.goal, agents, a.rounds, context=ctx, workers=a.workers,
                                timeout=a.timeout, out_path=a.out)
        else:
            transcript = dialogue(a.goal, agents, a.rounds, context=ctx, out_path=a.out)
        dead = [t["to_agent"] for t in transcript if t["verdict"] == "blocked"]
        print(json.dumps({"rounds": len(transcript), "blocked": dead,
                          "verdicts": [t["verdict"] for t in transcript]}, indent=2))
        return 0 if not dead else 3
    except (RuntimeError, ValueError, OSError) as e:
        print(f"consult: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
