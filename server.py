#!/usr/bin/env python3
"""JARVIS - a mobile-first control plane for OmniRoute + local models.

Stdlib only (Termux-friendly). Serves a PWA and proxies:
  /api/models         -> OmniRoute /v1/models (grouped) + optional APInex/Requesty
  /api/local          -> Ollama /api/tags
  /api/usage          -> read-only aggregates from ~/.omniroute/storage.sqlite
  /api/chat           -> OmniRoute /v1/chat/completions, falls back to Ollama
  /api/chat/stream    -> same, SSE-streamed (normalized events)
  /api/fs/*           -> list/read/write inside WORKSPACE only
  /api/agent          -> small tool loop (list_files/read_file/write_file)
  /api/remote/exec    -> ssh <host> <command> with BatchMode (no password prompts)

Run:  python3 server.py --port 8099
"""
import argparse
import base64
import fcntl
import gzip
import hmac
import json
import os
import pty
import re
import select
import shutil
import signal
import sqlite3
import struct
import subprocess
import termios
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import auth
import api_backup_restore
import api_companion
import api_routes
import api_selfheal
import metrics
import static
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:  # optional in-app intelligence: must never break the server
    import companion
    import selfheal
except Exception:  # noqa: BLE001
    companion = selfheal = None

SERVER_STARTED = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
OMNI = os.environ.get("OMNI_BASE", "http://127.0.0.1:20128")
OLLAMA = os.environ.get("OLLAMA_BASE", "http://127.0.0.1:11434")
DB = os.environ.get("OMNI_DB", os.path.expanduser("~/.omniroute/storage.sqlite"))
DEFAULT_LOCAL = os.environ.get("DEFAULT_LOCAL_MODEL", "qwen2.5-coder:3b")
WORKSPACE = os.path.realpath(os.environ.get("WORKSPACE", os.path.join(HERE, "workspace")))
SKILLS_DIR = os.environ.get("SKILLS_DIR", os.path.expanduser("~/.config/opencode/skills"))
KEYLESS_PREFIXES = ("cfp", "aho", "aihorde", "pln", "g4f")
MAX_FILE = 500_000
MAX_BODY = 1_000_000  # reject oversized API request bodies
os.makedirs(WORKSPACE, exist_ok=True)

# Optional OpenAI-compatible providers. Wiring exists; keys are optional and
# are never written to disk by this app.
EXTRA = {
    "apinex": ("https://api.apinex.bond/v1", "APINEX_API_KEY"),
    "requesty": ("https://router.requesty.ai/v1", "REQUESTY_API_KEY"),
}


