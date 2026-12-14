import argparse, json, os, sys
from pathlib import Path
from .engine import Maestro, WorkflowError
from .checks import run_checks
from .adapters.subprocess_adapter import SubprocessAdapter  # noqa: F401 — self-registers
from .adapters.protocol import Registry


def packet(value):
    p = Path(value)
    try:
        raw = p.read_text(encoding="utf-8") if p.is_file() else value
    except OSError:
        raw = value
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise WorkflowError("packet must be a JSON object")
    return obj


def check_specs(value):
    """JSON list of checks, from a file path or inline string."""
    p = Path(value)
    try:
        raw = p.read_text(encoding="utf-8") if p.is_file() else value
    except OSError:
        raw = value
    obj = json.loads(raw)
    if not isinstance(obj, list) or not obj:
        raise WorkflowError("check spec must be a non-empty JSON list")
    return obj


def jlist(value, flag):
    """JSON list argument; name the flag in the error (a quoting slip otherwise looks like a maestro bug)."""
    try:
        obj = json.loads(value)
    except json.JSONDecodeError as ex:
        raise WorkflowError(f"{flag} must be a JSON list (got {value[:60]!r}): {ex.msg}") from None
    if not isinstance(obj, list):
        raise WorkflowError(f"{flag} must be a JSON list")
    return obj


def main(argv=None):
    p = argparse.ArgumentParser(prog="maestro", description="Project-agnostic workflow orchestration")
    p.add_argument("--db", default=os.environ.get("MAESTRO_DB", ".maestro/state.sqlite3"))
    s = p.add_subparsers(dest="cmd", required=True)

    x = s.add_parser("start"); x.add_argument("project_id"); x.add_argument("title"); x.add_argument("objective"); x.add_argument("--baseline"); x.add_argument("--actor")
    x = s.add_parser("show"); x.add_argument("wid")
    x = s.add_parser("list"); x.add_argument("--project")
    for cmd in ("ground", "deliver", "learn"):
        x = s.add_parser(cmd); x.add_argument("wid"); x.add_argument("packet"); x.add_argument("--revision", type=int, required=True); x.add_argument("--actor")
    for cmd in ("begin-momentum", "submit-mastery", "unblock"):
        x = s.add_parser(cmd); x.add_argument("wid"); x.add_argument("--revision", type=int, required=True); x.add_argument("--actor")
    x = s.add_parser("review"); x.add_argument("wid"); x.add_argument("verdict", choices=["PASS", "FAIL", "BLOCKED", "CONDITIONAL"])
    x.add_argument("--revision", type=int, required=True); x.add_argument("--findings", default="[]"); x.add_argument("--evidence", default="[]")
    x.add_argument("--candidate-ref"); x.add_argument("--require-verified", action="store_true", default=None); x.add_argument("--actor")
    x = s.add_parser("cancel"); x.add_argument("wid"); x.add_argument("reason"); x.add_argument("--revision", type=int, required=True); x.add_argument("--actor")
    x = s.add_parser("add-work"); x.add_argument("wid"); x.add_argument("title"); x.add_argument("outcome"); x.add_argument("role")
    x.add_argument("--acceptance", required=True); x.add_argument("--dependencies", default="[]"); x.add_argument("--revision", type=int, required=True); x.add_argument("--actor")
    x = s.add_parser("start-work"); x.add_argument("wid"); x.add_argument("item"); x.add_argument("--revision", type=int, required=True); x.add_argument("--actor")
    x = s.add_parser("complete-work"); x.add_argument("wid"); x.add_argument("item"); x.add_argument("--revision", type=int, required=True)
    x.add_argument("--evidence", required=True); x.add_argument("--actor")
    x = s.add_parser("work-items"); x.add_argument("wid")
    x = s.add_parser("assign"); x.add_argument("wid"); x.add_argument("role"); x.add_argument("capability"); x.add_argument("packet"); x.add_argument("--actor")
    x = s.add_parser("assignment"); x.add_argument("aid"); x.add_argument("status", choices=["ACCEPTED", "RUNNING", "RETURNED", "CANCELLED"]); x.add_argument("--result"); x.add_argument("--actor")
    x = s.add_parser("assignments"); x.add_argument("wid")
    x = s.add_parser("events"); x.add_argument("wid")
    x = s.add_parser("run-checks"); x.add_argument("spec"); x.add_argument("--log-dir", default=".maestro/logs"); x.add_argument("--cwd", default=".")
    s.add_parser("adapters")

    a = p.parse_args(argv)
    try:
        if a.cmd == "run-checks":
            print(json.dumps(run_checks(check_specs(a.spec), cwd=a.cwd, log_dir=a.log_dir), indent=2))
            return 0
        if a.cmd == "adapters":
            print(json.dumps([{"name": n, "capabilities": Registry.get(n).capabilities().__dict__}
                              for n in Registry.list()], indent=2, default=str))
            return 0
        e = Maestro(a.db)
        kw = {"actor": a.actor} if getattr(a, "actor", None) else {}
        if a.cmd == "start": out = e.start(a.project_id, a.title, a.objective, a.baseline, **kw)
        elif a.cmd == "show": out = e.get(a.wid)
        elif a.cmd == "list": out = e.list(a.project)
        elif a.cmd == "ground": out = e.ground(a.wid, a.revision, packet(a.packet), **kw)
        elif a.cmd == "begin-momentum": out = e.begin_momentum(a.wid, a.revision, **kw)
        elif a.cmd == "deliver": out = e.deliver(a.wid, a.revision, packet(a.packet), **kw)
        elif a.cmd == "submit-mastery": out = e.submit_mastery(a.wid, a.revision, **kw)
        elif a.cmd == "review":
            out = e.review(a.wid, a.revision, a.verdict, jlist(a.findings, "--findings"), jlist(a.evidence, "--evidence"),
                           candidate_ref=a.candidate_ref, require_verified=a.require_verified, **kw)
        elif a.cmd == "learn": out = e.learn(a.wid, a.revision, packet(a.packet), **kw)
        elif a.cmd == "unblock": out = e.unblock(a.wid, a.revision, **kw)
        elif a.cmd == "cancel": out = e.cancel(a.wid, a.revision, a.reason, **kw)
        elif a.cmd == "add-work":
            out = e.add_work_item(a.wid, a.revision, a.title, a.outcome, a.role,
                                  jlist(a.acceptance, "--acceptance"), jlist(a.dependencies, "--dependencies"), **kw)
        elif a.cmd == "start-work": out = e.change_work_item(a.wid, a.item, a.revision, "IN_PROGRESS", **kw)
        elif a.cmd == "complete-work": out = e.change_work_item(a.wid, a.item, a.revision, "COMPLETED", jlist(a.evidence, "--evidence"), **kw)
        elif a.cmd == "work-items": out = e.work_items(a.wid)
        elif a.cmd == "assign": out = {"assignment_id": e.assign(a.wid, a.role, a.capability, packet(a.packet), **kw)}
        elif a.cmd == "assignment": out = e.assignment_transition(a.aid, a.status, packet(a.result) if a.result else None, **kw)
        elif a.cmd == "assignments": out = e.assignments(a.wid)
        elif a.cmd == "events": out = e.events(a.wid)
        print(json.dumps(out, indent=2, default=lambda o: o.__dict__))
        return 0
    except (WorkflowError, ValueError, OSError) as ex:
        print("maestro: " + str(ex), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
