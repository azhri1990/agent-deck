#!/usr/bin/env python3
"""Agent Deck - a mobile-first control plane for OmniRoute + local models.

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
MAX_FILE = 200_000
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
            results.append({"id": qid, "ok": False})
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
    hdrs = {"Content-Type": "application/json", "User-Agent": "agent-deck/0.2"}
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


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
    with open(p, encoding="utf-8", errors="replace") as fh:
        return {"ok": True, "name": key, "content": fh.read(MAX_FILE)}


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


def mining_payload():
    """Mining artifacts: report list (served as docs) + sweep-registry summary."""
    out = {"ok": True, "reports": sorted(k for k in DOCS_ALLOWED if k.startswith("MINING-"))}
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
    system = ("You are the Deck Companion inside Agent Deck, a local agent control plane on an Android phone. "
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
                                "detail": "A newer agent-deck bundle is in the workspace.",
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
            res = {"ok": True, "via": model.split("/")[0], "model": mid,
                   "text": (r.get("choices") or [{}])[0].get("message", {}).get("content", "")}
        else:
            r = http_json(OMNI + "/v1/chat/completions",
                          {"model": model, "messages": messages, "max_tokens": max_tokens}, timeout=180)
            res = {"ok": True, "via": "omniroute", "model": r.get("model", model),
                   "text": (r.get("choices") or [{}])[0].get("message", {}).get("content", "")}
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
                cb_record(fam, True)
                res = {"ok": True, "via": fam, "model": fb,
                       "text": (r.get("choices") or [{}])[0].get("message", {}).get("content", ""),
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
            res = {"ok": True, "via": "ollama", "model": local_model,
                   "text": (r.get("message") or {}).get("content", ""),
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
    "You are Agent Deck, running on an Android phone. You can inspect and edit files "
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
        return json.load(open(HOSTS_FILE))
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
    server_version = "AgentDeck/0.4.212"
    protocol_version = "HTTP/1.1"   # keep-alive: reuse the connection on mobile
    timeout = 60                   # idle keep-alive connections close after 60 s

    def log_message(self, *args):
        pass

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
        self.end_headers()
        self.wfile.write(raw)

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
    ap = argparse.ArgumentParser(description="Agent Deck local server")
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to expose on the LAN")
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
    print(f"Agent Deck on http://{args.host}:{args.port}  (omniroute={OMNI}, ollama={OLLAMA}, workspace={WORKSPACE})")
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
