"""Settings store tests: defaults, merge semantics, corrupt-file fallback."""

import os
import shutil
import tempfile
import unittest

import server


class SettingsStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="deck-settings-")
        self._old = server.SETTINGS_PATH
        server.SETTINGS_PATH = os.path.join(self.tmp, "settings.json")

    def tearDown(self):
        server.SETTINGS_PATH = self._old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_defaults_when_missing(self):
        self.assertEqual(server.load_settings(), server.SETTINGS_DEFAULTS)

    def test_roundtrip_and_merge(self):
        out = server.save_settings({"theme": "light"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["settings"]["theme"], "light")
        server.save_settings({"model": "auto/best-fast"})
        cur = server.load_settings()
        self.assertEqual(cur["theme"], "light")
        self.assertEqual(cur["model"], "auto/best-fast")

    def test_non_string_values_are_ignored(self):
        server.save_settings({"theme": 5, "system_prompt": "be brief"})
        cur = server.load_settings()
        self.assertEqual(cur["theme"], "dark")
        self.assertEqual(cur["system_prompt"], "be brief")

    def test_corrupt_file_falls_back(self):
        with open(server.SETTINGS_PATH, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        self.assertEqual(server.load_settings(), server.SETTINGS_DEFAULTS)


if __name__ == "__main__":
    unittest.main()
