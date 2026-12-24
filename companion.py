#!/usr/bin/env python3
"""Agent Deck Companion - a JARVIS-style assistant that lives inside the app.

It learns the user's preferences from what actually happens in the app
(chat prompts, models used, files touched, tabs used, skills opened), keeps
that memory in SQLite, knows everything the app itself can do, and turns it
into recommendations / options / advice.

Stdlib only. Every function is defensive: the companion must never be able
to break a chat reply or a file operation.
"""
import json
import math
import os
import re
import sqlite3
import time

DEFAULT_DB = os.environ.get("DECK_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "deck.db"))

# ---------------------------------------------------------------- memory ----

SCHEMA = """
create table if not exists companion_prefs (
    key text primary key,
    value text,
    confidence real default 0.5,
    hits integer default 1,
    updated text default current_timestamp
);
create table if not exists companion_events (
    id integer primary key autoincrement,
    ts text default current_timestamp,
    kind text,
    detail text
);
create table if not exists companion_blocks (
    label text primary key,
    value text,
    updated text default current_timestamp
);
create table if not exists companion_memories (
    id integer primary key autoincrement,
    ts text default current_timestamp,
    session_id text,
    title text,
    detail text
);
"""

BLOCK_LABEL_RE = r"^[a-z0-9][a-z0-9_.-]{0,39}$"
BLOCK_MAX_CHARS = 4000


def _con(db_path=None):
    path = db_path or DEFAULT_DB
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path, timeout=5)
    con.executescript(SCHEMA)
    return con


def _safe(fn, default=None):
    """Run a memory op; never raise into the caller."""
    try:
        return fn()
    except Exception:  # noqa: BLE001 - memory must never break the app
        return default


# ------------------------------------------------------------- learning ----
# Topic keyword map: what a user talks about -> which capability it implies.
TOPIC_HINTS = {
    "code": ("code", "python", "javascript", "rust", "bug", "refactor", "test", "compile", "error", "function"),
    "image": ("image", "picture", "photo", "design", "logo", "draw", "vision", "screenshot"),
    "audio": ("audio", "voice", "speech", "music", "sound", "tts", "whisper"),
    "video": ("video", "animation", "clip", "film", "youtube"),
    "docs": ("doc", "pdf", "readme", "paper", "book", "summary", "text"),
    "terminal": ("shell", "terminal", "ssh", "mosh", "pty", "command", "bash", "termux"),
    "agent": ("agent", "mcp", "tool", "skill", "subagent", "opencode", "claude"),
    "files": ("file", "folder", "directory", "workspace", "save", "open"),
    "remote": ("remote", "server", "host", "vps", "scp", "deploy"),
}

MODEL_HINTS = {
    "code": ["coding", "coder"],
    "image": ["vision"],
    "agent": ["coding", "best"],
    "docs": ["best-chat", "reasoning"],
    "reasoning": ["reasoning", "best"],
}


def _bump(con, key, value=None, inc=0.1, cap=0.99):
    row = con.execute("select value, confidence, hits from companion_prefs where key=?", (key,)).fetchone()
    if row:
        old_val, conf, hits = row
        conf = min(cap, conf + inc)
        val = value if value is not None else old_val
        con.execute("update companion_prefs set value=?, confidence=?, hits=?, updated=current_timestamp where key=?",
                    (val, conf, hits + 1, key))
    else:
        con.execute("insert into companion_prefs(key, value, confidence) values(?,?,?)", (key, value or "", 0.6))


def _log(con, kind, detail):
    con.execute("insert into companion_events(kind, detail) values(?,?)", (kind, str(detail)[:500]))


# Letta-style memory blocks: named, editable memory sections the agent can
# rewrite through MCP, instead of only inferred prefs.

