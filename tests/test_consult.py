"""Consult packet validation + dialogue chaining (no network: fake transport)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from consult import dialogue, validate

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

if __name__ == "__main__":
    unittest.main()
