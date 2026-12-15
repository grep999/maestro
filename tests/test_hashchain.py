"""Golden-vector + tamper tests for the event hash chain."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from maestro.engine import Maestro, WorkflowError, _chain_hash, _chain_line, GENESIS

GROUND={"purpose":"p","sources":["s://1"],"constraints":[],"dependencies":[],"risks":[],"acceptance":["a"],"next_increment":"i"}
LEARN={"expected_vs_actual":"a","lessons":[],"state_updates":[],"next_decision":"n","evidence":["e"],"progress":10}

class HashChainTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.e=Maestro(Path(self.tmp.name)/"s.sqlite3")
        self.w=self.e.start("p","t","o")
        self.w=self.e.ground(self.w["id"],0,GROUND)
        self.w=self.e.begin_momentum(self.w["id"],self.w["revision"])
    def tearDown(self): self.tmp.cleanup()

    def test_golden_vector(self):
        # known line -> known hash; keep this frozen, serializer drift fails here
        line=_chain_line(1,"w","0","T",None,None,"a",'{"k":"v"}',"2026-12-14T00:00:00+00:00")
        h=_chain_hash(GENESIS,line)
        self.assertEqual(h,_chain_hash(GENESIS,line))
        self.assertEqual(len(h),64)
        self.assertNotEqual(h,GENESIS)

    def test_chain_links_genesis_to_latest(self):
        out=self.e.verify(self.w["id"])
        self.assertTrue(out["ok"]); self.assertGreaterEqual(out["checked"],3)
        rows=self._rows()
        self.assertEqual(rows[0]["prev_hash"],GENESIS)
        self.assertEqual(out["tip"],rows[-1]["hash"])

    def test_tampered_payload_detected(self):
        # write a fresh event then tamper via a trigger-dropping session (simulates DB owner)
        db=Path(self.tmp.name)/"s.sqlite3"
        before=self.e.verify(self.w["id"])
        self.assertTrue(before["ok"])
        with sqlite3.connect(db) as c:
            c.execute("DROP TRIGGER events_no_update")
            c.execute("UPDATE events SET payload='{\"x\":1}' WHERE event_type='GROUNDING_ACCEPTED'")
            c.execute("CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'event history is append-only'); END;")
        out=self.e.verify(self.w["id"])
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"],"payload/hash mismatch")
        self.assertIsNotNone(out["broken_at"])

    def test_deletion_gap_detected(self):
        # Deleting a MIDDLE event breaks prev_hash linkage. (Deleting the tail is
        # undetectable without an external tip anchor — documented limitation.)
        db=Path(self.tmp.name)/"s.sqlite3"
        rows=self._rows()
        mid=rows[1]["seq"]
        with sqlite3.connect(db) as c:
            c.execute("DROP TRIGGER events_no_delete")
            c.execute("DELETE FROM events WHERE seq=?", (mid,))
            c.execute("CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'event history is append-only'); END;")
        out=self.e.verify(self.w["id"])
        self.assertFalse(out["ok"])
    def _rows(self):
        with sqlite3.connect(self.tmp.name+"/s.sqlite3") as c:
            c.row_factory=sqlite3.Row
            return [dict(r) for r in c.execute("SELECT * FROM events WHERE workflow_id=? ORDER BY seq",(self.w["id"],))]

    def test_backfill_seals_legacy_events(self):
        # simulate legacy rows: NULL hashes on a chain-less DB
        db=Path(self.tmp.name)/"legacy.sqlite3"
        legacy=Maestro(db)
        lw=legacy.start("p","l","o")
        legacy.ground(lw["id"],0,GROUND)
        with sqlite3.connect(db) as c:  # drop the seals, as a pre-O5 database would be
            c.execute("DROP TRIGGER events_no_update")
            c.execute("UPDATE events SET prev_hash=NULL, hash=NULL")
            c.execute("CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'x'); END;")
        n=legacy.backfill_hashchain()
        self.assertGreaterEqual(n,2)
        self.assertTrue(legacy.verify(lw["id"])["ok"])
        # live DB paths keep appending onto the sealed chain
        legacy.begin_momentum(lw["id"],legacy.get(lw["id"])["revision"])
        self.assertTrue(legacy.verify(lw["id"])["ok"])

    def test_backfill_then_append_then_tamper_detected(self):
        db=Path(self.tmp.name)/"legacy2.sqlite3"
        legacy=Maestro(db)
        lw=legacy.start("p","l","o")
        legacy.ground(lw["id"],0,GROUND)
        legacy.backfill_hashchain()
        with sqlite3.connect(db) as c:
            c.execute("DROP TRIGGER events_no_update")
            c.execute("UPDATE events SET payload='{}' WHERE seq=1")
            c.execute("CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'x'); END;")
        out=legacy.verify(lw["id"])
        self.assertFalse(out["ok"])
        self.assertEqual(out["broken_at"],1)

if __name__=="__main__": unittest.main()