def clamp_int(value, default, lo, hi):
    """Best-effort integer clamp for request parameters."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def load_env_file(path):
    """Load KEY=VALUE pairs from a dotenv file into os.environ (existing vars win)."""
    try:
        with open(path, errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                if key.startswith("export "):
                    key = key[7:].strip()
                val = val.strip().strip('"').strip("'")
                if key and val and key not in os.environ:
                    os.environ[key] = val
    except OSError:
        return False
    return True


def load_env_files():
    for p in (os.path.expanduser("~/.config/opencode/.env"),
              os.path.expanduser("~/.omniroute/.env"),
              os.path.expanduser("~/.agent-deck.env")):
        load_env_file(p)

# Durable local state: chat history + an offline retry queue.
DECK_DB = os.environ.get("DECK_DB", os.path.join(HERE, "data", "deck.db"))


def db():
    os.makedirs(os.path.dirname(DECK_DB), exist_ok=True)
    con = sqlite3.connect(DECK_DB)
    con.execute("create table if not exists messages (id integer primary key autoincrement, ts text default current_timestamp, role text, text text, via text, model text)")
    con.execute("create table if not exists queue (id integer primary key autoincrement, ts text default current_timestamp, payload text, status text default 'pending')")
    return con


SYNC_SCHEMA = """
create table if not exists sync_log (
    id integer primary key autoincrement,
    ts text default current_timestamp,
    origin text,
    kind text,
    payload text
);
create table if not exists sync_state (
    key text primary key,
    value text,
    clock integer default 0,
    origin text,
    deleted integer default 0,
    updated text default current_timestamp
);
"""


def sync_pull(since=0, limit=200):
    """Pull logged changes after a cursor (append-only journal, yjs-style)."""
    try:
        since = max(int(since or 0), 0)
        limit = max(1, min(int(limit or 200), 500))
    except (TypeError, ValueError):
        since, limit = 0, 200
    try:
        con = db()
        con.executescript(SYNC_SCHEMA)
        rows = con.execute(
            "select id, ts, origin, kind, payload from sync_log where id > ? order by id limit ?",
            (since, limit)).fetchall()
        head = con.execute("select coalesce(max(id),0) from sync_log").fetchone()[0]
        con.close()
        return {"ok": True, "cursor": rows[-1][0] if rows else since, "head": head,
                "changes": [{"id": r[0], "ts": r[1], "origin": r[2], "kind": r[3],
                             "payload": json.loads(r[4]) if r[4] else None} for r in rows]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200], "changes": []}


def sync_push(payload):
    """Append local changes to the journal; returns the new head cursor."""
    payload = payload or {}
    origin = str(payload.get("origin") or "")[:80]
    changes = payload.get("changes") or []
    if not isinstance(changes, list):
        return {"ok": False, "error": "changes must be a list"}
    try:
        con = db()
        con.executescript(SYNC_SCHEMA)
        pushed = 0
        for c in changes[:100]:
            if not isinstance(c, dict):
                continue
            kind = str(c.get("kind") or "")[:40]
            con.execute("insert into sync_log(origin, kind, payload) values(?,?,?)",
                        (origin, kind, json.dumps(c.get("payload"))[:8000]))
            pushed += 1
        con.commit()
        head = con.execute("select coalesce(max(id),0) from sync_log").fetchone()[0]
        con.close()
        return {"ok": True, "pushed": pushed, "head": head}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}


def _sync_con():
    """deck.db connection with the sync tables (migrates older sync_state)."""
    con = db()
    con.executescript(SYNC_SCHEMA)
    try:
        con.execute("alter table sync_state add column deleted integer default 0")
    except sqlite3.OperationalError:
        pass  # column already exists
    return con


def sync_merge(payload):
    """CRDT-style LWW merge into sync_state (last writer wins by (clock, origin)).

    Each change: {key, value, clock}. A change applies only when its
    (clock, origin) sorts after the stored one, so concurrent writers from
    different devices converge deterministically.
    """
    payload = payload or {}
    origin = str(payload.get("origin") or "")[:80]
    changes = payload.get("changes") or []
    if not isinstance(changes, list):
        return {"ok": False, "error": "changes must be a list"}
    try:
        con = _sync_con()
        applied, rejected = [], []
        for c in changes[:200]:
            if not isinstance(c, dict):
                continue
            key = str(c.get("key") or "")[:200]
            if not key:
                continue
            try:
                clock = max(int(c.get("clock") or 0), 0)
            except (TypeError, ValueError):
                clock = 0
            value = None if c.get("delete") else json.dumps(c.get("value"))[:8000]
            deleted = 1 if c.get("delete") else 0
            row = con.execute("select clock, origin from sync_state where key=?", (key,)).fetchone()
            if row is not None and (clock, origin) <= (row[0], row[1] or ""):
                rejected.append({"key": key, "clock": clock, "winner_clock": row[0],
                                 "winner_origin": row[1]})
                continue
            con.execute(
                "insert into sync_state(key, value, clock, origin, deleted, updated) values(?,?,?,?,?,current_timestamp) "
                "on conflict(key) do update set value=excluded.value, clock=excluded.clock, "
                "origin=excluded.origin, deleted=excluded.deleted, updated=current_timestamp",
                (key, value, clock, origin, deleted))
            con.execute("insert into sync_log(origin, kind, payload) values(?,?,?)",
                        (origin, "merge", json.dumps({"key": key, "clock": clock, "deleted": bool(deleted)})[:8000]))
            applied.append({"key": key, "clock": clock, "deleted": bool(deleted)})
        con.commit()
        con.close()
        return {"ok": True, "applied": applied, "rejected": rejected}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}


def sync_state():
    """The merged state: key -> {value, clock, origin, updated}."""
    try:
        con = _sync_con()
        rows = con.execute("select key, value, clock, origin, updated from sync_state where deleted=0 order by key").fetchall()
        con.close()
        return {"ok": True, "state": {r[0]: {"value": json.loads(r[1]) if r[1] else None,
                                            "clock": r[2], "origin": r[3], "updated": r[4]}
                                      for r in rows}}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200], "state": {}}


def save_message(role, text, via="", model=""):
    try:
        con = db()
        con.execute("insert into messages(role, text, via, model) values(?,?,?,?)", (role, (text or "")[:20000], via, model))
        con.commit(); con.close()
    except Exception:  # noqa: BLE001, S110 - history must never break a reply
        pass


def list_history(limit=50, q=None, before=None):
    try:
        con = db()
        where, args = [], []
        if q:
            where.append("text like ?")
            args.append("%" + q + "%")
        if before:
            where.append("id < ?")
            args.append(int(before))
        sql = "select id, ts, role, text, via, model from messages"
        if where:
            sql += " where " + " and ".join(where)
        sql += " order by id desc limit ?"
        args.append(limit)
        rows = con.execute(sql, args).fetchall()
        con.close()
        return [{"id": r[0], "ts": r[1], "role": r[2], "text": r[3], "via": r[4], "model": r[5]} for r in reversed(rows)]
    except Exception:  # noqa: BLE001
        return []


def clear_history():
    con = db(); con.execute("delete from messages"); con.commit(); con.close()
    return {"ok": True}


def queue_add(payload, reason=""):
    try:
        con = db()
        con.execute("insert into queue(payload, status) values(?, 'pending')", (json.dumps({"payload": payload, "reason": reason}),))
        con.commit(); con.close()
    except Exception:  # noqa: BLE001, S110 - queueing must never break a reply
        pass


def queue_list():
    con = db()
    rows = con.execute("select id, ts, payload, status from queue order by id desc limit 50").fetchall()
    con.close()
    items = []
    for r in rows:
        try:
            p = json.loads(r[2])
        except ValueError:
            p = {}
        items.append({"id": r[0], "ts": r[1], "payload": p, "status": r[3]})
    return items


def queue_flush():
    con = db()
    rows = con.execute("select id, payload from queue where status = 'pending' order by id").fetchall()
    results = []
    for qid, raw in rows:
        try:
            item = json.loads(raw)
        except ValueError:
            item = {}
        res = chat(item.get("payload") or {}, persist=False)
        if res.get("ok"):
            con.execute("update queue set status = 'done' where id = ?", (qid,))
            save_message("assistant", res.get("text", ""), res.get("via", ""), res.get("model", ""))
            results.append({"id": qid, "ok": True})
        else:
            attempts = int(item.get("attempts", 0) or 0) + 1
            item["attempts"] = attempts
            item["last_error"] = (res.get("errors") or ["unknown error"])[-1][:300]
            status = "error" if attempts >= 3 else "pending"
            con.execute("update queue set status = ?, payload = ? where id = ?", (status, json.dumps(item), qid))
            results.append({"id": qid, "ok": False, "attempts": attempts, "status": status})
    con.commit(); con.close()
    return {"ok": True, "results": results, "pending": sum(1 for r in results if not r["ok"])}


def queue_clear():
    """Discard pending retry items (the user chose to give up on them)."""
    con = db()
    n = con.execute("delete from queue where status = 'pending'").rowcount
    con.commit()
    con.close()
    return {"ok": True, "cleared": n}


def http_json(url, payload=None, timeout=120, headers=None):
    data = json.dumps(payload).encode() if payload is not None else None
    hdrs = {"Content-Type": "application/json", "User-Agent": "jarvis/0.2"}
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(2_000_000)
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read(500).decode("utf-8", errors="replace")
        except Exception:
            body = ""
        msg = f"HTTP {exc.code}"
        if body:
            msg += ": " + body[:200]
        raise RuntimeError(msg) from None
    except urllib.error.URLError as exc:
        raise RuntimeError(str(exc.reason)[:200]) from None
    try:
        return json.loads(raw.decode("utf-8", errors="replace"))
    except Exception as exc:
        raise RuntimeError("invalid json response: " + str(exc)[:120]) from None


def extra_providers(probe=True):
    out = {}
    for pid, (base, env) in EXTRA.items():
        key = os.environ.get(env)
        entry = {"configured": bool(key), "base": base, "env": env}
        if key and probe:
            try:
                d = http_json(base + "/models", timeout=10, headers={"Authorization": "Bearer " + key})
                entry["models"] = len(d.get("data", []))
            except Exception as exc:  # noqa: BLE001
                entry["error"] = str(exc)[:160]
        out[pid] = entry
    return out


def keyless_models(ids):
    return [i for i in ids if i.split("/")[0] in KEYLESS_PREFIXES]


def _pick_free(ids, exclude=(), limit=2):
    """One model per keyless family, skipping excluded ids."""
    out = []
    for prefix in KEYLESS_PREFIXES:
        for mid in ids:
            if mid and mid.startswith(prefix + "/") and mid not in exclude:
                out.append(mid)
                break
    return out[:limit]


FREE_CACHE = {"at": 0.0, "ids": []}


def free_fallback_models(exclude=()):
    """Keyless models to retry when the requested model fails (cached 30 s)."""
    now = time.time()
    if now - FREE_CACHE["at"] > 30 or not FREE_CACHE["ids"]:
        try:
            FREE_CACHE["ids"] = [m.get("id") for m in http_json(OMNI + "/v1/models", timeout=6).get("data", [])]
            FREE_CACHE["at"] = now
        except Exception:  # noqa: BLE001
            return []
    return _pick_free(FREE_CACHE["ids"], exclude=exclude)


MODELS_CACHE = {"at": 0.0, "payload": None}
MODELS_TTL = 30


def models_payload(force=False):
    now = time.time()
    if not force and MODELS_CACHE["payload"] and now - MODELS_CACHE["at"] < MODELS_TTL:
        return MODELS_CACHE["payload"]
    try:
        data = http_json(OMNI + "/v1/models", timeout=10)
        ids, meta = [], {}
        for m in data.get("data", []):
            mid = m.get("id")
            if not mid:
                continue
            ids.append(mid)
            caps = m.get("capabilities") or {}
            meta[mid] = {"ctx": m.get("context_length") or m.get("max_input_tokens") or 0,
                         "tools": bool(caps.get("tool_calling")),
                         "vision": "image" in (m.get("input_modalities") or []),
                         "reason": bool(caps.get("reasoning"))}
        families = {}
        for mid in ids:
            families.setdefault(mid.split("/")[0], []).append(mid)
        payload = {"ok": True, "source": "omniroute", "count": len(ids),
                   "families": {k: sorted(v)[:60] for k, v in sorted(families.items())},
                   "keyless": keyless_models(ids),
                   "meta": meta,
                   "extra": extra_providers()}
        MODELS_CACHE.update(at=now, payload=payload)
        return payload
    except Exception as exc:  # noqa: BLE001
        cached = MODELS_CACHE["payload"]
        if cached:  # gateway down but the catalog is known: keep the UI usable
            stale = dict(cached)
            stale["ok"] = False
            stale["stale"] = True
            stale["error"] = str(exc)[:200]
            return stale
        return {"ok": False, "source": "omniroute", "error": str(exc)[:200], "count": 0,
                "families": {}, "keyless": [], "extra": extra_providers(probe=False)}


BINARY_EXT = (".db", ".sqlite", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".gz", ".zip", ".apk", ".mp4",
              ".mp3", ".woff", ".woff2", ".ico", ".pdf", ".dex", ".jar", ".class", ".bin")


def is_text_file(fp):
    """Cheap binary sniff: known binary extensions or a NUL byte in the first KB."""
    if fp.lower().endswith(BINARY_EXT):
        return False
    try:
        with open(fp, "rb") as fh:
            return b"\x00" not in fh.read(1024)
    except OSError:
        return False


def fs_search(q, path=".", limit=40):
    """Bounded text search across the workspace."""
    if not q:
        raise ValueError("query required")
    root = safe_under(WORKSPACE, path)
    rx = re.compile(q, re.IGNORECASE)
    hits = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [x for x in dns if not x.startswith(".")][:30]
        for fn in fns[:200]:
            fp = os.path.join(dp, fn)
            try:
                if os.path.getsize(fp) > 512_000 or not is_text_file(fp):
                    continue
                with open(fp, encoding="utf-8", errors="replace") as fh:
                    for ln, line in enumerate(fh, 1):
                        if rx.search(line):
                            hits.append({"path": os.path.relpath(fp, WORKSPACE), "line": ln, "text": line.strip()[:160]})
                            if len(hits) >= limit:
                                return {"ok": True, "hits": hits}
            except OSError:
                continue
    return {"ok": True, "hits": hits}


def fs_rename(src, dst, root=None):
    """Rename/move a path inside the workspace sandbox."""
    root = root or WORKSPACE
    a = safe_under(root, src)
    b = safe_under(root, dst)
    if not os.path.exists(a):
        raise FileNotFoundError("source not found")
    if a == os.path.realpath(root):
        raise PermissionError("refusing to rename the workspace root")
    if os.path.exists(b):
        raise FileExistsError("destination exists")
    if os.path.dirname(b):
        os.makedirs(os.path.dirname(b), exist_ok=True)
    os.rename(a, b)
    return {"ok": True, "from": os.path.relpath(a, root), "to": os.path.relpath(b, root)}


DOCS_ALLOWED = {
    "README": "README.md",
    "CHANGELOG": "CHANGELOG.md",
    "REBUILD-MAP": "REBUILD-MAP.md",
    # Mining artifacts from this project's sweeps (see data/).
    "MINING-INDEX": "data/mined-chat-consolidated-20261223.md",
    "MINING-V3CODE": "data/mined-v3code-20261223.md",
    "MINING-GATEWAYS": "data/mined-ai-gateways-20261223.md",
    "MINING-EDITORS": "data/mined-editors-terminals-20261223.md",
    "MINING-ASSISTANTS": "data/mined-ai-assistants-20261223.md",
    "MINING-AGENTS": "data/mined-ai-agents-20261223.md",
    "MINING-PROVIDERS": "data/mined-ai-providers-20261223.md",
    "MINING-BROAD": "data/mined-broad-build-20261223.md",
    "MINING-REVERSE-API": "data/reverse-api-apinex-requesty-freeapi-20261225.md",
    "MINING-OPENCODE-SHORTLIST": "data/opencode-addon-shortlist-20261225.md",
    "MINING-GIT-SITES": "data/mined-broad-gateways-mcp-20261225.md",
    "MINING-TERMUX-MCP": "data/mined-termux-mcp-20261225.json",
    "MINING-FDROID": "data/mined-fdroid-20261225.json",
    "MINING-OPENCODE-TERMUX": "data/mined-opencode-termux-20261225.json",
    "MINING-FREE-GATEWAY": "data/mined-free-gateway-20261225.json",
    "MINING-JARVIS-ANDROID": "data/mined-jarvis-android-20261225.json",
    "MINING-JARVIS-BUZZATTI": "data/mined-jarvis-buzzatti-20261227.json",
    "MINING-OPEN-SOURCE-ALTERNATIVES-ECOSYSTEM": "data/mined-open-source-alternatives-ecosystem-20261227.json",
    "MINING-USER-SHARED-LINKS-20261227": "data/mined-user-shared-links-20261227.json",
    "MINING-BITBUCKET-WORKSPACE-API-20261227": "data/mined-bitbucket-workspace-api-20261227.json",
    "MINING-INSTAGRAM-SHARE-LINKS-20261227": "data/mined-instagram-share-links-20261227.json",
    "MINING-GITEE-WIDGET-JARVIS-20261227": "data/mined-gitee-widget-jarvis-20261227.json",
    "MINING-TERMUX-AI-CODING": "data/mined-termux-ai-coding-20261225.json",
    "MINING-TERMUX-LOCAL-API": "data/mined-termux-local-api-20261225.json",
    "MINING-OPENCODE-SKILLS-TERMUX": "data/mined-opencode-skills-termux-20261225.json",
    "MINING-ANDROID-AI-MCP": "data/mined-android-ai-mcp-20261225.json",
    "MINING-FREE-NOSIGNUP": "data/mined-free-nosignup-20261225.json",
    "MINING-TERMUX-AUTOMATION": "data/mined-termux-automation-20261225.json",
    "MINING-OPENCLAW-TERMUX": "data/mined-openclaw-termux-20261225.json",
    "MINING-TERMUX-API-MCP": "data/mined-termux-api-mcp-20261225.json",
    "MINING-TERMUX-BROWSER-MCP": "data/mined-termux-browser-mcp-20261225.json",
    "MINING-NPM-OPENCODE-MCP": "data/mined-npm-opencode-mcp-20261225.json",
    "MINING-LLM-GATEWAYS": "data/mined-llm-gateways-20261225.json",
    "MINING-VOICE-ANDROID": "data/mined-voice-android-20261225.json",
    "MINING-MOBILE-INVENTORY": "data/mined-mobile-inventory-20261225.json",
    "MINING-TERMUX-DASHBOARD": "data/mined-termux-dashboard-20261225.json",
    "MINING-TERMUX-PYTHON-AGENT": "data/mined-termux-python-agent-20261225.json",
    "MINING-CODING-AGENT-CLI": "data/mined-coding-agent-cli-20261225.json",
    "MINING-AGENT-SKILLS-MARKETPLACE": "data/mined-agent-skills-marketplace-20261225.json",
    "MINING-TERMUX-LOCAL-LLM": "data/mined-termux-local-llm-20261225.json",
    "MINING-TERMUX-STT": "data/mined-termux-stt-20261225.json",
    "MINING-TERMUX-VOICE-ASSISTANT": "data/mined-termux-voice-assistant-20261225.json",
    "MINING-NPM-TERMUX-MCP": "data/mined-npm-termux-mcp-20261225.json",
    "MINING-MCP-MEMORY": "data/mined-mcp-memory-20261225.json",
    "MINING-TERMUX-AUTOMATION-FW": "data/mined-termux-automation-fw-20261225.json",
    "MINING-ANDROID-PHONE-MCP": "data/mined-android-phone-mcp-20261225.json",
    "MINING-AGENT-DASHBOARD": "data/mined-agent-dashboard-20261225.json",
    "MINING-TERMUX-TASK-AUTOMATION": "data/mined-termux-task-automation-20261225.json",
    "MINING-OPENCODE-PLUGINS": "data/mined-opencode-plugins-20261225.json",
    "MINING-ANDROID-NOTIFICATION-MCP": "data/mined-android-notification-mcp-20261225.json",
    "MINING-TERMUX-API-BINS": "data/mined-termux-api-bins-20261225.json",
    "MINING-ANDROID-LOCAL-LLM-APPS": "data/mined-android-local-llm-apps-20261225.json",
    "MINING-SELFHOSTED-AGENT-UI": "data/mined-selfhosted-agent-ui-20261225.json",
    "MINING-FREE-AI-PROXY": "data/mined-free-ai-proxy-20261225.json",
    "MINING-TERMUX-BOOT-AGENT": "data/mined-termux-boot-agent-20261225.json",
    "MINING-ANDROID-DEVICE-MCP": "data/mined-android-device-mcp-20261225.json",
    "MINING-NPM-ANDROID-MCP": "data/mined-npm-android-mcp-20261225.json",
    "MINING-OFFLINE-VOICE-ANDROID": "data/mined-offline-voice-android-20261225.json",
    "MINING-ANDROID-AGENT-FRAMEWORK": "data/mined-android-agent-framework-20261225.json",
    "MINING-LOCAL-CAPABILITIES": "data/mined-local-capabilities-20261225.json",
    "MINING-TERMUX-AI-LAUNCHER": "data/mined-termux-ai-launcher-20261225.json",
    "MINING-AWESOME-TERMUX": "data/mined-awesome-termux-20261225.json",
    "MINING-LLAMACPP-TERMUX": "data/mined-llamacpp-termux-20261225.json",
    "MINING-OPENCLAW-TERMUX-SKILLS": "data/mined-openclaw-termux-skills-20261225.json",
    "MINING-TERMUX-X11-DESKTOP": "data/mined-termux-x11-desktop-20261225.json",
    "MINING-ANDROID-AI-LAUNCHER": "data/mined-android-ai-launcher-20261225.json",
    "MINING-LOCAL-OPENCODE-ADDONS": "data/mined-local-opencode-addons-20261225.json",
    "MINING-MCP-ANDROID-DEVICE": "data/mined-mcp-android-device-20261225.json",
    "MINING-CLOUDFLARED-TERMUX": "data/mined-cloudflared-termux-20261225.json",
    "MINING-TERMUX-WEB-DASHBOARD": "data/mined-termux-web-dashboard-20261225.json",
    "MINING-ANDROID-LOCAL-LLM": "data/mined-android-local-llm-20261225.json",
    "MINING-PIPER-TTS-TERMUX": "data/mined-piper-tts-termux-20261225.json",
    "MINING-TAILSCALE-TERMUX": "data/mined-tailscale-termux-20261225.json",
    "MINING-ANDROID-WHISPER-VOICE": "data/mined-android-whisper-voice-20261225.json",
    "MINING-NPM-TERMUX-MCP": "data/mined-npm-termux-mcp-20261225.json",
    "MINING-NPM-ANDROID-ADB-MCP": "data/mined-npm-android-adb-mcp-20261225.json",
    "MINING-SELFHOSTED-LLM-GATEWAY": "data/mined-selfhosted-llm-gateway-20261225.json",
    "MINING-FDROID-TERMUX": "data/mined-fdroid-termux-20261225.json",
    "MINING-GITHUB-OPENCODE-MCP-PLUGIN": "data/mined-github-opencode-mcp-plugin-20261225.json",
    "MINING-TERMUX-AI-AGENT": "data/mined-termux-ai-agent-20261225.json",
    "MINING-FREE-OPENAI-PROXY": "data/mined-free-openai-proxy-20261225.json",
    "MINING-AWESOME-TERMUX": "data/mined-awesome-termux-20261225.json",
    "MINING-ANDROID-WEBUI-SELFHOSTED": "data/mined-android-webui-selfhosted-20261225.json",
    "MINING-NPM-OPENAI-PROXY": "data/mined-npm-openai-proxy-20261225.json",
    "MINING-TERMUX-API-AUTOMATION": "data/mined-termux-api-automation-20261225.json",
    "MINING-COPILOT-OPENAI-PROXY": "data/mined-copilot-openai-proxy-20261225.json",
    "MINING-FDROID-AI-ASSISTANT": "data/mined-fdroid-ai-assistant-20261225.json",
    "MINING-TERMUX-TASKER-AUTOMATION": "data/mined-termux-tasker-automation-20261225.json",
    "MINING-NPM-OPENCODE-PLUGIN": "data/mined-npm-opencode-plugin-20261225.json",
    "MINING-FREE-LLM-NOKEY": "data/mined-free-llm-nokey-20261225.json",
    "MINING-OLLAMA-TERMUX": "data/mined-ollama-termux-20261225.json",
    "MINING-TERMUX-MCP-SERVER": "data/mined-termux-mcp-server-20261225.json",
    "MINING-WEBADB-ANDROID": "data/mined-webadb-android-20261225.json",
    "MINING-ANDROID-PHONE-AGENT": "data/mined-android-phone-agent-20261225.json",
    "MINING-ANDROID-AI-CODING-APP": "data/mined-android-ai-coding-app-20261225.json",
    "MINING-LOCAL-AI-SERVER-ANDROID": "data/mined-local-ai-server-android-20261225.json",
    "MINING-MCP-ANDROID-SMS-NOTIFY": "data/mined-mcp-android-sms-notify-20261225.json",
    "MINING-LOCAL-TERMUX-TOOLS": "data/mined-local-termux-tools-20261225.json",
    "MINING-CODESERVER-TERMUX": "data/mined-codeserver-termux-20261225.json",
    "MINING-PROOT-DISTRO-GUI": "data/mined-proot-distro-gui-20261225.json",
    "MINING-NPM-SCRCPY-WEB": "data/mined-npm-scrcpy-web-20261225.json",
    "MINING-TERMUX-API-TOOLS": "data/mined-termux-api-tools-20261225.json",
    "MINING-ANDROID-REMOTE-WEB": "data/mined-android-remote-web-20261225.json",
    "MINING-LLAMACPP-ANDROID": "data/mined-llamacpp-android-20261225.json",
    "MINING-AI-SHELL-TERMUX": "data/mined-ai-shell-termux-20261225.json",
    "MINING-FREE-API-PROVIDER-LIST": "data/mined-free-api-provider-list-20261225.json",
    "MINING-ANDROID-REMOTE-CONTROL": "data/mined-android-remote-control-20261225.json",
    "MINING-WEB-TERMINAL-TOOLS": "data/mined-web-terminal-tools-20261225.json",
    "MINING-TERMUX-DESKTOP-ENV": "data/mined-termux-desktop-env-20261225.json",
    "MINING-MCP-BROWSER-AUTOMATION": "data/mined-mcp-browser-automation-20261225.json",
    "MINING-PROMPT-LIBRARY-WEB": "data/mined-prompt-library-web-20261225.json",
    "MINING-LLM-GATEWAY-DASHBOARD": "data/mined-llm-gateway-dashboard-20261225.json",
    "MINING-NPM-LLM-ROUTER": "data/mined-npm-llm-router-20261225.json",
    "MINING-ANDROID-DEVICE-DASHBOARD": "data/mined-android-device-dashboard-20261225.json",
    "MINING-MCP-AGENT-TOOLS": "data/mined-mcp-agent-tools-20261225.json",
    "MINING-LOCAL-DPKG-RELEVANT": "data/mined-local-dpkg-relevant-20261225.json",
    "MINING-NPM-TERMUX-API-SERVER": "data/mined-npm-termux-api-server-20261225.json",
    "MINING-LLM-OBSERVABILITY-SELFHOSTED": "data/mined-llm-observability-selfhosted-20261225.json",
    "MINING-LLM-GUARDRAILS-OSS": "data/mined-llm-guardrails-oss-20261225.json",
    "MINING-LLM-SEMANTIC-CACHE": "data/mined-llm-semantic-cache-20261225.json",
    "MINING-MCP-REGISTRY": "data/mined-mcp-registry-20261225.json",
    "MINING-LLM-RATE-LIMIT-QUOTA": "data/mined-llm-rate-limit-quota-20261225.json",
    "MINING-AI-AGENT-SANDBOX": "data/mined-ai-agent-sandbox-20261225.json",
    "MINING-WORKFLOW-AUTOMATION-SELFHOSTED": "data/mined-workflow-automation-selfhosted-20261225.json",
    "MINING-LLM-EVALS-FRAMEWORK": "data/mined-llm-evals-framework-20261225.json",
    "MINING-LOCAL-RAG-SERVER": "data/mined-local-rag-server-20261225.json",
    "MINING-BROWSER-USE-COMPUTER-AGENT": "data/mined-browser-use-computer-agent-20261225.json",
    "MINING-SHIZUKU-ANDROID-AUTOMATION": "data/mined-shizuku-android-automation-20261225.json",
    "MINING-OPENAI-TTS-SERVER": "data/mined-openai-tts-server-20261225.json",
    "MINING-SYSTEM-MONITOR-MCP-SERVER": "data/mined-system-monitor-mcp-server-20261225.json",
    "MINING-SELFHOSTED-PUSH-NOTIFICATION": "data/mined-selfhosted-push-notification-20261225.json",
    "MINING-EMAIL-CALENDAR-MCP": "data/mined-email-calendar-mcp-20261225.json",
    "MINING-OPENAI-STT-SERVER": "data/mined-openai-stt-server-20261225.json",
    "MINING-UIAUTOMATOR-ANDROID-AUTOMATION": "data/mined-uiautomator-android-automation-20261225.json",
    "MINING-SELFHOSTED-SEARCH-SEARXNG": "data/mined-selfhosted-search-searxng-20261225.json",
    "MINING-AGENT-KNOWLEDGE-GRAPH-MEMORY": "data/mined-agent-knowledge-graph-memory-20261225.json",
    "MINING-SQLITE-MCP-SERVER": "data/mined-sqlite-mcp-server-20261225.json",
    "MINING-SELFHOSTED-CODE-EXECUTION-SANDBOX": "data/mined-selfhosted-code-execution-sandbox-20261226.json",
    "MINING-QDRANT-MCP-SERVER": "data/mined-qdrant-mcp-server-20261226.json",
    "MINING-PLAYWRIGHT-MCP-BROWSER-AUTOMATION": "data/mined-playwright-mcp-browser-automation-20261226.json",
    "MINING-MCP-FILESYSTEM-FILES": "data/mined-mcp-filesystem-files-20261226.json",
    "MINING-MCP-GIT-GITHUB": "data/mined-mcp-git-github-20261226.json",
    "MINING-MCP-FILESYSTEM-FILE": "data/mined-mcp-filesystem-file-20261226.json",
    "MINING-MCP-TERMINAL-SHELL-COMMAND": "data/mined-mcp-terminal-shell-command-20261226.json",
    "MINING-MCP-DOCKER-CONTAINER-MANAGEMENT": "data/mined-mcp-docker-container-management-20261226.json",
    "MINING-MCP-KUBERNETES-CLUSTER": "data/mined-mcp-kubernetes-cluster-20261226.json",
    "MINING-MCP-OBSERVABILITY-LOGS-METRICS": "data/mined-mcp-observability-logs-metrics-20261226.json",
    "MINING-MCP-NETWORK-SECURITY-SCANNING": "data/mined-mcp-network-security-scanning-20261226.json",
    "MINING-MCP-CLOUD-AWS-GCP-AZURE": "data/mined-mcp-cloud-aws-gcp-azure-20261226.json",
    "MINING-MCP-DEPENDENCY-MANAGEMENT-PACKAGES": "data/mined-mcp-dependency-management-packages-20261226.json",
    "MINING-MCP-API-TESTING-POSTMAN": "data/mined-mcp-api-testing-postman-20261226.json",
    "MINING-MCP-AI-CODE-REVIEW": "data/mined-mcp-ai-code-review-20261226.json",
    "MINING-MCP-TEXT-TO-SPEECH-TTS": "data/mined-mcp-text-to-speech-tts-20261226.json",
    "MINING-MCP-SPEECH-TO-TEXT-STT": "data/mined-mcp-speech-to-text-stt-20261226.json",
    "MINING-MCP-VIDEO-GENERATION": "data/mined-mcp-video-generation-20261226.json",
    "MINING-MCP-IMAGE-GENERATION": "data/mined-mcp-image-generation-20261226.json",
    "MINING-MCP-OBSIDIAN-NOTES": "data/mined-mcp-obsidian-notes-20261226.json",
    "MINING-MCP-LINEAR": "data/mined-mcp-linear-20261226.json",
    "MINING-MCP-FIGMA-DESIGN": "data/mined-mcp-figma-design-20261226.json",
    "MINING-MCP-SUPABASE": "data/mined-mcp-supabase-20261226.json",
    "MINING-MCP-TERRAFORM-INFRA": "data/mined-mcp-terraform-infra-20261226.json",
    "MINING-MCP-ELASTICSEARCH-SEARCH": "data/mined-mcp-elasticsearch-search-20261226.json",
    "MINING-MCP-MONGODB-ATLAS": "data/mined-mcp-mongodb-atlas-20261226.json",
    "MINING-MCP-NEO4J-GRAPH": "data/mined-mcp-neo4j-graph-20261226.json",
    "MINING-MCP-GITLAB": "data/mined-mcp-gitlab-20261226.json",
    "MINING-MCP-STRIPE-PAYMENTS": "data/mined-mcp-stripe-payments-20261226.json",
    "MINING-MCP-DOCKER-KUBERNETES": "data/mined-mcp-docker-kubernetes-20261226.json",
    "MINING-MCP-OBSIDIAN-NOTES": "data/mined-mcp-obsidian-notes-20261226.json",
    "MINING-MCP-SECURITY-VULNERABILITY": "data/mined-mcp-security-vulnerability-20261226.json",
    "MINING-MCP-DATABASE-SQL": "data/mined-mcp-database-sql-20261226.json",
    "MINING-MCP-EMAIL-CALENDAR": "data/mined-mcp-email-calendar-20261226.json",
    "MINING-MCP-GIT-GITHUB": "data/mined-mcp-git-github-20261226.json",
    "MINING-MCP-SSH-REMOTE-TERMINAL": "data/mined-mcp-ssh-remote-terminal-20261226.json",
    "MINING-MCP-VECTOR-DATABASE-EMBEDDING": "data/mined-mcp-vector-database-embedding-20261226.json",
    "MINING-MCP-CODE-EXECUTION-SANDBOX": "data/mined-mcp-code-execution-sandbox-20261226.json",
    "MINING-MCP-BROWSER-AUTOMATION-WEB-SCRAPING": "data/mined-mcp-browser-automation-web-scraping-20261226.json",
    "MINING-MCP-FILESYSTEM-FILE-OPERATIONS": "data/mined-mcp-filesystem-file-operations-20261226.json",
    "MINING-MCP-GITHUB-GIT-VERSION-CONTROL": "data/mined-mcp-github-git-version-control-20261226.json",
    "MINING-MCP-DATABASE-SQL-POSTGRES-MYSQL": "data/mined-mcp-database-sql-postgres-mysql-20261226.json",
    "MINING-MCP-SLACK-DISCORD": "data/mined-mcp-slack-discord-20261226.json",
    "MINING-MCP-MONITORING-METRICS-PROMETHEUS": "data/mined-mcp-monitoring-metrics-prometheus-20261226.json",
    "MINING-MCP-KNOWLEDGE-GRAPH": "data/mined-mcp-knowledge-graph-20261226.json",
    "MINING-MCP-TESTING-QA-AUTOMATION": "data/mined-mcp-testing-qa-automation-20261226.json",
    "MINING-MCP-ANALYTICS-DATA": "data/mined-mcp-analytics-data-20261226.json",
    "MINING-MCP-CLOUD-AWS-AZURE": "data/mined-mcp-cloud-aws-azure-20261226.json",
    "MINING-MCP-AI-AGENT-ORCHESTRATION": "data/mined-mcp-ai-agent-orchestration-20261226.json",
    "MINING-MCP-WORKFLOW-AUTOMATION": "data/mined-mcp-workflow-automation-20261226.json",
    "MINING-MCP-IMAGE-GENERATION": "data/mined-mcp-image-generation-20261226.json",
    "MINING-MCP-WEB-SCRAPING": "data/mined-mcp-web-scraping-20261226.json",
    "MINING-MCP-SEARCH-ENGINES": "data/mined-mcp-search-engines-20261226.json",
    "MINING-MCP-NOTION-CONFLUENCE": "data/mined-mcp-notion-confluence-20261226.json",
    "MINING-MCP-POSTGRES-MYSQL-DATABASE": "data/mined-mcp-postgres-mysql-database-20261226.json",
    "MINING-MCP-SLACK-DISCORD-TELEGRAM": "data/mined-mcp-slack-discord-telegram-20261226.json",
    "MINING-MCP-PDF-DOCUMENT-CONVERTER": "data/mined-mcp-pdf-document-converter-20261226.json",
    "MINING-MCP-EMAIL-GMAIL-IMAP-SMTP": "data/mined-mcp-email-gmail-imap-smtp-20261226.json",
    "MINING-MCP-GITLAB-GITEA": "data/mined-mcp-gitlab-gitea-20261226.json",
    "MINING-MCP-CALENDAR-GOOGLE-OUTLOOK": "data/mined-mcp-calendar-google-outlook-20261226.json",
    "MINING-MCP-BROWSER-AUTOMATION-PUPPETEER": "data/mined-mcp-browser-automation-puppeteer-20261226.json",
    "MINING-MCP-MEMORY-KNOWLEDGE-GRAPH": "data/mined-mcp-memory-knowledge-graph-20261226.json",
    "MINING-MCP-SHELL-COMMAND": "data/mined-mcp-shell-command-20261226.json",
    "MINING-MCP-REDIS-CACHE": "data/mined-mcp-redis-cache-20261226.json",
    "MINING-MCP-PROMETHEUS-GRAFANA-MONITORING": "data/mined-mcp-prometheus-grafana-monitoring-20261226.json",
    "MINING-MCP-SCREENSHOT-CAPTURE-SCREEN": "data/mined-mcp-screenshot-capture-screen-20261226.json",
    "MINING-MCP-DESKTOP-AUTOMATION-COMPUTER-USE": "data/mined-mcp-desktop-automation-computer-use-20261226.json",
    "MINING-MCP-EMAIL-GMAIL-SMTP": "data/mined-mcp-email-gmail-smtp-20261226.json",
    "MINING-MCP-CALENDAR-GOOGLE-CALENDAR": "data/mined-mcp-calendar-google-calendar-20261226.json",
    "MINING-MCP-TRANSLATION-LANGUAGE": "data/mined-mcp-translation-language-20261226.json",
    "MINING-MCP-WEATHER-FORECAST": "data/mined-mcp-weather-forecast-20261226.json",
    "MINING-MCP-PDF-MARKDOWN-DOCX": "data/mined-mcp-pdf-markdown-docx-20261226.json",
    "MINING-MCP-IMAGE-GENERATION": "data/mined-mcp-image-generation-20261226.json",
    "MINING-LOCAL-AI-STACK": "data/mined-local-ai-stack-20261225.json",
    "MINING-TERMUX-WEBUI": "data/mined-termux-webui-20261225.json",
    "MINING-LOCAL-PROJECTS": "data/mined-local-projects-20261225.json",
    "MINING-TERMUX-AI-CHAT": "data/mined-termux-ai-chat-20261225.json",
    "MINING-NPM-TERMUX-AGENT": "data/mined-npm-termux-agent-20261225.json",
    "MINING-FREE-NOKEY-API": "data/mined-free-nokey-api-20261225.json",
    "MINING-OSS-AI-PROVIDER": "data/mined-oss-ai-provider-20261225.json",
    "MINING-SELFHOSTED-LLM-PROVIDER": "data/mined-selfhosted-llm-provider-20261225.json",
    "MINING-AI-PROVIDER-GATEWAY-PY": "data/mined-ai-provider-gateway-py-20261225.json",
    "MINING-OSS-AI-PROVIDER-FREE": "data/mined-oss-ai-provider-free-20261225.json",
    "MINING-LLM-PROVIDER-ROUTER": "data/mined-llm-provider-router-20261225.json",
    "MINING-OSS-AI-GATEWAY": "data/mined-oss-ai-gateway-20261225.json",
    "MINING-LLM-PROXY-OSS": "data/mined-llm-proxy-oss-20261225.json",
    "MINING-OPENAI-COMPAT-PROVIDER": "data/mined-openai-compat-provider-20261225.json",
    "MINING-OSS-AI-PROVIDER-REPORT": "data/mined-oss-ai-provider-report-20261225.md",
    "MINING-MONGODB-MCP": "data/mined-mongodb-mcp-20261225.json",
    "MINING-DEEPAI": "data/mined-deepai-20261225.json",
    "MINING-CODERABBIT": "data/mined-coderabbit-20261225.json",
    "MINING-OMNIROUTE": "data/mined-omniroute-20261225.json",
    "MINING-REQUESTY": "data/mined-requesty-20261225.json",
    "MINING-APINEX": "data/mined-apinex-20261225.json",
    "MINING-FREEAPI-LLM": "data/mined-freeapi-llm-20261225.json",
    "MINING-NPM-TARGET-PROVIDERS": "data/mined-npm-target-providers-20261225.json",
    "MINING-LOCAL-PROVIDER-REFS": "data/mined-local-provider-refs-20261225.json",
    "MINING-OPENROUTER-ALTS": "data/mined-openrouter-alts-20261225.json",
    "MINING-FREE-LLM-AGGREGATOR": "data/mined-free-llm-aggregator-20261225.json",
    "MINING-LITELLM-ALTS": "data/mined-litellm-alts-20261225.json",
    "MINING-AWESOME-FREE-LLM": "data/mined-awesome-free-llm-20261225.json",
    "MINING-FREE-PROVIDER-LISTS": "data/mined-free-provider-lists-20261225.json",
    "MINING-G4F-PROVIDERS": "data/mined-g4f-providers-20261225.json",
    "MINING-OMNIROUTE-DB-SHAPE": "data/mined-omniroute-db-shape-20261225.json",
    "MINING-NPM-FREE-PROVIDER": "data/mined-npm-free-provider-20261225.json",
    "MINING-AI-CODING-CLI-OSS": "data/mined-ai-coding-cli-oss-20261225.json",
    "MINING-OPENAI-COMPAT-PROXY": "data/mined-openai-compat-proxy-20261225.json",
    "MINING-GEMINI-PROXY": "data/mined-gemini-proxy-20261225.json",
    "MINING-FREE-TIER-PROVIDER": "data/mined-free-tier-provider-20261225.json",
    "MINING-TARGET-LOCAL-PRESENCE": "data/mined-target-local-presence-20261225.json",
    "MINING-CODE-REVIEW-OSS": "data/mined-code-review-oss-20261225.json",
    "MINING-FREE-INFERENCE-GATEWAY": "data/mined-free-inference-gateway-20261225.json",
    "MINING-WEB-FREE-LLM-SOURCES": "data/mined-web-free-llm-sources-20261225.json",
    "MINING-FREEAPI-APIHUB": "data/mined-freeapi-apihub-20261225.json",
    "MINING-OMNIROUTE-MODELS": "data/mined-omniroute-models-20261225.json",
    "MINING-CLI-BINS-TARGETS": "data/mined-cli-bins-targets-20261225.json",
    "MINING-OPENCODE-FREE-MODELS": "data/mined-opencode-free-models-20261225.json",
    "MINING-LLM-ROUTER-OSS": "data/mined-llm-router-oss-20261225.json",
    "MINING-OPENROUTER-PROXY": "data/mined-openrouter-proxy-20261225.json",
    "MINING-DEEPSEEK-FREE": "data/mined-deepseek-free-20261225.json",
    "MINING-GITHUB-MODELS-FREE": "data/mined-github-models-free-20261225.json",
    "MINING-GH-AUTH-STATUS": "data/mined-gh-auth-status-20261225.json",
    "MINING-REQUESTY-GH": "data/mined-requesty-gh-20261225.json",
    "MINING-NPM-MONGODB-MCP": "data/mined-npm-mongodb-mcp-20261225.json",
    "MINING-NPM-CODERABBIT": "data/mined-npm-coderabbit-20261225.json",
    "MINING-SELFHOSTED-AI-DASHBOARD": "data/mined-selfhosted-ai-dashboard-20261225.json",
    "MINING-AI-SDK-GATEWAY": "data/mined-ai-sdk-gateway-20261225.json",
    "MINING-FDROID-AI-CHAT": "data/mined-fdroid-ai-chat-20261225.json",
    "MINING-GITHUB-MODELS-DEADEND": "data/mined-github-models-deadend-20261225.json",
    "MINING-GOOGLE-AISTUDIO-FREE": "data/mined-google-aistudio-free-20261225.json",
    "MINING-POLLINATIONS-VERIFIED": "data/mined-pollinations-verified-20261225.json",
    "MINING-AIHORDE-VERIFIED": "data/mined-aihorde-verified-20261225.json",
    "MINING-FREE-LLM-RESOURCES": "data/mined-free-llm-resources-20261225.json",
    "MINING-LOCAL-COPILOT-REFS": "data/mined-local-copilot-refs-20261225.json",
    "MINING-OMNIROUTE-LIVE-TEST": "data/mined-omniroute-live-test-20261225.json",
    "MINING-FREE-AI-GATEWAY-SELFHOSTED": "data/mined-free-ai-gateway-selfhosted-20261225.json",
    "MINING-GITHUB-OMNI-NAME": "data/mined-github-omni-name-20261225.json",
    "MINING-TERMUX-AI-DASHBOARD": "data/mined-termux-ai-dashboard-20261225.json",
    "MINING-OPENCODE-PLUGIN-FREEAPI": "data/mined-opencode-plugin-freeapi-20261225.json",
    "MINING-ANDROID-LLM-AGENT": "data/mined-android-llm-agent-20261225.json",
    "MINING-AWESOME-AI-PROVIDERS": "data/mined-awesome-ai-providers-20261225.json",
    "MINING-COPILOT-PROXY-FREE": "data/mined-copilot-proxy-free-20261225.json",
    "MINING-GROQ-ALT-FREE": "data/mined-groq-alt-free-20261225.json",
    "MINING-CF-WORKER-LLM-PROXY": "data/mined-cf-worker-llm-proxy-20261225.json",
    "MINING-FREE-OPENAI-NOKEY": "data/mined-free-openai-nokey-20261225.json",
    "MINING-MOBILE-WEB-TERMINAL-DASH": "data/mined-mobile-web-terminal-dash-20261225.json",
    "MINING-PY-WEB-FILEMGR": "data/mined-py-web-filemgr-20261225.json",
    "MINING-NPM-TERMUX-API-MCP": "data/mined-npm-termux-api-mcp-20261225.json",
    "MINING-SINGLEFILE-LLM-CHATUI": "data/mined-singlefile-llm-chatui-20261225.json",
    "MINING-PUTER-FREE-AI": "data/mined-puter-free-ai-20261225.json",
    "MINING-TAILSCALE-TERMUX": "data/mined-tailscale-termux-20261225.json",
    "MINING-TERMUX-TASKER-PLUGIN": "data/mined-termux-tasker-plugin-20261225.json",
    "MINING-LOCAL-TERMUX-ADDONS": "data/mined-local-termux-addons-20261225.json",
    "MINING-TERMUX-SMS-BOT": "data/mined-termux-sms-bot-20261225.json",
    "MINING-LOCAL-HOME-PROJECTS": "data/mined-local-home-projects-20261225.json",
    "MINING-OLLAMA-TERMUX-UI": "data/mined-ollama-termux-ui-20261225.json",
    "MINING-WHISPER-TERMUX-STT": "data/mined-whisper-termux-stt-20261225.json",
    "MINING-TERMUX-CAMERA-AUTOMATION": "data/mined-termux-camera-automation-20261225.json",
    "MINING-NPM-OPENAI-PROXY-GATEWAY": "data/mined-npm-openai-proxy-gateway-20261225.json",
    "MINING-CF-WORKERS-AI-FREE": "data/mined-cf-workers-ai-free-20261225.json",
    "MINING-GITLAB-TERMUX-AI": "data/mined-gitlab-termux-ai-20261225.json",
    "MINING-WEBSEARCH-TERMUX-AI-AGENTS": "data/mined-websearch-termux-ai-agents-20261225.json",
    "MINING-TERMUX-API-SCRIPTS": "data/mined-termux-api-scripts-20261225.json",
    "MINING-ANDROID-OLLAMA-ASSISTANT": "data/mined-android-ollama-assistant-20261225.json",
    "MINING-SCRCPY-WEB-ANDROID": "data/mined-scrcpy-web-android-20261225.json",
    "MINING-FDROID-TERMUX-ADDONS": "data/mined-fdroid-termux-addons-20261225.json",
    "MINING-TERMUX-API-PYTHON": "data/mined-termux-api-python-20261225.json",
    "MINING-SOLUTION-REPORT": "data/mined-solution-report-20261225.md",
    "MINING-TARGETS-REPORT": "data/mined-targets-20261225.md",
    "MINING-WAKEWORD-ANDROID": "data/mined-wakeword-android-20261225.json",
    "MINING-OPENCODE-FREE-PROVIDER": "data/mined-opencode-free-provider-20261225.json",
    "MINING-POCKETPAL-ANDROID": "data/mined-pocketpal-android-20261225.json",
    "MINING-ANDROID-ACCESSIBILITY-MCP": "data/mined-android-accessibility-mcp-20261225.json",
    "MINING-TERMUX-BOOT": "data/mined-termux-boot-20261225.json",
    "MINING-TERMUX-TASKER": "data/mined-termux-tasker-20261225.json",
    "MINING-TERMUX-LOCAL-AUTOMATION": "data/mined-termux-local-automation-20261225.json",
    "MINING-ANDROID-SMS-CALL-MCP": "data/mined-android-sms-call-mcp-20261225.json",
    "MINING-SCRCPY-MCP": "data/mined-scrcpy-mcp-20261225.json",
    "MINING-LOCAL-BINS": "data/mined-local-bins-20261225.json",
    "MINING-AGENT-ZERO-TERMUX": "data/mined-agent-zero-termux-20261225.json",
    "MINING-LLM-ROUTER-LIGHT": "data/mined-llm-router-light-20261225.json",
    "MINING-TERMUX-SSH-MCP": "data/mined-termux-ssh-mcp-20261225.json",
    "MINING-MOBILE-WEB-TERMINAL": "data/mined-mobile-web-terminal-20261225.json",
    "MINING-REMOTE-ACCESS": "data/mined-remote-access-20261225.json",
    "MINING-AI-AGENT-BROWSER-OBSCURA": "data/mined-ai-agent-browser-obscura-20261226.json",
    "MINING-AI-AGENT-BROWSER-CDP": "data/mined-ai-agent-browser-cdp-20261226.json",
    "MINING-ANDROID-WEBVIEW-MCP-20261226": "data/mined-android-webview-mcp-20261226.json",
    "MINING-BROWSER-LLM-AGENT-AUTOMATION-20261226": "data/mined-browser-llm-agent-automation-20261226.json",
    "MINING-MCP-ANDROID-PHONE-CONTROL-20261226": "data/mined-mcp-android-phone-control-20261226.json",
    "MINING-MCP-WEAVIATE-VECTOR-20261226": "data/mined-mcp-weaviate-vector-20261226.json",
    "MINING-MCP-QDRANT-20261226": "data/mined-mcp-qdrant-20261226.json",
    "MINING-MCP-QDRANT-MILVUS-VECTOR-20261226": "data/mined-mcp-qdrant-milvus-vector-20261226.json",
    "MINING-TERMUX-AI-AGENT-SELFHOSTED-20261226": "data/mined-termux-ai-agent-selfhosted-20261226.json",
    "MINING-MCP-WHATSAPP-20261226": "data/mined-mcp-whatsapp-20261226.json",
    "MINING-MCP-TELEGRAM-20261226": "data/mined-mcp-telegram-20261226.json",
    "MINING-MCP-HOME-ASSISTANT-20261226": "data/mined-mcp-home-assistant-20261226.json",
    "MINING-MCP-GOOGLE-DRIVE-20261226": "data/mined-mcp-google-drive-20261226.json",
    "MINING-MCP-YOUTUBE-20261226": "data/mined-mcp-youtube-20261226.json",
    "MINING-MCP-RSS-FEED-20261226": "data/mined-mcp-rss-feed-20261226.json",
    "MINING-MCP-CRYPTO-BLOCKCHAIN-20261226": "data/mined-mcp-crypto-blockchain-20261226.json",
    "MINING-MCP-MAPS-LOCATION-20261226": "data/mined-mcp-maps-location-20261226.json",
    "MINING-MCP-PLAYWRIGHT-AUTOMATION-20261226": "data/mined-mcp-playwright-automation-20261226.json",
    "MINING-MCP-SQLITE-LOCAL-20261226": "data/mined-mcp-sqlite-local-20261226.json",
    "MINING-MCP-SQLITE-20261226": "data/mined-mcp-sqlite-20261226.json",
    "MINING-MCP-JIRA-20261226": "data/mined-mcp-jira-20261226.json",
    "MINING-MCP-AIRTABLE-20261226": "data/mined-mcp-airtable-20261226.json",
    "MINING-MCP-CLOUDFLARE-20261226": "data/mined-mcp-cloudflare-20261226.json",
    "MINING-MCP-VERCEL-DEPLOY-20261226": "data/mined-mcp-vercel-deploy-20261226.json",
    "MINING-MCP-OFFICIAL-REFERENCE-SERVERS-20261226": "data/mined-mcp-official-reference-servers-20261226.json",
    "MINING-NPM-MCP-TERMUX-ANDROID-20261226": "data/mined-npm-mcp-termux-android-20261226.json",
    "MINING-FDROID-AI-ASSISTANT-20261226": "data/mined-fdroid-ai-assistant-20261226.json",
    "MINING-FDROID-TERMUX-20261226": "data/mined-fdroid-termux-20261226.json",
    "MINING-TERMUX-AI-CODING-AGENT-20261226": "data/mined-termux-ai-coding-agent-20261226.json",
    "MINING-MCP-REDDIT-20261226": "data/mined-mcp-reddit-20261226.json",
    "MINING-MCP-ARXIV-20261226": "data/mined-mcp-arxiv-20261226.json",
    "MINING-MCP-NOTION-20261226": "data/mined-mcp-notion-20261226.json",
    "MINING-MCP-TODOIST-TASKS-20261226": "data/mined-mcp-todoist-tasks-20261226.json",
    "MINING-MCP-SPOTIFY-MUSIC-20261227": "data/mined-mcp-spotify-music-20261227.json",
    "MINING-MCP-OPENAPI-SWAGGER-20261227": "data/mined-mcp-openapi-swagger-20261227.json",
    "MINING-MCP-SOCIAL-BLUESKY-MASTODON-20261227": "data/mined-mcp-social-bluesky-mastodon-20261227.json",
    "MINING-MCP-LINKEDIN-20261227": "data/mined-mcp-linkedin-20261227.json",
    "MINING-AI_AGGREGATORS_20261225": "data/mined-ai-aggregators-20261225.json",
    "MINING-AI_PHONE_AGENT_20261225": "data/mined-ai-phone-agent-20261225.json",
    "MINING-ANDROID_LOGCAT_WEB_20261225": "data/mined-android-logcat-web-20261225.json",
    "MINING-ANDROID_TERMINAL_DASHBOARD_20261225": "data/mined-android-terminal-dashboard-20261225.json",
    "MINING-ANDROID_VNC_NOROOT_20261225": "data/mined-android-vnc-noroot-20261225.json",
    "MINING-CLI_FREE_PROVIDER_20261225": "data/mined-cli-free-provider-20261225.json",
    "MINING-CLOUDFLARE_AI_GATEWAY_20261225": "data/mined-cloudflare-ai-gateway-20261225.json",
    "MINING-COPILOT_ALT_FREE_PROXY_20261225": "data/mined-copilot-alt-free-proxy-20261225.json",
    "MINING-COPILOT_PROXY_OSS_20261225": "data/mined-copilot-proxy-oss-20261225.json",
    "MINING-DROIDVNC_REMOTE_20261225": "data/mined-droidvnc-remote-20261225.json",
    "MINING-EMBEDDED_DB_PYTHON_20261225": "data/mined-embedded-db-python-20261225.json",
    "MINING-FDROID_LLM_20261225": "data/mined-fdroid-llm-20261225.json",
    "MINING-FREE_IMAGE_AI_20261225": "data/mined-free-image-ai-20261225.json",
    "MINING-FREE_LLM_SOLUTIONS_20261225": "data/mined-free-llm-solutions-20261225.json",
    "MINING-FREE_NOCARD_LLM_20261225": "data/mined-free-nocard-llm-20261225.json",
    "MINING-FREE_OPENROUTER_ALT_20261225": "data/mined-free-openrouter-alt-20261225.json",
    "MINING-FRP_TERMUX_TUNNEL_20261225": "data/mined-frp-termux-tunnel-20261225.json",
    "MINING-GATEWAY_TERMUX_FREE_20261225": "data/mined-gateway-termux-free-20261225.json",
    "MINING-KILO_CLI_20261225": "data/mined-kilo-cli-20261225.json",
    "MINING-LIGHTWEIGHT_CHATGPT_UI_20261225": "data/mined-lightweight-chatgpt-ui-20261225.json",
    "MINING-LOCAL_TTS_ANDROID_20261225": "data/mined-local-tts-android-20261225.json",
    "MINING-MCP_ANDROID_FILEMANAGER_20261225": "data/mined-mcp-android-filemanager-20261225.json",
    "MINING-MCP_ANDROID_NOTIFY_LISTENER_20261225": "data/mined-mcp-android-notify-listener-20261225.json",
    "MINING-MCP_CALENDAR_ICAL_EVENTS_20261226": "data/mined-mcp-calendar-ical-events-20261226.json",
    "MINING-MCP_CALENDAR_SCHEDULE_CRON_20261226": "data/mined-mcp-calendar-schedule-cron-20261226.json",
    "MINING-MCP_FILE_SYSTEM_STORAGE_20261226": "data/mined-mcp-file-system-storage-20261226.json",
    "MINING-MCP_IMAGE_VISION_MEDIA_20261226": "data/mined-mcp-image-vision-media-20261226.json",
    "MINING-MCP_MESSAGING_20261225": "data/mined-mcp-messaging-20261225.json",
    "MINING-MCP_MONITORING_GRAFANA_20261226": "data/mined-mcp-monitoring-grafana-20261226.json",
    "MINING-MCP_NOTIFICATION_SLACK_DISCORD_20261226": "data/mined-mcp-notification-slack-discord-20261226.json",
    "MINING-MCP_PACKAGE_MANAGER_NPM_PYPI_20261226": "data/mined-mcp-package-manager-npm-pypi-20261226.json",
    "MINING-MCP_SEARCH_ENGINE_TAVILY_BRAVE_20261226": "data/mined-mcp-search-engine-tavily-brave-20261226.json",
    "MINING-MCP_SENTRY_ERROR_TRACKING_20261226": "data/mined-mcp-sentry-error-tracking-20261226.json",
    "MINING-MCP_SUPABASE_FIREBASE_BACKEND_20261226": "data/mined-mcp-supabase-firebase-backend-20261226.json",
    "MINING-MCP_TERMINAL_SHELL_COMMAND_EXECUTION_20261226": "data/mined-mcp-terminal-shell-command-execution-20261226.json",
    "MINING-MCP_VECTOR_DB_20261226": "data/mined-mcp-vector-db-20261226.json",
    "MINING-MONGO_LOCAL_ALTS_20261225": "data/mined-mongo-local-alts-20261225.json",
    "MINING-NANOBOT_PICOCLAW_20261225": "data/mined-nanobot-picoclaw-20261225.json",
    "MINING-NPM_OSS_LLM_PROVIDER_20261225": "data/mined-npm-oss-llm-provider-20261225.json",
    "MINING-OPEN_INTERPRETER_TERMUX_20261225": "data/mined-open-interpreter-termux-20261225.json",
    "MINING-OSS_LLM_INFERENCE_20261225": "data/mined-oss-llm-inference-20261225.json",
    "MINING-POLLINATIONS_20261225": "data/mined-pollinations-20261225.json",
    "MINING-PROMPT_COMPRESS_20261225": "data/mined-prompt-compress-20261225.json",
    "MINING-PROOT_AI_20261225": "data/mined-proot-ai-20261225.json",
    "MINING-PUTER_FREEAPI_20261225": "data/mined-puter-freeapi-20261225.json",
    "MINING-REQUESTY_ALTS_20261225": "data/mined-requesty-alts-20261225.json",
    "MINING-SELFHOSTED_AI_CHAT_MOBILEUI_20261225": "data/mined-selfhosted-ai-chat-mobileui-20261225.json",
    "MINING-SELFHOSTED_VECTOR_DB_AGENT_MEMORY_20261226": "data/mined-selfhosted-vector-db-agent-memory-20261226.json",
    "MINING-TERMUX_API_MCP_PY_20261225": "data/mined-termux-api-mcp-py-20261225.json",
    "MINING-TERMUX_BOOT_STARTUP_20261225": "data/mined-termux-boot-startup-20261225.json",
    "MINING-TERMUX_BOOT_SVC_20261225": "data/mined-termux-boot-svc-20261225.json",
    "MINING-TERMUX_FILEMANAGER_WEBUI_20261225": "data/mined-termux-filemanager-webui-20261225.json",
    "MINING-TERMUX_GUI_XFCE_20261225": "data/mined-termux-gui-xfce-20261225.json",
    "MINING-TERMUX_LITELLM_NORUST_20261225": "data/mined-termux-litellm-norust-20261225.json",
    "MINING-TERMUX_LLM_PROXY_NORUST_20261225": "data/mined-termux-llm-proxy-norust-20261225.json",
    "MINING-TERMUX_NODE_DASHBOARD_20261225": "data/mined-termux-node-dashboard-20261225.json",
    "MINING-TERMUX_PHONE_MCP_20261225": "data/mined-termux-phone-mcp-20261225.json",
    "MINING-TERMUX_SERVICE_DAEMON_20261225": "data/mined-termux-service-daemon-20261225.json",
    "MINING-TERMUX_SERVICES_20261225": "data/mined-termux-services-20261225.json",
    "MINING-TERMUX_SHORTCUTS_SCRIPTS_20261225": "data/mined-termux-shortcuts-scripts-20261225.json",
    "MINING-TERMUX_WEB_PANEL_20261225": "data/mined-termux-web-panel-20261225.json",
    "MINING-TERMUX_WEBDASH_PWA_20261225": "data/mined-termux-webdash-pwa-20261225.json",
    "MINING-TERMUX_WEBUI_NODE_20261225": "data/mined-termux-webui-node-20261225.json",
    "MINING-TERMUX_WIDGET_ADDON_20261225": "data/mined-termux-widget-addon-20261225.json",
    "MINING-TTYD_TERMUX_WEBTERM_20261225": "data/mined-ttyd-termux-webterm-20261225.json",
    "MINING-TUNNEL_TERMUX_20261225": "data/mined-tunnel-termux-20261225.json",
    "MINING-VERCEL_AI_GATEWAY_ALTS_20261225": "data/mined-vercel-ai-gateway-alts-20261225.json",
    "MINING-WEB_TERMINAL_ANDROID_SELFHOSTED_20261225": "data/mined-web-terminal-android-selfhosted-20261225.json",
    "MINING-CODEBERG_HARVEST_20261227": "data/codeberg_harvest.json",
    "MINING-INSTAGRAM_MINED_20261225": "data/instagram_mined_20261225.json",
    "MINING-INSTAGRAM_PROFILE_DRCINTAS_20261227": "data/mined-instagram-profile-drcintas-20261227.json",
    "MINING-PLAYSTORE_JARVIS_AI_APPS_20261227": "data/mined-playstore-jarvis-ai-apps-20261227.json",
    "MINING-GITHUB_JARVIS_REMAINING_20261227": "data/mined-github-jarvis-remaining-20261227.json",
    "MINING-GITHUB_AGENT_TERMUX_REMAINING_20261227": "data/mined-github-agent-termux-remaining-20261227.json",
    "MINING-SWEEP_GITLAB_RELEVANT_20261227": "data/mined-sweep-gitlab-relevant-20261227.json",
    "MINING-SWEEP_CODEBERG_GITEE_BITBUCKET_20261227": "data/mined-sweep-codeberg-gitee-bitbucket-20261227.json",
    "MINING-AWESOME_REPOS_FOUND_20261227": "data/mined-awesome-repos-found-20261227.json",
    "MINING-GITLAB_HARVEST_HOME_20261227": "data/mined-gitlab-harvest-home-20261227.json",
    "MINING-GITEA_DISROOT_HARVEST_20261227": "data/mined-gitea-disroot-harvest-20261227.json",
    "MINING-HOME_JSON_RELEVANT_EXTRACT_20261227": "data/mined-home-json-relevant-extract-20261227.json",
    "MINING-SITEMAP_KEYWORD_EXTRACT_20261227": "data/mined-sitemap-keyword-extract-20261227.json",
    "MINING-SWEEP_MASTER_RELEVANT_20261227": "data/mined-sweep-master-relevant-20261227.json",
    "MINING-RECOVERY_SESSION_URLS_20261227": "data/mined-recovery-session-urls-20261227.json",
    "MINING-MINE_EVERYTHING_GIT_SOLUTIONS_20261227": "data/mined-mine-everything-git-solutions-20261227.json",
    "MINING-MINE_EVERYTHING_SOCIAL_20261227": "data/mined-mine-everything-social-20261227.json",
    "MINING-MINE_EVERYTHING_MOBILE_INVENTORY_20261227": "data/mined-mine-everything-mobile-inventory-20261227.json",
    "MINING-GIT_SKILLS_TOOLS_TOP_STACK_20261227": "data/mined-git-skills-tools-top-stack-20261227.json",
    "MINING-GIT_SKILLS_TOOLS_REPOS_RELEVANT_20261227": "data/mined-git-skills-tools-repos-relevant-20261227.json",
    "MINING-BLOCKED_SOURCE_ALTERNATES_20261227": "data/mined-blocked-source-alternates-20261227.json",
    "MINING-OPENALTERNATIVE_JARVIS_ALTERNATIVES_20261227": "data/mined-openalternative-jarvis-alternatives-20261227.json",
    "MINING-NEO4J_GCP_AGENT_ALTERNATE_20261227": "data/mined-neo4j-gcp-agent-alternate-20261227.json",
    "MINING-ACODE_20261228": "data/mined-acode-20261228.json",
    "MINING-ACODE_AI_AGENT_20261228": "data/mined-acode_ai_agent-20261228.json",
    "MINING-ACODE_OPENCODE_20261228": "data/mined-acode_opencode-20261228.json",
    "MINING-ACODE_ROUTE_20261228": "data/mined-acode_route-20261228.json",
    "MINING-ANYTHING_LLM_20261228": "data/mined-anything_llm-20261228.json",
    "MINING-GITHUB_BACKUP_20261228": "data/mined-github-backup-20261228.json",
    "MINING-JARVIS_APP_FLUTTER_20261228": "data/mined-jarvis_app_flutter-20261228.json",
    "MINING-JARVIS_BOOT_20261228": "data/mined-jarvis_boot-20261228.json",
    "MINING-JARVIS_GATEWAY_20261228": "data/mined-jarvis_gateway-20261228.json",
    "MINING-JARVIS_GATEWAY_NODE_20261228": "data/mined-jarvis_gateway_node-20261228.json",
    "MINING-JARVIS_MEGA_REPO_20261228": "data/mined-jarvis_mega_repo-20261228.json",
    "MINING-JARVIS_MONOREPO_20261228": "data/mined-jarvis_monorepo-20261228.json",
    "MINING-JARVIS_PLUGINS_20261228": "data/mined-jarvis_plugins-20261228.json",
    "MINING-JARVIS_ROADMAP_20261228": "data/mined-jarvis_roadmap-20261228.json",
    "MINING-JARVIS_SCRIPTS_20261228": "data/mined-jarvis_scripts-20261228.json",
    "MINING-JARVIS_UNIFIED_20261228": "data/mined-jarvis_unified-20261228.json",
    "MINING-LLAMA_CPP_CONFIG_20261228": "data/mined-llama_cpp_config-20261228.json",
    "MINING-MY_AUTOMATOR_20261228": "data/mined-my_automator-20261228.json",
    "MINING-NAS_EXTRA_20261228": "data/mined-nas_extra-20261228.json",
    "MINING-NAS_GET_20261228": "data/mined-nas_get-20261228.json",
    "MINING-NAS_HARNESS_20261228": "data/mined-nas_harness-20261228.json",
    "MINING-NAS_LAPIS_20261228": "data/mined-nas_lapis-20261228.json",
    "MINING-NAS_ROUTE_20261228": "data/mined-nas_route-20261228.json",
    "MINING-NAS_SCRAPLING_20261228": "data/mined-nas_scrapling-20261228.json",
    "MINING-NAS_SKILLZ_20261228": "data/mined-nas_skillz-20261228.json",
    "MINING-OMNIROUTE_20261228": "data/mined-omniroute-20261228.json",
    "MINING-OMNIROUTE_CONFIG_20261228": "data/mined-omniroute_config-20261228.json",
    "MINING-POCKETSTRIKE_AI_20261228": "data/mined-pocketstrike_ai-20261228.json",
    "MINING-PROJECT_GENESIS_20261228": "data/mined-project_genesis-20261228.json",
    "MINING-PROJECT_NAS_20261228": "data/mined-project_nas-20261228.json",
    "MINING-DEEP_SKILLS_AGENTS_CLAUDE_20261228": "data/mined-deep-skills-agents-claude-20261228.json",
}


def read_doc(name):
    """Serve the app's own documentation (allowlisted, never arbitrary files)."""
    key = str(name or "").upper()
    if key in ("LIST", "__LIST__"):
        return {"ok": True, "name": "LIST", "docs": sorted(DOCS_ALLOWED.keys())}
    fn = DOCS_ALLOWED.get(key)
    if not fn:
        raise ValueError("unknown doc")
    p = os.path.join(HERE, fn)
    size = os.path.getsize(p)
    with open(p, encoding="utf-8", errors="replace") as fh:
        content = fh.read(MAX_FILE)
    truncated = size > len(content.encode("utf-8", errors="replace"))
    out = {"ok": True, "name": key, "content": content, "bytes": size}
    if truncated:
        out["truncated"] = True
        out["note"] = f"content capped at {MAX_FILE} chars; use /api/mining/summary or registry for full view"
    return out