def block_list(db_path=None):
    """All memory blocks (label, value, updated, chars), ordered by label."""
    def op():
        con = _con(db_path)
        rows = con.execute("select label, value, updated from companion_blocks order by label").fetchall()
        con.close()
        return [{"label": r[0], "value": r[1] or "", "updated": r[2], "chars": len(r[1] or "")} for r in rows]
    return _safe(op, [])


def block_get(label, db_path=None):
    """One memory block by label, or None."""
    def op():
        con = _con(db_path)
        row = con.execute("select label, value, updated from companion_blocks where label=?",
                          (str(label or "").lower()[:40],)).fetchone()
        con.close()
        return {"label": row[0], "value": row[1] or "", "updated": row[2]} if row else None
    return _safe(op)


def block_set(label, value, db_path=None):
    """Insert or replace a memory block. Labels are slugs, values are capped."""
    label = str(label or "").strip().lower()
    if not re.fullmatch(BLOCK_LABEL_RE, label):
        return {"ok": False, "error": "label must be a slug (a-z, 0-9, dot, dash, underscore; max 40)"}
    value = str(value if value is not None else "")[:BLOCK_MAX_CHARS]

    def op():
        con = _con(db_path)
        con.execute("insert into companion_blocks(label, value, updated) values(?,?,current_timestamp) "
                    "on conflict(label) do update set value=excluded.value, updated=current_timestamp",
                    (label, value))
        con.execute("insert into companion_events(kind, detail) values(?,?)", ("block", f"{label} ({len(value)} chars)"))
        con.commit()
        con.close()
        return {"ok": True, "label": label, "chars": len(value)}
    return _safe(op, {"ok": False, "error": "could not save block"})


def block_delete(label, db_path=None):
    """Delete a memory block. Returns how many rows were removed."""
    def op():
        con = _con(db_path)
        n = con.execute("delete from companion_blocks where label=?", (str(label or "").lower()[:40],)).rowcount
        con.commit()
        con.close()
        return {"ok": True, "deleted": n}
    return _safe(op, {"ok": False, "error": "could not delete block"})


# Append-only session memories (claude-mem pattern): what happened in a
# session, searchable later by any connected agent.

MEMORY_MAX_CHARS = 2000


def memory_remember(session_id, title, detail="", db_path=None):
    """Store one session memory (append-only)."""
    title = str(title or "").strip()[:200]
    if not title:
        return {"ok": False, "error": "title required"}
    detail = str(detail or "")[:MEMORY_MAX_CHARS]
    session_id = str(session_id or "")[:120]

    def op():
        con = _con(db_path)
        cur = con.execute("insert into companion_memories(session_id, title, detail) values(?,?,?)",
                          (session_id, title, detail))
        con.commit()
        rid = cur.lastrowid
        con.close()
        return {"ok": True, "id": rid, "title": title}
    return _safe(op, {"ok": False, "error": "could not save memory"})


def memory_search(q="", limit=20, db_path=None):
    """Search session memories (LIKE over title/detail/session), newest first."""
    try:
        limit = max(1, min(int(limit), 100))
    except (TypeError, ValueError):
        limit = 20
    q = str(q or "").strip()

    def op():
        con = _con(db_path)
        if q:
            like = f"%{q}%"
            rows = con.execute(
                "select id, ts, session_id, title, detail from companion_memories "
                "where title like ? or detail like ? or session_id like ? "
                "order by id desc limit ?", (like, like, like, limit)).fetchall()
        else:
            rows = con.execute(
                "select id, ts, session_id, title, detail from companion_memories "
                "order by id desc limit ?", (limit,)).fetchall()
        con.close()
        return [{"id": r[0], "ts": r[1], "session_id": r[2], "title": r[3],
                 "detail": r[4] or ""} for r in rows]
    return _safe(op, [])


