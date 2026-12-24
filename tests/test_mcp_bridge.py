"""Tests for the MCP live-endpoint bridge (mcp_server) and server registration."""

import json
import os
import tempfile
import unittest

import mcp_server
import server


class ResolveBaseTest(unittest.TestCase):
    def test_workspace_longest_prefix_wins(self):
        entries = [
            {"url": "http://127.0.0.1:8099", "workspace": "/home/user", "updated_at": "2026-01-02"},
            {"url": "http://127.0.0.1:8100", "workspace": "/home/user/agent-deck", "updated_at": "2026-01-01"},
            {"url": "http://127.0.0.1:8101", "workspace": "/elsewhere", "updated_at": "2026-01-03"},
        ]
        self.assertEqual(
            mcp_server.resolve_base(entries=entries, cwd="/home/user/agent-deck/sub", env_url=""),
            "http://127.0.0.1:8100")
        self.assertEqual(
            mcp_server.resolve_base(entries=entries, cwd="/home/user/other", env_url=""),
            "http://127.0.0.1:8099")

    def test_no_workspace_match_falls_back_to_newest(self):
        entries = [
            {"url": "http://127.0.0.1:8099", "workspace": "/a", "updated_at": "2026-01-01"},
            {"url": "http://127.0.0.1:8100", "workspace": "/b", "updated_at": "2026-01-05"},
        ]
        self.assertEqual(mcp_server.resolve_base(entries=entries, cwd="/zzz", env_url=""), "http://127.0.0.1:8100")

    def test_env_then_default_when_registry_empty(self):
        self.assertEqual(mcp_server.resolve_base(entries=[], cwd="/x", env_url="http://127.0.0.1:9000"),
                         "http://127.0.0.1:9000")
        self.assertEqual(mcp_server.resolve_base(entries=[], cwd="/x", env_url=""), mcp_server.DEFAULT_URL)

    def test_load_endpoints_drops_dead_pids(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump([{"url": "http://127.0.0.1:8099", "pid": 111},
                       {"url": "http://127.0.0.1:8100", "pid": 222}], tf)
        try:
            live = mcp_server.load_endpoints(path=tf.name, alive=lambda pid: pid == 222)
            self.assertEqual([e["url"] for e in live], ["http://127.0.0.1:8100"])
        finally:
            os.unlink(tf.name)

    def test_load_endpoints_missing_file_is_empty(self):
        self.assertEqual(mcp_server.load_endpoints(path="/nonexistent/nope.json"), [])


class RegisterEndpointTest(unittest.TestCase):
    def test_registers_and_updates_in_place(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "endpoints.json")
            server.register_endpoint(8099, path=path)
            server.register_endpoint(8099, path=path)  # same URL: updated, not duplicated
            server.register_endpoint(8100, path=path)
            entries = json.load(open(path))
            urls = sorted(e["url"] for e in entries)
            self.assertEqual(urls, ["http://127.0.0.1:8099", "http://127.0.0.1:8100"])
            for e in entries:
                self.assertEqual(e["workspace"], server.HERE)
                self.assertEqual(e["pid"], os.getpid())
                self.assertTrue(e["updated_at"])


if __name__ == "__main__":
    unittest.main()
