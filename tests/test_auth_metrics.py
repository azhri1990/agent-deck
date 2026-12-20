"""Tests for the extracted auth and metrics modules.

Kept separate from test_deck.py so the HTTP handler's integration is covered
there and the pure modules here stay fast and dependency-free.
"""
import unittest
import unittest.mock

import auth
import metrics
import server


class AuthTests(unittest.TestCase):
    def test_token_ok_accepts_matching_and_empty_expected(self):
        self.assertTrue(auth.token_ok("abc", "abc"))
        self.assertFalse(auth.token_ok("abc", "abd"))
        self.assertFalse(auth.token_ok("", "abc"))
        self.assertTrue(auth.token_ok("", ""))       # no token configured = open
        self.assertTrue(auth.token_ok(None, ""))

    def test_authorized_rejects_missing_token(self):
        # Fake handler: only the attributes _authorized touches.
        class FakeHandler:
            path = "/api/models"
            headers = {}

        with unittest.mock.patch.object(server, "TOKEN", "s3cret"):
            self.assertFalse(server.Handler._authorized(FakeHandler()))

    def test_authorized_accepts_valid_header_and_query(self):
        class FakeHandler:
            path = "/api/models"
            headers = {"X-Deck-Token": "s3cret"}

        class QueryHandler(FakeHandler):
            path = "/api/models?token=s3cret"

        with unittest.mock.patch.object(server, "TOKEN", "s3cret"):
            self.assertTrue(server.Handler._authorized(FakeHandler()))
            self.assertTrue(server.Handler._authorized(QueryHandler()))

    def test_authorized_open_without_token_and_non_api_paths(self):
        class FakeHandler:
            path = "/api/models"
            headers = {}

        class StaticHandler(FakeHandler):
            path = "/index.html"

        with unittest.mock.patch.object(server, "TOKEN", "s3cret"):
            self.assertFalse(server.Handler._authorized(FakeHandler()))
        with unittest.mock.patch.object(server, "TOKEN", ""):
            self.assertTrue(server.Handler._authorized(FakeHandler()))
            self.assertTrue(server.Handler._authorized(StaticHandler()))


class MetricsTests(unittest.TestCase):
    def setUp(self):
        metrics.LAT.clear()
        metrics.REQS["get"] = 0
        metrics.REQS["post"] = 0

    def test_metrics_records_latency(self):
        metrics.track_latency("/api/x?a=1", 100)
        metrics.track_latency("/api/x", 50)
        self.assertEqual(metrics.LAT["/api/x"], [2, 150.0])

    def test_sse_endpoints_are_not_recorded(self):
        metrics.track_latency("/api/chat/stream", 99999)
        metrics.track_latency("/api/remote/pty/stream?x=1", 12345)
        self.assertNotIn("/api/chat/stream", metrics.LAT)
        self.assertNotIn("/api/remote/pty/stream", metrics.LAT)

    def test_request_counters_are_shared(self):
        self.assertIs(metrics.REQS, server.REQS)
        metrics.REQS["get"] += 1
        self.assertEqual(server.REQS["get"], 1)


if __name__ == "__main__":
    unittest.main()