def learn_from_message(text, model="", via="", db_path=None):
    """Observe a chat message: topics, language, model preference."""
    text = (text or "").lower()
    if not text:
        return {}

    def op():
        con = _con(db_path)
        topics = [t for t, kws in TOPIC_HINTS.items() if any(k in text for k in kws)]
        for t in topics:
            _bump(con, "topic:" + t)
            if model:
                _bump(con, f"topic-model:{t}:{model}")   # which model worked for this topic
        if model:
            _bump(con, "model:" + model)
        if via:
            _bump(con, "via:" + via)
        if re.search(r"[\u4e00-\u9fff]", text):
            _bump(con, "lang:zh", "zh")
        elif re.search(r"[áéíóúñ¿¡]", text):
            _bump(con, "lang:es", "es")
        if len(text) > 400:
            _bump(con, "style:long-prompts")
        if "?" in text:
            _bump(con, "style:asks-questions")
        _log(con, "message", json.dumps({"topics": topics, "model": model, "via": via})[:500])
        con.commit()
        con.close()
        return {"topics": topics}
    return _safe(op, {})


def learn_event(kind, detail="", db_path=None):
    """Observe a non-chat interaction: tab, file, skill, error, pty, host..."""
    def op():
        con = _con(db_path)
        _bump(con, f"event:{kind}")
        if detail:
            _bump(con, f"{kind}:{str(detail)[:60]}")
        _log(con, kind, detail)
        con.commit()
        con.close()
        return {"ok": True}
    return _safe(op, {"ok": False})


def _decay(conf, updated_ts, now=None, half_life_days=30):
    """Preferences fade with age: confidence halves every ~30 days untouched."""
    try:
        ts = time.mktime(time.strptime(str(updated_ts), "%Y-%m-%d %H:%M:%S"))
    except (TypeError, ValueError):
        return conf
    age_days = max(0.0, ((now or time.time()) - ts) / 86400)
    return conf * (0.5 ** (age_days / half_life_days))


def prefs(db_path=None, limit=40):
    def op():
        con = _con(db_path)
        rows = con.execute("select key, value, confidence, hits, updated from companion_prefs", ).fetchall()
        con.close()
        items = [{"key": r[0], "value": r[1], "confidence": round(_decay(r[2], r[4]), 2), "hits": r[3]} for r in rows]
        items.sort(key=lambda x: (-x["confidence"], -x["hits"]))
        return items[:limit]
    return _safe(op, [])


def top_topics(db_path=None, n=5):
    return [p["key"].split(":", 1)[1] for p in prefs(db_path, 60)
            if p["key"].startswith("topic:")][:n]


