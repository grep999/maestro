import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

# READ-ONLY sweep items (Runner runs against the live DB, never mutates):
#   live_sync_full      -> PRAGMA synchronous == 2
#   live_indexes        -> all 4 indexes present
#   live_builder_backfill -> builder_actor set wherever MOMENTUM_DELIVERED events exist

from maestro.engine import Maestro, WorkflowError

GROUND={"purpose":"p","sources":["s://1"],"constraints":[],"dependencies":[],"risks":[],"acceptance":["a"],"next_increment":"i"}

class ConcurrencyTests(unittest.TestCase):
    def test_concurrent_writers_exactly_one_wins(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "s.sqlite3"
            e = Maestro(db)
            w = e.start("p", "t", "o")
            w = e.ground(w["id"], 0, GROUND)  # rev 1
            child = Path(d) / "child.py"
            child.write_text(
                "import sys\nsys.path.insert(0, %r)\n"
                "from maestro.engine import Maestro, WorkflowError\n"
                "m = Maestro(%r)\n"
                "try:\n"
                "    m.begin_momentum(%r, 1)\n"
                "    print('win')\n"
                "except WorkflowError:\n"
                "    print('lose')\n"
                % (str(Path(__file__).resolve().parents[1]), str(db), w["id"])
            )
            outs = []
            procs = [subprocess.Popen(["python3", str(child)], stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True) for _ in range(4)]
            for p in procs:
                outs.append(p.communicate()[0].strip().splitlines())
            flat = [line for sub in outs for line in sub]
            self.assertEqual(flat.count("win"), 1, outs)
            self.assertEqual(flat.count("lose"), 3, outs)

class DurabilityTests(unittest.TestCase):
    def test_sync_full_on_new_connection(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "s.sqlite3"
            Maestro(db)
            with sqlite3.connect(db) as c:
                self.assertEqual(c.execute("PRAGMA synchronous").fetchone()[0], 2)
                self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_stale_revision_rolls_back_whole_transaction(self):
        # BEGIN IMMEDIATE + rollback on exception: a workflow is never half-moved.
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "s.sqlite3"
            e = Maestro(db)
            w = e.start("p", "t", "o")
            w = e.ground(w["id"], 0, GROUND)
            with self.assertRaises(WorkflowError):
                e.begin_momentum(w["id"], 99)  # stale revision: txn must roll back whole
            after = e.get(w["id"])
            self.assertEqual((after["stage"], after["revision"]), ("GROUNDING", 1))

if __name__ == "__main__": unittest.main()
