import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import companion


class CompanionOrbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db = self.tmp.name

    def tearDown(self):
        try:
            os.unlink(self.db)
        except OSError:
            pass

    def test_recommend_counsel_shape_empty(self):
        out = companion.recommend_counsel("", db_path=self.db)
        self.assertEqual(out, {"ok": False, "error": "empty prompt"})

    def test_recommend_counsel_shape(self):
        out = companion.recommend_counsel("explain this python code to me", db_path=self.db)
        self.assertTrue(out["ok"])
        self.assertIn(out["tone"], ("focused", "helpful", "alert", "thinking"))
        self.assertIsInstance(out["advice"], str)
        self.assertGreater(len(out["advice"]), 0)
        self.assertIsInstance(out["actions"], list)
        self.assertLessEqual(len(out["actions"]), 3)
        self.assertGreaterEqual(out["confidence"], 0.0)
        self.assertLessEqual(out["confidence"], 1.0)
        self.assertEqual(out["source"], "companion")

    def test_recommend_counsel_urgent_tone(self):
        out = companion.recommend_counsel("fix this broken error asap", db_path=self.db)
        self.assertTrue(out["ok"])
        self.assertEqual(out["tone"], "alert")

    def test_recommend_counsel_learned_confidence(self):
        # Teach the companion a topic-model preference first.
        companion.learn_from_message("write a python function", model="auto/coding", via="chat", db_path=self.db)
        out = companion.recommend_counsel("refactor this python code", db_path=self.db)
        self.assertTrue(out["ok"])
        self.assertGreaterEqual(out["confidence"], 0.75)

    def test_orb_state_shape(self):
        out = companion.orb_state(db_path=self.db)
        self.assertTrue(out["ok"])
        self.assertIn(out["mood"], ("alert", "thinking", "idle"))
        self.assertIsInstance(out["pulse"], float)
        self.assertGreaterEqual(out["pulse"], 0.0)
        self.assertLessEqual(out["pulse"], 1.0)
        self.assertIsInstance(out["color"], str)
        self.assertGreater(len(out["color"]), 0)
        self.assertGreaterEqual(out["intensity"], 0.0)
        self.assertLessEqual(out["intensity"], 1.0)
        self.assertIn("last_event", out)

    def test_orb_state_alert_on_error_event(self):
        companion.learn_event("error", "something blew up", db_path=self.db)
        out = companion.orb_state(db_path=self.db)
        self.assertTrue(out["ok"])
        self.assertEqual(out["mood"], "alert")
        self.assertGreaterEqual(out["intensity"], 0.8)

    def test_avatar_overlay_contract_matches_orb_state(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js = open(os.path.join(root, "avatar.js"), encoding="utf-8").read()
        self.assertIn("/api/companion/state", js)
        for field in ("mood", "color", "pulse", "intensity"):
            self.assertIn("o." + field, js)
        for mood in ("idle", "thinking", "alert"):
            self.assertIn(mood + ":", js)
        self.assertIn("AvatarOverlay.mount", js)
        self.assertIn("d.orb || d", js)
        voice_js = open(os.path.join(root, "voice.js"), encoding="utf-8").read()
        self.assertIn("AvatarOverlay.mount", voice_js)
        self.assertIn("setMood", voice_js)


if __name__ == "__main__":
    unittest.main()