# ------------------------------------------------------------- knowledge ----
# Everything the app itself can do, so the companion can answer for it.
APP_KNOWLEDGE = [
    {"about": "chat", "keys": ("chat", "talk", "ask", "message", "reply", "regenerate", "send"),
     "answer": "Chat streams replies over SSE with cloud -> local fallback. Pick a model at the bottom (or enable keyless), type, and Send. The ↻ button regenerates the last reply, ■ stops a running one, and failed requests are queued for retry."},
    {"about": "models", "keys": ("model", "provider", "omniroute", "favorite", "recent", "picker"),
     "answer": "The model picker lists everything OmniRoute exposes (grouped by family), optional APInex/Requesty providers when configured, and local Ollama models. Use the filter box to search, ☆ pins favorites, recently used models appear automatically, and 'keyless' filters to no-key providers."},
    {"about": "files", "keys": ("file", "folder", "edit", "save", "upload", "download", "mkdir", "delete", "recent"),
     "answer": "The Files tab browses/edits only inside the workspace (path-sandboxed). You can list, open (with a recent-files shelf), edit, save, upload from the device, download to it, create folders and delete entries."},
    {"about": "remote", "keys": ("ssh", "remote", "mosh", "host", "server", "terminal", "pty", "resize", "reconnect"),
     "answer": "Remote tab: save SSH hosts, run commands over SSH (BatchMode, key-based), transfer files with SCP, open a PTY terminal over ssh/mosh/local shell with resize/reconnect and quick keys (Ctrl+C/D/Z, Tab, Esc, up), and get a ready mosh+tmux command."},
    {"about": "skills", "keys": ("skill",),
     "answer": "Skills tab searches the local OpenCode skills on this device; tap a skill to read its full SKILL.md."},
    {"about": "tools", "keys": ("tool", "ide", "editor", "vscode", "rscode", "desktop", "environment"),
     "answer": "For desktop code work, RSCode is a strong open-source IDE candidate (VS Code-compatible extensions, terminal integration). In-app, the Agents tab and OpenCode sessions cover the same job from the phone; files stay path-sandboxed inside the workspace."},
    {"about": "agents", "keys": ("agent", "opencode", "session", "subagent", "tool loop"),
     "answer": "Agents tab lists OpenCode agents over the /api/oc passthrough, starts sessions, shows this server's sessions and their messages, and runs a tool loop that can list/read/write workspace files from a prompt."},
    {"about": "offline", "keys": ("offline", "outbox", "queue", "retry", "network", "wifi", "data"),
     "answer": "Network handling has three layers: a mid-stream drop is retried automatically ('reconnecting...'), sending while fully offline goes to the local outbox and replays when the network returns, and requests that fail on both cloud and local are queued in SQLite with the Retry button. The app also works offline as a PWA."},
    {"about": "companion", "keys": ("companion", "jarvis", "assistant", "recommend", "advice", "preference", "learn"),
     "answer": "I am the Companion: I watch what happens in the app, remember your preferences locally in SQLite (topics, models, languages, events), build a profile, and turn it into recommendations, next-best actions, routing hints and advice. You can export/import my memory or forget single preferences."},
    {"about": "selfheal", "keys": ("self", "heal", "fix", "update", "upgrade", "health", "check", "metrics", "score"),
     "answer": "Self-heal probes every subsystem (OmniRoute, Ollama, database, workspace, disk) on a 5-minute watchdog and applies safe remedies; the self-rectify ledger keeps errors with hints; self-check runs the app's own unit tests; /api/metrics exposes uptime, requests and device readings; self-update applies a verified bundle from the workspace and restarts the server."},
    {"about": "providers", "keys": ("provider", "api key", "apinex", "requesty", "keyless", "signup", "configure"),
     "answer": "Three chat providers can be passed through: omniroute (the local gateway, always on), apinex and requesty (need a key). Add keys with ~/agent-deck/scripts/set-provider-keys.sh (hidden input, stored in ~/.agent-deck.env) - APInex keys come from apinex.bond/register, Requesty from requesty.ai. GET /api/providers shows each provider's status, and models are addressed as apinex/<model> or requesty/<model>."},
    {"about": "voice", "keys": ("voice", "mic", "speech", "dictate", "listen"),
     "answer": "The 🎤 button dictates into the composer using the browser's speech recognition when available; it hides itself when the platform has none."},
    {"about": "theme", "keys": ("theme", "dark", "light", "appearance", "amoled"),
     "answer": "The ☾/☀ button in the header switches between the dark and light palettes; the choice is remembered on this device."},
    {"about": "rebuild", "keys": ("rebuild", "rewire", "redesign", "system", "architecture", "map", "ecc"),
     "answer": "REBUILD-MAP.md (served by /api/docs?name=REBUILD-MAP) is the merged wiring map: chat fallback/queue, sandboxed tools with risk+audit, self-heal/update, companion memory, OpenCode MCP integration, and the rebuild sequence. The design follows an agent-system pattern: route/plan -> act with guardrails -> verify/self-heal -> remember."},
]


