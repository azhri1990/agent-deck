#!/usr/bin/env python3
"""Agent Deck MCP server (stdio).

Exposes the local Agent Deck HTTP API as MCP tools so any MCP client - an IDE, a
CLI agent, OpenCode - can drive the phone's AI stack (gateway models, chat, workspace
files, PTY terminals) through one passthrough.

Run:  python3 mcp_server.py        (expects Agent Deck on http://127.0.0.1:8099)
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.join(HERE, "data", "endpoints.json")
DEFAULT_URL = "http://127.0.0.1:8099"


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except Exception:  # noqa: BLE001 - any failure means "not provably alive"
        return False


def load_endpoints(path=None, alive=None):
    """Live Agent Deck endpoints from the registry (entries with dead pids dropped).

    Read fresh on every request: the server's port is per-process, so a client
    must never cache it.
    """
    alive = _pid_alive if alive is None else alive
    try:
        with open(path or REGISTRY, encoding="utf-8") as fh:
            entries = json.load(fh)
    except Exception:  # noqa: BLE001 - no registry yet is a normal state
        return []
    out = []
    for e in entries if isinstance(entries, list) else []:
        if not isinstance(e, dict) or not e.get("url"):
            continue
        if e.get("pid") and not alive(e["pid"]):
            continue
        out.append(e)
    return out


def _match_len(workspace, cwd):
    ws = os.path.normpath(workspace or "")
    cur = os.path.normpath(cwd or "")
    if not ws or not cur or ws == "." or cur == ".":
        return 0
    if cur == ws:
        return len(ws) + 1
    return len(ws) if cur.startswith(ws + os.sep) else 0


def resolve_base(entries=None, cwd=None, env_url=None):
    """Pick the live endpoint for this client.

    Order: the endpoint whose workspace contains the client's cwd (longest
    prefix wins), else the most recently updated one, else AGENT_DECK_URL,
    else the default. Never cached across requests.
    """
    entries = load_endpoints() if entries is None else entries
    cwd = os.getcwd() if cwd is None else cwd
    env_url = (os.environ.get("AGENT_DECK_URL") if env_url is None else env_url) or ""
    best, best_score = None, 0
    for e in entries:
        score = _match_len(e.get("workspace"), cwd)
        if score > best_score:
            best, best_score = e, score
    if best:
        return best["url"]
    if entries:
        return sorted(entries, key=lambda e: str(e.get("updated_at") or ""))[-1]["url"]
    return env_url or DEFAULT_URL


def call(method, path, payload=None, timeout=120):
    base = resolve_base()  # per request: the endpoint can move between calls
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        try:
            return json.load(exc)
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": f"HTTP {exc.code}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}


TOOLS = [
    ("deck_health", "Check the Agent Deck server, workspace and ssh/mosh availability.", {}, []),
    ("deck_models", "List the live model catalog from OmniRoute (count, families, keyless routes).",
     {"keyless_only": {"type": "boolean", "description": "return only the keyless model ids"}}, []),
    ("deck_chat", "Send a prompt through OmniRoute with automatic local Ollama fallback.",
     {"prompt": {"type": "string"}, "model": {"type": "string"}, "max_tokens": {"type": "integer"}}, ["prompt"]),
    ("deck_fs_list", "List files in the Agent Deck workspace.", {"path": {"type": "string"}}, []),
    ("deck_fs_read", "Read a file from the workspace.", {"path": {"type": "string"}}, ["path"]),
    ("deck_fs_write", "Write a file inside the workspace.", {"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"]),
    ("deck_pty_start", "Start a PTY terminal: mode local, ssh or mosh.",
     {"mode": {"type": "string", "enum": ["local", "ssh", "mosh"]}, "host": {"type": "string", "description": "host or saved-host alias"}}, []),
    ("deck_pty_input", "Send keystrokes to a PTY session.", {"id": {"type": "string"}, "data": {"type": "string"}}, ["id", "data"]),
    ("deck_pty_read", "Read buffered PTY output without blocking (pass the last offset to get only new output).",
     {"id": {"type": "string"}, "offset": {"type": "integer"}}, ["id"]),
    ("deck_pty_close", "Close a PTY session.", {"id": {"type": "string"}}, ["id"]),
    ("deck_remote_exec", "Run a shell command on a saved SSH host (honors its port and key).",
     {"host": {"type": "string", "description": "saved-host alias or user@host"}, "command": {"type": "string"}}, ["host", "command"]),
    ("deck_remote_scp", "Copy a file between the workspace and a saved SSH host.",
     {"host": {"type": "string"}, "direction": {"type": "string", "enum": ["push", "pull"]},
      "local": {"type": "string", "description": "path inside the workspace"}, "remote": {"type": "string", "description": "path on the remote host"}},
     ["host", "local", "remote"]),
    ("deck_memory_blocks", "Read or write the companion's persistent memory blocks (letta-style labeled memory sections).",
     {"action": {"type": "string", "enum": ["list", "get", "set", "delete"], "description": "default list"},
      "label": {"type": "string", "description": "block label slug (e.g. user, project, persona)"},
      "value": {"type": "string", "description": "new block content for set (max 4000 chars)"}}, ["action"]),
    ("deck_session_memory", "Search or add companion session memories (append-only notes about what happened in a session).",
     {"action": {"type": "string", "enum": ["search", "remember"], "description": "default search"},
      "q": {"type": "string", "description": "search text (search)"},
      "session_id": {"type": "string"}, "title": {"type": "string"},
      "detail": {"type": "string", "description": "max 2000 chars"}}, ["action"]),
    ("deck_oc_get", "GET a path from the local OpenCode server through Agent Deck (e.g. /api/info).",
     {"path": {"type": "string", "description": "path starting with /api/"}}, ["path"]),
]


def handle(name, args):
    if name == "deck_health":
        return call("GET", "/api/health")
    if name == "deck_models":
        r = call("GET", "/api/models", timeout=30)
        if args.get("keyless_only"):
            return {"ok": r.get("ok"), "keyless": r.get("keyless", []), "count": len(r.get("keyless", []))}
        fams = r.get("families") or {}
        return {"ok": r.get("ok"), "count": r.get("count"), "families": {k: len(v) for k, v in fams.items()},
                "keyless": len(r.get("keyless", [])), "extra": r.get("extra")}
    if name == "deck_chat":
        return call("POST", "/api/chat", {"prompt": args.get("prompt", ""), "model": args.get("model"),
                                          "max_tokens": args.get("max_tokens")}, timeout=300)
    if name == "deck_fs_list":
        return call("GET", "/api/fs/list?path=" + urllib.parse.quote(args.get("path", ".")))
    if name == "deck_fs_read":
        return call("GET", "/api/fs/read?path=" + urllib.parse.quote(args.get("path", "")))
    if name == "deck_fs_write":
        return call("POST", "/api/fs/write", {"path": args.get("path", ""), "content": args.get("content", "")})
    if name == "deck_pty_start":
        return call("POST", "/api/remote/pty/start", {"mode": args.get("mode", "local"), "host": args.get("host", "")})
    if name == "deck_pty_input":
        return call("POST", "/api/remote/pty/input", {"id": args.get("id"), "data": args.get("data", "")})
    if name == "deck_pty_read":
        return call("GET", f"/api/remote/pty/read?id={urllib.parse.quote(str(args.get('id') or ''))}&offset={int(args.get('offset') or 0)}")
    if name == "deck_pty_close":
        return call("POST", "/api/remote/pty/close", {"id": args.get("id")})
    if name == "deck_remote_exec":
        return call("POST", "/api/remote/exec", {"host": args.get("host", ""), "command": args.get("command", "")}, timeout=90)
    if name == "deck_remote_scp":
        return call("POST", "/api/remote/scp", {"host": args.get("host", ""), "direction": args.get("direction", "push"),
                                                 "local": args.get("local", ""), "remote": args.get("remote", "")}, timeout=150)
    if name == "deck_memory_blocks":
        action = args.get("action") or "list"
        if action == "list":
            return call("GET", "/api/companion/blocks")
        if action == "get":
            return call("GET", "/api/companion/blocks?label=" + urllib.parse.quote(args.get("label", "")))
        if action == "set":
            return call("POST", "/api/companion/blocks",
                        {"label": args.get("label", ""), "value": args.get("value", "")})
        if action == "delete":
            return call("POST", "/api/companion/blocks/delete", {"label": args.get("label", "")})
        return {"ok": False, "error": "unknown action " + str(action)}
    if name == "deck_session_memory":
        action = args.get("action") or "search"
        if action == "search":
            return call("GET", "/api/companion/memories?q=" + urllib.parse.quote(args.get("q", "")))
        if action == "remember":
            return call("POST", "/api/companion/memories",
                        {"session_id": args.get("session_id", ""), "title": args.get("title", ""),
                         "detail": args.get("detail", "")})
        return {"ok": False, "error": "unknown action " + str(action)}
    if name == "deck_oc_get":
        return call("GET", "/api/oc" + urllib.parse.quote(args.get("path", ""), safe="/:?=&"), timeout=40)
    return {"ok": False, "error": "unknown tool " + name}


def reply(msg_id, result):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": result}) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if not isinstance(msg, dict):
            continue
        method, msg_id = msg.get("method"), msg.get("id")
        if method == "initialize":
            reply(msg_id, {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                           "serverInfo": {"name": "agent-deck-mcp", "version": "0.1"}})
        elif method == "tools/list":
            reply(msg_id, {"tools": [{"name": n, "description": d,
                                      "inputSchema": {"type": "object", "properties": p, "required": req}}
                                     for n, d, p, req in TOOLS]})
        elif method == "tools/call":
            params = msg.get("params") or {}
            try:
                res = handle(params.get("name"), params.get("arguments") or {})
                text = json.dumps(res)[:6000]
                reply(msg_id, {"content": [{"type": "text", "text": text}],
                               "isError": not bool(res.get("ok", True))})
            except Exception as exc:  # noqa: BLE001 - never kill the stdio server on a bad call
                reply(msg_id, {"content": [{"type": "text", "text": json.dumps(
                    {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:200]}"})}],
                    "isError": True})
        elif method == "ping":
            reply(msg_id, {})
        elif method in ("notifications/initialized", "notifications/cancelled"):
            continue
        elif method == "shutdown":
            reply(msg_id, {})
            break
        elif msg_id is not None:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": msg_id,
                                         "error": {"code": -32601, "message": "method not found"}}) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
