"""Dispatch tests for the split API modules (fake handler, no sockets)."""

import os
import unittest

import api_backup_restore
import api_companion
import api_routes
import api_selfheal
import companion
import selfheal
import server

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FakeHandler:
    def __init__(self):
        self.sent = []

    def _send(self, code, body):
        self.sent.append((code, body))


class DispatchTest(unittest.TestCase):
    def test_handle_get_unknown_path_returns_false(self):
        h = FakeHandler()
        self.assertFalse(api_routes.handle_get(h, "/api/definitely-not-a-route", {}))
        self.assertEqual(h.sent, [])

    def test_handle_post_unknown_path_returns_false(self):
        h = FakeHandler()
        self.assertFalse(api_routes.handle_post(h, "/api/definitely-not-a-route", {}))
        self.assertEqual(h.sent, [])

    def test_companion_unknown_path_returns_none(self):
        h = FakeHandler()
        self.assertIsNone(api_companion.companion_routes(h, "/api/companion/nope", params={}))
        self.assertIsNone(api_companion.companion_routes(h, "/api/companion/nope", {}))

    def test_handle_post_companion_ask(self):
        old = server.companion_ask
        server.companion_ask = lambda q, model: {"ok": True, "q": q, "model": model}
        try:
            out = api_companion.companion_routes(FakeHandler(), "/api/companion/ask",
                                                 {"q": "hello", "model": "m1"})
        finally:
            server.companion_ask = old
        self.assertEqual(out, {"ok": True, "q": "hello", "model": "m1"})

    def test_companion_counsel_route(self):
        old = companion.recommend_counsel
        companion.recommend_counsel = lambda q: {"ok": True, "echo": q}
        try:
            out = api_companion.companion_routes(FakeHandler(), "/api/companion/counsel", {"q": "hi"})
        finally:
            companion.recommend_counsel = old
        self.assertEqual(out, {"ok": True, "echo": "hi"})

    def test_selfheal_version_and_restart_guard(self):
        out = api_selfheal.selfheal_routes(FakeHandler(), "/api/version", params={})
        self.assertEqual(out["version"], selfheal.VERSION)
        out = api_selfheal.selfheal_routes(FakeHandler(), "/api/selfupdate/restart", {"confirm": False})
        self.assertEqual(out["_status"], 400)
        self.assertFalse(out["ok"])

    def test_selfheal_unknown_returns_none(self):
        self.assertIsNone(api_selfheal.selfheal_routes(FakeHandler(), "/api/selfheal/nope", params={}))
        self.assertIsNone(api_selfheal.selfheal_routes(FakeHandler(), "/api/selfheal/nope", {}))

    def test_backup_restore_dispatch(self):
        old = api_backup_restore.backup_db
        api_backup_restore.backup_db = lambda: {"ok": True, "path": "stub.db"}
        try:
            out = api_backup_restore.backup_restore_routes(FakeHandler(), "/api/backup", {})
        finally:
            api_backup_restore.backup_db = old
        self.assertEqual(out, {"ok": True, "path": "stub.db"})
        self.assertIsNone(api_backup_restore.backup_restore_routes(FakeHandler(), "/nope", {}))

    def test_server_is_thin_dispatcher(self):
        with open(os.path.join(HERE, "server.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn("api_routes.handle_get", src)
        self.assertIn("api_routes.handle_post", src)
        self.assertNotIn('path == "/api/companion/state"', src)
        self.assertNotIn('path == "/api/selfheal/status"', src)


if __name__ == "__main__":
    unittest.main()
