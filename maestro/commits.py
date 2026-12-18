"""Commit treatment per workflow phase — parse trailers, enforce invariants.

Schema: schemas/commit.schema.json. Every check is derived from the workflow's
live state via maestro.engine.Maestro; nothing is trusted from the message
itself except that it must declare the same phase the workflow is in.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SUBJECT_RE = re.compile(r"^(feat|fix|refactor|test|docs|chore|perf|build|ci)(\([a-z0-9._/-]+\))?: .{3,72}$")
TRAILER_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*):\s*(.+)$")
VALID_PHASES = ("GROUNDING", "MOMENTUM", "MASTERY", "REPETITION")
REQUIRED = ("Maestro-Workflow", "Maestro-Phase", "Maestro-Cycle")


@dataclass
class Commit:
    subject: str
    body: str
    trailers: dict[str, str]


def parse(message: str) -> Commit:
    lines = message.replace("\r\n", "\n").split("\n")
    subject = lines[0].strip() if lines else ""
    # git trailer block: contiguous Trailer: value lines at the end (blank line before it allowed)
    trailers: dict[str, str] = {}
    i = len(lines) - 1
    while i >= 0:
        line = lines[i].strip()
        if not line:
            if trailers:
                break
            i -= 1
            continue
        m = TRAILER_RE.match(line)
        if not m:
            break
        trailers[m.group(1)] = m.group(2).strip()
        i -= 1
    body = "\n".join(lines[1:i + 1]).strip()
    return Commit(subject, body, trailers)


def validate(message: str, workflow: dict) -> list[str]:
    """Return list of invariant violations ([] = commit is acceptable).

    Body structure is fixed for every commit in every phase:
    What: <one or two lines> / Why: <one line> / Evidence: <links or hashes>.
    Same shape at all times; Evidence: becomes mandatory once a candidate exists.
    """
    c = parse(message)
    errs: list[str] = []
    if not SUBJECT_RE.match(c.subject):
        errs.append("subject must be '<type>(<scope>): <3..72 chars>'")
    if "What:" not in c.body:
        errs.append("body must contain a 'What:' section")
    if "Why:" not in c.body:
        errs.append("body must contain a 'Why:' section")
    for k in REQUIRED:
        if not c.trailers.get(k):
            errs.append(f"trailer missing: {k}")
    tr = c.trailers
    phase = tr.get("Maestro-Phase")
    if phase not in VALID_PHASES:
        errs.append("Maestro-Phase must be one of " + "/".join(VALID_PHASES))
        return errs
    if phase != workflow["stage"]:
        errs.append(f"Maestro-Phase {phase} does not match workflow stage {workflow['stage']}")
    if tr.get("Maestro-Workflow") and not workflow["id"].startswith(tr["Maestro-Workflow"]):
        errs.append("Maestro-Workflow does not match this workflow id")
    if tr.get("Maestro-Cycle") and str(workflow["cycle"]) != tr["Maestro-Cycle"]:
        errs.append(f"Maestro-Cycle {tr['Maestro-Cycle']} != workflow cycle {workflow['cycle']}")

    momentum = (workflow.get("packets") or {}).get("momentum") or {}
    mastery = (workflow.get("packets") or {}).get("mastery") or {}
    cand = momentum.get("candidate_ref") or ""
    cand_sha = cand.rsplit("@", 1)[-1] if "@" in cand else cand

    if phase == "GROUNDING":
        if tr.get("Maestro-Candidate"):
            errs.append("GROUNDING commits must not carry Maestro-Candidate (nothing built yet)")
    elif phase == "MOMENTUM":
        # MOMENTUM is the only phase that produces the candidate; candidate trailer is optional
        if tr.get("Maestro-Candidate") and not cand_sha:
            errs.append("Maestro-Candidate set but no candidate delivered yet — deliver first")
        elif tr.get("Maestro-Candidate") and cand_sha and not cand_sha.startswith(tr["Maestro-Candidate"]):
            errs.append(f"Maestro-Candidate {tr['Maestro-Candidate']} != delivered candidate {cand_sha}")
    if phase in ("MASTERY", "REPETITION") and "Evidence:" not in c.body:
        errs.append("body must contain an 'Evidence:' section once a candidate exists")
    if phase == "MASTERY":
        if not mastery.get("reviewer_actor"):
            errs.append("MASTERY commits are recorded after review — no reviewer recorded yet")
        if not tr.get("Maestro-Candidate"):
            errs.append("MASTERY commits require Maestro-Candidate")
        elif cand_sha and not cand_sha.startswith(tr["Maestro-Candidate"]):
            errs.append(f"Maestro-Candidate {tr['Maestro-Candidate']} != delivered candidate {cand_sha}")
        if not tr.get("Reviewed-By"):
            errs.append("MASTERY commits require Reviewed-By")
        elif mastery.get("reviewer_actor") and tr["Reviewed-By"] != mastery["reviewer_actor"]:
            errs.append(f"Reviewed-By {tr['Reviewed-By']} != recorded reviewer {mastery['reviewer_actor']}")
        checks = momentum.get("checks", [])
        flagged = [x.get("name") for x in checks if x.get("required", True) and x.get("outcome") == "passed"]
        if flagged and not tr.get("Evidence-Checks"):
            errs.append("MASTERY commits require Evidence-Checks listing required checks")
    elif phase == "REPETITION":
        if not tr.get("Maestro-Candidate"):
            errs.append("REPETITION commits require Maestro-Candidate")
        elif cand_sha and not cand_sha.startswith(tr["Maestro-Candidate"]):
            errs.append(f"Maestro-Candidate {tr['Maestro-Candidate']} != accepted candidate {cand_sha}")
    return errs


def trailered_message(subject: str, *, wid: str, phase: str, cycle: int,
                      what: str, why: str, evidence: str | None = None,
                      sha: str | None = None, reviewed_by: str | None = None,
                      checks: list[str] | None = None) -> str:
    """Build a compliant commit message: subject, What/Why/Evidence, trailers."""
    body = f"What: {what}\nWhy: {why}" + (f"\nEvidence: {evidence}" if evidence else "")
    out = [subject, "", body, ""]
    out.append(f"Maestro-Workflow: {wid}")
    out.append(f"Maestro-Phase: {phase}")
    out.append(f"Maestro-Cycle: {cycle}")
    if sha:
        out.append(f"Maestro-Candidate: {sha[:12]}")
    if reviewed_by:
        out.append(f"Reviewed-By: {reviewed_by}")
    if checks:
        out.append("Evidence-Checks: " + ",".join(checks))
    return "\n".join(out) + "\n"
