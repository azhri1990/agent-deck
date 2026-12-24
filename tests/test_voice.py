"""Tests for the voice companion pipeline (VAD -> STT -> LLM -> TTS).

Engine detection/exec is always faked here: unit tests never speak, synthesize
or transcribe for real.
"""

import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import voice


def _completed(stdout="", returncode=0):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr="")


class VoicePipelineTest(unittest.TestCase):
    def test_vad_detects_speech(self):
        self.assertTrue(voice.vad("hello deck")["speech"])
        self.assertFalse(voice.vad("   ")["speech"])
        self.assertFalse(voice.vad("[silence]")["speech"])
        self.assertFalse(voice.vad("")["speech"])

    def test_vad_audio_by_size(self):
        with tempfile.NamedTemporaryFile(suffix=".wav") as tf:
            tf.write(b"\0" * 5000)
            tf.flush()
            self.assertTrue(voice.vad({"audio": tf.name})["speech"])
        with tempfile.NamedTemporaryFile(suffix=".wav") as tf:
            tf.write(b"\0" * 10)
            tf.flush()
            self.assertFalse(voice.vad({"audio": tf.name})["speech"])
        self.assertFalse(voice.vad({"audio": "/nonexistent.wav"})["speech"])

    def test_run_turn_full_pipeline(self):
        seen = []

        def fake_llm(text):
            seen.append(text)
            return "pong"

        out = voice.run_turn("ping", llm=fake_llm, tts_mode="none")
        self.assertTrue(out["ok"])
        self.assertEqual(out["transcript"], "ping")
        self.assertEqual(out["reply"], "pong")
        self.assertIsNone(out["audio"])
        self.assertEqual([s["stage"] for s in out["stages"]], ["vad", "stt", "llm", "tts"])
        self.assertEqual(out["stages"][1]["engine"], "passthrough")
        self.assertEqual(seen, ["ping"])

    def test_no_speech_short_circuits(self):
        out = voice.run_turn("[silence]", llm=lambda t: "x")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "no speech detected")
        self.assertEqual([s["stage"] for s in out["stages"]], ["vad"])

    def test_no_llm_stage(self):
        out = voice.run_turn("hi", tts_mode="none")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "no llm stage configured")
        self.assertEqual(out["transcript"], "hi")

    def test_llm_failure_is_a_result_not_a_crash(self):
        def boom(text):
            raise RuntimeError("model down")

        out = voice.run_turn("hi", llm=boom)
        self.assertFalse(out["ok"])
        self.assertIn("model down", out["error"])

    def test_empty_reply_is_not_ok(self):
        out = voice.run_turn("hi", llm=lambda t: "   ", tts_mode="none")
        self.assertFalse(out["ok"])

    def test_status_lists_all_stages(self):
        st = voice.status()
        self.assertTrue(st["ok"])
        self.assertEqual([s["name"] for s in st["stages"]], list(voice.STAGES))

    def test_wake_word_detection(self):
        out = voice.wake_word("Hey Deck, open the terminal")
        self.assertTrue(out["woke"])
        self.assertEqual(out["phrase"], "hey deck")
        self.assertEqual(out["command"], "open the terminal")
        mid = voice.wake_word("please ask jarvis to summarize")
        self.assertEqual(mid["phrase"], "jarvis")
        self.assertEqual(mid["command"], "to summarize")
        self.assertEqual(voice.wake_word("nothing here"), {"woke": False, "phrase": None, "command": ""})
        custom = voice.wake_word("ok computer do it", phrases=["ok computer"])
        self.assertEqual(custom["command"], "do it")


class VoiceEngineTest(unittest.TestCase):
    """STT/TTS adapters with faked binaries - no process is ever spawned."""

    def test_stt_audio_uses_whisper(self):
        calls = []

        def fake_run(cmd, timeout=120):
            calls.append(cmd)
            return _completed(stdout="  hello  from  whisper \n")

        with unittest.mock.patch.object(voice, "_which", side_effect=lambda n: "/bin/" + n if n == "whisper-cli" else None), \
             unittest.mock.patch.object(voice, "whisper_model", return_value="/models/ggml-base.en.bin"), \
             unittest.mock.patch.object(voice, "_run", side_effect=fake_run):
            out = voice.stt({"audio": "/tmp/x.wav"})
        self.assertEqual(out["text"], "hello from whisper")
        self.assertEqual(out["engine"], "whisper.cpp:ggml-base.en.bin")
        self.assertEqual(calls[0][0], "/bin/whisper-cli")
        self.assertIn("-m", calls[0])
        self.assertIn("/tmp/x.wav", calls[0])

    def test_stt_audio_without_whisper_is_unavailable(self):
        with unittest.mock.patch.object(voice, "_which", return_value=None):
            out = voice.stt({"audio": "/tmp/x.wav"})
        self.assertEqual(out["engine"], "unavailable")
        self.assertIn("whisper", out["error"])

    def test_stt_text_passthrough(self):
        self.assertEqual(voice.stt("plain text"), {"text": "plain text", "engine": "passthrough"})

    def test_tts_synth_writes_wav(self):
        calls = []

        def fake_run(cmd, timeout=120):
            calls.append(cmd)
            with open(cmd[2], "wb") as fh:  # cmd = [espeak-ng, -w, out, text]
                fh.write(b"RIFF")
            return _completed()

        with unittest.mock.patch.object(voice, "_which", side_effect=lambda n: "/bin/" + n if n == "espeak-ng" else None), \
             unittest.mock.patch.object(voice, "_run", side_effect=fake_run):
            out = voice.tts("hello", mode="synth")
        try:
            self.assertEqual(out["engine"], "espeak-ng")
            self.assertTrue(out["audio"].endswith(".wav"))
            self.assertTrue(os.path.isfile(out["audio"]))
            self.assertEqual(calls[0][0], "/bin/espeak-ng")
            self.assertEqual(calls[0][-1], "hello")
        finally:
            if out.get("audio") and os.path.exists(out["audio"]):
                os.unlink(out["audio"])

    def test_tts_speak_mode_uses_termux(self):
        calls = []

        def fake_run(cmd, timeout=120):
            calls.append(cmd)
            return _completed()

        with unittest.mock.patch.object(voice, "_which", side_effect=lambda n: "/bin/" + n if n == "termux-tts-speak" else None), \
             unittest.mock.patch.object(voice, "_run", side_effect=fake_run):
            out = voice.tts("hi there", mode="speak")
        self.assertEqual(out["engine"], "termux-tts-speak")
        self.assertTrue(out["spoken"])
        self.assertEqual(calls, [["/bin/termux-tts-speak", "hi there"]])

    def test_tts_stub_without_engines(self):
        with unittest.mock.patch.object(voice, "_which", return_value=None):
            out = voice.tts("hi", mode="synth")
        self.assertEqual(out["engine"], "stub")
        self.assertIsNone(out["audio"])

    def test_tts_none_mode_is_off(self):
        out = voice.tts("hi", mode="none")
        self.assertEqual(out["engine"], "off")
        self.assertIsNone(out["audio"])


if __name__ == "__main__":
    unittest.main()