def answer(question):
    """Answer a question about the app from its knowledge base."""
    q = (question or "").lower()
    if not q:
        return {"ok": False, "error": "empty question"}
    # model-choice questions get a live routing suggestion first
    if re.search(r"\b(which|what)\b.*\bmodel\b|recommend.*model|model.*\bfor\b", q):
        sug = suggest_for_prompt(q)
        hints = sug.get("hints") or []
        if hints:
            h = hints[0]
            pick = h.get("model") or ("auto/" + h["family"])
            return {"ok": True, "about": "models",
                    "answer": "For this, " + pick + " fits the '" + h["topic"] + "' topic best. "
                              + "GET /api/companion/route gives the full list, and the chip in the composer applies it."}
    scored = []
    for item in APP_KNOWLEDGE:
        score = sum(1 for k in item["keys"] if k in q)
        if score:
            scored.append((score, item))
    scored.sort(key=lambda x: -x[0])
    if scored:
        return {"ok": True, "about": scored[0][1]["about"], "answer": scored[0][1]["answer"]}
    return {"ok": True, "about": None,
            "answer": "I know every feature of this app - chat, models, files, remote SSH/Mosh terminals, skills, agents, offline queue, self-heal, self-update, and the rebuild/system map. Ask about any of them, or ask me for a recommendation."}


# --------------------------------------------------------- recommendations --

def recommend(db_path=None):
    """Turn learned preferences into concrete options the user can act on."""
    topics = top_topics(db_path)
    p = prefs(db_path, 80)
    models_seen = [x["key"].split(":", 1)[1] for x in p if x["key"].startswith("model:")]
    recs = []
    if topics:
        recs.append({"type": "focus", "title": "You work mostly on " + ", ".join(topics[:3]),
                     "detail": "Shortcuts and suggestions below are tuned to that."})
    for t in topics[:2]:
        hints = MODEL_HINTS.get(t) or []
        if hints:
            recs.append({"type": "model", "title": f"Model family for {t} work",
                         "detail": "Try one of: " + ", ".join(hints) + " (auto/" + hints[0] + ")".replace("auto/auto/", "auto/"),
                         "topic": t})
    if models_seen:
        recs.append({"type": "model", "title": "Your most used model",
                     "detail": models_seen[0] + " - it is already in the picker."})
    if not topics:
        recs.append({"type": "start", "title": "New here",
                     "detail": "Try asking me: 'what can this app do?' or send a message and I will start learning your preferences."})
    recs.append({"type": "tip", "title": "Keep it smooth",
                 "detail": "On mobile data, prefer keyless or local models - they skip provider auth round-trips."})
    return {"ok": True, "topics": topics, "recommendations": recs}


def recommend_counsel(prompt, db_path=None):
    """JARVIS/ULTRON-style advisor for a user request.

    Returns a short tactical brief: a tone, one piece of advice, up to three
    concrete next actions, and a confidence derived from what the companion
    already knows about this topic and the user. Stdlib only, never raises.
    """
    text = (prompt or "").strip()
    if not text:
        return {"ok": False, "error": "empty prompt"}
    q = text.lower()
    topics = [t for t, kws in TOPIC_HINTS.items() if any(k in q for k in kws)]

    def op():
        con = _con(db_path)
        learned = {}
        for t in topics:
            row = con.execute("select key from companion_prefs where key like ? order by hits desc limit 1",
                              (f"topic-model:{t}:%",)).fetchone()
            if row:
                learned[t] = row[0].split(":", 2)[2]
        con.close()
        return learned
    learned = _safe(op, {}) or {}

    # Tone reflects the companion's current read on the user and topic.
    if topics:
        tone = "focused"
        advice = "Stick with the " + ", ".join(topics[:3]) + " angle you're working in."
        if learned:
            advice += " The model that worked before for " + topics[0] + " is " + learned[topics[0]] + "."
    else:
        tone = "helpful"
        advice = "I don't yet have a learned preference for this - send it and I'll pick up the pattern."
    if any(k in q for k in ("urgent", "asap", "fix now", "broken", "error", "fail")):
        tone = "alert"
        advice = "Treat this as urgent - address it before anything else on this topic."
    elif any(k in q for k in ("explain", "how", "why", "what is")):
        tone = "thinking"
        advice = "Walk through it step by step before acting."

    actions = []
    if topics:
        for t in topics[:2]:
            fam = (MODEL_HINTS.get(t) or ["coding"])[0]
            actions.append("Use model auto/" + fam + " for " + t + " work.")
        actions.append("Save this as a quick-prompt chip so you can re-run it.")
    else:
        actions.append("Describe the task in one sentence so I can route it to the right model.")
        actions.append("Enable keyless models to skip provider auth round-trips.")
    actions = actions[:3]

    conf = 0.5
    if topics:
        conf = 0.75
    if learned:
        conf = 0.9
    conf = round(max(0.0, min(1.0, conf)), 2)

    return {"ok": True, "tone": tone, "advice": advice,
            "actions": actions, "confidence": conf, "source": "companion"}