def read_skill(name):
    """Read one skill's SKILL.md, sandboxed to SKILLS_DIR."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", name or ""):
        raise ValueError("bad skill name")
    p = safe_under(SKILLS_DIR, name)
    f = os.path.join(p, "SKILL.md")
    if not os.path.isfile(f):
        raise FileNotFoundError("no SKILL.md for " + name)
    with open(f, encoding="utf-8", errors="replace") as fh:
        return {"ok": True, "name": name, "path": os.path.relpath(f, SKILLS_DIR), "content": fh.read(50000)}


SWEEP_REGISTRY = os.path.join(HERE, "data", "related-sweep-20261221", "registry.json")
CATALOG_FILE = os.path.join(HERE, "data", "provider-catalog.json")


def _md_cells(line):
    """Split a markdown table row into cleaned cells (HTML stripped, links kept)."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return cells


def _md_key_url(cell):
    m = re.search(r'href="([^"]+)"', cell)
    return m.group(1) if m else None


def _md_text(cell):
    return re.sub(r"<[^>]+>", "", cell).strip()


def parse_provider_directory(md_text):
    """Parse the awesome-freellm-apis Provider Directory tables into entries.

    Section headings (e.g. "Permanent Free Tiers") become the tier; each table's
    header row maps its columns, so differing table layouts still parse.
    """
    entries = []
    tier = None
    header = None
    in_directory = False
    for line in (md_text or "").splitlines():
        s = line.strip()
        if s.startswith("#"):
            level = len(s) - len(s.lstrip("#"))
            title = s.lstrip("#").strip()
            if "provider directory" in title.lower():
                in_directory = True
            elif level <= 2:
                in_directory = False
            if in_directory:
                tier = title or tier
            header = None
            continue
        if not in_directory:
            continue
        if not s.startswith("|"):
            header = None
            continue
        cells = _md_cells(s)
        if all(set(c) <= set("-: ") for c in cells):
            continue  # separator row
        low = [c.lower() for c in cells]
        if "provider" in low:
            header = low
            continue
        if not header or len(cells) < 4:
            continue
        row = dict(zip(header, cells))
        name = _md_text(row.get("provider", ""))
        if not name:
            continue
        fm = _md_text(row.get("free models", ""))
        try:
            free_models = int(fm)
        except ValueError:
            free_models = None
        entries.append({
            "name": name,
            "tier": tier,
            "free_models": free_models,
            "signup": _md_text(row.get("credit card?") or row.get("credit model") or "") or None,
            "max_context": _md_text(row.get("max context", "")) or None,
            "modalities": _md_text(row.get("modalities", "")) or None,
            "key_url": _md_key_url(row.get("get api key", "")),
        })
    return entries


