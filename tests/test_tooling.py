import subprocess
import tempfile
import unittest
from pathlib import Path

from maestro.checks import run_checks
from maestro.adapters.protocol import AdapterError, AssignmentPacket, Registry
from maestro.adapters.subprocess_adapter import SubprocessAdapter
from maestro.engine import Maestro, WorkflowError

GROUND={"purpose":"p","sources":["s://1"],"constraints":[],"dependencies":[],"risks":[],"acceptance":["a"],"next_increment":"i"}

class GateRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.dir=self.tmp.name
    def tearDown(self): self.tmp.cleanup()
    def test_verified_proof_on_pass_and_fail(self):
        out=run_checks([{"name":"ok","argv":["true"]},{"name":"bad","argv":["false"]}],log_dir=self.dir)
        self.assertEqual([c["outcome"] for c in out],["passed","failed"])
        for c in out:
            self.assertEqual(c["evidence_class"],"VERIFIED")
            self.assertTrue(c["log_hash"])
            self.assertTrue(Path(c["log_path"]).is_file())
        self.assertEqual(out[0]["exit_code"],0); self.assertEqual(out[1]["exit_code"],1)
    def test_missing_command_is_failed_not_crash(self):
        out=run_checks([{"name":"ghost","argv":["definitely-not-a-binary-xyz"]}],log_dir=self.dir)
        self.assertEqual((out[0]["outcome"],out[0]["exit_code"]),("failed",127))
    def test_engine_accepts_gate_runner_proof_with_require_verified(self):
        e=Maestro(Path(self.dir)/"s.sqlite3")
        w=e.start("p","t","o"); w=e.ground(w["id"],0,GROUND); w=e.begin_momentum(w["id"],w["revision"])
        checks=run_checks([{"name":"unit","argv":["true"]}],log_dir=self.dir)
        w=e.deliver(w["id"],w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":checks,"risks":[]})
        w=e.submit_mastery(w["id"],w["revision"])
        w=e.review(w["id"],w["revision"],"PASS",[],["gate:unit"],require_verified=True)
        self.assertEqual(w["stage"],"REPETITION")
    def test_self_reported_check_cannot_claim_verified(self):
        e=Maestro(Path(self.dir)/"s2.sqlite3")
        w=e.start("p","t","o"); w=e.ground(w["id"],0,GROUND); w=e.begin_momentum(w["id"],w["revision"])
        fake={"name":"unit","outcome":"passed","evidence_class":"VERIFIED"}  # no exit_code/log_hash
        w=e.deliver(w["id"],w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":[fake],"risks":[]})
        w=e.submit_mastery(w["id"],w["revision"])
        with self.assertRaises(WorkflowError):
            e.review(w["id"],w["revision"],"PASS",[],["x"],require_verified=True)

class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=Path.cwd()
        import os; os.chdir(self.tmp.name)
    def tearDown(self):
        import os; os.chdir(self.old); self.tmp.cleanup()
    def pkt(self,cmd):
        return AssignmentPacket("w","p","MOMENTUM",1,0,"BUILDER","execute",{"cmd":cmd})
    def test_registry_has_subprocess(self):
        self.assertIn("subprocess",Registry.list())
    def test_launch_poll_success_and_log_hash(self):
        a=SubprocessAdapter(); tid=a.launch(self.pkt(["sh","-c","echo hi"]))
        r=a.poll_result(tid,timeout=10)
        self.assertEqual((r.status,r.exit_code),("SUCCESS",0))
        self.assertTrue(r.log_hash); self.assertTrue(Path(r.evidence[0]).is_file())
    def test_missing_binary_raises_adapter_error(self):
        with self.assertRaises(AdapterError):
            SubprocessAdapter().launch(self.pkt(["definitely-not-a-binary-xyz"]))

class BackfillMigrationTests(unittest.TestCase):
    def test_builder_actor_backfilled_from_event_log(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/"s.sqlite3"; e=Maestro(db)
            w=e.start("p","t","o"); w=e.ground(w["id"],0,GROUND); w=e.begin_momentum(w["id"],w["revision"])
            w=e.deliver(w["id"],w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":[{"name":"c","outcome":"passed"}],"risks":[]},actor="alice")
            with sqlite3.connect(db) as c: c.execute("UPDATE workflows SET builder_actor=NULL")
            sql=Path(__file__).resolve().parents[1]/"migration"/"002_backfill_builder_actor.sql"
            with sqlite3.connect(db) as c: c.executescript(sql.read_text())
            with sqlite3.connect(db) as c:
                self.assertEqual(c.execute("SELECT builder_actor FROM workflows").fetchone()[0],"alice")

if __name__=="__main__": unittest.main()
