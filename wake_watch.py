"""Continuous wake-word watcher: the stateful half of wake-word support.

``voice.wake_word`` is pure one-shot detection over a transcript. This module
adds the listening state machine a background audio service would drive:
start/stop, a cooldown debounce so repeated detections of the same utterance
do not retrigger, and an "armed" command window right after a wake so the
next transcript is captured as the command.

All timers run on accumulated sim time (``tick`` clamped to 1s per step,
mirroring MobileBar), never the wall clock. Effects are injected callables
so the watcher stays testable headlessly; the server wires ``on_wake`` /
``on_command`` onto the companion.
"""

# Mirrors voice.WAKE_PHRASES; a unit test pins the two together.
DEFAULT_PHRASES = ("hey deck", "hey agent", "agent deck", "jarvis")
COOLDOWN_S = 3.0
COMMAND_WINDOW_S = 8.0
HISTORY_MAX = 50
TICK_CLAMP_S = 1.0


def normalize(text):
    return " ".join(str(text or "").lower().split())


def detect(transcript, phrases=None):
    """Find the earliest wake phrase; return the command text after it."""
    phrases = tuple(p for p in (phrases or DEFAULT_PHRASES) if p)
    text = normalize(transcript)
    best = None
    for p in phrases:
        i = text.find(p)
        if i != -1 and (best is None or i < best[0]):
            best = (i, p)
    if best is None:
        return {"woke": False, "phrase": None, "command": "", "index": -1}
    i, p = best
    return {"woke": True, "phrase": p,
            "command": text[i + len(p):].strip(" ,.:;!?"), "index": i}


class WakeWatcher:
    """Listening state machine fed transcript chunks by an audio frontend."""

    def __init__(self, phrases=None, cooldown=COOLDOWN_S,
                 command_window=COMMAND_WINDOW_S, effects=None):
        self.phrases = tuple(phrases or DEFAULT_PHRASES)
        self.cooldown = float(cooldown)
        self.command_window = float(command_window)
        self.effects = dict(effects or {})
        self.listening = False
        self.sim_now = 0.0
        self.triggers = 0
        self.suppressed = 0
        self.captures = 0
        self.last_trigger_at = None
        self.last_command = ""
        self._armed_until = None
        self.history = []

    # -- sim time -----------------------------------------------------------
    def tick(self, dt):
        try:
            step = float(dt or 0)
        except (TypeError, ValueError):
            step = 0.0
        step = max(0.0, min(step, TICK_CLAMP_S))
        self.sim_now += step
        return self.sim_now

    # -- lifecycle ----------------------------------------------------------
    def start(self):
        self.listening = True
        return self.status()

    def stop(self):
        self.listening = False
        self._armed_until = None
        return self.status()

    def reset(self):
        self.triggers = 0
        self.suppressed = 0
        self.captures = 0
        self.last_trigger_at = None
        self.last_command = ""
        self._armed_until = None
        self.history = []
        return self.status()

    # -- helpers ------------------------------------------------------------
    def _armed(self):
        return self._armed_until is not None and self.sim_now <= self._armed_until

    def _run_effect(self, name, ctx):
        fn = self.effects.get(name)
        if not callable(fn):
            return None
        try:
            return fn(ctx)
        except Exception as exc:  # noqa: BLE001 - an effect must never break the watcher
            return {"error": str(exc)[:120]}

    def _record(self, entry):
        self.history.append(entry)
        if len(self.history) > HISTORY_MAX:
            self.history = self.history[-HISTORY_MAX:]

    # -- main entry point ---------------------------------------------------
    def feed(self, transcript, dt=None):
        if dt is not None:
            self.tick(dt)
        text = normalize(transcript)
        out = {"ok": True, "transcript": text, "woke": False,
               "triggered": False, "captured": False, "reason": "no-wake"}
        if not self.listening:
            out["reason"] = "not-listening"
            out["status"] = self.status()
            return out
        det = detect(text, self.phrases)
        if det["woke"]:
            out["woke"] = True
            out["phrase"] = det["phrase"]
            out["command"] = det["command"]
            if (self.last_trigger_at is not None
                    and self.sim_now - self.last_trigger_at < self.cooldown):
                self.suppressed += 1
                out["reason"] = "cooldown"
                out["remaining"] = round(
                    self.cooldown - (self.sim_now - self.last_trigger_at), 3)
                out["status"] = self.status()
                return out
            self.triggers += 1
            self.last_trigger_at = self.sim_now
            self.last_command = det["command"]
            self._armed_until = self.sim_now + self.command_window
            ctx = {"kind": "wake", "phrase": det["phrase"],
                   "command": det["command"], "transcript": text,
                   "at": round(self.sim_now, 3)}
            effect = self._run_effect("on_wake", ctx)
            out["triggered"] = True
            out["reason"] = "wake"
            if effect is not None:
                out["effect"] = effect
            self._record(dict(ctx, effect_ok=not (isinstance(effect, dict)
                                                  and "error" in effect)))
            out["status"] = self.status()
            return out
        if self._armed() and text:
            # Follow-up utterance inside the command window: capture it.
            self.captures += 1
            self.last_command = text
            self._armed_until = None
            ctx = {"kind": "command", "phrase": None, "command": text,
                   "transcript": text, "at": round(self.sim_now, 3)}
            effect = self._run_effect("on_command", ctx)
            out["captured"] = True
            out["command"] = text
            out["reason"] = "command"
            if effect is not None:
                out["effect"] = effect
            self._record(dict(ctx, effect_ok=not (isinstance(effect, dict)
                                                  and "error" in effect)))
            out["status"] = self.status()
            return out
        out["status"] = self.status()
        return out

    def status(self):
        return {"ok": True, "listening": self.listening,
                "phrases": list(self.phrases),
                "cooldown_s": self.cooldown,
                "command_window_s": self.command_window,
                "sim_now": round(self.sim_now, 3),
                "triggers": self.triggers, "suppressed": self.suppressed,
                "captures": self.captures,
                "last_trigger_at": self.last_trigger_at,
                "last_command": self.last_command,
                "armed": self._armed(),
                "armed_remaining": (round(self._armed_until - self.sim_now, 3)
                                     if self._armed() else 0),
                "history": list(reversed(self.history[-20:]))}
