#!/usr/bin/env python3
"""Voice companion pipeline: VAD -> STT -> LLM -> TTS (pipecat shape).

Real engines when present, stubs otherwise - the stage interface never
changes:
  - STT: whisper.cpp (whisper-cli/whisper + a ggml model) for audio input;
         text input passes through.
  - TTS: termux-tts-speak (speak mode) or espeak-ng/espeak (synth mode,
         writes a WAV); text-only stub when neither exists.
  - VAD: text heuristic for text, file-size heuristic for audio.
The LLM stage is injected by the caller (the server passes its OmniRoute
chat).

Stdlib only.
"""
import os
import shutil
import subprocess
import tempfile
import time

STAGES = ("vad", "stt", "llm", "tts")

SILENCE_MARKERS = {"[silence]", "[blank_audio]", "[noise]", ""}
MIN_AUDIO_BYTES = 2000  # shorter than this is an empty/near-empty recording
WHISPER_MODEL_DIRS = (
    os.path.expanduser("~/.local/share/whispercpp"),
    os.path.expanduser("~/.cache/whisper.cpp"),
    os.path.expanduser("~/models"),
)
WHISPER_MODELS = ("ggml-base.en.bin", "ggml-tiny.en.bin", "ggml-base.bin", "ggml-tiny.bin")


def _which(name):
    return shutil.which(name)


def _run(cmd, timeout=120):
    """Run a local engine command (tests inject a fake)."""
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)


def whisper_bin():
    return _which("whisper-cli") or _which("whisper")


def whisper_model():
    env = os.environ.get("WHISPER_MODEL")
    if env and os.path.isfile(env):
        return env
    for d in WHISPER_MODEL_DIRS:
        for m in WHISPER_MODELS:
            p = os.path.join(d, m)
            if os.path.isfile(p):
                return p
    return None


def tts_bin():
    return _which("termux-tts-speak") or _which("espeak-ng") or _which("espeak") or _which("piper")


# ----------------------------------------------------------------- stages ---

def vad(payload):
    """Is there something worth processing? Text or {"audio": path}."""
    if isinstance(payload, dict) and payload.get("audio"):
        path = payload["audio"]
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        return {"speech": size >= MIN_AUDIO_BYTES, "kind": "audio", "audio": path,
                "bytes": size, "text": ""}
    t = str(payload or "").strip()
    return {"speech": t.lower() not in SILENCE_MARKERS, "kind": "text", "text": t}


def stt(payload):
    """Audio -> text via whisper.cpp when installed; text passes through."""
    if isinstance(payload, dict) and payload.get("audio"):
        wb, wm = whisper_bin(), whisper_model()
        if not wb or not wm:
            return {"text": "", "engine": "unavailable",
                    "error": "whisper.cpp (whisper-cli + ggml model) not found"}
        try:
            r = _run([wb, "-m", wm, "-f", payload["audio"], "-nt", "-np"])
            text = " ".join((r.stdout or "").split())
            return {"text": text, "engine": f"whisper.cpp:{os.path.basename(wm)}"}
        except Exception as exc:  # noqa: BLE001
            return {"text": "", "engine": "error", "error": str(exc)[:160]}
    return {"text": str(payload or ""), "engine": "passthrough"}


def tts(reply, mode="synth"):
    """Text -> speech. mode: speak (termux-tts-speak), synth (wav file), none."""
    reply = reply or ""
    if mode == "none" or not reply.strip():
        return {"text": reply, "audio": None, "engine": "off"}
    speak = _which("termux-tts-speak")
    if mode == "speak" and speak:
        try:
            _run([speak, reply])
            return {"text": reply, "audio": None, "engine": "termux-tts-speak", "spoken": True}
        except Exception as exc:  # noqa: BLE001
            return {"text": reply, "audio": None, "engine": "error", "error": str(exc)[:160]}
    synth = _which("espeak-ng") or _which("espeak")
    if synth:
        out = os.path.join(tempfile.gettempdir(), f"deck-tts-{int(time.time() * 1000)}.wav")
        try:
            _run([synth, "-w", out, reply])
            if os.path.isfile(out):
                return {"text": reply, "audio": out, "engine": os.path.basename(synth)}
        except Exception as exc:  # noqa: BLE001
            return {"text": reply, "audio": None, "engine": "error", "error": str(exc)[:160]}
    return {"text": reply, "audio": None, "engine": "stub"}


