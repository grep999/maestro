"""Execute one allow-listed Maestro CLI operation from a trusted GitHub issue."""
from __future__ import annotations

import io
import json
import os
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.parse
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


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Never forward the GitHub bearer token to a signed external download URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is None:
            return None
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        if (old.scheme, old.netloc) != (new.scheme, new.netloc):
            redirected.remove_header("Authorization")
            redirected.remove_header("Proxy-Authorization")
        return redirected


HTTP = urllib.request.build_opener(SafeRedirectHandler)


def request(url: str, *, stage: str, data=None):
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
    try:
        with HTTP.open(req, timeout=30) as response:
            return response.read(), response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        # Keep diagnostics actionable without exposing tokens or signed URLs.
        raise RuntimeError(f"{stage} failed: HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"{stage} failed: {type(exc).__name__}") from exc


def _install_database_bytes(database: bytes, destination: Path, artifact_id: int) -> None:
    """Validate a downloaded database before atomically replacing durable state."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".restore.tmp")
    temporary.unlink(missing_ok=True)
    try:
        temporary.write_bytes(database)
        try:
            with sqlite3.connect(temporary) as conn:
                integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        except sqlite3.DatabaseError as exc:
            raise RuntimeError(
                f"restored artifact {artifact_id} does not contain a readable SQLite database"
            ) from exc
        if integrity != "ok":
            raise RuntimeError(
                f"restored artifact {artifact_id} has SQLite integrity failure: {integrity}"
            )
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def restore_state() -> str:
    raw, _ = request(
        f"{API}/repos/{REPO}/actions/artifacts?per_page=100",
        stage="GitHub Actions artifact listing",
    )
    artifacts = json.loads(raw).get("artifacts", [])
    candidates = [
        item for item in artifacts
        if item.get("name") == "maestro-state" and not item.get("expired")
    ]
    if not candidates:
        return "no previous state artifact; initialized a new workflow database"

    artifact = max(candidates, key=lambda item: item["created_at"])
    archive, _ = request(
        f"{API}/repos/{REPO}/actions/artifacts/{artifact['id']}/zip",
        stage=f"GitHub Actions artifact {artifact['id']} ZIP download",
    )
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as zf:
            db_entries = [
                name for name in zf.namelist()
                if name == "state.sqlite3" or name.endswith("/state.sqlite3")
            ]
            if len(db_entries) != 1:
                raise RuntimeError(
                    f"artifact {artifact['id']} must contain exactly one state.sqlite3; "
                    f"found {len(db_entries)}"
                )
            _install_database_bytes(zf.read(db_entries[0]), DB, artifact["id"])
    except zipfile.BadZipFile as exc:
        raise RuntimeError(
            f"artifact {artifact['id']} download was not a valid ZIP archive"
        ) from exc
    return f"restored and integrity-checked artifact {artifact['id']} ({artifact['created_at']})"


def main() -> int:
    event_path = Path(os.environ["GITHUB_EVENT_PATH"])
    event = json.loads(event_path.read_text())
    issue = event.get("issue", {})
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
        OUT.write_text(json.dumps({"ok": False, "error": str(exc)}, indent=2) + "\\n")
        print(f"maestro-worker: {exc}", file=sys.stderr)
        raise