def provider_catalog():
    """The cached free-LLM provider catalog (built by scripts/build-provider-catalog.py)."""
    try:
        with open(CATALOG_FILE, encoding="utf-8", errors="replace") as fh:
            return json.load(fh)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:160], "providers": []}


def mining_sources_payload():
    """List all MINING-* docs with file existence and item counts."""
    out = {"ok": True, "sources": []}
    for k in sorted(x for x in DOCS_ALLOWED if x.startswith("MINING-")):
        pth = os.path.join(HERE, DOCS_ALLOWED[k])
        item = {"name": k, "file": DOCS_ALLOWED[k], "exists": os.path.exists(pth)}
        if item["exists"]:
            try:
                item["bytes"] = os.path.getsize(pth)
                if pth.endswith(".json"):
                    with open(pth, encoding="utf-8", errors="replace") as fh:
                        d = json.load(fh)
                    if isinstance(d, dict):
                        item["count"] = d.get("count") or len(d.get("items") or d.get("entries") or d.get("results") or [])
                    elif isinstance(d, list):
                        item["count"] = len(d)
            except Exception:
                pass
        out["sources"].append(item)
    out["total"] = len(out["sources"])
    return out


def provider_status_payload():
    """Local provider/CLI status (no secrets)."""
    import shutil, subprocess
    status={'ok':True,'generated':time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    # omniroute
    try:
        req=urllib.request.Request('http://127.0.0.1:20128/api/health', headers={'User-Agent':'jarvis/1.0'})
        with urllib.request.urlopen(req, timeout=3) as r:
            status['omniroute']=json.loads(r.read().decode('utf-8',errors='replace'))
    except Exception as e:
        status['omniroute']={'ok':False,'error':str(e)[:120]}
    # ollama
    status['ollama_installed']=bool(shutil.which('ollama'))
    try:
        r=subprocess.run(['ollama','list'], capture_output=True, text=True, timeout=5)
        lines=[l for l in (r.stdout or '').splitlines() if l.strip()]
        status['ollama_models'] = max(0, len(lines)-1) if lines else 0
    except Exception as e:
        status['ollama_models_error']=str(e)[:120]
    # opencode
    try:
        r=subprocess.run(['opencode','--version'], capture_output=True, text=True, timeout=5)
        status['opencode_version']=(r.stdout or r.stderr or '').strip()[:80]
    except Exception as e:
        status['opencode_version_error']=str(e)[:120]
    # cli agents present
    bins=['aider','codex','goose','pi','cline','crush','droid-proot','cursor-agent-proot','gemini','claude']
    status['cli_agents']={b: bool(shutil.which(b)) for b in bins}
    return status


def mining_targets_payload():
    """Curated view for named targets: omniroute/freeapi/apinex/requesty/mongodb/coderabbit/deepai."""
    report_path = os.path.join(HERE, DOCS_ALLOWED.get("MINING-TARGETS-REPORT",""))
    refs_path = os.path.join(HERE, DOCS_ALLOWED.get("MINING-LOCAL-PROVIDER-REFS",""))
    report = ""
    if os.path.exists(report_path):
        try:
            with open(report_path, encoding='utf-8', errors='replace') as fh:
                report = fh.read()
        except Exception:
            report = ""
    refs = {}
    if os.path.exists(refs_path):
        try:
            with open(refs_path, encoding='utf-8', errors='replace') as fh:
                refs = json.load(fh)
        except Exception:
            refs = {}
    keys = ["omniroute","freeapi","apinex","requesty","mongodb","coderabbit","deepai"]
    sources = []
    for k in sorted(x for x in DOCS_ALLOWED if x.startswith("MINING-")):
        kl=k.lower()
        if any(t in kl for t in keys) or "target" in kl or "provider-ref" in kl:
            sources.append(k)
    return {"ok": True, "targets": keys, "sources": sources, "local_refs": refs, "report_chars": len(report), "report_preview": report[:4000]}


def mining_summary_payload(limit=30):
    """Aggregate top actionable items across MINING-* JSON artifacts."""
    items=[]
    for k in sorted(x for x in DOCS_ALLOWED if x.startswith("MINING-")):
        pth = os.path.join(HERE, DOCS_ALLOWED[k])
        if not os.path.exists(pth) or not pth.endswith('.json'):
            continue
        try:
            with open(pth, encoding='utf-8', errors='replace') as fh:
                d=json.load(fh)
        except Exception:
            continue
        rows = d.get('items') if isinstance(d, dict) else (d if isinstance(d, list) else [])
        for it in rows or []:
            if not isinstance(it, dict):
                continue
            name = it.get('repo') or it.get('name') or it.get('full_name') or it.get('title')
            url = it.get('url') or it.get('html_url') or it.get('link')
            stars = it.get('stars') or it.get('stargazers_count') or 0
            desc = (it.get('desc') or it.get('description') or '')[:140]
            if not name and not url:
                continue
            try:
                stars = int(stars)
            except Exception:
                stars = 0
            items.append({'source':k,'name':name,'url':url,'stars':stars,'desc':desc})
    # dedupe by name/url
    seen=set(); uniq=[]
    for it in sorted(items, key=lambda x:(-x.get('stars',0), (x.get('name') or ''))):
        key=(it.get('url') or it.get('name') or '').lower()
        if not key or key in seen: continue
        seen.add(key); uniq.append(it)
    return {'ok':True,'total_scanned':len(items),'unique':len(uniq),'top':uniq[:max(1,min(int(limit),100))]}


def mining_payload():
    """Mining artifacts: report list (served as docs) + sweep-registry summary."""
    reports = sorted(k for k in DOCS_ALLOWED if k.startswith("MINING-"))
    out = {"ok": True, "reports": reports, "sources_total": len(reports)}
    try:
        with open(SWEEP_REGISTRY, encoding="utf-8", errors="replace") as fh:
            reg = json.load(fh)
        channels = {}
        for e in reg.get("repos", []):
            for c in e.get("channels") or []:
                channels[c] = channels.get(c, 0) + 1
        out["registry"] = {
            "generated": reg.get("generated"),
            "counts": reg.get("counts"),
            "repo_channels": dict(sorted(channels.items(), key=lambda kv: -kv[1])),
        }
    except Exception as exc:  # noqa: BLE001
        out["registry"] = {"error": str(exc)[:160]}
    # termux-mcp mining artifact
    try:
        pth = os.path.join(HERE, "data", "mined-termux-mcp-20261225.json")
        with open(pth, encoding="utf-8", errors="replace") as fh:
            tm = json.load(fh)
        out["termux_mcp"] = {"count": tm.get("count"), "generated": tm.get("generated"), "top": (tm.get("items") or [])[:5]}
    except Exception as exc:  # noqa: BLE001
        out["termux_mcp"] = {"error": str(exc)[:160]}
    # git-skills-tools-research index (external workspace)
    try:
        idx = os.path.expanduser("~/git-skills-tools-research/github_skills_tools_repos.json")
        if os.path.exists(idx):
            with open(idx, encoding="utf-8", errors="replace") as fh:
                gi = json.load(fh)
            if isinstance(gi, list):
                out["git_skills_index"] = {"count": len(gi), "path": idx}
            elif isinstance(gi, dict):
                # try common shapes
                n = gi.get("count") or len(gi.get("repos") or gi.get("items") or [])
                out["git_skills_index"] = {"count": n, "path": idx}
        else:
            out["git_skills_index"] = {"count": 0, "path": idx}
    except Exception as exc:  # noqa: BLE001
        out["git_skills_index"] = {"error": str(exc)[:160]}
    # fdroid mining
    try:
        pth = os.path.join(HERE, "data", "mined-fdroid-20261225.json")
        with open(pth, encoding="utf-8", errors="replace") as fh:
            fd = json.load(fh)
        if isinstance(fd, dict):
            out["fdroid"] = {k: len(v) for k, v in fd.items() if isinstance(v, list)}
    except Exception as exc:  # noqa: BLE001
        out["fdroid"] = {"error": str(exc)[:160]}
    return out


MCP_REGISTRY_PATHS = [
    "/data/data/com.termux/files/usr/tmp/opencode/mcp_registry_20261225.json",
    "/data/data/com.termux/files/home/agent-deck/data/mcp_registry.json",
]


def mcp_payload():
    """MCP servers: curated list from the official MCP registry (local cache)."""
    out = {"ok": True, "servers": [], "count": 0, "source": None}
    for cand in MCP_REGISTRY_PATHS:
        if os.path.exists(cand):
            try:
                with open(cand, encoding="utf-8", errors="replace") as fh:
                    reg = json.load(fh)
                srvs = reg.get("servers", []) if isinstance(reg, dict) else reg
                names = []
                for s in srvs:
                    info = s.get("server", {}) if isinstance(s, dict) else {}
                    name = info.get("name") or (s.get("name") if isinstance(s, dict) else None)
                    if name:
                        names.append(name)
                out["servers"] = sorted(set(names))[:500]
                out["count"] = len(set(names))
                out["source"] = cand
                break
            except Exception as exc:  # noqa: BLE001
                out["error"] = str(exc)[:160]
    return out


def selfcheck(test_cmd=None):
    """Run the app's own unit test suite in an isolated subprocess and report."""
    import sys
    cmd = test_cmd or [sys.executable, "-m", "unittest", "test_deck", "-v"]
    try:
        r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=180, check=False)
        out = (r.stderr or "") + (r.stdout or "")
        m = re.search(r"Ran (\d+) tests?", out)
        return {"ok": r.returncode == 0, "tests": int(m.group(1)) if m else 0,
                "summary": out.strip().splitlines()[-1] if out.strip() else "",
                "tail": out[-1500:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:160]}