# --------------------------------------------------------------- pipeline ---

def run_turn(utterance, llm=None, max_chars=2000, tts_mode="synth"):
    """Run one conversational turn through VAD -> STT -> LLM -> TTS.

    ``utterance`` is text or {"audio": wav_path}; ``llm`` is text->text.
    Returns transcript, reply, optional audio path and a per-stage log.
    Never raises.
    """
    log = []

    def step(name, fn, *args, **kw):
        t0 = time.time()
        out = fn(*args, **kw)
        log.append({"stage": name, "ms": int((time.time() - t0) * 1000)})
        return out

    try:
        v = step("vad", vad, utterance)
        log[-1]["speech"] = v["speech"]
        if not v["speech"]:
            return {"ok": False, "error": "no speech detected", "stages": log}
        s = step("stt", stt, utterance if v["kind"] == "audio" else v["text"])
        log[-1]["engine"] = s["engine"]
        if s.get("error"):
            return {"ok": False, "error": s["error"], "stages": log}
        if not (s["text"] or "").strip():
            return {"ok": False, "error": "empty transcript", "stages": log}
        if llm is None:
            return {"ok": False, "error": "no llm stage configured",
                    "transcript": s["text"], "stages": log}
        reply = llm(s["text"][:max_chars]) or ""
        log.append({"stage": "llm", "ms": 0, "chars": len(reply)})
        t = step("tts", tts, reply, tts_mode)
        log[-1]["engine"] = t["engine"]
        return {"ok": bool(reply.strip()), "transcript": s["text"], "reply": t["text"],
                "audio": t["audio"], "stages": log}
    except Exception as exc:  # noqa: BLE001 - the pipeline must never break the caller
        return {"ok": False, "error": str(exc)[:160], "stages": log}


WAKE_PHRASES = ("hey deck", "hey agent", "agent deck", "jarvis")


def wake_word(transcript, phrases=None):
    """Detect a wake phrase in a transcript and return the command after it.

    This is the detection half of wake-word support; continuous listening
    needs a background audio service and is not part of this slice.
    """
    phrases = tuple(p for p in (phrases or WAKE_PHRASES) if p)
    text = " ".join(str(transcript or "").lower().split())
    best = None
    for p in phrases:
        i = text.find(p)
        if i != -1 and (best is None or i < best[0]):
            best = (i, p)
    if best is None:
        return {"woke": False, "phrase": None, "command": ""}
    i, p = best
    command = text[i + len(p):].strip(" ,.:;!?")
    return {"woke": True, "phrase": p, "command": command}


def status():
    """Which engine backs each stage right now."""
    wb, wm = whisper_bin(), whisper_model()
    stt_backend = f"whisper.cpp ({os.path.basename(wm)})" if wb and wm else "stub (install whisper-cli + a ggml model)"
    tb = tts_bin()
    if tb:
        tts_backend = ("termux-tts-speak (speak) + " + os.path.basename(tb)) if tb == "termux-tts-speak" else os.path.basename(tb)
    else:
        tts_backend = "stub"
    return {"ok": True, "stages": [
        {"name": "vad", "backend": "text/file-size heuristic"},
        {"name": "stt", "backend": stt_backend},
        {"name": "llm", "backend": "omniroute (injected by server)"},
        {"name": "tts", "backend": tts_backend},
    ], "note": "stages degrade to stubs when a local engine is missing"}
