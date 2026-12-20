#!/usr/bin/env python3
"""Agent Deck CLI - drive a running Agent Deck server from any terminal."""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("AGENT_DECK_URL", "http://127.0.0.1:8099")


def call(method, path, payload=None, timeout=300):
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


def main():
    ap = argparse.ArgumentParser(prog="agent-deck", description="Agent Deck CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("health", help="server health")
    pm = sub.add_parser("models", help="live model catalog")
    pm.add_argument("--keyless", action="store_true")
    pc = sub.add_parser("chat", help="send a prompt (cloud -> keyless -> local fallback)")
    pc.add_argument("prompt")
    pc.add_argument("--model")
    pc.add_argument("--max-tokens", type=int, default=256)
    pc.add_argument("--local")

    pf = sub.add_parser("fs", help="workspace files")
    fs = pf.add_subparsers(dest="fs", required=True)
    ls = fs.add_parser("ls"); ls.add_argument("path", nargs="?", default=".")
    rd = fs.add_parser("read"); rd.add_argument("path")
    wr = fs.add_parser("write"); wr.add_argument("path"); wr.add_argument("content")

    pp = sub.add_parser("pty", help="PTY terminals")
    pt = pp.add_subparsers(dest="pty", required=True)
    st = pt.add_parser("start"); st.add_argument("--mode", default="local", choices=["local", "ssh", "mosh"]); st.add_argument("--host", default="")
    ip = pt.add_parser("input"); ip.add_argument("id"); ip.add_argument("data")
    rp = pt.add_parser("read"); rp.add_argument("id"); rp.add_argument("--offset", type=int, default=0)
    cp = pt.add_parser("close"); cp.add_argument("id")

    args = ap.parse_args()
    if args.cmd == "health":
        out = call("GET", "/api/health")
    elif args.cmd == "models":
        out = call("GET", "/api/models", timeout=30)
        if args.keyless:
            out = {"ok": out.get("ok"), "keyless": out.get("keyless", [])}
    elif args.cmd == "chat":
        out = call("POST", "/api/chat", {"prompt": args.prompt, "model": args.model,
                                         "max_tokens": args.max_tokens, "local_model": args.local})
    elif args.cmd == "fs":
        if args.fs == "ls":
            out = call("GET", "/api/fs/list?path=" + urllib.parse.quote(args.path))
        elif args.fs == "read":
            out = call("GET", "/api/fs/read?path=" + urllib.parse.quote(args.path))
        else:
            out = call("POST", "/api/fs/write", {"path": args.path, "content": args.content})
    elif args.cmd == "pty":
        if args.pty == "start":
            out = call("POST", "/api/remote/pty/start", {"mode": args.mode, "host": args.host})
        elif args.pty == "input":
            out = call("POST", "/api/remote/pty/input", {"id": args.id, "data": args.data})
        elif args.pty == "read":
            out = call("GET", f"/api/remote/pty/read?id={urllib.parse.quote(args.id)}&offset={args.offset}", timeout=30)
        else:
            out = call("POST", "/api/remote/pty/close", {"id": args.id})
    else:
        out = {"ok": False, "error": "unknown command"}
    print(json.dumps(out, indent=1)[:6000])
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
