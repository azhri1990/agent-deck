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

BASE = os.environ.get("AGENT_DECK_URL", "http://127.0.0.1:8099")


def call(method, path, payload=None, timeout=120):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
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
            res = handle(params.get("name"), params.get("arguments") or {})
            reply(msg_id, {"content": [{"type": "text", "text": json.dumps(res)[:6000]}],
                           "isError": not bool(res.get("ok", True))})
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
