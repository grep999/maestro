"""Regression tests for GitHub artifact redirect credential handling."""
import importlib.util
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request

os.environ.setdefault("GITHUB_REPOSITORY", "owner/repo")
os.environ.setdefault("GITHUB_TOKEN", "test-token")

spec = importlib.util.spec_from_file_location(
    "github_actions_worker",
    Path(__file__).resolve().parents[1] / "scripts" / "github_actions_worker.py",
)
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class RestoreDatabaseSafetyTests(unittest.TestCase):
    def test_invalid_download_does_not_replace_existing_state(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "state.sqlite3"
            destination.write_bytes(b"known-good-state")
            with self.assertRaises(RuntimeError):
                worker._install_database_bytes(b"not-a-sqlite-database", destination, 42)
            self.assertEqual(destination.read_bytes(), b"known-good-state")
            self.assertFalse(destination.with_name(destination.name + ".restore.tmp").exists())

    def test_valid_download_replaces_state_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.sqlite3"
            destination = Path(directory) / "state.sqlite3"
            with sqlite3.connect(source) as conn:
                conn.execute("CREATE TABLE state (value TEXT)")
                conn.execute("INSERT INTO state VALUES ('valid')")
            destination.write_bytes(b"old-state")
            worker._install_database_bytes(source.read_bytes(), destination, 43)
            with sqlite3.connect(destination) as conn:
                self.assertEqual(conn.execute("SELECT value FROM state").fetchone()[0], "valid")
            self.assertFalse(destination.with_name(destination.name + ".restore.tmp").exists())


class SafeRedirectTests(unittest.TestCase):
    def setUp(self):
        self.handler = worker.SafeRedirectHandler()

    def redirect(self, source, destination):
        request = Request(
            source,
            headers={
                "Authorization": "Bearer test-token",
                "Proxy-Authorization": "Basic proxy-secret",
                "Accept": "application/vnd.github+json",
            },
        )
        return self.handler.redirect_request(
            request, None, 302, "Found", {}, destination
        )

    def test_cross_origin_redirect_drops_both_credentials(self):
        redirected = self.redirect(
            "https://api.github.com/repos/o/r/actions/artifacts/1/zip",
            "https://blob.example.invalid/signed-download?sig=abc",
        )
        self.assertNotIn("Authorization", redirected.headers)
        self.assertNotIn("Proxy-Authorization", redirected.headers)
        self.assertEqual(
            redirected.get_header("Accept"), "application/vnd.github+json"
        )

    def test_same_origin_redirect_keeps_github_authorization(self):
        redirected = self.redirect(
            "https://api.github.com/repos/o/r/actions/artifacts/1/zip",
            "https://api.github.com/repos/o/r/actions/artifacts/1/zip?download=1",
        )
        self.assertEqual(
            redirected.get_header("Authorization"), "Bearer test-token"
        )

    def test_scheme_change_is_treated_as_cross_origin(self):
        redirected = self.redirect(
            "https://api.github.com/repos/o/r/actions/artifacts/1/zip",
            "http://api.github.com/repos/o/r/actions/artifacts/1/zip",
        )
        self.assertNotIn("Authorization", redirected.headers)


if __name__ == "__main__":
    unittest.main()