def device_stats():
    """Cheap live device readings (no subprocess, no permissions)."""
    out = {}
    try:
        with open("/proc/meminfo") as fh:
            mi = {}
            for line in fh:
                if ":" in line:
                    k, v = line.split(":", 1)
                    mi[k] = int(v.split()[0])
        total, avail = mi.get("MemTotal", 0), mi.get("MemAvailable", 0)
        if total:
            out["mem_total_mb"] = total // 1024
            out["mem_used_mb"] = (total - avail) // 1024
    except Exception:  # noqa: BLE001, S110
        pass
    try:
        getloadavg = getattr(os, "getloadavg", None)  # not available on Android
        if getloadavg:
            out["load1"] = round(getloadavg()[0], 2)
    except OSError:
        pass
    for name in ("battery", "Battery"):
        try:
            with open(f"/sys/class/power_supply/{name}/capacity") as fh:
                out["battery_pct"] = int(fh.read().strip())
            break
        except (OSError, ValueError):
            continue
    return out


def enrich_route(hints, used=None):
    """Attach a real model id to each routing hint, preferring ones already used
    and matching the topic's capability needs (vision for images, tools for code/agents)."""
    used = used or []
    meta = (MODELS_CACHE["payload"] or {}).get("meta") or {}
    out = []
    for h in hints:
        h = dict(h)
        if not h.get("model"):
            want_vision = h.get("topic") == "image"
            want_tools = h.get("topic") in ("agent", "terminal", "code")
            for mid in list(used) + list(meta):
                m = meta.get(mid) or {}
                if meta and want_vision and not m.get("vision"):
                    continue
                if meta and want_tools and not m.get("tools"):
                    continue
                h["model"] = mid
                break
        out.append(h)
    return out[:3]


def companion_ask(question, model=""):
    """Let the companion answer open questions with a model, grounded in app knowledge."""
    if not question:
        return {"ok": False, "error": "empty question"}
    knowledge = ""
    if companion:
        try:
            knowledge = "\n".join(f"- {k['about']}: {k['answer']}" for k in companion.APP_KNOWLEDGE if k.get("about"))
        except Exception:  # noqa: BLE001
            knowledge = ""
    system = ("You are the Deck Companion inside JARVIS, a local agent control plane on an Android phone. "
              "Answer briefly and concretely. Be direct: challenge weak assumptions instead of agreeing, "
              "and keep facts, assumptions and guesses apart. You know the app:\n" + knowledge[:6000])
    res = chat({"messages": [{"role": "system", "content": system},
                             {"role": "user", "content": question[:4000]}],
                "model": model or "auto/best-fast", "max_tokens": 500}, persist=False)
    ok = bool(res.get("ok"))
    return {"ok": ok, "answer": res.get("text", ""), "model": res.get("model", ""), "via": res.get("via", ""),
            "error": "" if ok else ((res.get("errors") or [""])[0])}


GATEWAY_WAIT = 3


def gateway_remedy(name):
    """Explicitly restart a local gateway service (never automatic)."""
    if name != "omniroute" or not selfheal:
        return {"ok": False, "error": "unknown gateway"}
    before = selfheal.probe_omniroute()
    try:
        r = subprocess.run(["omniroute", "restart"], capture_output=True, text=True, timeout=120, check=False)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:160], "before": before}
    time.sleep(GATEWAY_WAIT)
    after = selfheal.probe_omniroute()
    out = ((r.stdout or "") + (r.stderr or ""))[-400:]
    return {"ok": bool(after.get("ok")), "before": before, "after": after, "exit": r.returncode, "output": out}


def companion_plan():
    """Prioritized next actions, combining self-heal, updates, the queue and learning."""
    actions = []
    if selfheal:
        try:
            if selfheal.update_check().get("update_available"):
                actions.append({"id": "update", "title": "Apply the pending update",
                                "detail": "A newer jarvis bundle is in the workspace.",
                                "action": "selfupdate"})
        except Exception:  # noqa: BLE001, S110
            pass
        last = AUTO_HEAL.get("last")
        if last and not last.get("ok"):
            actions.append({"id": "heal", "title": "Run self-heal",
                            "detail": f"Last automatic check scored {last.get('score')}/100.",
                            "action": "selfheal"})
    pending = 0
    try:
        pending = sum(1 for i in queue_list() if i.get("status") == "pending")
    except Exception:  # noqa: BLE001, S110
        pass
    if pending:
        actions.append({"id": "queue", "title": f"Retry {pending} queued request(s)",
                        "detail": "They failed earlier and are waiting in the offline queue.",
                        "action": "flush"})
    if companion:
        try:
            if not companion.profile().get("models"):
                actions.append({"id": "learn", "title": "Chat once so I can learn your model preference",
                                "detail": "The companion has no model history yet.", "action": "none"})
        except Exception:  # noqa: BLE001, S110
            pass
    if not actions:
        actions.append({"id": "idle", "title": "Everything looks healthy",
                        "detail": "No action needed - keep exploring.", "action": "none"})
    return {"ok": True, "actions": actions}


def tail_log(lines=100, path=None):
    """Tail the app's own log file for on-phone debugging."""
    p = path or os.path.join(HERE, "deck.log")
    try:
        n = clamp_int(lines, 100, 1, 500)
        with open(p, encoding="utf-8", errors="replace") as fh:
            last = fh.readlines()[-n:]
        return {"ok": True, "path": os.path.basename(p), "lines": [ln.rstrip("\n")[-500:] for ln in last]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:160]}


SETTINGS_PATH = os.path.join(HERE, "data", "settings.json")
SETTINGS_DEFAULTS = {"theme": "dark", "model": "", "system_prompt": ""}


def load_settings():
    """Read UI preferences from data/settings.json, falling back to defaults."""
    out = dict(SETTINGS_DEFAULTS)
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            for key in out:
                val = data.get(key)
                if isinstance(val, str):
                    out[key] = val[:4000]
    except (OSError, ValueError):
        pass
    return out


def save_settings(patch):
    """Merge a validated patch into data/settings.json and return the result."""
    cur = load_settings()
    if isinstance(patch, dict):
        for key in cur:
            val = patch.get(key)
            if isinstance(val, str):
                cur[key] = val[:4000]
    try:
        os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
        tmp = SETTINGS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(cur, fh, indent=1, sort_keys=True)
        os.replace(tmp, SETTINGS_PATH)
    except OSError as exc:
        return {"ok": False, "error": str(exc)[:160], "settings": cur}
    return {"ok": True, "settings": cur}


def metrics_payload():
    """Operational snapshot for the UI and for post-mortem debugging."""
    pending = 0
    try:
        pending = sum(1 for i in queue_list() if i.get("status") == "pending")
    except Exception:  # noqa: BLE001, S110
        pass
    return {"ok": True, "version": selfheal.VERSION if selfheal else "0.2",
            "uptime_s": int(time.time() - SERVER_STARTED), "requests": dict(REQS),
            "pty_sessions": len(PTY_SESSIONS), "queue_pending": pending,
            "models_cached": bool(MODELS_CACHE["payload"]),
            "models_cache_age_s": int(time.time() - MODELS_CACHE["at"]) if MODELS_CACHE["payload"] else None,
            "auto_heal_last": AUTO_HEAL["last"], "device": device_stats(),
            "provider_breakers": {k: ("open" if not cb_ok(k) else "closed") for k in PROVIDER_HEALTH},
            "latency": {k: {"n": v[0], "avg_ms": round(v[1] / v[0], 1)}
                        for k, v in sorted(LAT.items(), key=lambda kv: -kv[1][1])[:10]}}


LOCAL_CACHE = {"at": 0.0, "payload": None}
LOCAL_TTL = 20


def local_payload(force=False):
    now = time.time()
    if not force and LOCAL_CACHE["payload"] and now - LOCAL_CACHE["at"] < LOCAL_TTL:
        return LOCAL_CACHE["payload"]
    try:
        data = http_json(OLLAMA + "/api/tags", timeout=5)
        names = [m.get("name") for m in data.get("models", []) if m.get("name")]
        payload = {"ok": True, "count": len(names), "models": names}
        LOCAL_CACHE.update(at=now, payload=payload)
        return payload
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200], "count": 0, "models": []}


AGENT_CLIS = [
    ("opencode", "opencode"),
    ("hermes", "hermes"),
    ("aider", "aider"),
    ("codex", "codex"),
    ("goose", "goose"),
    ("cline", "cline"),
    ("crush", "crush"),
    ("pi", "pi"),
    ("droid", "droid-proot"),
    ("cursor-agent", "cursor-agent-proot"),
    ("antigravity", "agy"),
    ("claude", "claude"),
    ("gemini", "gemini"),
    ("qwen", "qwen"),
]

AGENTS_CACHE = {"at": 0, "payload": None}
AGENTS_TTL = 60


def agents_payload(force=False):
    """Agent CLIs installed on this device and their first --version line (cached)."""
    now = time.time()
    if not force and AGENTS_CACHE["payload"] and now - AGENTS_CACHE["at"] < AGENTS_TTL:
        return AGENTS_CACHE["payload"]
    out = []
    for name, cmd in AGENT_CLIS:
        path = shutil.which(cmd)
        item = {"name": name, "command": cmd, "installed": bool(path), "path": path, "version": None}
        if path:
            try:
                r = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=3)
                lines = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
                item["version"] = lines[0][:80] if lines else None
            except Exception:  # noqa: BLE001 - a slow/broken CLI just reports no version
                pass
        out.append(item)
    payload = {"ok": True, "agents": out, "installed": sum(1 for a in out if a["installed"])}
    AGENTS_CACHE.update(at=now, payload=payload)
    return payload


def usage_daily(days=7):
    """Per-day message counts from local history (for the UI sparkline)."""
    try:
        con = db()
        rows = con.execute("select substr(ts,1,10) d, count(*), sum(length(text)) from messages group by d order by d desc limit ?",
                           (days,)).fetchall()
        con.close()
        return {"ok": True, "days": [{"date": r[0], "calls": r[1], "chars": r[2] or 0} for r in reversed(rows)]}
    except Exception:  # noqa: BLE001
        return {"ok": False, "days": []}


def usage_top_models(limit=5):
    """Which models actually did the work, from local history."""
    try:
        con = db()
        rows = con.execute("select model, count(*) c from messages where model != '' group by model order by c desc limit ?",
                           (limit,)).fetchall()
        con.close()
        return {"ok": True, "models": [{"model": r[0], "messages": r[1]} for r in rows]}
    except Exception:  # noqa: BLE001
        return {"ok": False, "models": []}


def skills_payload(q=""):
    items = []
    try:
        names = sorted(os.listdir(SKILLS_DIR))
    except OSError as exc:
        return {"ok": False, "error": str(exc)[:160], "skills": []}
    for name in names:
        p = os.path.join(SKILLS_DIR, name)
        if not os.path.isdir(p):
            continue
        desc = ""
        sp = os.path.join(p, "SKILL.md")
        if os.path.exists(sp):
            with open(sp, encoding="utf-8", errors="replace") as fh:
                head = fh.read(2000)
            m = re.search(r"^description:\s*(.+)$", head, re.MULTILINE)
            if m:
                desc = m.group(1).strip()[:200]
        if q and q.lower() not in (name + " " + desc).lower():
            continue
        items.append({"name": name, "desc": desc})
    return {"ok": True, "root": SKILLS_DIR, "count": len(items), "skills": items}


def usage_payload():
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        today = con.execute(
            "select count(*), coalesce(sum(tokens_input),0), coalesce(sum(tokens_output),0) "
            "from usage_history where timestamp >= date('now')").fetchone()
        total = con.execute(
            "select count(*), coalesce(sum(tokens_input),0), coalesce(sum(tokens_output),0) from usage_history").fetchone()
        top = con.execute(
            "select model, count(*) from usage_history where timestamp >= date('now') "
            "group by model order by 2 desc limit 5").fetchall()
        return {"ok": True, "today": {"calls": today[0], "in": today[1], "out": today[2]},
                "all_time": {"calls": total[0], "in": total[1], "out": total[2]},
                "top_today": [{"model": m, "calls": n} for m, n in top]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}


OC_DB = os.environ.get("OPENCODE_DB",
                       os.path.expanduser("~/.local/share/opencode/opencode-stable.db"))


def sessions_graph(limit=80):
    """Recent OpenCode sessions as a parent/child graph (read-only, no content)."""
    try:
        limit = max(1, min(int(limit), 500))
    except (TypeError, ValueError):
        limit = 80
    try:
        con = sqlite3.connect(f"file:{OC_DB}?mode=ro", uri=True, timeout=3)
        rows = con.execute(
            "select id, parent_id, title, agent, model, cost, tokens_input, tokens_output, time_created "
            "from session_v2 order by time_created desc limit ?", (limit,)).fetchall()
        con.close()
        ids = {r[0] for r in rows}
        nodes = [{
            "id": r[0],
            "parent": r[1] or None,
            "title": (r[2] or "")[:120],
            "agent": r[3],
            "model": r[4],
            "cost": round(float(r[5] or 0), 4),
            "tokens_in": int(r[6] or 0),
            "tokens_out": int(r[7] or 0),
            "created": r[8],
            "orphan": bool(r[1] and r[1] not in ids),  # parent outside the window
        } for r in rows]
        edges = [{"from": n["parent"], "to": n["id"]} for n in nodes if n["parent"] and not n["orphan"]]
        return {"ok": True, "count": len(nodes),
                "roots": sum(1 for n in nodes if not n["parent"]),
                "children": sum(1 for n in nodes if n["parent"]),
                "nodes": nodes, "edges": edges}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200], "nodes": [], "edges": []}


def voice_turn(payload):
    """Run one voice-companion turn (VAD->STT->LLM->TTS) using the deck chat as LLM.

    Accepts text, a server-side wav path (audio), or recorded audio
    (audio_b64 + format) which is converted to 16 kHz mono wav with ffmpeg.
    """
    import base64
    import tempfile
    import voice
    payload = payload or {}
    text = str(payload.get("text") or "")
    audio = str(payload.get("audio") or "")
    audio_b64 = str(payload.get("audio_b64") or "")
    fmt = str(payload.get("format") or "audio/webm")[:40].lower()
    model = str(payload.get("model") or "") or "auto/best-fast"
    tts_mode = str(payload.get("tts_mode") or "synth")
    if tts_mode not in ("speak", "synth", "none"):
        tts_mode = "synth"

    tmp_files = []
    if audio_b64 and not audio:
        try:
            raw_bytes = base64.b64decode(audio_b64[:14_000_000])
            ext = ".webm" if "webm" in fmt else ".m4a" if "mp4" in fmt else ".ogg" if "ogg" in fmt else ".bin"
            fd, raw = tempfile.mkstemp(prefix="deck-mic-", suffix=ext)
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw_bytes)
            tmp_files.append(raw)
            wav = raw + ".wav"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw,
                            "-ar", "16000", "-ac", "1", wav],
                           capture_output=True, timeout=60, check=True)
            tmp_files.append(wav)
            audio = wav
        except Exception as exc:  # noqa: BLE001
            for p in tmp_files:
                try:
                    os.unlink(p)
                except OSError:
                    pass
            return {"ok": False, "error": f"could not decode recorded audio: {str(exc)[:140]}"}

    def _llm(t):
        r = chat({"messages": [{"role": "user", "content": t}], "model": model, "max_tokens": 400})
        return r.get("text", "") if r.get("ok") else ""

    try:
        out = voice.run_turn({"audio": audio} if audio else text, llm=_llm, tts_mode=tts_mode)
    finally:
        for p in tmp_files:
            try:
                os.unlink(p)
            except OSError:
                pass
    out["model"] = model
    return out


