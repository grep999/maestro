"""Commit treatment invariants: fixed body shape, per-phase trailers, chained recording."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, "/home/m/src/maestro")
from maestro.commits import parse, trailered_message, validate
from maestro.engine import Maestro, WorkflowError

GROUND = {"purpose": "c", "sources": ["s"], "constraints": [], "dependencies": [],
          "risks": [], "acceptance": ["a"], "next_increment": "i"}
GOOD_SUBJECT = "fix(engine): reject truncated frames at the parser edge"


def make_workflow(e: Maestro) -> dict:
    w = e.start("p", "t", "o", actor="bob")
    e.ground(w["id"], w["revision"], GROUND, actor="bob")
    e.begin_momentum(w["id"], e.get(w["id"])["revision"], actor="bob")
    return e.get(w["id"])


class CommitShapeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.e = Maestro(str(Path(self.tmp.name) / "s.sqlite3"))
    def tearDown(self):
        self.tmp.cleanup()

    def test_parse_splits_subject_body_trailers(self):
        msg = trailered_message(GOOD_SUBJECT, wid="w" * 8, phase="MOMENTUM", cycle=1,
                                what="guard added", why="fw crashed", evidence="log:1",
                                sha="abc1234def")
        c = parse(msg)
        self.assertEqual(c.subject, GOOD_SUBJECT)
        self.assertIn("What: guard added", c.body)
        self.assertEqual(c.trailers["Maestro-Phase"], "MOMENTUM")
        self.assertEqual(c.trailers["Maestro-Candidate"], "abc1234def")

    def test_missing_what_or_why_rejected_at_any_phase(self):
        w = make_workflow(self.e)
        msg = f"{GOOD_SUBJECT}\n\nWhat: x\n\nMaestro-Workflow: {w['id']}\nMaestro-Phase: MOMENTUM\nMaestro-Cycle: {w['cycle']}"
        errs = validate(msg, w)
        self.assertTrue(any("Why:" in e for e in errs), errs)

    def test_phase_mismatch_and_cycle_mismatch_rejected(self):
        w = make_workflow(self.e)
        msg = trailered_message(GOOD_SUBJECT, wid=w["id"], phase="MASTERY", cycle=w["cycle"] + 3,
                                what="a", why="b", sha="deadbeef")
        errs = validate(msg, w)
        self.assertTrue(any("does not match workflow stage" in e for e in errs), errs)
        self.assertTrue(any("Maestro-Cycle" in e for e in errs), errs)

    def test_grounding_commit_cannot_carry_candidate(self):
        w = self.e.get(self.e.start("p", "g", "o")["id"])  # still GROUNDING
        msg = trailered_message(GOOD_SUBJECT, wid=w["id"], phase="GROUNDING", cycle=w["cycle"],
                                what="a", why="b", sha="abc1234")
        self.assertTrue(any("must not carry Maestro-Candidate" in e for e in validate(msg, w)))

    def test_mastery_commit_before_review_rejected(self):
        w = make_workflow(self.e)
        # deliver a candidate, enter MASTERY, but do NOT review yet
        self.e.deliver(w["id"], w["revision"], {
            "candidate_ref": "agent:deepseek@abc1234def", "outcome": "o",
            "changed_artifacts": [], "risks": [],
            "checks": [{"name": "c", "outcome": "passed"}]}, actor="deepseek")
        self.e.submit_mastery(w["id"], self.e.get(w["id"])["revision"], actor="deepseek")
        w = self.e.get(w["id"])
        msg = trailered_message(GOOD_SUBJECT, wid=w["id"], phase="MASTERY", cycle=w["cycle"],
                                what="a", why="b", evidence="e", sha="abc1234def",
                                reviewed_by="nemosuper", checks=["c"])
        errs = validate(msg, w)
        self.assertTrue(any("recorded after review" in e for e in errs), errs)

    def test_momentum_candidate_without_delivery_rejected(self):
        w = make_workflow(self.e)
        msg = trailered_message(GOOD_SUBJECT, wid=w["id"], phase="MOMENTUM", cycle=w["cycle"],
                                what="a", why="b", sha="abc1234def")
        errs = validate(msg, w)
        self.assertTrue(any("no candidate delivered yet" in e for e in errs), errs)

    def test_record_commit_seals_chain_and_feed(self):
        w = make_workflow(self.e)
        msg = trailered_message(GOOD_SUBJECT, wid=w["id"], phase="MOMENTUM", cycle=w["cycle"],
                                what="guard added", why="crash on truncated frame",
                                evidence="test: parser_bounds")  # no sha: no candidate delivered
        out = self.e.record_commit(w["id"], w["revision"], msg, "abc1234def",
                                   lanes=[{"agent": "deepseek", "verdict": "PASS", "text": "lgtm"}])
        self.assertTrue(self.e.verify(w["id"])["ok"])
        evs = [ev for ev in self.e.events(w["id"]) if ev["type"] == "COMMIT_RECORDED"]
        self.assertEqual(len(evs), 1)
        feed = Path(self.tmp.name) / "commits.jsonl"
        rows = [json.loads(l) for l in feed.read_text().splitlines()]
        self.assertEqual(rows[0]["sha"], "abc1234def")
        self.assertEqual(rows[0]["lanes"][0]["agent"], "deepseek")

    def test_bad_commit_raises_and_writes_nothing(self):
        w = make_workflow(self.e)
        msg = f"{GOOD_SUBJECT}\n\njust a body\n\nMaestro-Workflow: {w['id']}\nMaestro-Phase: MOMENTUM\nMaestro-Cycle: {w['cycle']}"
        with self.assertRaises(WorkflowError):
            self.e.record_commit(w["id"], w["revision"], msg, "abc1234")
        self.assertFalse((Path(self.tmp.name) / "commits.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