def orb_state(db_path=None):
    """Companion orb UI state: mood, pulse, color, intensity and last event.

    Stdlib only, never raises. intensity is 0-1; pulse is a slow 0-1 breath
    value derived from the last event timestamp so the orb feels alive.
    """
    m = mood(db_path) or "idle"
    events = recent_events(db_path, 1) or []
    last_event = events[0] if events else None

    tone_map = {"alert": ("#ef4444", 0.9, 1.0),
                "thinking": ("#3b82f6", 0.6, 0.75),
                "idle": ("#10b981", 0.3, 0.5)}
    color, pulse, intensity = tone_map.get(m, ("#6b7280", 0.3, 0.5))

    # breath slows when idle, quickens when alert/thinking
    now = time.time()
    if last_event:
        try:
            ts = time.mktime(time.strptime(str(last_event.get("ts", "")), "%Y-%m-%d %H:%M:%S"))
            age = max(0.0, now - ts)
        except (TypeError, ValueError):
            age = 0.0
        speed = 2.0 if m == "alert" else 1.0
        pulse = (0.5 + 0.5 * math.sin(now * speed)) if age < 300 else 0.3
    else:
        pulse = 0.3

    return {"ok": True, "mood": m, "pulse": round(pulse, 2), "color": color,
            "intensity": round(intensity, 2), "last_event": last_event}


def suggest_for_prompt(text, db_path=None):
    """Pre-send routing hint: what kind of request is this, which model fits.

    Uses the model that previously worked for each detected topic when known.
    """
    text = (text or "").lower()
    if not text:
        return {"ok": False, "error": "empty"}
    topics = [t for t, kws in TOPIC_HINTS.items() if any(k in text for k in kws)]
    learned = {}
    if topics:
        def op():
            con = _con(db_path)
            for t in topics:
                row = con.execute("select key from companion_prefs where key like ? order by hits desc limit 1",
                                  (f"topic-model:{t}:%",)).fetchone()
                if row:
                    learned[t] = row[0].split(":", 2)[2]
            con.close()
            return learned
        learned = _safe(op, {}) or {}
    hints = []
    for t in topics:
        if learned.get(t):
            hints.append({"topic": t, "family": "learned", "model": learned[t]})
        for fam in MODEL_HINTS.get(t, []):
            hints.append({"topic": t, "family": fam})
    return {"ok": True, "topics": topics, "hints": hints[:3]}


def snapshot(db_path=None):
    """Everything the UI needs to render the companion panel."""
    return _safe(lambda: {
        "ok": True,
        "name": "Deck Companion",
        "mood": mood(db_path),
        # orb UI state (color / pulse / intensity) derived from the mood
        "orb": orb_state(db_path),
        "prefs": prefs(db_path, 12),
        "topics": top_topics(db_path),
        "recommendations": recommend(db_path)["recommendations"],
        # folded in so the panel needs one request instead of four
        "profile": profile(db_path),
        "digest": digest(db_path),
        "briefing": briefing(db_path),
        "events": recent_events(db_path, 10),
    }, {"ok": False, "prefs": [], "topics": [], "recommendations": []})


