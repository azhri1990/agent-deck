"""Tests for root-level static.py: static asset dispatch + 404 fallback."""

import builtins
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import static  # noqa: E402


class _RecordingHandler:
    def __init__(self):
        self.sent = []

    def _send(self, code, body, ctype="application/json"):
        self.sent.append((code, body, ctype))


class StaticDispatchTest(unittest.TestCase):
    def test_static_serves_index(self):
        handler = _RecordingHandler()
        self.assertTrue(static.serve_static(handler, "/"))
        self.assertEqual(len(handler.sent), 1)
        code, body, ctype = handler.sent[0]
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        self.assertIsInstance(body, bytes)
        self.assertIn(b"<html", body.lower())

    def test_static_serves_all_assets(self):
        handler = _RecordingHandler()
        for path in ("/index.html", "/manifest.webmanifest", "/sw.js", "/icon.svg"):
            handler.sent.clear()
            self.assertTrue(static.serve_static(handler, path))
            self.assertEqual(handler.sent[0][0], 200)

    def test_static_returns_false_for_api_path(self):
        handler = _RecordingHandler()
        self.assertFalse(static.serve_static(handler, "/api/models"))
        self.assertFalse(static.serve_static(handler, "/api/chat?x=1"))
        self.assertEqual(handler.sent, [])

    def test_static_missing_asset_404(self):
        handler = _RecordingHandler()
        orig_open = builtins.open

        def fake_open(file, *args, **kwargs):
            if isinstance(file, str) and "index.html" in file:
                raise OSError("no such file")
            return orig_open(file, *args, **kwargs)

        builtins.open = fake_open
        try:
            self.assertTrue(static.serve_static(handler, "/index.html"))
            self.assertEqual(handler.sent[0][0], 404)
            self.assertIn("index.html missing", str(handler.sent[0][1]))
        finally:
            builtins.open = orig_open


if __name__ == "__main__":
    unittest.main()
