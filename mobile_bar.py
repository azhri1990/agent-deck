"""8-action mobile command bar merged from the cross-genre rebuild (MINING-LOG.md v4.447).

The mined game bar (Hitman/Manhunt, Watch Dogs, Punisher, Sleeping Dogs/Yakuza,
Tomb Raider/Uncharted, Need for Speed, Matrix/Max Payne, Sifu) is rewired onto
Agent Deck's own subsystems: companion, self-heal, mining registry, sync journal,
voice focus and traces. Pure helpers are exported for unit tests; side effects are
injected so the core never touches SQLite, the network or the filesystem.

Action timing uses accumulated sim time via tick(dt), never wall clock.
"""
import time

ACTIONS = {
    "takedown": {"label": "🎯 Takedown", "genre": "Hitman/Manhunt", "cooldown": 2,
                 "score": 150, "deck": "quiet companion alert triage"},
    "hack": {"label": "📡 Hack", "genre": "Watch Dogs", "cooldown": 5,
             "score": 120, "deck": "read-only self-heal diagnostics"},
    "interrogate": {"label": "❓ Interrogate", "genre": "Punisher", "cooldown": 3,
                    "score": 80, "deck": "companion counsel / advice"},
    "strike": {"label": "👊 Strike", "genre": "Sleeping Dogs/Yakuza", "cooldown": 0.35,
               "score": 40, "deck": "quick companion nudge + combo chain"},
    "salvage": {"label": "💎 Salvage", "genre": "Tomb Raider/Uncharted", "cooldown": 1,
                "score": 0, "deck": "mine a distinct artifact from the registry"},
    "bankDrift": {"label": "💨 Bank Drift", "genre": "Need for Speed", "cooldown": 1,
                  "score": 0, "deck": "bank the current sync journal head"},
    "bulletTime": {"label": "⏱ Focus", "genre": "Matrix/Max Payne", "cooldown": 0.5,
                   "score": 0, "deck": "focus mode (drains focus, slows noise)"},
    "recover": {"label": "🧘 Recover", "genre": "Sifu", "cooldown": 8,
                "score": 0, "deck": "self-check and restore focus/structure"},
}
TOUCH_ACTIONS = tuple(ACTIONS)

FOCUS_MAX = 100
FOCUS_DRAIN = 25       # per sim second while in focus mode
FOCUS_REGEN = 8        # per sim second out of focus mode
FOCUS_START_COST = 20
STRUCTURE_MAX = 100
STRUCTURE_REGEN = 4    # per sim second after the calm window
STRUCTURE_CALM = 3
COMBO_WINDOW = 2.5
SALVAGE_TIERS = (25, 60, 120, 250)


def sight_factor(ctx=None):
    """Stealth visibility multiplier: dusk/night or disguise lowers detection."""
    ctx = ctx or {}
    f = 1.0
    if str(ctx.get("time") or "").lower() in ("night", "dusk"):
        f *= 0.6
    if ctx.get("disguised"):
        f *= 0.5
    return max(0.15, min(1.0, f))


def heat_for(action_id, ctx=None):
    """Wanted heat for an action (in Agent Deck: companion alert pressure)."""
    ctx = ctx or {}
    if action_id == "takedown":
        return 0 if int(ctx.get("witnesses") or 0) == 0 else int(12 * sight_factor(ctx))
    if action_id in ("hack", "interrogate"):
        base = 8 if action_id == "hack" else 6
        return int(base * (1.5 if ctx.get("traced") else 1.0))
    if action_id == "strike":
        return 4 + 2 * min(int(ctx.get("combo") or 0), 4)
    return 0


def strike_multiplier(chain):
    """Combo multiplier for consecutive strikes."""
    return round(1.0 + 0.25 * min(max(int(chain or 0), 0), 5), 2)


def score_for(action_id, ctx=None):
    """Points for an action; salvage/bankDrift score comes from their own state."""
    ctx = ctx or {}
    defn = ACTIONS.get(action_id)
    if not defn:
        return 0
    if action_id == "strike":
        return int(defn["score"] * strike_multiplier(ctx.get("combo")))
    if action_id == "takedown" and not int(ctx.get("witnesses") or 0):
        return defn["score"] + 50  # silent bonus
    return defn["score"]


def focus_step(focus, bullet_time, dt):
    """Sim-time focus drain/regen, clamped to [0, FOCUS_MAX]."""
    delta = (-FOCUS_DRAIN if bullet_time else FOCUS_REGEN) * max(0.0, float(dt))
    return round(max(0.0, min(FOCUS_MAX, float(focus) + delta)), 2)


def structure_step(structure, dt, seconds_since_hit):
    """Sifu-style structure regen only after the calm window has passed."""
    if float(seconds_since_hit) < STRUCTURE_CALM:
        return round(max(0.0, min(STRUCTURE_MAX, float(structure))), 2)
    return round(min(STRUCTURE_MAX, float(structure) + STRUCTURE_REGEN * max(0.0, float(dt))), 2)


def structure_hit(structure, damage):
    """Apply incoming damage to structure."""
    return round(max(0.0, min(STRUCTURE_MAX, float(structure) - max(0.0, float(damage)))), 2)