def voice_status():
    """Voice pipeline stage backends."""
    import voice
    return voice.status()


def voice_wake(payload):
    """Wake-word detection over a transcript (command after the wake phrase)."""
    import voice
    return voice.wake_word((payload or {}).get("text", ""))


_WAKE_WATCH = None


def _wake_watch_effects():
    """Wire watcher triggers onto the companion (event log + orb mood)."""

    def on_wake(ctx):
        if companion:
            try:
                companion.learn_event("voice:wake", str(ctx.get("phrase") or "")[:80])
            except Exception:  # noqa: BLE001
                pass
        orb = {}
        if companion:
            try:
                orb = companion.orb_state() or {}
            except Exception:  # noqa: BLE001
                orb = {}
        return {"mood": orb.get("mood"), "pulse": orb.get("pulse"),
                "command": ctx.get("command")}

    def on_command(ctx):
        if companion:
            try:
                companion.learn_event("voice:command", str(ctx.get("command") or "")[:80])
            except Exception:  # noqa: BLE001
                pass
        return {"command": ctx.get("command"), "captured": True}

    return {"on_wake": on_wake, "on_command": on_command}


def wake_watch():
    """Singleton continuous wake-word watcher (accumulated sim time via tick)."""
    global _WAKE_WATCH
    if _WAKE_WATCH is None:
        import wake_watch as ww
        _WAKE_WATCH = ww.WakeWatcher(effects=_wake_watch_effects())
    return _WAKE_WATCH


def wake_watch_status():
    return wake_watch().status()


def wake_watch_action(payload):
    payload = payload or {}
    watcher = wake_watch()
    action = str(payload.get("action") or "status").lower()
    if action == "feed":
        return watcher.feed(payload.get("transcript", ""), dt=payload.get("dt"))
    if action == "start":
        watcher.start()
    elif action == "stop":
        watcher.stop()
    elif action == "reset":
        watcher.reset()
    elif action == "tick":
        watcher.tick(payload.get("dt", 0))
    elif action == "status":
        pass
    else:
        return {"ok": False, "error": "unknown-action",
                "actions": ["start", "stop", "reset", "feed", "tick", "status"]}
    return {"ok": True, "action": action, "status": watcher.status()}


def companion_state():
    """Expose companion orb state, prefs, recent events and top topics.

    Defensive: never raises; each sub-slice is reported independently so one
    failing slice never hides the others. Drives the /companion.html orb panel.
    """
    if companion is None:
        return {"ok": False, "error": "companion unavailable"}
    out = {"ok": True}
    try:
        out["orb"] = companion.orb_state()
    except Exception:  # noqa: BLE001
        out["orb"] = {"ok": False, "error": "orb unavailable"}
    try:
        out["prefs"] = companion.prefs()
    except Exception:  # noqa: BLE001
        out["prefs"] = []
    try:
        out["events"] = companion.recent_events(limit=20)
    except Exception:  # noqa: BLE001
        out["events"] = []
    try:
        out["topics"] = companion.top_topics(n=5)
    except Exception:  # noqa: BLE001
        out["topics"] = []
    return out


def companion_ask_api(payload):
    """Answer a user question via the companion (model-grounded, brief)."""
    payload = payload or {}
    question = str(payload.get("question") or "")
    model = str(payload.get("model") or "") or "auto/best-fast"
    return companion_ask(question, model)


def _voice_transcript(payload):
    """Transcript only (VAD + STT, no LLM/TTS) from text, a wav path, or audio_b64.

    This is the feed source for a background mic service: any frontend can
    stream recorded chunks here and the wake watcher decides what is a wake.
    """
    import base64
    import tempfile
    import voice
    payload = payload or {}
    text = str(payload.get("text") or "")
    if text:
        return {"ok": True, "transcript": text, "engine": "text"}
    audio = str(payload.get("audio") or "")
    audio_b64 = str(payload.get("audio_b64") or "")
    fmt = str(payload.get("format") or "audio/webm")[:40].lower()
    tmp_files = []
    if audio_b64 and not audio:
        try:
            raw_bytes = base64.b64decode(audio_b64[:14_000_000], validate=True)
            ext = ".webm" if "webm" in fmt else ".m4a" if "mp4" in fmt else ".ogg" if "ogg" in fmt else ".bin"
            fd, raw = tempfile.mkstemp(prefix="deck-watch-", suffix=ext)
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw_bytes)
            tmp_files.append(raw)
            wav = raw + ".wav"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw,
                            "-ar", "16000", "-ac", "1", wav],
                           capture_output=True, timeout=60, check=True)
            tmp_files.append(wav)
            audio = wav
        except Exception as exc:  # noqa: BLE001
            for p in tmp_files:
                try:
                    os.unlink(p)
                except OSError:
                    pass
            return {"ok": False, "error": "could not decode recorded audio: %s" % str(exc)[:140]}
    try:
        if not audio:
            return {"ok": False, "error": "no audio or text supplied"}
        v = voice.vad({"audio": audio})
        if not v["speech"]:
            return {"ok": False, "error": "no speech detected", "bytes": v.get("bytes")}
        s = voice.stt({"audio": audio})
        if s.get("error"):
            return {"ok": False, "error": s["error"], "engine": s.get("engine")}
        return {"ok": bool((s["text"] or "").strip()), "transcript": s["text"],
                "engine": s.get("engine")}
    finally:
        for p in tmp_files:
            try:
                os.unlink(p)
            except OSError:
                pass


def wake_watch_feed_audio(payload):
    """Transcribe one audio chunk (or text) and feed it to the wake watcher."""
    payload = payload or {}
    tr = _voice_transcript(payload)
    watcher = wake_watch()
    if not tr.get("ok"):
        return {"ok": False, "error": tr.get("error") or "empty transcript",
                "transcript": tr.get("transcript", ""), "engine": tr.get("engine"),
                "status": watcher.status()}
    out = watcher.feed(tr["transcript"], dt=payload.get("dt"))
    out["engine"] = tr.get("engine")
    out["source"] = "audio" if (payload.get("audio") or payload.get("audio_b64")) else "text"
    return out


_MOBILE_BAR = None


def _mobile_bar_effects():
    """Wire the 8 mined actions onto existing, read-only-ish deck capabilities."""
    import mobile_bar

    def event(kind, detail=""):
        if companion:
            try:
                companion.learn_event(kind, detail[:80])
            except Exception:  # noqa: BLE001
                pass

    def hack(ctx):
        out = selfheal.check_all() if selfheal else {"ok": False, "error": "selfheal unavailable"}
        event("mobile:hack", "score=%s" % out.get("score"))
        return {"score": out.get("score"), "checks": len(out.get("checks") or []),
                "ok": out.get("ok")}

    def interrogate(ctx):
        q = str(ctx.get("q") or "which model should I use")
        ans = companion.answer(q) if companion else {"ok": False, "error": "companion unavailable"}
        event("mobile:interrogate", q)
        return {"tone": ans.get("tone"), "advice": (ans.get("advice") or "")[:220]}

    def salvage(ctx):
        cell = str(ctx.get("cell") or "")
        points = mobile_bar.salvage_value(*(int(v) for v in cell.split(":")[:2]),
                                          already_collected=ctx.get("collected") or set()) if ":" in cell else 0
        mf = mining_payload()
        docs = mf.get("reports") or mf.get("docs") or []
        item = docs[(int(ctx.get("x") or 0) + int(ctx.get("z") or 0)) % len(docs)] if docs else None
        event("mobile:salvage", cell)
        return {"points": points, "cell": cell, "item": item}

    def bank_drift(ctx):
        head = sync_pull(limit=1)
        cursor = head.get("cursor") if isinstance(head, dict) else 0
        event("mobile:bank", "cursor=%s" % cursor)
        return {"cursor": cursor, "points": 30 + min(120, int(cursor or 0))}

    def bullet_time(ctx):
        event("mobile:focus", str(ctx.get("bullet_time")))
        return {"focus_mode": bool(ctx.get("bullet_time"))}

    return {
        "takedown": lambda ctx: (event("mobile:takedown", "quiet"), {"quiet": not int(ctx.get("witnesses") or 0)})[1],
        "hack": hack,
        "interrogate": interrogate,
        "strike": lambda ctx: (event("mobile:strike", "combo=%s" % ctx.get("combo")), {"combo": ctx.get("combo")})[1],
        "salvage": salvage,
        "bankDrift": bank_drift,
        "bulletTime": bullet_time,
        "recover": lambda ctx: (event("mobile:recover", "reset"), {"restored": True})[1],
    }


def mobile_bar():
    """Singleton 8-action mobile command bar (accumulated sim time via tick)."""
    global _MOBILE_BAR
    if _MOBILE_BAR is None:
        import mobile_bar as mb
        _MOBILE_BAR = mb.MobileBar(effects=_mobile_bar_effects())
    return _MOBILE_BAR


def mobile_bar_status():
    return mobile_bar().status()


def mobile_bar_perform(payload):
    payload = payload or {}
    bar = mobile_bar()
    dt = payload.get("dt")
    if dt is not None:
        bar.tick(dt)
    ctx = dict(payload.get("ctx") or {})
    # Pass state the effects need without letting the caller forge collected cells.
    if str(payload.get("action") or "") == "salvage":
        ctx["collected"] = set(bar.collected)
        cell = str(ctx.get("cell") or "")
        if ":" in cell:
            x, z = (int(v) for v in cell.split(":")[:2])
            ctx["x"], ctx["z"] = x, z
    out = bar.perform(payload.get("action"), ctx)
    if out.get("ok"):
        out["status"] = bar.status()
    return out


def spend_payload():
    """Today's token usage vs the daily budget (OmniRoute usage aggregates)."""
    try:
        return selfheal.spend_snapshot()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}


def traces_payload(limit=20):
    """Recent OmniRoute call logs (read-only): the trace view for agent requests."""
    try:
        limit = max(1, min(int(limit), 200))
    except (TypeError, ValueError):
        limit = 20
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        rows = con.execute(
            "select timestamp, method, path, status, model, provider, duration, "
            "tokens_in, tokens_out, tokens_cache_read from call_logs "
            "order by id desc limit ?", (limit,)).fetchall()
        agg = con.execute(
            "select count(*), coalesce(sum(case when status >= 400 then 1 else 0 end), 0), "
            "coalesce(avg(duration), 0) from (select status, duration from call_logs order by id desc limit ?)",
            (limit,)).fetchone()
        top = con.execute(
            "select model, count(*) from (select model from call_logs order by id desc limit ?) "
            "where model is not null and model != '' group by model order by 2 desc limit 5", (limit,)).fetchall()
        con.close()
        cols = ("timestamp", "method", "path", "status", "model", "provider", "duration",
                "tokens_in", "tokens_out", "tokens_cache_read")
        return {"ok": True, "count": len(rows), "traces": [dict(zip(cols, r)) for r in rows],
                "stats": {"calls": agg[0], "errors": agg[1], "avg_ms": round(float(agg[2] or 0), 1),
                          "top_models": [{"model": m, "calls": n} for m, n in top]}}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200], "traces": []}


def providers_payload(probe=True):
    """All chat providers this server can pass through to."""
    out = {"omniroute": {"base": OMNI, "env": None, "configured": True, "prefix": "omniroute/"}}
    out.update(extra_providers(probe=probe))
    for pid, e in out.items():
        e.setdefault("prefix", pid + "/")
        if probe and pid != "omniroute" and not e.get("configured"):
            try:  # some routers serve their model catalog without a key (Requesty does)
                d = http_json(e["base"] + "/models", timeout=6)
                e["public_models"] = len(d.get("data", []))
            except Exception:  # noqa: BLE001, S110 - a probe failure is just missing info
                pass
    cat = provider_catalog()
    out["catalog"] = {"source": cat.get("source"), "generated": cat.get("generated"),
                      "count": len(cat.get("providers") or []),
                      "providers": cat.get("providers") or []}
    return {"ok": True, "providers": out}


def route_for(model):
    """Return (base, key_env, model_id) for a provider prefix, else None.

    Providers: omniroute/ (no key), apinex/ and requesty/ (key from env).
    """
    if "/" not in model:
        return None
    pid, rest = model.split("/", 1)
    if pid == "omniroute":
        return OMNI, None, rest
    if pid not in EXTRA:
        return None
    base, env = EXTRA[pid]
    return base, env, rest


def summarize_chat(messages, model=""):
    """Summarize a conversation with a model, keeping decisions, errors and open questions."""
    if not messages:
        return {"ok": False, "error": "nothing to summarize"}
    convo = "\n".join(
        f"{m.get('role', '?')}: {str(m.get('text') or m.get('content') or '')[:1500]}"
        for m in messages[-30:])
    res = chat({"messages": [
        {"role": "system", "content": "Summarize the conversation the user provides in a few bullet points, keeping decisions, errors and open questions. Never ask for more text - the conversation is complete."},
        {"role": "user", "content": "CONVERSATION:\n" + convo[:12000]}],
        "model": model or "auto/best-fast", "max_tokens": 400}, persist=False)
    return {"ok": bool(res.get("ok")), "summary": res.get("text", ""), "via": res.get("via", ""),
            "model": res.get("model", ""), "error": "" if res.get("ok") else ((res.get("errors") or [""])[0])}


def model_test(model):
    """Ping one model with a tiny prompt and report latency."""
    t0 = time.time()
    res = chat({"prompt": "Reply with OK.", "model": model, "max_tokens": 8}, persist=False)
    return {"ok": bool(res.get("ok")), "model": res.get("model", model), "via": res.get("via", ""),
            "ms": int((time.time() - t0) * 1000), "text": (res.get("text") or "")[:80],
            "error": "" if res.get("ok") else ((res.get("errors") or [""])[0])}


def content_text(content):
    """Flatten OpenAI-style content (string or list of parts) to plain text."""
    if isinstance(content, list):
        return " ".join(str(p.get("text", "")) for p in content
                        if isinstance(p, dict) and p.get("type") == "text").strip()
    return str(content or "")


def with_system(messages, system):
    """Prepend a system message when the caller supplied one."""
    if not system:
        return messages
    return [{"role": "system", "content": str(system)[:4000]}] + list(messages or [])


def chat(payload, persist=True):
    messages = payload.get("messages") or [{"role": "user", "content": payload.get("prompt", "")}]
    messages = with_system(messages, payload.get("system"))
    model = payload.get("model") or "auto/best-fast"
    max_tokens = clamp_int(payload.get("max_tokens"), 512, 1, 8192)
    local_model = payload.get("local_model") or DEFAULT_LOCAL
    errors = []
    if persist:
        save_message("user", content_text(messages[-1].get("content", "")) if messages else "")
    route = route_for(model)
    res = None
    try:
        if route:
            base, env, mid = route
            key = os.environ.get(env) if env else None
            if env and not key:
                raise RuntimeError(f"{env} is not set")
            r = http_json(base + "/chat/completions",
                          {"model": mid, "messages": messages, "max_tokens": max_tokens},
                          timeout=180, headers=({"Authorization": "Bearer " + key} if key else {}))
            text = content_text((r.get("choices") or [{}])[0].get("message", {}).get("content", ""))
            if not str(text).strip():
                raise RuntimeError("empty model response")
            res = {"ok": True, "via": model.split("/")[0], "model": mid, "text": text}
        else:
            r = http_json(OMNI + "/v1/chat/completions",
                          {"model": model, "messages": messages, "max_tokens": max_tokens}, timeout=180)
            text = content_text((r.get("choices") or [{}])[0].get("message", {}).get("content", ""))
            if not str(text).strip():
                raise RuntimeError("empty model response")
            res = {"ok": True, "via": "omniroute", "model": r.get("model", model), "text": text}
    except Exception as exc:  # noqa: BLE001 - fall through to local
        errors.append("cloud: " + str(exc)[:180])
    if res is None:
        for fb in free_fallback_models(exclude={model}):
            fam = fb.split("/")[0]
            if not cb_ok(fam):
                continue
            try:
                r = http_json(OMNI + "/v1/chat/completions",
                              {"model": fb, "messages": messages, "max_tokens": max_tokens}, timeout=45)
                text = content_text((r.get("choices") or [{}])[0].get("message", {}).get("content", ""))
                if not str(text).strip():
                    raise RuntimeError("empty model response")
                cb_record(fam, True)
                res = {"ok": True, "via": fam, "model": fb,
                       "text": text,
                       "fallback_chain": errors + [fb]}
                break
            except Exception as exc:  # noqa: BLE001
                cb_record(fam, False)
                errors.append(fam + ": " + str(exc)[:120])
    if res is None:
        try:
            r = http_json(OLLAMA + "/api/chat",
                          {"model": local_model, "messages": messages, "stream": False,
                           "options": {"num_predict": max_tokens}}, timeout=300)
            text = content_text((r.get("message") or {}).get("content", ""))
            if not str(text).strip():
                raise RuntimeError("empty model response")
            res = {"ok": True, "via": "ollama", "model": local_model,
                   "text": text,
                   "fallback_reason": errors[0] if errors else "",
                   "fallback_chain": errors}
        except Exception as exc:  # noqa: BLE001
            errors.append("ollama: " + str(exc)[:180])
            res = {"ok": False, "errors": errors, "queued": True}
            queue_add({"messages": messages, "model": model, "local_model": local_model,
                       "max_tokens": max_tokens}, " | ".join(errors))
    if persist and res.get("ok"):
        save_message("assistant", res.get("text", ""), res.get("via", ""), res.get("model", ""))
    if companion:
        try:
            companion.learn_from_message(messages[-1].get("content", "") if messages else "",
                                         res.get("model", ""), res.get("via", ""))
        except Exception:  # noqa: BLE001, S110
            pass
    res["companion"] = companion_hint(messages[-1].get("content", "") if messages else "")
    return res


def safe_under(root, rel):
    root = os.path.realpath(root)
    p = os.path.realpath(os.path.join(root, rel or "."))
    if p != root and not p.startswith(root + os.sep):
        raise PermissionError("path outside workspace")
    return p


TOOL_RE = re.compile(r"```tool\s*(.*?)\s*```", re.DOTALL)
XML_TOOL_RE = re.compile(r"<tool_call>\s*<function=([\w.-]+)>(.*?)</function>\s*</tool_call>", re.DOTALL)
PARAM_RE = re.compile(r"<parameter=([\w.-]+)>(.*?)</parameter>", re.DOTALL)


def parse_tools(text):
    """Accept both fenced ```tool JSON blocks and Qwen/Hermes-style XML tool calls."""
    specs = []
    for m in TOOL_RE.finditer(text):
        try:
            specs.append(json.loads(m.group(1)))
        except ValueError:
            specs.append({"_bad": True})
    for m in XML_TOOL_RE.finditer(text):
        params = {k: v.strip() for k, v in PARAM_RE.findall(m.group(2))}
        specs.append({"name": m.group(1), **params})
    return specs


TOOL_RISK = {"list_files": "low", "read_file": "low", "search_files": "low", "write_file": "medium",
             "remote_exec": "high", "pty_start": "medium"}
AUDIT_KEEP = 1000


RISK_POLICY = {"low": "allow", "medium": "ask", "high": "ask"}


def tool_decision(tool, approve=False):
    """allow / deny for one tool action, honouring the risk policy."""
    risk = TOOL_RISK.get(tool, "medium")
    policy = RISK_POLICY.get(risk, "ask")
    if policy == "allow":
        return "allow"
    if policy == "ask" and approve and risk == "medium":
        return "allow"
    return "deny"


