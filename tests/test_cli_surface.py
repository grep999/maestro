"""Surface contract: every documented subcommand must actually run.

This is the boundary proof — if an edge stops working (flag drift, import rot,
schema change), this file fails. Runs against a throwaway DB; no network, no LLM.
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from maestro import cli

GROUND = {"purpose":"surface proof","sources":["s://surface"],"constraints":[],"dependencies":[],
          "risks":[],"acceptance":["each subcommand runs"],"next_increment":"exercise edges"}

def run(store, *argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(["--db", store, *argv])
    return code, buf.getvalue()

def jout(store, *argv):
    code, out = run(store, *argv)
    if code != 0:
        raise AssertionError(f"{argv} exited {code}: {out[:300]}")
    return json.loads(out) if out.strip() else None

class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "surface.sqlite3")
    def tearDown(self):
        self.tmp.cleanup()

    def test_every_documented_subcommand_runs(self):
        # meta commands
        caps = jout(self.db, "adapters")
        self.assertIn("echo", caps)  # built-in; CLI agents via MAESTRO_ADAPTERS
        self.assertTrue(jout(self.db, "adapter-health", "--name", "echo").get("healthy"))

        # lifecycle with auto-revision end to end
        w = jout(self.db, "start", "proj", "surface", "exercise every edge")
        wid = w["id"]
        jout(self.db, "list")
        jout(self.db, "show", wid)
        jout(self.db, "add-work", wid, "research", "verify", "RESEARCHER",
             "--acceptance", '["checked"]')
        items = jout(self.db, "work-items", wid)
        jout(self.db, "start-work", wid, items[0]["id"])
        jout(self.db, "complete-work", wid, items[0]["id"], "--evidence", '["done"]')

        jout(self.db, "ground", wid, json.dumps(GROUND))
        jout(self.db, "begin-momentum", wid)

        # commit contract (schemas/commit.schema.json)
        import maestro.commits as cm
        w = jout(self.db, "show", wid)
        msg = cm.trailered_message("fix(engine): reject truncated frames", wid=wid,
            phase="MOMENTUM", cycle=w["cycle"], what="guard at parse edge",
            why="silent daemon kill", evidence="tests/test_parser.py")
        mf = Path(self.tmp.name) / "c.msg"; mf.write_text(msg)
        self.assertTrue(jout(self.db, "commit-check", wid, str(mf), "--sha", "abc1234def")["ok"])
        bad = msg.replace("Why: silent daemon kill", "just a body")
        bf = Path(self.tmp.name) / "b.msg"; bf.write_text(bad)
        code, out = run(self.db, "commit-check", wid, str(bf))
        self.assertEqual(code, 2)
        jout(self.db, "commit-record", wid, str(mf), "abc1234def",
             "--lanes", json.dumps([{"agent": "deepseek", "verdict": "PASS", "text": "lgtm"}]))
        self.assertTrue(any(ev["type"] == "COMMIT_RECORDED" for ev in jout(self.db, "events", wid)))
        # commit feed lands next to the db
        self.assertTrue((Path(self.db).resolve().parent / "commits.jsonl").exists())

        aid = jout(self.db, "assign", wid, "BUILDER", "implementation", '{"deliverable":"x"}')["assignment_id"]
        jout(self.db, "assignment", aid, "ACCEPTED")
        jout(self.db, "assignment", aid, "RUNNING")
        jout(self.db, "assignment", aid, "CANCELLED")
        jout(self.db, "assignments", wid)

        checks = jout(self.db, "run-checks", "--workspace", self.tmp.name, "--preset", "smoke")
        self.assertTrue(checks[0]["log_path"], "gate runner must persist a log")
        pkt = {"candidate_ref":"artifact:surface","outcome":"edges work","changed_artifacts":[],
               "risks":[],"checks":[]}
        pktf = Path(self.tmp.name) / "momentum.json"; pktf.write_text(json.dumps(pkt))
        checksf = Path(self.tmp.name) / "checks.json"; checksf.write_text(json.dumps(checks))
        jout(self.db, "deliver", wid, str(pktf), "--checks-from", str(checksf), "--actor", "alice")
        jout(self.db, "submit-mastery", wid)
        jout(self.db, "review", wid, "PASS", "--evidence", '["gate:smoke"]', "--actor", "bob",
             "--require-verified")
        jout(self.db, "learn", wid, json.dumps(
            {"expected_vs_actual":"a","lessons":[],"state_updates":[],"next_decision":"n",
             "evidence":["e"],"progress":10}))

        jout(self.db, "events", wid)
        self.assertTrue(jout(self.db, "verify", wid)["ok"])
        self.assertTrue(all(r["ok"] for r in jout(self.db, "verify")))

        # blocked pause + unblock edge
        w2 = jout(self.db, "start", "proj2", "blocked", "pause edge")
        jout(self.db, "ground", w2["id"], json.dumps(GROUND))
        jout(self.db, "begin-momentum", w2["id"])
        jout(self.db, "deliver", w2["id"], json.dumps(
            {"candidate_ref":"artifact:b","outcome":"o","changed_artifacts":[],
             "risks":[],"checks":[{"name":"c","outcome":"passed"}]}), "--actor", "alice")
        jout(self.db, "submit-mastery", w2["id"])
        jout(self.db, "review", w2["id"], "BLOCKED", "--findings", '[{"blocker":"access"}]',
             "--actor", "bob")
        jout(self.db, "unblock", w2["id"])
        jout(self.db, "cancel", w2["id"], "surface proof complete")

        # coding presets (git workspace = this temp dir is not a repo -> still must not crash)
        code, out = run(self.db, "coding-start", "p3", "coding", "coding edge", "--workspace", self.tmp.name)
        self.assertEqual(code, 0, out[:300])

    def test_configured_cli_adapter_is_registered(self):
        from maestro.adapters import register_configured_adapters
        names = register_configured_adapters(
            '[{"name":"probe","command":["true"],"model_identity":"probe-v1"}]')
        self.assertEqual(names, ["probe"])
        out = jout(self.db, "adapters")
        self.assertIn("probe", out)
        self.assertTrue(jout(self.db, "adapter-health", "--name", "probe")["healthy"])
        # invalid config fails loudly
        from maestro.adapters import AdapterError
        with self.assertRaises(AdapterError):
            register_configured_adapters("not json")

    def test_stale_writer_cannot_unseal_chain(self):
        import sqlite3
        w = jout(self.db, "start", "p", "t", "o")
        with sqlite3.connect(self.db) as c:
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("INSERT INTO events(workflow_id,revision,event_type,actor,payload,created_at) "
                          "VALUES(?,0,'LEGACY',?, '{}','2026-01-01T00:00:00+00:00')", (w["id"], "old-engine"))

if __name__ == "__main__":
    unittest.main()
