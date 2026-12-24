"""Companion API routes for the Agent Deck server.

Extracted from server.py: every ``/api/companion/*`` branch for GET and POST.
``companion_routes`` returns a JSON-able dict (the server sends it) or None
when the path is not a companion route. Stdlib only.
"""

import urllib.parse


def _srv():
    """The server module, imported lazily to avoid an import cycle."""
    import server
    return server


def companion_routes(handler, path, payload=None, params=None):
    """Handle /api/companion/*. Returns the response dict, or None if unhandled.

    ``params`` is passed for GET dispatch, ``payload`` for POST dispatch.
    """
    srv = _srv()
    companion = srv.companion
    if params is not None:
        params = params or {}
        if path == "/api/companion/state":
            snap = companion.snapshot() if companion else {"ok": False, "error": "companion unavailable"}
            try:
                snap["plan"] = srv.companion_plan()["actions"]
            except Exception:  # noqa: BLE001
                snap["plan"] = []
            return snap
        if path == "/api/companion/advice":
            return (companion.answer(urllib.parse.unquote(params.get("q", "")))
                    if companion else {"ok": False, "error": "companion unavailable"})
        if path == "/api/companion/route":
            if not companion:
                return {"ok": False, "error": "companion unavailable"}
            base = companion.suggest_for_prompt(urllib.parse.unquote(params.get("q", "")))
            used = [p["key"].split(":", 1)[1] for p in companion.prefs(limit=80) if p["key"].startswith("model:")]
            if base.get("hints"):
                base["hints"] = srv.enrich_route(base["hints"], used)
            return base
        if path == "/api/companion/export":
            return companion.export_memory() if companion else {"ok": False, "error": "companion unavailable"}
        if path == "/api/companion/events":
            return ({"ok": True, "events": companion.recent_events(limit=min(int(params.get("limit", 20) or 20), 100))}
                    if companion else {"ok": False, "events": []})
        if path == "/api/companion/prompts":
            return companion.quick_prompts() if companion else {"ok": False, "prompts": []}
        if path == "/api/companion/profile":
            return companion.profile() if companion else {"ok": False}
        if path == "/api/companion/digest":
            return companion.digest() if companion else {"ok": False}
        if path == "/api/companion/briefing":
            return companion.briefing() if companion else {"ok": False}
        if path == "/api/companion/plan":
            return srv.companion_plan()
        if path == "/api/companion/blocks":
            if not companion:
                return {"ok": False, "error": "companion unavailable"}
            label = params.get("label")
            if label:
                blk = companion.block_get(urllib.parse.unquote(label))
                return {"ok": blk is not None, "block": blk} if blk else {"ok": False, "error": "no such block"}
            return {"ok": True, "blocks": companion.block_list()}
        if path == "/api/companion/memories":
            if not companion:
                return {"ok": False, "error": "companion unavailable"}
            return {"ok": True, "memories": companion.memory_search(
                urllib.parse.unquote(params.get("q", "")), int(params.get("limit", 20) or 20))}
        return None

    payload = payload or {}
    if path == "/api/companion/summarize":
        return srv.summarize_chat(payload.get("messages") or [], str(payload.get("model") or ""))
    if path == "/api/companion/learn":
        return (companion.learn_event(payload.get("kind", "event"), payload.get("detail", ""))
                if companion else {"ok": False, "error": "companion unavailable"})
    if path == "/api/companion/forget":
        return companion.forget() if companion else {"ok": False, "error": "companion unavailable"}
    if path == "/api/companion/ask":
        return srv.companion_ask(str(payload.get("q", "")), str(payload.get("model", "")))
    if path == "/api/companion/counsel":
        return (companion.recommend_counsel(str(payload.get("q") or ""))
                if companion else {"ok": False, "error": "companion unavailable"})
    if path == "/api/companion/import":
        return companion.import_memory(payload) if companion else {"ok": False, "error": "companion unavailable"}
    if path == "/api/companion/blocks":
        return (companion.block_set(payload.get("label", ""), payload.get("value", ""))
                if companion else {"ok": False, "error": "companion unavailable"})
    if path == "/api/companion/blocks/delete":
        return (companion.block_delete(payload.get("label", ""))
                if companion else {"ok": False, "error": "companion unavailable"})
    if path == "/api/companion/memories":
        return (companion.memory_remember(payload.get("session_id", ""), payload.get("title", ""),
                                          payload.get("detail", ""))
                if companion else {"ok": False, "error": "companion unavailable"})
    if path == "/api/companion/forget-pref":
        return companion.forget_pref(payload.get("key", "")) if companion else {"ok": False, "error": "companion unavailable"}
    return None