def mood(db_path=None):
    """Orb mood: alert if errors were seen recently, thinking if chats are
    flowing, otherwise idle."""
    def op():
        con = _con(db_path)
        rows = con.execute("select kind from companion_events order by id desc limit 30").fetchall()
        con.close()
        kinds = [r[0] for r in rows]
        if any(k in ("error", "selfheal:fail") for k in kinds):
            return "alert"
        if kinds.count("message") >= 3:
            return "thinking"
        return "idle"
    return _safe(op, "idle")


QUICK_PROMPTS = [
    {"id": "explain", "title": "Explain", "prompt": "Explain this concisely, with an example: ", "tags": ["docs"]},
    {"id": "code-fix", "title": "Fix code", "prompt": "Find and fix the bug in this code, then explain the fix: ", "tags": ["code"]},
    {"id": "tests", "title": "Write tests", "prompt": "Write unit tests for this code, covering edge cases: ", "tags": ["code", "testing"]},
    {"id": "shell", "title": "Shell help", "prompt": "Give me the exact shell commands to ", "tags": ["terminal"]},
    {"id": "summarize", "title": "Summarize", "prompt": "Summarize this into key points: ", "tags": ["docs"]},
    {"id": "translate", "title": "Translate", "prompt": "Translate this keeping the tone: ", "tags": ["docs"]},
    {"id": "review", "title": "Review", "prompt": "Review this for correctness, security and regressions: ", "tags": ["code", "agent"]},
    {"id": "humanize", "title": "Humanize", "prompt": "Rewrite this to sound natural and human, keeping the meaning: ", "tags": ["docs"]},
]


def quick_prompts(db_path=None, n=6):
    """A starter shelf ordered by what the companion has learned about you."""
    topics = set(top_topics(db_path, 8))
    scored = []
    for i, qp in enumerate(QUICK_PROMPTS):
        score = len(topics & set(qp["tags"])) * 10 - i
        scored.append((score, qp))
    scored.sort(key=lambda x: -x[0])
    return {"ok": True, "topics": sorted(topics), "prompts": [qp for _, qp in scored[:n]]}


def recent_events(db_path=None, limit=20):
    """The latest interactions the companion observed (for the UI)."""
    def op():
        con = _con(db_path)
        rows = con.execute("select ts, kind, detail from companion_events order by id desc limit ?", (limit,)).fetchall()
        con.close()
        return [{"ts": r[0], "kind": r[1], "detail": r[2]} for r in rows]
    return _safe(op, [])


