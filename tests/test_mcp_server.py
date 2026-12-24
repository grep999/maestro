from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from maestro.engine import Maestro
from maestro.mcp_server import create_server


@unittest.skipUnless(importlib.util.find_spec("mcp"), "optional MCP extra not installed")
class MCPServerSmokeTests(unittest.TestCase):
    def test_server_registers_against_existing_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "state.sqlite3"
            Maestro(db)  # Explicitly create the test database before connector startup.
            server = create_server(str(db))
            self.assertIsNotNone(server)

    def test_server_refuses_missing_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "missing.sqlite3"
            with self.assertRaises(Exception):
                create_server(str(db))
            self.assertFalse(db.exists())


if __name__ == "__main__":
    unittest.main()
