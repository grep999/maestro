#!/usr/bin/env python3
"""Phase 0 snapshot: live Maestro DB state vector -> migration/pre_state.json."""
import json
import sqlite3
import sys

DB = sys.argv[1] if len(sys.argv) > 1 else "/home/m/.maestro/state.sqlite3"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/home/m/src/maestro/migration/pre_state.json"

d = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
d.row_factory = sqlite3.Row
state = {
    "db": DB,
    "workflows": [
        {
            k: r[k]
            for k in ("id", "project_id", "title", "stage", "status", "cycle", "revision", "progress")
        }
        | {
            "packets_set": [p for p in ("grounding", "momentum", "mastery", "repetition") if r[p] not in ("{}", "", None)]
        }
        for r in d.execute("SELECT * FROM workflows ORDER BY id")
    ],
    "counts": {
        t: d.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ("workflows", "events", "work_items", "assignments")
    },
    "integrity": d.execute("PRAGMA integrity_check").fetchone()[0],
}
json.dump(state, open(OUT, "w"), indent=2)
print(json.dumps({"workflows": len(state["workflows"]), "counts": state["counts"], "integrity": state["integrity"]}))