def audit_tool(tool, path, outcome):
    """Record every tool action (mirrors the consent/audit idea from jarvis-monorepo)."""
    try:
        con = db()
        con.execute("create table if not exists audit (id integer primary key autoincrement, ts text default current_timestamp, "
                    "tool text, path text, risk text, outcome text)")
        con.execute("insert into audit(tool, path, risk, outcome) values(?,?,?,?)",
                    (str(tool)[:40], str(path)[:200], TOOL_RISK.get(tool, "medium"), str(outcome)[:200]))
        con.execute("delete from audit where id not in (select id from audit order by id desc limit ?)", (AUDIT_KEEP,))
        con.commit()
        con.close()
    except Exception:  # noqa: BLE001, S110 - auditing must never break a tool
        pass


def audit_list(limit=50):
    try:
        con = db()
        con.execute("create table if not exists audit (id integer primary key autoincrement, ts text default current_timestamp, "
                    "tool text, path text, risk text, outcome text)")
        rows = con.execute("select id, ts, tool, path, risk, outcome from audit order by id desc limit ?",
                           (clamp_int(limit, 50, 1, 200),)).fetchall()
        con.close()
        return [{"id": r[0], "ts": r[1], "tool": r[2], "path": r[3], "risk": r[4], "outcome": r[5]} for r in rows]
    except Exception:  # noqa: BLE001
        return []


def run_tools(text, root=WORKSPACE, approve=False):
    results = []
    for spec in parse_tools(text):
        if spec.get("_bad"):
            results.append("tool: bad json")
            continue
        name = spec.get("name")
        path = spec.get("path", ".")
        if tool_decision(name, approve) != "allow":
            risk = TOOL_RISK.get(name, "medium")
            audit_tool(name, path, f"denied by policy (risk {risk})")
            results.append(f"{name}({path}) -> DENIED: {risk} risk - resend with approve=true")
            continue
        try:
            p = safe_under(root, path)
            if name == "list_files":
                out = sorted(os.listdir(p))[:100]
            elif name == "read_file":
                if not is_text_file(p):
                    out = "ERR binary file (refusing to read)"
                else:
                    with open(p, encoding="utf-8", errors="replace") as fh:
                        out = fh.read(4000)
            elif name == "write_file":
                content = str(spec.get("content", ""))[:MAX_FILE]
                if os.path.dirname(p):
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(content)
                out = f"wrote {len(content)} bytes"
            elif name == "search_files":
                pat = str(spec.get("pattern") or "")
                if not pat:
                    out = "ERR pattern required"
                elif len(pat) > 200:
                    out = "ERR pattern too long"
                else:
                    rx = re.compile(pat, re.IGNORECASE)
                    hits = []
                    for dp, dns, fns in os.walk(p):
                        dns[:] = [x for x in dns if not x.startswith(".")][:30]
                        for fn in fns[:200]:
                            fp = os.path.join(dp, fn)
                            try:
                                if os.path.getsize(fp) > 512_000 or not is_text_file(fp):
                                    continue
                                with open(fp, encoding="utf-8", errors="replace") as fh:
                                    for ln, line in enumerate(fh, 1):
                                        if rx.search(line):
                                            hits.append(f"{os.path.relpath(fp, root)}:{ln}: {line.strip()[:120]}")
                                            if len(hits) >= 40:
                                                break
                            except OSError:
                                continue
                            if len(hits) >= 40:
                                break
                        if len(hits) >= 40:
                            break
                    out = "\n".join(hits) if hits else "(no matches)"
            else:
                out = "unknown tool"
        except Exception as exc:  # noqa: BLE001
            out = "ERR " + str(exc)[:160]
        audit_tool(name, path, out)
        results.append(f"{name}({path}) -> {out}")
    return results


AGENT_SYSTEM = (
    "You are JARVIS, running on an Android phone. You can inspect and edit files "
    "inside the workspace with tools. To call a tool, emit a fenced block exactly like:\n"
    '```tool\n{"name": "list_files", "path": "."}\n```\n'
    "Tools: list_files(path), read_file(path), write_file(path, content), search_files(path, pattern). "
    "After the tool results come back, continue. When done, answer the user normally."
)


def agent(payload):
    prompt = payload.get("prompt") or ""
    model = payload.get("model") or "auto/best-fast"
    max_steps = min(int(payload.get("max_steps") or 3), 6)
    messages = [{"role": "system", "content": AGENT_SYSTEM}, {"role": "user", "content": prompt}]
    if payload.get("system"):
        messages.insert(0, {"role": "system", "content": str(payload["system"])[:4000]})
    steps = []
    for _ in range(max_steps):
        r = chat({"messages": messages, "model": model, "max_tokens": 800,
                  "local_model": payload.get("local_model")}, persist=False)
        if not r.get("ok"):
            return {"ok": False, "steps": steps, "errors": r.get("errors")}
        text = r.get("text") or ""
        if not parse_tools(text):
            steps.append({"model": r.get("model"), "via": r.get("via"), "tools": [], "text": text[:2000]})
            return {"ok": True, "via": r.get("via"), "answer": text, "steps": steps}
        tool_results = run_tools(text, approve=bool(payload.get('approve')))
        steps.append({"model": r.get("model"), "via": r.get("via"), "tools": tool_results})
        messages += [{"role": "assistant", "content": text[:6000]},
                     {"role": "user", "content": "TOOL RESULTS:\n" + "\n".join(tool_results)}]
    return {"ok": True, "steps": steps, "answer": "(max steps reached)"}


OC_SERVICE = os.path.expanduser("~/.local/state/opencode/service-stable.json")


def oc_call(path, payload=None, method=None):
    """Passthrough to the local OpenCode server (Basic auth handled server-side)."""
    if not path.startswith("/api/") or ".." in path or len(path) > 300:
        return 400, {"ok": False, "error": "only /api/ paths are allowed"}
    try:
        with open(OC_SERVICE) as fh:
            cfg = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        return 500, {"ok": False, "error": "opencode service config unreadable: " + str(exc)[:120]}
    base = (cfg.get("url") or "http://127.0.0.1:52031").rstrip("/")
    auth = base64.b64encode(("opencode:" + str(cfg.get("password") or "")).encode()).decode()
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", "replace")
            try:
                return 200, {"ok": True, "status": resp.status, "json": json.loads(body)}
            except ValueError:
                return 200, {"ok": True, "status": resp.status, "text": body[:4000]}
    except urllib.error.HTTPError as exc:
        return exc.code, {"ok": False, "status": exc.code, "error": exc.read().decode("utf-8", "replace")[:500]}
    except Exception as exc:  # noqa: BLE001
        return 502, {"ok": False, "error": str(exc)[:160]}


def remote_scp(payload):
    direction = "pull" if str(payload.get("direction")) == "pull" else "push"
    local = str(payload.get("local") or "")
    remote = str(payload.get("remote") or "")
    t = ssh_target(str(payload.get("host") or ""))
    if not t:
        return 400, {"ok": False, "error": "invalid host/port/key"}
    target, port, key = t
    try:
        lp = safe_under(WORKSPACE, local)
    except Exception as exc:  # noqa: BLE001
        return 403, {"ok": False, "error": str(exc)[:120]}
    if not re.fullmatch(r"[A-Za-z0-9_./~ -]{1,200}", remote) or ".." in remote:
        return 400, {"ok": False, "error": "invalid remote path"}
    scp = shutil.which("scp")
    if not scp:
        return 500, {"ok": False, "error": "scp not installed"}
    argv = [scp, "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new"]
    if port != 22:
        argv += ["-P", str(port)]
    if key:
        argv += ["-i", key]
    if direction == "push":
        argv += [lp, f"{target}:{remote}"]
    else:
        argv += [f"{target}:{remote}", lp]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=120, check=False)
        if r.returncode != 0 and "subsystem request failed" in (r.stderr or ""):
            # server has no SFTP subsystem: fall back to the legacy scp protocol
            r = subprocess.run(argv[:1] + ["-O"] + argv[1:], capture_output=True, text=True, timeout=120, check=False)
        return 200, {"ok": r.returncode == 0, "code": r.returncode,
                     "stdout": r.stdout[-2000:], "stderr": r.stderr[-2000:]}
    except subprocess.TimeoutExpired:
        return 200, {"ok": False, "error": "scp timeout (120s)"}


def remote_exec(payload):
    host = str(payload.get("host") or "")
    command = str(payload.get("command") or "")
    if not command or len(command) > 500:
        return 400, {"ok": False, "error": "command required (max 500 chars)"}
    t = ssh_target(host)
    if not t:
        return 400, {"ok": False, "error": "invalid host/port/key"}
    target, port, key = t
    ssh = shutil.which("ssh")
    if not ssh:
        return 500, {"ok": False, "error": "ssh not installed"}
    argv = [ssh, "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"]
    if port != 22:
        argv += ["-p", str(port)]
    if key:
        argv += ["-i", key]
    argv += [target, command]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=60, check=False)
        audit_tool("remote_exec", target, (command[:120] + " -> code " + str(r.returncode)))
        return 200, {"ok": r.returncode == 0, "code": r.returncode,
                     "stdout": r.stdout[-4000:], "stderr": r.stderr[-2000:]}
    except subprocess.TimeoutExpired:
        audit_tool("remote_exec", target, command[:120] + " -> timeout")
        return 200, {"ok": False, "error": "ssh timeout (60s)"}


HOSTS_FILE = os.path.join(HERE, "data", "hosts.json")


def load_hosts():
    try:
        with open(HOSTS_FILE) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return []


def save_hosts(hosts):
    os.makedirs(os.path.dirname(HOSTS_FILE), exist_ok=True)
    with open(HOSTS_FILE, "w") as fh:
        json.dump(hosts, fh, indent=1)


def ssh_config_hosts():
    path = os.path.expanduser("~/.ssh/config")
    names = []
    if os.path.exists(path):
        with open(path, errors="replace") as fh:
            for line in fh:
                m = re.match(r"^\s*Host\s+(.+)$", line, re.IGNORECASE)
                if m:
                    names += [n for n in m.group(1).split() if not any(ch in n for ch in "*?!")]
    return names


def remote_hosts():
    kh = os.path.expanduser("~/.ssh/known_hosts")
    known = 0
    if os.path.exists(kh):
        with open(kh, errors="replace") as fh:
            known = sum(1 for line in fh if line.strip() and not line.startswith("|"))
    return {"ok": True, "saved": load_hosts(), "ssh_config": ssh_config_hosts(), "known_hosts_entries": known}


def add_host(payload):
    alias = str(payload.get("alias") or "").strip()
    host = str(payload.get("host") or alias).strip()
    user = str(payload.get("user") or "").strip()
    key = str(payload.get("key") or "").strip()
    try:
        port = int(payload.get("port") or 22)
    except (TypeError, ValueError):
        port = 0
    if not re.fullmatch(r"[A-Za-z0-9_.@-]{1,100}", alias) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", host):
        return 400, {"ok": False, "error": "invalid alias/host"}
    if not 1 <= port <= 65535:
        return 400, {"ok": False, "error": "invalid port"}
    if key and (not re.fullmatch(r"[\w@./-]{1,200}", key) or not os.path.isfile(key)):
        return 400, {"ok": False, "error": "invalid key path"}
    hosts = [h for h in load_hosts() if h.get("alias") != alias]
    hosts.append({"alias": alias, "host": host, "user": user, "port": port, "key": key})
    save_hosts(hosts)
    return 200, {"ok": True, "saved": hosts}


def remove_host(payload):
    alias = str(payload.get("alias") or "")
    hosts = [h for h in load_hosts() if h.get("alias") != alias]
    save_hosts(hosts)
    return 200, {"ok": True, "saved": hosts}


def mosh_command(payload):
    alias = str(payload.get("alias") or payload.get("host") or "")
    saved = {h["alias"]: h for h in load_hosts()}
    h = saved.get(alias)
    target = ((h.get("user") + "@") if h and h.get("user") else "") + (h["host"] if h else alias)
    if not re.fullmatch(r"[A-Za-z0-9_.@-]{1,200}", target):
        return 400, {"ok": False, "error": "invalid host"}
    session = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session") or "deck"))[:32] or "deck"
    return 200, {"ok": True, "target": target,
                 "command": f"mosh {target} -- tmux new -A -s {session}",
                 "note": "mosh is interactive - run this in Termux, not in the web UI"}


# Re-exports: the HTTP handler and the public surface keep the exact names
# they always had; the state itself lives in metrics (single source of truth).
LAT = metrics.LAT
LAT_EXCLUDE = metrics.LAT_EXCLUDE
REQS = metrics.REQS
backup_db = api_backup_restore.backup_db
restore_db = api_backup_restore.restore_db


def track_latency(path, ms):
    """Accumulate per-endpoint latency (query strings collapse, SSE excluded)."""
    metrics.track_latency(path, ms)


PTY_SESSIONS = {}
PTY_IDLE_LIMIT = int(os.environ.get("PTY_IDLE_LIMIT", "1800"))
TOKEN = os.environ.get("DECK_TOKEN", "")


def ssh_target(host):
    """Resolve a host or saved alias to (target, port, key)."""
    saved = {h["alias"]: h for h in load_hosts()}
    rec = saved.get(host) or {}
    target = ((rec.get("user") + "@") if rec.get("user") else "") + (rec.get("host") or host)
    if not re.fullmatch(r"[A-Za-z0-9_.@-]{1,100}", target):
        return None
    try:
        port = int(rec.get("port") or 22)
    except (TypeError, ValueError):
        port = 22
    if not 1 <= port <= 65535:
        return None
    key = str(rec.get("key") or "")
    if key and (not re.fullmatch(r"[\w@./-]{1,200}", key) or not os.path.isfile(key)):
        return None
    return target, port, key


def pty_start(payload):
    for old_id, old in list(PTY_SESSIONS.items()):
        if not old["alive"]:
            PTY_SESSIONS.pop(old_id, None)
    host = str(payload.get("host") or "").strip()
    mode = str(payload.get("mode") or "ssh")
    if mode == "local":
        argv, label = ["bash", "-i"], "local shell"
    else:
        t = ssh_target(host)
        if not t:
            return 400, {"ok": False, "error": "invalid host/port/key"}
        target, port, key = t
        if mode == "mosh":
            ssh_cmd = "ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new"
            if port != 22:
                ssh_cmd += f" -p {port}"
            if key:
                ssh_cmd += " -i " + key
            argv = ["mosh", "--ssh=" + ssh_cmd, target]
        else:
            argv = ["ssh", "-tt", "-o", "BatchMode=yes"]
            if port != 22:
                argv += ["-p", str(port)]
            if key:
                argv += ["-i", key]
            argv.append(target)
        label = mode + " " + target + (f":{port}" if port != 22 else "")
    if not shutil.which(argv[0]):
        return 500, {"ok": False, "error": argv[0] + " not installed"}
    pid, fd = pty.fork()
    if pid == 0:  # child
        try:
            os.execvp(argv[0], argv)
        finally:
            os._exit(127)
    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
    except OSError:
        pass
    sid = uuid.uuid4().hex[:12]
    sess = {"pid": pid, "fd": fd, "buffer": bytearray(), "base": 0, "lock": threading.Lock(),
            "label": label, "alive": True, "started": time.time(), "last": time.time()}
    PTY_SESSIONS[sid] = sess
    audit_tool("pty_start", label, mode)

    def reader():
        while sess["alive"]:
            try:
                ready, _, _ = select.select([fd], [], [], 0.5)
            except (OSError, ValueError):
                break
            if not ready:
                try:
                    wpid, _ = os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    break
                if wpid:
                    break
                continue
            try:
                data = os.read(fd, 8192)
            except OSError:
                break
            if not data:
                break
            with sess["lock"]:
                sess["buffer"] += data
                if len(sess["buffer"]) > 300_000:
                    del sess["buffer"][:100_000]
                    sess["base"] += 100_000
        sess["alive"] = False

    threading.Thread(target=reader, daemon=True).start()
    return 200, {"ok": True, "id": sid, "label": label}


def pty_input(payload):
    sess = PTY_SESSIONS.get(str(payload.get("id") or ""))
    if not sess or not sess["alive"]:
        return 404, {"ok": False, "error": "no session"}
    try:
        os.write(sess["fd"], str(payload.get("data") or "")[:20000].encode())
    except OSError as exc:
        return 400, {"ok": False, "error": str(exc)[:120]}
    return 200, {"ok": True}


def pty_read(sid, offset=0):
    sess = PTY_SESSIONS.get(str(sid or ""))
    if not sess:
        return 404, {"ok": False, "error": "no session"}
    sess["last"] = time.time()
    try:
        offset = max(int(offset or 0), 0)
    except (TypeError, ValueError):
        offset = 0
    with sess["lock"]:
        off = max(offset - sess["base"], 0)
        data = bytes(sess["buffer"][off:]).decode("utf-8", "replace")
        total = sess["base"] + len(sess["buffer"])
    return 200, {"ok": True, "data": data, "offset": total, "alive": sess["alive"], "label": sess["label"]}


