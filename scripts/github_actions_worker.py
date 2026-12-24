"""Execute one allow-listed Maestro CLI operation from a trusted GitHub issue."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ["GITHUB_TOKEN"]
DB = Path(".maestro/state.sqlite3")
OUT = Path("maestro-result.json")
API = "https://api.github.com"
ALLOWED = {
    "list", "show", "verify", "events", "work-items", "assignments",
    "adapters", "adapter-health", "coding-start", "coding-seed-work",
    "start", "ground", "begin-momentum", "deliver", "submit-mastery",
    "review", "learn", "unblock", "cancel", "add-work", "start-work",
    "complete-work", "assign", "assignment", "run-checks",
}


def request(url: str, *, data=None):
    req = urllib.request.Request(
        url, data=data,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "maestro-github-actions-worker",
        },
        method="GET" if data is None else "POST",
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read(), response.headers.get("Content-Type", "")


def restore_state() -> str:
    url = f"{API}/repos/{REPO}/actions/artifacts?per_page=100"
    try:
        raw, _ = request(url)
        artifacts = json.loads(raw).get("artifacts", [])
        candidates = [
            item for item in artifacts
            if item.get("name") == "maestro-state" and not item.get("expired")
        ]
        if not candidates:
            return "no previous state artifact; initialized a new workflow database"
        artifact = max(candidates, key=lambda item: item["created_at"])
        archive, _ = request(
            f"{API}/repos/{REPO}/actions/artifacts/{artifact['id']}/zip"
        )
        with zipfile.ZipFile(__import__("io").BytesIO(archive)) as zf:
            names = zf.namelist()
            db_entries = [n for n in names if n == "state.sqlite3"]
            if len(db_entries) != 1:
                raise RuntimeError("state artifact has no unique state.sqlite3")
            DB.parent.mkdir(parents=True, exist_ok=True)
            DB.write_bytes(zf.read(db_entries[0]))
        return f"restored state artifact {artifact['id']} from run {artifact['workflow_run']['id']}"
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"GitHub artifact restore failed: HTTP {exc.code}") from exc


def main() -> int:
    event_path = Path(os.environ["GITHUB_EVENT_PATH"])
    event = json.loads(event_path.read_text())
    issue = event.get("issue", {})
    association = event.get("sender", {}).get("type", "")
    author_association = issue.get("author_association", "")
    if author_association not in {"OWNER", "MEMBER", "COLLABORATOR"}:
        raise RuntimeError("only repository owners, members or collaborators may dispatch Maestro")

    payload = json.loads(issue.get("body") or "{}")
    if not isinstance(payload, dict) or set(payload) - {"command", "args"}:
        raise RuntimeError("issue body must be JSON with only command and args")
    command = payload.get("command")
    args = payload.get("args", [])
    if command not in ALLOWED or not isinstance(args, list) or not all(isinstance(x, str) for x in args):
        raise RuntimeError("command is not allow-listed or args is not a string array")
    if any(x == "--db" or x.startswith("--db=") for x in args):
        raise RuntimeError("database path override is forbidden")
    if command in {"adapters", "list", "verify"} and args and command != "list":
        raise RuntimeError(f"{command} does not accept positional arguments here")

    restore_note = restore_state()
    DB.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [sys.executable, "-m", "maestro", "--db", str(DB), command, *args],
        text=True, capture_output=True, timeout=300, check=False,
    )
    result = {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "command": command,
        "args": args,
        "stdout": proc.stdout[-50000:],
        "stderr": proc.stderr[-20000:],
        "state_restore": restore_note,
        "issue_url": issue.get("html_url"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
    }
    # Close/checkpoint WAL before artifact upload so the DB is self-contained.
    if DB.exists():
        with sqlite3.connect(DB) as conn:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return proc.returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        OUT.write_text(json.dumps({"ok": False, "error": str(exc)}, indent=2) + "\n")
        print(f"maestro-worker: {exc}", file=sys.stderr)
        raise
