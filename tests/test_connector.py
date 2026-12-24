from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from maestro.connector import Connector
from maestro.engine import Maestro, WorkflowError


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "state.sqlite3")
        self.engine = Maestro(self.db)
        self.workflow = self.engine.start(
            "quiet-path", "Connector test", "Exercise bidirectional workflow events",
            baseline_ref="test:baseline", actor="test",
        )
        self.wid = self.workflow["id"]
        self.connector = Connector(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def test_connector_refuses_to_create_a_missing_database(self):
        missing = str(Path(self.tmp.name) / "missing.sqlite3")
        with self.assertRaises(WorkflowError):
            Connector(missing)
        self.assertFalse(Path(missing).exists())

    def test_snapshot_contains_live_state_and_chain(self):
        result = self.connector.snapshot(self.wid)
        self.assertEqual(result["workflow"]["id"], self.wid)
        self.assertTrue(result["event_chain"]["ok"])
        self.assertGreaterEqual(result["event_chain"]["checked"], 1)

    def test_event_cursor_is_resumable_and_monotonic(self):
        first = self.connector.events(self.wid)
        self.assertTrue(first["events"])
        second = self.connector.events(self.wid, first["next_after_seq"])
        self.assertEqual(second["events"], [])
        self.assertEqual(second["next_after_seq"], first["next_after_seq"])

    def test_event_cursor_reads_only_later_events(self):
        before = self.connector.events(self.wid)
        self.engine.ground(self.wid, self.engine.get(self.wid)["revision"], {
            "purpose": "test", "sources": ["test:source"], "constraints": [],
            "dependencies": [], "risks": [], "acceptance": ["event visible"],
            "next_increment": "test", "baseline_ref": "test:baseline",
        })
        after = self.connector.events(self.wid, before["next_after_seq"])
        self.assertTrue(after["events"])
        self.assertGreater(after["events"][0]["seq"], before["next_after_seq"])

    def test_event_wait_is_bounded(self):
        with self.assertRaises(WorkflowError):
            self.connector.events(self.wid, wait_seconds=26)

    def test_work_item_transition_requires_current_revision_and_evidence(self):
        item = self.engine.add_work_item(
            self.wid, self.engine.get(self.wid)["revision"], "Inspect", "Inspect baseline",
            "RESEARCHER", ["baseline inspected"], actor="test",
        )
        rev = self.engine.get(self.wid)["revision"]
        started = self.connector.transition_work_item(
            self.wid, item["id"], rev, "IN_PROGRESS"
        )
        self.assertEqual(started["status"], "IN_PROGRESS")
        with self.assertRaises(WorkflowError):
            self.connector.transition_work_item(
                self.wid, item["id"], rev, "COMPLETED", []
            )
        rev = self.engine.get(self.wid)["revision"]
        done = self.connector.transition_work_item(
            self.wid, item["id"], rev, "COMPLETED", ["test:evidence"]
        )
        self.assertEqual(done["status"], "COMPLETED")

    def test_invalid_assignment_status_is_rejected(self):
        with self.assertRaises(WorkflowError):
            self.connector.transition_assignment("missing", "FORGED")


if __name__ == "__main__":
    unittest.main()
