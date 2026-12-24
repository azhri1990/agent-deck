"""Service-worker cache contract tests (source-level, no browser needed)."""

import os
import re
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SW = os.path.join(HERE, "sw.js")


def _source():
    with open(SW, encoding="utf-8") as fh:
        return fh.read()


class ServiceWorkerCacheTest(unittest.TestCase):
    def test_cache_name_is_versioned(self):
        # cache name is bumped on redesign/rebuild to force fresh shell
        self.assertRegex(_source(), r"const CACHE = 'agent-deck-v\d+[^']*';")

    def test_shell_is_precached(self):
        src = _source()
        for asset in ("/index.html", "/manifest.webmanifest", "/icon.svg"):
            self.assertIn(asset, src)

    def test_offline_shell_fallback(self):
        self.assertRegex(_source(), r"caches\.match\('/index\.html'\)")

    def test_api_responses_never_cached(self):
        self.assertIn("/api/", _source())

    def test_navigation_is_network_first(self):
        self.assertIn("isDoc", _source())


if __name__ == "__main__":
    unittest.main()