def digest(db_path=None, limit=200):
    """A short human summary of recent activity, for the Companion tab."""
    events = recent_events(db_path, limit)
    counts = {}
    for e in events:
        counts[e["kind"]] = counts.get(e["kind"], 0) + 1
    topics = top_topics(db_path, 3)
    models = [p["key"].split(":", 1)[1] for p in prefs(db_path, 80) if p["key"].startswith("model:")][:2]
    parts = [f"{k} ×{v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:5]]
    summary = "Recently: " + (", ".join(parts) if parts else "nothing yet")
    if topics:
        summary += ". You focus on " + ", ".join(topics) + "."
    if models:
        summary += " Models in play: " + ", ".join(models) + "."
    return {"ok": True, "summary": summary, "counts": counts, "topics": topics, "models": models}


def briefing(db_path=None):
    """One advisor-style paragraph combining digest, topics and model memory."""
    dg = digest(db_path)
    topics = top_topics(db_path, 3)
    models = [p["key"].split(":", 1)[1] for p in prefs(db_path, 80) if p["key"].startswith("model:")][:1]
    parts = ["Good to see you."]
    if topics:
        parts.append("You've been working on " + ", ".join(topics) + ".")
    if models:
        parts.append("Your go-to model is " + models[0] + ".")
    parts.append(dg["summary"])
    return {"ok": True, "briefing": " ".join(parts), "topics": topics, "models": models}


def profile(db_path=None):
    """A human-readable summary of what the companion knows about you."""
    def op():
        con = _con(db_path)
        rows = con.execute("select key, value, confidence, hits from companion_prefs").fetchall()
        ev = con.execute("select count(*), min(ts), max(ts) from companion_events").fetchone()
        con.close()
        topics, models, langs = [], [], []
        for k, v, conf, hits in rows:
            kind, _, rest = k.partition(":")
            if kind == "topic":
                topics.append({"topic": rest, "confidence": round(conf, 2), "hits": hits})
            elif kind == "model":
                models.append({"model": rest, "hits": hits})
            elif kind == "lang":
                langs.append(rest)
        topics.sort(key=lambda x: -x["hits"])
        models.sort(key=lambda x: -x["hits"])
        return {"ok": True, "topics": topics[:5], "models": models[:5], "langs": langs,
                "events": ev[0] or 0, "since": ev[1] or "", "until": ev[2] or ""}
    return _safe(op, {"ok": False})


def forget_pref(key, db_path=None):
    """Remove exactly one learned preference."""
    def op():
        con = _con(db_path)
        n = con.execute("delete from companion_prefs where key=?", (str(key)[:120],)).rowcount
        con.commit()
        con.close()
        return {"ok": True, "removed": n}
    return _safe(op, {"ok": False, "removed": 0})


def forget(db_path=None):
    def op():
        con = _con(db_path)
        con.execute("delete from companion_prefs")
        con.execute("delete from companion_events")
        con.commit()
        con.close()
        return {"ok": True}
    return _safe(op, {"ok": False})


def export_memory(db_path=None):
    """Dump everything learned so far as portable JSON."""
    def op():
        con = _con(db_path)
        prefs_rows = con.execute("select key, value, confidence, hits from companion_prefs order by confidence desc").fetchall()
        ev = con.execute("select kind, detail from companion_events order by id desc limit 200").fetchall()
        con.close()
        return {"ok": True, "app": "agent-deck-companion", "version": 1,
                "exported": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "prefs": [{"key": r[0], "value": r[1], "confidence": r[2], "hits": r[3]} for r in prefs_rows],
                "events": [{"kind": r[0], "detail": r[1]} for r in ev]}
    return _safe(op, {"ok": False})


def import_memory(payload, db_path=None):
    """Merge an exported memory dump: confidence takes the max, hits add up."""
    def op():
        con = _con(db_path)
        n = 0
        for p in (payload.get("prefs") or [])[:500]:
            key = str(p.get("key", ""))[:120]
            if not key:
                continue
            con.execute(
                "insert into companion_prefs(key, value, confidence, hits) values(?,?,?,?) "
                "on conflict(key) do update set confidence=max(confidence, excluded.confidence), "
                "hits=hits+excluded.hits, updated=current_timestamp",
                (key, str(p.get("value", ""))[:200], float(p.get("confidence") or 0.5), int(p.get("hits") or 1)))
            n += 1
        for e in (payload.get("events") or [])[:200]:
            _log(con, str(e.get("kind", "import"))[:60], str(e.get("detail", ""))[:400])
        con.commit()
        con.close()
        return {"ok": True, "imported_prefs": n}
    return _safe(op, {"ok": False, "error": "import failed"})


# ------------------------------------------------------------------ demo ----
if __name__ == "__main__":
    import sys
    if "--demo" in sys.argv:
        learn_from_message("fix this python bug in my code", model="auto/best-fast", via="omniroute")
        learn_event("tab", "remote")
        print(json.dumps(snapshot(), indent=1)[:1200])
    else:
        print(json.dumps({"info": "companion module - use --demo to try it"}, indent=1))
    _ = time  # keep import used
