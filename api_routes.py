"""General API route dispatch for the JARVIS server.

Extracted from server.py ``do_GET`` / ``do_POST``. These functions send the
response through the handler and report whether the path was handled; the
server then falls through to the specialized companion / selfheal / backup
modules and finally to 404. Stdlib only.
"""

import os
import shutil
import urllib.parse

import static
import work


def _srv():
    """The server module, imported lazily to avoid an import cycle."""
    import server
    return server


def handle_get(handler, path, params):
    """Serve a general GET route. Returns True when the path was handled."""
    srv = _srv()
    handled = True
    if path in ("/", "/index.html", "/manifest.webmanifest", "/sw.js", "/icon.svg",
                "/term.html", "/term.js", "/vendor/xterm.js", "/vendor/xterm.css",
                "/vendor/addon-fit.js", "/voice.html", "/voice.js", "/avatar.js",
                "/mobile-bar.html", "/mobile-bar.js",
                "/wake-watch.html", "/wake-watch.js",
                "/crdt.html", "/crdt.js",
                "/hub.html", "/hub.js",
                "/work.html", "/work.js",
                "/spend.html", "/spend.js",
                "/usagemodels.html", "/usagemodels.js",
                "/usagedaily.html", "/usagedaily.js",
                "/companiondigest.html", "/companiondigest.js",
                "/companionbriefing.html", "/companionbriefing.js",
                "/selfhealerrors.html", "/selfhealerrors.js",
                "/selfhealstatus.html", "/selfhealstatus.js",
                "/version.html", "/version.js",
                "/selfheallast.html", "/selfheallast.js",
                "/companionprofile.html", "/companionprofile.js",
                "/selfupdatecheck.html", "/selfupdatecheck.js",
                "/mcp.html", "/mcp.js"):
        static.serve_static(handler, path)
    elif path in static._ASSETS:
        static.serve_static(handler, path)
    elif path == "/api/models":
        handler._send(200, srv.models_payload(force=bool(params.get("force"))))
    elif path == "/api/providers":
        handler._send(200, srv.providers_payload())
    elif path == "/api/local":
        handler._send(200, srv.local_payload())
    elif path == "/api/usage":
        handler._send(200, srv.usage_payload())
    elif path == "/api/usage/daily":
        handler._send(200, srv.usage_daily(int(params.get("days", 7) or 7)))
    elif path == "/api/usage/models":
        handler._send(200, srv.usage_top_models())
    elif path == "/api/traces":
        handler._send(200, srv.traces_payload(int(params.get("limit", 20) or 20)))
    elif path == "/api/spend":
        handler._send(200, srv.spend_payload())
    elif path == "/api/sessions/graph":
        handler._send(200, srv.sessions_graph(int(params.get("limit", 80) or 80)))
    elif path == "/api/voice/status":
        handler._send(200, srv.voice_status())
    elif path == "/api/mobile-bar":
        handler._send(200, srv.mobile_bar_status())
    elif path == "/api/voice/wake-watch":
        handler._send(200, srv.wake_watch_status())
    elif path == "/api/sync":
        handler._send(200, srv.sync_pull(params.get("since", 0), params.get("limit", 200)))
    elif path == "/api/sync/state":
        handler._send(200, srv.sync_state())
    elif path == "/api/crdt":
        handler._send(200, srv.crdt_state(params.get("key")))
    elif path == "/api/companion/state":
        handler._send(200, srv.companion_state())
    elif path == "/api/skills":
        handler._send(200, srv.skills_payload(urllib.parse.unquote(params.get("q", ""))))
    elif path == "/api/docs":
        try:
            handler._send(200, srv.read_doc(params.get("name", "README")))
        except Exception as exc:  # noqa: BLE001
            handler._send(404, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/mining":
        handler._send(200, srv.mining_payload())
    elif path == "/api/mining/sources":
        handler._send(200, srv.mining_sources_payload())
    elif path == "/api/mining/summary":
        handler._send(200, srv.mining_summary_payload(int(params.get("limit", 30) or 30)))
    elif path == "/api/mining/targets":
        handler._send(200, srv.mining_targets_payload())
    elif path == "/api/provider-status":
        handler._send(200, srv.provider_status_payload())
    elif path == "/api/mcp":
        handler._send(200, srv.mcp_payload())
    elif path == "/api/agents":
        handler._send(200, srv.agents_payload(force=bool(params.get("force"))))
    elif path.startswith("/api/skills/"):
        try:
            handler._send(200, srv.read_skill(urllib.parse.unquote(path[len("/api/skills/"):])))
        except Exception as exc:  # noqa: BLE001
            handler._send(404, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/history":
        handler._send(200, {"ok": True, "messages": srv.list_history(int(params.get("limit", 50)),
                                                                   urllib.parse.unquote(params.get("q", "")) or None,
                                                                   params.get("before") or None)})
    elif path == "/api/queue":
        handler._send(200, {"ok": True, "items": srv.queue_list()})
    elif path == "/api/work":
        try:
            handler._send(200, work.payload())
        except Exception as exc:  # noqa: BLE001
            handler._send(500, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/logs":
        handler._send(200, srv.tail_log(params.get("lines", 100)))
    elif path == "/api/logs/stream":
        handler._log_stream(params.get("lines", 40))
    elif path == "/api/settings":
        handler._send(200, {"ok": True, "settings": srv.load_settings()})
    elif path == "/api/audit":
        handler._send(200, {"ok": True, "entries": srv.audit_list(int(params.get("limit", 50) or 50))})
    elif path == "/api/metrics":
        handler._send(200, srv.metrics_payload())
    elif path == "/api/selfcheck":
        handler._send(200, srv.selfcheck())
    elif path.startswith("/api/oc/"):
        code, body = srv.oc_call(handler.path[len("/api/oc"):])
        handler._send(code, body)
    elif path == "/api/health":
        try:
            provs = {pid: bool(e.get("configured")) for pid, e in srv.providers_payload(probe=False)["providers"].items()}
        except Exception:  # noqa: BLE001
            provs = {}
        handler._send(200, {"ok": True, "app": "jarvis", "version": srv.selfheal.VERSION if srv.selfheal else "0.2",
                            "workspace": srv.WORKSPACE, "remote": bool(shutil.which("ssh")),
                            "mosh": bool(shutil.which("mosh")), "requests": dict(srv.REQS),
                            "providers": provs, "auto_heal": srv.AUTO_HEAL["last"],
                            "apk": {"package": "deck.agent.app", "versionName": "0.5.0", "versionCode": 900}})
    elif path == "/api/fs/list":
        try:
            p = srv.safe_under(srv.WORKSPACE, urllib.parse.unquote(params.get("path", ".")))
            entries = [{"name": n, "dir": os.path.isdir(os.path.join(p, n)),
                        "size": os.path.getsize(os.path.join(p, n)) if os.path.isfile(os.path.join(p, n)) else None}
                       for n in sorted(os.listdir(p))[:200]]
            handler._send(200, {"ok": True, "root": srv.WORKSPACE, "path": os.path.relpath(p, srv.WORKSPACE), "entries": entries})
        except Exception as exc:  # noqa: BLE001
            handler._send(403, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/fs/search":
        try:
            handler._send(200, srv.fs_search(urllib.parse.unquote(params.get("q", "")), params.get("path", ".")))
        except Exception as exc:  # noqa: BLE001
            handler._send(400, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/fs/read":
        try:
            p = srv.safe_under(srv.WORKSPACE, urllib.parse.unquote(params.get("path", "")))
            with open(p, encoding="utf-8", errors="replace") as fh:
                handler._send(200, {"ok": True, "path": os.path.relpath(p, srv.WORKSPACE), "content": fh.read(srv.MAX_FILE)})
        except Exception as exc:  # noqa: BLE001
            handler._send(403, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/remote/hosts":
        handler._send(200, srv.remote_hosts())
    elif path == "/api/remote/pty/stream":
        handler._pty_stream(params.get("id", ""), params.get("offset", 0))
    elif path == "/api/remote/pty/read":
        code, body = srv.pty_read(params.get("id", ""), params.get("offset", 0))
        handler._send(code, body)
    else:
        handled = False
    return handled


def _work_send(handler, fn, payload):
    """Run a work-board operation and map its errors to HTTP codes."""
    try:
        handler._send(200, fn(payload))
    except work.WorkError as exc:
        handler._send(exc.status, {"ok": False, "error": str(exc)})
    except Exception as exc:  # noqa: BLE001
        handler._send(500, {"ok": False, "error": str(exc)[:160]})


def handle_post(handler, path, payload):
    """Serve a general POST route. Returns True when the path was handled."""
    srv = _srv()
    handled = True
    if path == "/api/chat":
        handler._send(200, srv.chat(payload))
    elif path == "/api/chat/stream":
        handler._stream(payload)
    elif path == "/api/models/test":
        handler._send(200, srv.model_test(str(payload.get("model") or "auto/best-fast")))
    elif path == "/api/agent":
        handler._send(200, srv.agent(payload))
    elif path == "/api/history/clear":
        handler._send(200, srv.clear_history())
    elif path == "/api/queue/flush":
        handler._send(200, srv.queue_flush())
    elif path == "/api/queue/clear":
        handler._send(200, srv.queue_clear())
    elif path == "/api/work/create-project":
        _work_send(handler, work.create_project, payload)
    elif path == "/api/work/create-task":
        _work_send(handler, work.create_task, payload)
    elif path == "/api/work/update-task":
        _work_send(handler, work.update_task, payload)
    elif path == "/api/work/delete-task":
        _work_send(handler, work.delete_task, payload)
    elif path == "/api/work/assign":
        _work_send(handler, work.assign_task, payload)
    elif path == "/api/settings":
        handler._send(200, srv.save_settings(payload))
    elif path.startswith("/api/oc/"):
        code, body = srv.oc_call(handler.path[len("/api/oc"):], payload)
        handler._send(code, body)
    elif path == "/api/fs/write":
        try:
            p = srv.safe_under(srv.WORKSPACE, payload.get("path", ""))
            content = str(payload.get("content", ""))
            if len(content) > srv.MAX_FILE:
                raise ValueError("file too large")
            if os.path.dirname(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(content)
            handler._send(200, {"ok": True, "path": os.path.relpath(p, srv.WORKSPACE), "bytes": len(content)})
        except Exception as exc:  # noqa: BLE001
            handler._send(403, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/fs/mkdir":
        try:
            p = srv.safe_under(srv.WORKSPACE, payload.get("path", ""))
            os.makedirs(p, exist_ok=True)
            handler._send(200, {"ok": True, "path": os.path.relpath(p, srv.WORKSPACE)})
        except Exception as exc:  # noqa: BLE001
            handler._send(403, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/fs/rename":
        try:
            handler._send(200, srv.fs_rename(str(payload.get("from", "")), str(payload.get("to", ""))))
        except Exception as exc:  # noqa: BLE001
            handler._send(403, {"ok": False, "error": str(exc)[:160]})
    elif path == "/api/remote/exec":
        code, body = srv.remote_exec(payload)
        handler._send(code, body)
    elif path == "/api/remote/hosts":
        code, body = srv.add_host(payload)
        handler._send(code, body)
    elif path == "/api/remote/hosts/remove":
        code, body = srv.remove_host(payload)
        handler._send(code, body)
    elif path == "/api/remote/mosh":
        code, body = srv.mosh_command(payload)
        handler._send(code, body)
    elif path == "/api/voice/turn":
        handler._send(200, srv.voice_turn(payload))
    elif path == "/api/voice/wake":
        handler._send(200, srv.voice_wake(payload))
    elif path == "/api/mobile-bar":
        handler._send(200, srv.mobile_bar_perform(payload))
    elif path == "/api/voice/wake-watch":
        handler._send(200, srv.wake_watch_action(payload))
    elif path == "/api/voice/wake-watch/feed-audio":
        handler._send(200, srv.wake_watch_feed_audio(payload))
    elif path == "/api/sync":
        handler._send(200, srv.sync_push(payload))
    elif path == "/api/sync/merge":
        handler._send(200, srv.sync_merge(payload))
    elif path == "/api/crdt/merge":
        handler._send(200, srv.crdt_merge(payload))
    elif path == "/api/companion/ask":
        handler._send(200, srv.companion_ask_api(payload))
    elif path == "/api/remote/scp":
        code, body = srv.remote_scp(payload)
        handler._send(code, body)
    elif path == "/api/remote/pty/start":
        code, body = srv.pty_start(payload)
        handler._send(code, body)
    elif path == "/api/remote/pty/input":
        code, body = srv.pty_input(payload)
        handler._send(code, body)
    elif path == "/api/remote/pty/resize":
        code, body = srv.pty_resize(payload)
        handler._send(code, body)
    elif path == "/api/remote/pty/close":
        code, body = srv.pty_close(payload)
        handler._send(code, body)
    else:
        handled = False
    return handled
