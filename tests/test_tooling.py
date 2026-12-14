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
        # logs must live under the DB's logs/ dir — the only path require_verified trusts
        checks=run_checks([{"name":"unit","argv":["true"]}],log_dir=str(Path(self.dir)/"logs"))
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

class HiveReviewFixTests(unittest.TestCase):
    """v0.3.3 — findings from the 3-lane hive review."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.e=Maestro(Path(self.tmp.name)/"state.sqlite3")
        self.w=self.e.start("p","t","o")
        self.w=self.e.ground(self.w["id"],0,GROUND)
        self.w=self.e.begin_momentum(self.w["id"],self.w["revision"])
    def tearDown(self): self.tmp.cleanup()
    def _deliver_submit_review(self, actor_builder="builder-alice", actor_reviewer="reviewer-bob", verdict="PASS", extra_checks=None):
        checks=extra_checks or [{"name":"smoke","outcome":"passed"}]
        w=self.e.deliver(self.w["id"],self.w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":checks,"risks":[]},actor=actor_builder)
        w=self.e.submit_mastery(w["id"],w["revision"])
        if verdict=="FAIL":
            return self.e.review(w["id"],w["revision"],"FAIL",[{"finding":"x"}],[],actor=actor_reviewer)
        return self.e.review(w["id"],w["revision"],verdict,[],["e"],actor=actor_reviewer)
    def test_cancelled_assignment_escapes_stale_cycle(self):
        w=self.e.deliver(self.w["id"],self.w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":[{"name":"c","outcome":"passed"}],"risks":[]})
        aid=self.e.assign(w["id"],"BUILDER","implementation",{"deliverable":"x"})
        self.e.assignment_transition(aid,"ACCEPTED"); self.e.assignment_transition(aid,"RUNNING")
        w=self.e.submit_mastery(w["id"],w["revision"])
        w=self.e.review(w["id"],w["revision"],"PASS",[],["e"],actor="reviewer-bob")
        w=self.e.learn(w["id"],w["revision"],{"expected_vs_actual":"a","lessons":[],"state_updates":[],"next_decision":"n","evidence":["e"],"progress":10})  # cycle 2
        out=self.e.assignment_transition(aid,"CANCELLED")  # was permanently stale-rejected
        self.assertEqual(out["status"],"CANCELLED")
        # cycle 2 is GROUNDING now; advance to MOMENTUM and re-use the freed slot.
        w=self.e.ground(w["id"],w["revision"],{"purpose":"p2","sources":["s://2"],"constraints":[],"dependencies":[],"risks":[],"acceptance":["a2"],"next_increment":"i2"})
        w=self.e.begin_momentum(w["id"],w["revision"])
        self.e.assign(w["id"],"BUILDER","implementation",{"deliverable":"y"})  # slot no longer wedged
    def test_same_name_checks_same_second_no_collision(self):
        out=run_checks([{"name":"unit","argv":["true"]},{"name":"unit","argv":["sh","-c","sleep 0.1 && echo x"]}],log_dir=self.tmp.name)
        self.assertNotEqual(out[0]["log_path"],out[1]["log_path"])
        # Different content → different hashes (collision was filename overwrite, not hash equality)
        self.assertNotEqual(out[0]["log_hash"],out[1]["log_hash"])
    def test_forged_log_hash_rejected_under_require_verified(self):
        w=self.e.deliver(self.w["id"],self.w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":[{"name":"c","outcome":"passed","evidence_class":"VERIFIED","exit_code":0,"log_hash":"x"}],"risks":[]})
        w=self.e.submit_mastery(w["id"],w["revision"])
        with self.assertRaises(WorkflowError):
            self.e.review(w["id"],w["revision"],"PASS",[],["e"],require_verified=True)
    def test_proof_outside_log_dir_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as outside:
            p=Path(outside)/"forge.log"; p.write_text("forged")
            h=__import__("hashlib").sha256(p.read_bytes()).hexdigest()
            w=self.e.deliver(self.w["id"],self.w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":[{"name":"c","outcome":"passed","evidence_class":"VERIFIED","exit_code":0,"log_hash":h,"log_path":str(p)}],"risks":[]})
            w=self.e.submit_mastery(w["id"],w["revision"])
            with self.assertRaises(WorkflowError):
                self.e.review(w["id"],w["revision"],"PASS",[],["e"],require_verified=True)
    def test_cancel_rejects_unknown_workflow(self):
        with self.assertRaises(WorkflowError):
            self.e.assignment_transition("no-such-assignment","CANCELLED")

if __name__=="__main__": unittest.main()

