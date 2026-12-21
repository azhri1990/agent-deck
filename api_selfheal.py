"""Self-heal and self-update API routes for the Agent Deck server.

Extracted from server.py: ``/api/selfheal/*`` and ``/api/selfupdate/*`` for GET
and POST. Returns a JSON-able dict (the server sends it) or None when the path
is not handled. A ``_status`` key requests a non-200 response; ``restarting``
tells the server to re-exec itself after the response flushes. Stdlib only.
"""


def _srv():
    """The server module, imported lazily to avoid an import cycle."""
    import server
    return server


def selfheal_routes(handler, path, payload=None, params=None):
    """Handle self-heal / self-update routes. Returns the response dict or None."""
    srv = _srv()
    selfheal = srv.selfheal
    if params is not None:
        if path == "/api/selfheal/status":
            return selfheal.check_all() if selfheal else {"ok": False, "error": "selfheal unavailable"}
        if path == "/api/selfheal/errors":
            return {"ok": True, "errors": selfheal.recent_errors() if selfheal else []}
        if path == "/api/selfheal/last":
            return {"ok": True, "last": srv.AUTO_HEAL["last"], "interval": srv.AUTO_HEAL["interval"]}
        if path == "/api/selfupdate/check":
            return selfheal.update_check() if selfheal else {"ok": False, "error": "selfheal unavailable"}
        if path == "/api/version":
            return selfheal.version() if selfheal else {"version": "0.2"}
        return None

    payload = payload or {}
    if path == "/api/selfheal/run":
        return selfheal.run(auto=bool(payload.get("auto", True))) if selfheal else {"ok": False, "error": "selfheal unavailable"}
    if path == "/api/selfheal/gateway":
        return srv.gateway_remedy(str(payload.get("name") or "omniroute"))
    if path == "/api/selfupdate/apply":
        return selfheal.update_apply(payload.get("bundle", "")) if selfheal else {"ok": False, "error": "selfheal unavailable"}
    if path == "/api/selfupdate/restart":
        if payload.get("confirm") is not True:
            return {"_status": 400, "ok": False, "error": 'send {"confirm": true} to restart'}
        if not selfheal:
            return {"_status": 500, "ok": False, "error": "selfheal unavailable"}
        return {"ok": True, "restarting": True, "argv": selfheal.restart_argv()}
    return None