def pty_resize(payload):
    sess = PTY_SESSIONS.get(str(payload.get("id") or ""))
    if not sess or not sess["alive"]:
        return 404, {"ok": False, "error": "no session"}
    try:
        cols = max(10, min(int(payload.get("cols") or 80), 400))
        rows = max(5, min(int(payload.get("rows") or 24), 200))
        fcntl.ioctl(sess["fd"], termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    except (OSError, ValueError) as exc:
        return 400, {"ok": False, "error": str(exc)[:120]}
    return 200, {"ok": True, "cols": cols, "rows": rows}


def pty_close(payload):
    sess = PTY_SESSIONS.pop(str(payload.get("id") or ""), None)
    if sess:
        sess["alive"] = False
        try:
            os.killpg(os.getpgid(sess["pid"]), 15)  # the shell is a session leader; take its children too
        except OSError:
            try:
                os.kill(sess["pid"], 15)
            except OSError:
                pass
        try:
            os.close(sess["fd"])
        except OSError:
            pass
    return 200, {"ok": True}

def reap_idle_ptys(now=None):
    """Close PTY sessions idle past the limit (resource-leak guard)."""
    now = now or time.time()
    reaped = []
    for sid, sess in list(PTY_SESSIONS.items()):
        last = sess.get("last") or sess.get("started") or 0
        if sess.get("alive") and now - last > PTY_IDLE_LIMIT:
            try:
                pty_close({"id": sid})
            except Exception:  # noqa: BLE001, S110
                pass
            reaped.append(sid)
    return reaped


def pty_reaper_loop(stop):
    while not stop.is_set():
        try:
            reap_idle_ptys()
        except Exception:  # noqa: BLE001, S110 - the reaper must never die
            pass
        stop.wait(60)


PROVIDER_HEALTH = {}
CB_THRESHOLD = 3
CB_COOLDOWN = 30


def cb_ok(pid, now=None):
    """Circuit breaker: is this provider family allowed right now?"""
    h = PROVIDER_HEALTH.get(pid)
    return not h or (h.get("open_until") or 0) <= (now or time.time())


def cb_record(pid, ok, now=None):
    """Record a provider outcome; trip the breaker after repeated failures."""
    now = now or time.time()
    h = PROVIDER_HEALTH.setdefault(pid, {"failures": 0, "open_until": 0})
    if ok:
        h["failures"] = 0
        h["open_until"] = 0
        return h
    h["failures"] += 1
    if h["failures"] >= CB_THRESHOLD:
        h["open_until"] = now + CB_COOLDOWN
        h["failures"] = 0
    return h


def token_ok(supplied, expected):
    """Constant-time token comparison (no timing leak on the auth check)."""
    return auth.token_ok(supplied, expected)


def companion_hint(text):
    """First routing hint for a prompt, for inline insights. Never raises."""
    if not companion:
        return None
    try:
        hints = companion.suggest_for_prompt(text).get("hints") or []
        return hints[0] if hints else None
    except Exception:  # noqa: BLE001
        return None


def record_handler_error(kind, exc):
    """Last-resort net: turn an unexpected handler exception into a JSON 500
    and feed the self-rectify ledger. Never raises."""
    return metrics.record_handler_error(kind, exc)


AUTO_HEAL = {"last": None, "interval": int(os.environ.get("SELFHEAL_INTERVAL", "300"))}


def auto_heal_cycle():
    """One automatic self-heal pass; records the outcome for the UI."""
    if not selfheal:
        return None
    res = selfheal.run(auto=True)
    AUTO_HEAL["last"] = {
        "ts": time.strftime("%H:%M:%S"),
        "ok": res["ok"],
        "score": res["after"]["score"],
        "actions": [a["check"] for a in res["actions"] if a.get("applied")],
        "interval": AUTO_HEAL["interval"],
    }
    if not res["ok"]:
        failed = [c["name"] for c in res["after"]["checks"] if not c["ok"]]
        selfheal.record_error("selfheal:fail", json.dumps({"score": res["after"]["score"], "failed": failed})[:180])
    return AUTO_HEAL["last"]


def auto_heal_loop(stop):
    while not stop.is_set():
        try:
            auto_heal_cycle()
        except Exception:  # noqa: BLE001, S110 - the watchdog must never die
            pass
        stop.wait(AUTO_HEAL["interval"])


TEXTISH = ("text/", "application/json", "application/manifest+json", "image/svg+xml")


def maybe_gzip(raw, ctype, accept=""):
    """Compress text-ish responses when the client accepts gzip (mobile data saver).
    Returns (body_bytes, content_encoding_or_None)."""
    if "gzip" not in (accept or "").lower() or len(raw) < 1024:
        return raw, None
    if not ctype.startswith(TEXTISH):
        return raw, None
    return gzip.compress(raw, 6), "gzip"


class Handler(BaseHTTPRequestHandler):
    server_version = "JARVIS/0.5.0"
    protocol_version = "HTTP/1.1"   # keep-alive: reuse the connection on mobile
    timeout = 60                   # idle keep-alive connections close after 60 s

    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            # Benign client disconnect/idle-timeout; avoid noisy traceback.
            self.close_connection = True

    def _send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        raw, encoding = maybe_gzip(raw, ctype, self.headers.get("Accept-Encoding", ""))
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if encoding:
            self.send_header("Content-Encoding", encoding)
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            self.wfile.write(raw)
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            return

    def _sse(self, obj):
        self.wfile.write(b"data: " + json.dumps(obj).encode() + b"\n\n")
        self.wfile.flush()

    def _log_stream(self, lines=40):
        """SSE tail of deck.log for the terminal view (bounded, disconnect-safe)."""
        path = os.path.join(HERE, "deck.log")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.close_connection = True
        try:
            n = clamp_int(lines, 40, 1, 200)
            with open(path, encoding="utf-8", errors="replace") as fh:
                for ln in fh.readlines()[-n:]:
                    self._sse({"line": ln.rstrip("\n")[-500:]})
                fh.seek(0, os.SEEK_END)
                pos = fh.tell()
                deadline = time.time() + 180
                last_ping = time.time()
                while time.time() < deadline:
                    fh.seek(pos)
                    ln = fh.readline()
                    if ln:
                        pos = fh.tell()
                        self._sse({"line": ln.rstrip("\n")[-500:]})
                        continue
                    try:
                        if os.path.getsize(path) < pos:  # rotated
                            pos = 0
                    except OSError:
                        pos = 0
                    time.sleep(0.5)
                    if time.time() - last_ping >= 15:
                        last_ping = time.time()
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except OSError as exc:
            try:
                self._sse({"line": "log stream unavailable: " + str(exc)[:160]})
            except OSError:
                pass

    def _authorized(self):
        if not TOKEN or not self.path.startswith("/api/"):
            return True
        supplied = self.headers.get("X-Deck-Token") or ""
        if not supplied:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            supplied = (qs.get("token") or [""])[0]
        return token_ok(supplied, TOKEN)

    def _pty_stream(self, sid, offset=0):
        sess = PTY_SESSIONS.get(sid)
        if not sess:
            self._send(404, {"ok": False, "error": "no session"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.close_connection = True  # SSE streams are one-shot
        sent = max(int(offset or 0), 0)
        while True:
            with sess["lock"]:
                off = max(sent - sess["base"], 0)
                chunk = bytes(sess["buffer"][off:])
                sent = sess["base"] + len(sess["buffer"])
            if chunk:
                try:
                    self._sse({"data": chunk.decode("utf-8", "replace"), "offset": sent})
                except OSError:
                    return
            if not sess["alive"] and not chunk:
                try:
                    self._sse({"done": True})
                except OSError:
                    pass
                return
            time.sleep(0.3)

    def _restart(self):
        """Re-launch this server with the same argv after the response flushes."""
        import shlex
        time.sleep(0.7)
        argv = selfheal.restart_argv()
        cmd = "sleep 1; exec " + " ".join(shlex.quote(a) for a in argv)
        try:
            subprocess.Popen(["/bin/sh", "-c", cmd], cwd=HERE, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        finally:
            os._exit(0)

    def do_GET(self):
        REQS["get"] += 1
        t0 = time.time()
        try:
            self._do_get()
        except Exception as exc:  # noqa: BLE001 - last-resort self-rectify net
            try:
                self._send(500, record_handler_error("get", exc))
            except Exception:  # noqa: BLE001, S110
                pass
        finally:
            track_latency(self.path, (time.time() - t0) * 1000)

    def _do_get(self):
        if not self._authorized():
            self._send(401, {"ok": False, "error": "token required"})
            return
        path, _, qs = self.path.partition("?")
        params = dict(p.split("=", 1) for p in qs.split("&") if "=" in p)
        if api_routes.handle_get(self, path, params):
            return
        out = api_companion.companion_routes(self, path, params=params)
        if out is None:
            out = api_selfheal.selfheal_routes(self, path, params=params)
        if out is not None:
            self._send(200, out)
            return
        self._send(404, {"error": "not found", "path": path})

    def do_POST(self):
        REQS["post"] += 1
        t0 = time.time()
        try:
            self._do_post()
        except Exception as exc:  # noqa: BLE001 - last-resort self-rectify net
            try:
                self._send(500, record_handler_error("post", exc))
            except Exception:  # noqa: BLE001, S110
                pass
        finally:
            track_latency(self.path, (time.time() - t0) * 1000)

    def _do_post(self):
        if not self._authorized():
            self._send(401, {"ok": False, "error": "token required"})
            return
        path = self.path.split("?")[0]
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                self._send(413, {"ok": False, "error": "request body too large", "max": MAX_BODY})
                return
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._send(400, {"ok": False, "error": "bad json"})
            return
        if api_routes.handle_post(self, path, payload):
            return
        out = api_companion.companion_routes(self, path, payload)
        if out is None:
            out = api_selfheal.selfheal_routes(self, path, payload)
        if out is None:
            out = api_backup_restore.backup_restore_routes(self, path, payload)
        if out is not None:
            code = out.pop("_status", 200)
            self._send(code, out)
            if out.get("restarting") is True:
                threading.Thread(target=self._restart, daemon=True).start()
            return
        self._send(404, {"error": "not found", "path": path})

    def do_DELETE(self):
        REQS["post"] += 1
        t0 = time.time()
        try:
            self._do_delete()
        except Exception as exc:  # noqa: BLE001 - last-resort self-rectify net
            try:
                self._send(500, record_handler_error("delete", exc))
            except Exception:  # noqa: BLE001, S110
                pass
        finally:
            track_latency(self.path, (time.time() - t0) * 1000)

    def _do_delete(self):
        if not self._authorized():
            self._send(401, {"ok": False, "error": "token required"})
            return
        path = self.path.split("?")[0]
        if path.startswith("/api/oc/"):
            code, body = oc_call(self.path[len("/api/oc"):], method="DELETE")
            self._send(code, body)
        elif path == "/api/fs":
            params = dict(p.split("=", 1) for p in self.path.partition("?")[2].split("&") if "=" in p)
            try:
                p = safe_under(WORKSPACE, urllib.parse.unquote(params.get("path", "")))
                if p == os.path.realpath(WORKSPACE):
                    raise PermissionError("refusing to delete the workspace root")
                if os.path.isdir(p):
                    shutil.rmtree(p)
                elif os.path.exists(p):
                    os.unlink(p)
                else:
                    raise FileNotFoundError("not found")
                self._send(200, {"ok": True, "deleted": os.path.relpath(p, WORKSPACE)})
            except Exception as exc:  # noqa: BLE001
                self._send(403, {"ok": False, "error": str(exc)[:160]})
        else:
            self._send(404, {"error": "not found", "path": path})

    def _stream(self, payload):
        messages = payload.get("messages") or [{"role": "user", "content": payload.get("prompt", "")}]
        messages = with_system(messages, payload.get("system"))
        chint = companion_hint(messages[-1].get("content", "") if messages else "")
        model = payload.get("model") or "auto/best-fast"
        local_model = payload.get("local_model") or DEFAULT_LOCAL
        max_tokens = clamp_int(payload.get("max_tokens"), 512, 1, 8192)
        save_message("user", content_text(messages[-1].get("content", "")) if messages else "")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.close_connection = True  # SSE streams are one-shot
        err = ""
        route = route_for(model)
        try:
            if route:
                base, env, mid = route
                key = os.environ.get(env) if env else None
                if env and not key:
                    raise RuntimeError(f"{env} is not set")
                url, hdrs, use_model = base + "/chat/completions", ({"Authorization": "Bearer " + key} if key else {}), mid
            else:
                url, hdrs, use_model = OMNI + "/v1/chat/completions", {}, model
            body = json.dumps({"model": use_model, "messages": messages, "max_tokens": max_tokens, "stream": True}).encode()
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", **hdrs})
            with urllib.request.urlopen(req, timeout=180) as resp:
                ctype = resp.headers.get("Content-Type", "")
                if "text/event-stream" not in ctype:
                    body = resp.read()
                    try:
                        j = json.loads(body)
                    except ValueError:
                        raise RuntimeError("unparseable upstream response")
                    if j.get("error"):
                        raise RuntimeError(str(j["error"])[:180])
                    text = ((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                    if not text:
                        raise RuntimeError("empty upstream response")
                    self._sse({"text": text})
                    save_message("assistant", text, model.split("/")[0] if route else "omniroute", use_model)
                    self._sse({"done": True, "via": model.split("/")[0] if route else "omniroute", "model": use_model, "companion": chint})
                    return
                emitted = False
                acc = ""
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        j = json.loads(data)
                    except ValueError:
                        continue
                    if j.get("error"):
                        msg = (j.get("error") or {}).get("message") or str(j["error"])
                        raise RuntimeError(msg[:180])
                    delta = (((j.get("choices") or [{}])[0].get("delta") or {}).get("content") or "")
                    if delta:
                        self._sse({"text": delta})
                        acc += delta
                        emitted = True
                if not emitted:
                    raise RuntimeError("upstream stream produced no text")
                save_message("assistant", acc, model.split("/")[0] if route else "omniroute", use_model)
                if companion:
                    try:
                        companion.learn_from_message(messages[-1].get("content", "") if messages else "",
                                                     use_model, model.split("/")[0] if route else "omniroute")
                    except Exception:  # noqa: BLE001, S110
                        pass
                self._sse({"done": True, "via": model.split("/")[0] if route else "omniroute", "model": use_model, "companion": chint})
                return
        except Exception as exc:  # noqa: BLE001
            err = str(exc)[:180]
            if selfheal:
                try:
                    selfheal.record_error("stream", err)
                except Exception:  # noqa: BLE001, S110
                    pass
            for fb in free_fallback_models(exclude={model}):
                fam = fb.split("/")[0]
                if not cb_ok(fam):
                    continue
                try:
                    r = http_json(OMNI + "/v1/chat/completions",
                                  {"model": fb, "messages": messages, "max_tokens": max_tokens}, timeout=45)
                    text = (r.get("choices") or [{}])[0].get("message", {}).get("content", "")
                    if not text:
                        raise RuntimeError("empty response")
                    cb_record(fam, True)
                    self._sse({"text": text})
                    save_message("assistant", text, fam, fb)
                    self._sse({"done": True, "via": fam, "model": fb, "fallback_reason": err, "companion": chint})
                    return
                except Exception as exc2:  # noqa: BLE001
                    cb_record(fam, False)
                    err += " | " + fam + ": " + str(exc2)[:100]
        try:
            body = json.dumps({"model": local_model, "messages": messages, "stream": True,
                               "options": {"num_predict": max_tokens}}).encode()
            req = urllib.request.Request(OLLAMA + "/api/chat", data=body, headers={"Content-Type": "application/json"})
            acc = ""
            with urllib.request.urlopen(req, timeout=300) as resp:
                for raw in resp:
                    try:
                        j = json.loads(raw)
                    except ValueError:
                        continue
                    txt = (j.get("message") or {}).get("content") or ""
                    if txt:
                        self._sse({"text": txt})
                        acc += txt
                    if j.get("done"):
                        break
            save_message("assistant", acc, "ollama", local_model)
            if companion:
                try:
                    companion.learn_from_message(messages[-1].get("content", "") if messages else "",
                                                 local_model, "ollama")
                except Exception:  # noqa: BLE001, S110
                    pass
            self._sse({"done": True, "via": "ollama", "model": local_model, "fallback_reason": err, "companion": chint})
        except Exception as exc:  # noqa: BLE001
            if selfheal:
                try:
                    selfheal.record_error("network", err + " | ollama: " + str(exc)[:120])
                except Exception:  # noqa: BLE001, S110
                    pass
            queue_add({"messages": messages, "model": model, "local_model": local_model, "max_tokens": max_tokens},
                      err + " | ollama: " + str(exc)[:180])
            self._sse({"done": True, "error": err + " | ollama: " + str(exc)[:180], "queued": True})


ENDPOINTS_FILE = os.path.join(HERE, "data", "endpoints.json")


def register_endpoint(port, host="127.0.0.1", path=None):
    """Record this server's live endpoint so stdio MCP bridges can resolve it.

    The bridge re-reads the registry on every request (the port is
    per-process), so one entry per URL is kept, updated in place.
    """
    path = path or ENDPOINTS_FILE
    host = "127.0.0.1" if host in ("0.0.0.0", "", "::") else host
    url = f"http://{host}:{port}"
    entry = {"url": url, "pid": os.getpid(), "workspace": HERE,
             "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, encoding="utf-8") as fh:
                entries = [e for e in json.load(fh) if isinstance(e, dict)]
        except Exception:  # noqa: BLE001 - missing/corrupt registry starts fresh
            entries = []
        entries = [e for e in entries if e.get("url") != url]
        entries.append(entry)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(entries, fh, indent=1)
        os.replace(tmp, path)
    except Exception:  # noqa: BLE001 - registration must never block startup
        pass


def main():
    ap = argparse.ArgumentParser(description="JARVIS local server")
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--host", default=os.environ.get("AGENT_DECK_HOST","127.0.0.1"), help="use 0.0.0.0 to expose on the LAN (or set AGENT_DECK_HOST)")
    ap.add_argument("--token", default="", help="require this token for /api requests (recommended with --host 0.0.0.0)")
    args = ap.parse_args()
    load_env_files()
    global TOKEN
    TOKEN = args.token or TOKEN or os.environ.get("DECK_TOKEN", "")
    auth.TOKEN = TOKEN
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"WARNING: bound to {args.host} with no authentication - anyone on the network can use this API.")
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    register_endpoint(srv.server_address[1], args.host)
    stop = threading.Event()
    threading.Thread(target=auto_heal_loop, args=(stop,), daemon=True).start()
    threading.Thread(target=pty_reaper_loop, args=(stop,), daemon=True).start()

    def _graceful(signum, frame):
        stop.set()
        for sid in list(PTY_SESSIONS):
            try:
                pty_close({"id": sid})
            except Exception:  # noqa: BLE001, S110
                pass
        threading.Thread(target=srv.shutdown, daemon=True).start()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _graceful)
        except (ValueError, OSError):
            pass
    print(f"JARVIS on http://{args.host}:{args.port}  (omniroute={OMNI}, ollama={OLLAMA}, workspace={WORKSPACE})")
    srv.serve_forever()


if __name__ == "__main__":
    main()


# --- CRDT beyond LWW/tombstones (MVReg / OR-Set), persisted to sync_state ---
_CRDT_STATE = {}
_CRDT_LOADED = False


def _crdt_load():
    """Hydrate _CRDT_STATE from sync_state rows keyed ``crdt:<mode>:<key>``.

    Runs once per process (lazy, on first CRDT access) so merges survive
    restarts. DB failures never break the in-memory merge path.
    """
    global _CRDT_LOADED
    if _CRDT_LOADED:
        return
    _CRDT_LOADED = True
    try:
        con = _sync_con()
        rows = con.execute(
            "select key, value from sync_state where key like 'crdt:%' and deleted=0").fetchall()
        con.close()
    except Exception:  # noqa: BLE001
        return
    for skey, raw in rows:
        parts = str(skey).split(":", 2)
        if len(parts) != 3:
            continue
        try:
            val = json.loads(raw) if raw else None
        except ValueError:
            continue
        if isinstance(val, dict):
            _CRDT_STATE[parts[2]] = val


def _crdt_persist(mode, key, state, origin):
    """Upsert one CRDT entry into sync_state (+ a sync_log audit row).

    Returns True on success; a persistence failure must never fail a merge
    that already applied in memory, so callers only report the flag.
    """
    try:
        import crdt
        con = _sync_con()
        clock = crdt.state_clock(mode, state)
        con.execute(
            "insert into sync_state(key, value, clock, origin, deleted, updated) "
            "values(?,?,?,?,0,current_timestamp) "
            "on conflict(key) do update set value=excluded.value, clock=excluded.clock, "
            "origin=excluded.origin, deleted=0, updated=current_timestamp",
            (crdt.state_key(mode, key), json.dumps(state), clock, origin))
        con.execute("insert into sync_log(origin, kind, payload) values(?,?,?)",
                    (origin, "crdt:%s" % mode,
                     json.dumps({"key": key, "clock": clock})[:8000]))
        con.commit()
        con.close()
        return True
    except Exception:  # noqa: BLE001
        return False


def crdt_merge(payload):
    """Merge CRDT values (MVReg or OR-Set) beyond LWW/tombstones.

    payload: {mode: "mvreg"|"orset", origin, changes: [{key, value, vc?, tag?, delete?}]}
    Every applied change is persisted to sync_state (see _crdt_persist) and
    reported with ``persisted: true/false``; hydrated back on first access
    after a restart via _crdt_load.
    """
    import crdt
    payload = payload or {}
    mode = str(payload.get("mode") or "mvreg").lower()
    origin = str(payload.get("origin") or "")[:80]
    changes = payload.get("changes") or []
    if not isinstance(changes, list):
        return {"ok": False, "error": "changes must be a list"}
    _crdt_load()
    applied, rejected = [], []
    for c in changes[:200]:
        if not isinstance(c, dict):
            continue
        key = str(c.get("key") or "")[:200]
        if not key:
            continue
        try:
            if mode == "orset":
                s = _CRDT_STATE.get(key, {"elements": [], "tombstones": []})
                if c.get("delete"):
                    s = crdt.orset_remove(s, c.get("value"))
                else:
                    tag = str(c.get("tag") or "%s:%s" % (origin, int(c.get("clock") or 0)))
                    s = crdt.orset_add(s, c.get("value"), tag)
                _CRDT_STATE[key] = s
                applied.append({"key": key, "members": crdt.orset_members(s),
                                "persisted": _crdt_persist(mode, key, s, origin)})
            else:
                reg = _CRDT_STATE.get(key, {"values": [], "vc": {}})
                incoming = {"values": [c.get("value")], "vc": c.get("vc") or {}}
                # auto-bump vector clock for this origin when none supplied
                if not incoming["vc"]:
                    incoming["vc"] = crdt.vc_inc({}, origin)
                merged = crdt.mvreg_merge(reg, incoming)
                _CRDT_STATE[key] = merged
                applied.append({"key": key, "values": merged["values"], "vc": merged["vc"],
                                "persisted": _crdt_persist(mode, key, merged, origin)})
        except Exception as exc:  # noqa: BLE001
            rejected.append({"key": key, "error": str(exc)[:120]})
    return {"ok": True, "mode": mode, "origin": origin, "applied": applied, "rejected": rejected}


def crdt_state(key=None):
    _crdt_load()
    if key is None:
        return {"ok": True, "state": _CRDT_STATE, "keys": len(_CRDT_STATE)}
    return {"ok": True, "key": key, "value": _CRDT_STATE.get(str(key))}
