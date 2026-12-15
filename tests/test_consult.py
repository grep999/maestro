"""Consult packet validation + dialogue chaining (no network: fake transport)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from consult import broker, dialogue, validate

GOOD = {"schema_version": 1, "round": 1, "from_agent": "a", "to_agent": "b",
        "question": "?", "verdict": "pending", "created_at": "2026-12-15T00:00:00+00:00"}

class ConsultTests(unittest.TestCase):
    def test_validate_accepts_good_packet(self):
        self.assertEqual(validate(dict(GOOD)), [])
    def test_validate_rejects_missing_and_bad_verdict(self):
        bad = dict(GOOD); del bad["question"]; bad["verdict"] = "maybe"
        errs = validate(bad)
        self.assertTrue(any("question" in e for e in errs))
        self.assertTrue(any("verdict" in e for e in errs))
    def test_dialogue_chains_replies_and_records_dead_lane(self):
        seen = {}
        def ask(agent, q):
            if agent == "b":
                raise RuntimeError("dead lane")
            return f"{agent}:NEXT"
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "t.json"
            rounds = dialogue("goal", ["a", "b"], 1, context="", ask=ask, out_path=str(out))
            self.assertEqual([r["verdict"] for r in rounds], ["advance", "blocked"])
            self.assertIn("NO contribution" if False else "(no contribution from b", rounds[1]["reply"])
            saved = json.loads(out.read_text())
            self.assertEqual(len(saved), 2)
            # second round of a 2-round chain would carry the first reply forward
        def ask2(agent, q): return f"[{agent}-reply]"
        rounds2 = dialogue("g", ["a", "b"], 2, ask=ask2)
        self.assertEqual(rounds2[2]["question"][:120].splitlines()[0], "GOAL: g")  # chained carry
        self.assertIn("[b-reply]", rounds2[2]["question"] + rounds2[3]["question"])

class BrokerTests(unittest.TestCase):
    def test_hung_lane_cannot_stall_the_round(self):
        import threading, time
        gate = threading.Event()
        def ask(agent, q):
            if agent == "b":
                gate.wait(60)  # simulates a wedged lane
            return f"{agent}:ok"
        t0 = time.time()
        rounds = broker("g", ["a", "b", "c"], 1, ask=ask, workers=2, timeout=1)
        elapsed = time.time() - t0
        gate.set()
        self.assertLess(elapsed, 5, "broker must return despite a hung lane")
        self.assertEqual([r["verdict"] for r in rounds], ["advance", "blocked", "advance"])

    def test_broker_chains_rounds_and_writes_transcript(self):
        seen = []
        def ask(agent, q):
            seen.append((agent, q[:40])); return f"{agent}-reply"
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "b.json"
            rounds = broker("goal", ["a", "b"], 2, ask=ask, workers=2, out_path=str(out))
            self.assertEqual(len(rounds), 4)
            self.assertTrue(all(r["verdict"] == "advance" for r in rounds))
            # round 2 prompts carry round 1 replies
            self.assertIn("PREVIOUS ROUND 1", rounds[2]["question"])
            self.assertIn("a-reply", rounds[2]["question"])
            self.assertEqual(len(json.loads(out.read_text())), 4)

if __name__ == "__main__":
    unittest.main()
