"""Request counters, latency buckets and the last-resort error net.

Extracted from server.py so metrics stay observable without dragging the HTTP
handler along. ``record_handler_error`` keeps the self-rectify ledger and the
companion event log in the loop, but imports them lazily so this module has no
import-time dependency on them.
"""
import time

REQS = {"get": 0, "post": 0}
LAT = {}  # path -> [count, total_ms]
LAT_EXCLUDE = ("/api/chat/stream", "/api/remote/pty/stream")  # long-lived SSE would skew averages


def track_latency(path, ms):
    """Accumulate per-endpoint latency (query strings collapse, SSE excluded)."""
    key = (path or "/").split("?")[0]
    if key.startswith(LAT_EXCLUDE):
        return
    rec = LAT.setdefault(key, [0, 0.0])
    rec[0] += 1
    rec[1] += float(ms)


def record_handler_error(kind, exc):
    """Last-resort net: turn an unexpected handler exception into a JSON 500
    and feed the self-rectify ledger. Never raises."""
    detail = f"{type(exc).__name__}: {exc}"[:200]
    hint = ""
    try:
        import selfheal
        hint = selfheal.record_error(kind, detail).get("hint", "")
    except Exception:  # noqa: BLE001, S110
        pass
    try:
        import companion
        companion.learn_event("error", detail)
    except Exception:  # noqa: BLE001, S110
        pass
    return {"ok": False, "error": detail, "hint": hint}