def salvage_value(x, z, already_collected=None):
    """Deterministic salvage payout from a map cell, zero if already collected."""
    key = "%s:%s" % (int(x), int(z))
    if already_collected and key in already_collected:
        return 0
    h = sum((i + 1) * ord(c) for i, c in enumerate(key))
    return SALVAGE_TIERS[h % len(SALVAGE_TIERS)]


class MobileBar:
    """Stateful 8-action bar driven by sim time and injected effects."""

    def __init__(self, effects=None):
        self.effects = effects or {}
        self.sim_now = 0.0
        self.focus = float(FOCUS_MAX)
        self.structure = float(STRUCTURE_MAX)
        self.bullet_time = False
        self.combo = 0
        self.last_hit = -999.0
        self.ready_at = {}
        self.total_points = 0
        self.total_heat = 0
        self.counts = {a: 0 for a in TOUCH_ACTIONS}
        self.collected = set()
        self.history = []

    def tick(self, dt=0.0):
        step = max(0.0, min(1.0, float(dt or 0.0)))
        self.sim_now += step
        self.focus = focus_step(self.focus, self.bullet_time, step)
        self.structure = structure_step(self.structure, step, self.sim_now - self.last_hit)
        if self.combo and self.sim_now - self.last_hit > COMBO_WINDOW:
            self.combo = 0
        return self.status()

    def _cooling(self, action_id):
        return self.sim_now < self.ready_at.get(action_id, 0.0)

    def perform(self, action_id, ctx=None):
        defn = ACTIONS.get(str(action_id or ""))
        if not defn:
            return {"ok": False, "error": "unknown-action"}
        if self._cooling(action_id):
            return {"ok": False, "error": "cooldown",
                    "remaining": round(self.ready_at[action_id] - self.sim_now, 2)}
        ctx = dict(ctx or {})
        if action_id == "bulletTime":
            if not self.bullet_time and self.focus < FOCUS_START_COST:
                return {"ok": False, "error": "focus-too-low", "need": FOCUS_START_COST}
            self.bullet_time = not self.bullet_time
        elif action_id == "recover":
            self.bullet_time = False
            self.focus = float(FOCUS_MAX)
            self.structure = float(STRUCTURE_MAX)
            self.combo = 0
        elif action_id == "strike":
            self.combo += 1
            self.last_hit = self.sim_now
            self.structure = structure_hit(self.structure, 4)
        elif action_id == "takedown":
            self.structure = structure_hit(self.structure, 6)

        points = score_for(action_id, {**ctx, "combo": self.combo})
        if action_id in ("salvage", "bankDrift"):
            fn = self.effects.get(action_id)
            if fn:
                try:
                    res = fn(ctx) or {}
                    if isinstance(res, dict):
                        points = int(res.get("points") or 0)
                        if action_id == "salvage" and res.get("cell"):
                            self.collected.add(str(res["cell"]))
                except Exception as exc:  # noqa: BLE001 - effects never break the bar
                    res = {"error": str(exc)[:120]}
            else:
                x, z = int(ctx.get("x") or 0), int(ctx.get("z") or 0)
                points = salvage_value(x, z, self.collected)
                self.collected.add("%s:%s" % (x, z))
                res = {"cell": "%s:%s" % (x, z)}

        effect = None
        if action_id not in ("salvage", "bankDrift"):
            fn = self.effects.get(action_id)
            if fn:
                try:
                    effect = fn(ctx)
                except Exception as exc:  # noqa: BLE001
                    effect = {"error": str(exc)[:120]}

        heat = heat_for(action_id, {**ctx, "combo": self.combo})
        self.total_heat += heat
        self.total_points += points
        self.counts[action_id] += 1
        self.ready_at[action_id] = self.sim_now + defn["cooldown"]
        out = {"ok": True, "action": action_id, "label": defn["label"],
               "genre": defn["genre"], "points": points, "heat": heat,
               "focus": self.focus, "structure": self.structure,
               "combo": self.combo, "bullet_time": self.bullet_time}
        if effect:
            out["effect"] = effect
        if action_id in ("salvage", "bankDrift") and res:
            # injected effect result (or the local deterministic fallback)
            out["effect"] = res
        if action_id == "salvage":
            out["salvage"] = res
        self.history.append({"action": action_id, "points": points,
                             "heat": heat, "at": round(self.sim_now, 2)})
        self.history = self.history[-30:]
        return out

    def status(self):
        return {"ok": True, "actions": [
            {"id": a, "label": ACTIONS[a]["label"], "genre": ACTIONS[a]["genre"],
             "deck": ACTIONS[a]["deck"], "cooldown": ACTIONS[a]["cooldown"],
             "ready": not self._cooling(a),
             "remaining": round(max(0.0, self.ready_at.get(a, 0.0) - self.sim_now), 2)}
            for a in TOUCH_ACTIONS],
            "focus": self.focus, "structure": self.structure,
            "bullet_time": self.bullet_time, "combo": self.combo,
            "total_points": self.total_points, "total_heat": self.total_heat,
            "counts": dict(self.counts), "history": self.history[-8:]}
