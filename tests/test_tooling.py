import subprocess
import tempfile
import unittest
from pathlib import Path

from maestro.checks import CheckSpec, GateRunner
from maestro.engine import Maestro, WorkflowError

GROUND={"purpose":"p","sources":["s://1"],"constraints":[],"dependencies":[],"risks":[],"acceptance":["a"],"next_increment":"i"}

class GateRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.dir=self.tmp.name
    def tearDown(self): self.tmp.cleanup()
    def test_verified_proof_on_pass_and_fail(self):
        out=GateRunner(workspace=self.dir).run([CheckSpec(name="ok",command=["true"]),CheckSpec(name="bad",command=["false"])])
        self.assertEqual([c["outcome"] for c in out],["passed","failed"])
        for c in out:
            self.assertEqual(c["evidence_class"],"VERIFIED")
            self.assertTrue(c["log_hash"]); self.assertTrue(c["runner_identity"]); self.assertTrue(c["ran_on_sha"])
        self.assertEqual(out[0]["exit_code"],0); self.assertEqual(out[1]["exit_code"],1)
    def test_missing_command_is_failed_not_crash(self):
        out=GateRunner(workspace=self.dir).run([CheckSpec(name="ghost",command=["definitely-not-a-binary-xyz"])])
        self.assertEqual((out[0]["outcome"],out[0]["exit_code"]),("failed",127))
    def test_engine_accepts_gate_runner_proof_with_require_verified(self):
        e=Maestro(Path(self.dir)/"s.sqlite3")
        w=e.start("p","t","o"); w=e.ground(w["id"],0,GROUND); w=e.begin_momentum(w["id"],w["revision"])
        # O1: the runner persists the log; the engine re-hashes it under the DB's logs/ dir
        checks=GateRunner(workspace=self.dir, log_dir=Path(self.dir)/"logs").run([CheckSpec(name="unit",command=["true"])])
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
    def test_identity_strings_alone_are_not_proof(self):
        # runner_identity + ran_on_sha without a persisted log must not satisfy require_verified
        fake={"name":"c","outcome":"passed","evidence_class":"VERIFIED","exit_code":0,
              "log_hash":"a"*64,"runner_identity":"gate-runner@host","ran_on_sha":"b"*40}
        w=self.e.deliver(self.w["id"],self.w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":[fake],"risks":[]})
        w=self.e.submit_mastery(w["id"],w["revision"])
        with self.assertRaises(WorkflowError):
            self.e.review(w["id"],w["revision"],"PASS",[],["e"],require_verified=True)
    def test_fail_requires_fresh_deliver(self):
        w=self.e.deliver(self.w["id"],self.w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":[{"name":"c","outcome":"passed"}],"risks":[]},actor="alice")
        w=self.e.submit_mastery(w["id"],w["revision"])
        w=self.e.review(w["id"],w["revision"],"FAIL",[{"finding":"x"}],[],actor="bob")
        with self.assertRaises(WorkflowError):
            self.e.submit_mastery(w["id"],w["revision"])  # old candidate invalidated
        w=self.e.deliver(w["id"],w["revision"],{"candidate_ref":"artifact:c2","outcome":"o2","changed_artifacts":[],"checks":[{"name":"c","outcome":"passed"}],"risks":[]},actor="alice")
        self.assertEqual(self.e.submit_mastery(w["id"],w["revision"])["stage"],"MASTERY")
    def test_open_mastery_item_does_not_block_fail_retreat(self):
        w=self.e.deliver(self.w["id"],self.w["revision"],{"candidate_ref":"artifact:c","outcome":"o","changed_artifacts":[],"checks":[{"name":"c","outcome":"passed"}],"risks":[]},actor="alice")
        w=self.e.submit_mastery(w["id"],w["revision"])
        # a still-open MASTERY work item must not force dummy completion to retreat
        item=self.e.add_work_item(w["id"],w["revision"],"review task","verify","INDEPENDENT_REVIEWER",["checked"])
        w=self.e.review(w["id"],w["revision"],"FAIL",[{"finding":"incomplete"}],[],actor="bob")
        self.assertEqual(w["stage"],"MOMENTUM")
    def test_cancel_rejects_unknown_workflow(self):
        with self.assertRaises(WorkflowError):
            self.e.assignment_transition("no-such-assignment","CANCELLED")

if __name__=="__main__": unittest.main()

