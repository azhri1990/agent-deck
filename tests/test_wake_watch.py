import os
import tempfile
import unittest
from unittest import mock

import voice
import wake_watch as ww
import server


class WakeWatchTest(unittest.TestCase):
    def test_phrases_mirror_voice_module(self):
        self.assertEqual(ww.DEFAULT_PHRASES, voice.WAKE_PHRASES)

    def test_detect_matches_one_shot_wake_word(self):
        for text in ("hey deck, open the map", "hello there", "Jarvis STATUS please"):
            det = ww.detect(text)
            one = voice.wake_word(text)
            self.assertEqual(det["woke"], one["woke"])
            self.assertEqual(det["phrase"], one["phrase"])
            self.assertEqual(det["command"], one["command"])

    def test_not_listening_never_triggers(self):
        w = ww.WakeWatcher()
        out = w.feed("hey deck status")
        self.assertEqual(out["reason"], "not-listening")
        self.assertFalse(out["triggered"])
        self.assertEqual(w.triggers, 0)

    def test_wake_cooldown_and_armed_capture(self):
        calls = []
        w = ww.WakeWatcher(effects={
            "on_wake": lambda ctx: (calls.append(("wake", ctx["command"])), {"mood": "alert"})[1],
            "on_command": lambda ctx: (calls.append(("cmd", ctx["command"])), {"captured": True})[1],
        })
        w.start()
        out = w.feed("hey deck, what time is it")
        self.assertTrue(out["triggered"])
        self.assertEqual(out["command"], "what time is it")
        self.assertEqual(out["effect"], {"mood": "alert"})
        self.assertTrue(w.status()["armed"])
        # immediate repeat is debounced by the cooldown
        again = w.feed("hey deck status")
        self.assertEqual(again["reason"], "cooldown")
        self.assertGreater(again["remaining"], 0)
        self.assertEqual(w.suppressed, 1)
        # follow-up inside the command window is captured, then disarms
        cap = w.feed("actually just the date")
        self.assertTrue(cap["captured"])
        self.assertEqual(w.last_command, "actually just the date")
        self.assertFalse(w.status()["armed"])
        self.assertEqual(calls, [("wake", "what time is it"),
                                 ("cmd", "actually just the date")])

    def test_cooldown_expires_on_sim_time_and_tick_clamps(self):
        w = ww.WakeWatcher()
        w.start()
        self.assertTrue(w.feed("agent deck ping")["triggered"])
        w.tick(99)  # clamped to 1s per step, like every deck timer
        self.assertEqual(w.sim_now, 1.0)
        self.assertFalse(w.feed("agent deck ping")["triggered"])
        for _ in range(3):
            w.tick(1)
        self.assertTrue(w.feed("agent deck ping")["triggered"])
        self.assertEqual(w.triggers, 2)

    def test_armed_window_expires(self):
        w = ww.WakeWatcher()
        w.start()
        w.feed("jarvis")
        for _ in range(9):  # past the 8s command window
            w.tick(1)
        self.assertFalse(w.status()["armed"])
        out = w.feed("some random speech")
        self.assertEqual(out["reason"], "no-wake")
        self.assertFalse(out["captured"])

    def test_effect_failure_isolated_and_stop_disarms(self):
        def boom(ctx):
            raise RuntimeError("effect down")

        w = ww.WakeWatcher(effects={"on_wake": boom})
        w.start()
        out = w.feed("hey agent lights")
        self.assertTrue(out["triggered"])
        self.assertIn("error", out["effect"])
        self.assertFalse(w.history[-1]["effect_ok"])
        w.stop()
        self.assertFalse(w.status()["armed"])
        self.assertEqual(w.feed("hey agent lights")["reason"], "not-listening")

    def _fresh_server_watcher(self):
        old = server._WAKE_WATCH
        server._WAKE_WATCH = None
        server.wake_watch_action({"action": "start"})
        return old

    def test_feed_audio_text_triggers_watcher(self):
        old = self._fresh_server_watcher()
        try:
            out = server.wake_watch_feed_audio({"text": "hey deck via text"})
            self.assertTrue(out["triggered"])
            self.assertEqual(out["source"], "text")
            self.assertEqual(out["engine"], "text")
            self.assertEqual(out["command"], "via text")
        finally:
            server._WAKE_WATCH = old

    def test_feed_audio_bad_b64_is_decode_error_without_trigger(self):
        old = self._fresh_server_watcher()
        try:
            out = server.wake_watch_feed_audio({"audio_b64": "!!!not-base64!!!"})
            self.assertFalse(out["ok"])
            self.assertIn("decode", out["error"])
            self.assertEqual(server.wake_watch().triggers, 0)
        finally:
            server._WAKE_WATCH = old

    def test_feed_audio_short_recording_is_no_speech(self):
        old = self._fresh_server_watcher()
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as fh:
                fh.write(b"x" * 10)
                path = fh.name
            try:
                out = server.wake_watch_feed_audio({"audio": path})
            finally:
                os.unlink(path)
            self.assertFalse(out["ok"])
            self.assertEqual(out["error"], "no speech detected")
            self.assertEqual(server.wake_watch().triggers, 0)
        finally:
            server._WAKE_WATCH = old

    def test_feed_audio_transcribes_then_triggers(self):
        old = self._fresh_server_watcher()
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as fh:
                fh.write(b"x" * 3000)
                path = fh.name
            try:
                with mock.patch("voice.stt", return_value={
                        "text": "hey deck from the mic", "engine": "fake-whisper"}):
                    out = server.wake_watch_feed_audio({"audio": path})
            finally:
                os.unlink(path)
            self.assertTrue(out["triggered"])
            self.assertEqual(out["command"], "from the mic")
            self.assertEqual(out["engine"], "fake-whisper")
            self.assertEqual(out["source"], "audio")
        finally:
            server._WAKE_WATCH = old

    def test_server_wake_watch_wires_real_effects(self):
        old = server._WAKE_WATCH
        server._WAKE_WATCH = None
        try:
            started = server.wake_watch_action({"action": "start"})
            self.assertTrue(started["status"]["listening"])
            out = server.wake_watch_action(
                {"action": "feed", "transcript": "hey deck deck status", "dt": 0.1})
            self.assertTrue(out["triggered"])
            self.assertIn("mood", out["effect"])
            bad = server.wake_watch_action({"action": "explode"})
            self.assertEqual(bad["error"], "unknown-action")
        finally:
            server._WAKE_WATCH = old


if __name__ == "__main__":
    unittest.main()
