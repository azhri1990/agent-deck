#!/usr/bin/env python3
"""Self-healing, self-rectifying and self-updating for JARVIS.

- check_all(): probes every subsystem the app depends on and scores health.
- run(): applies *safe* remedies automatically to what is broken.
- record_error()/recent_errors(): an error ledger with remediation hints.
- update_check()/update_apply(): verified self-update from a bundle placed in
  the workspace, with backup and a restart handoff.

Stdlib only, defensive by design: a failing probe is a result, not a crash.
"""
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tarfile
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "0.5.0"
OMNI = os.environ.get("OMNI_BASE", "http://127.0.0.1:20128")
OLLAMA = os.environ.get("OLLAMA_BASE", "http://127.0.0.1:11434")
DECK_DB = os.environ.get("DECK_DB", os.path.join(HERE, "data", "deck.db"))
OMNI_DB = os.environ.get("OMNI_DB", os.path.expanduser("~/.omniroute/storage.sqlite"))
DAILY_TOKEN_BUDGET = int(os.environ.get("DAILY_TOKEN_BUDGET", "60000000"))
WORKSPACE = os.environ.get("WORKSPACE", os.path.join(HERE, "workspace"))
STARTED = time.time()

_ERRORS = []  # ring buffer: (ts, kind, detail)


# ----------------------------------------------------------------- probes ---

def _http_ok(url, timeout=4):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200, f"HTTP {r.status}"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)[:120]


def probe_omniroute():
    ok, detail = _http_ok(OMNI + "/v1/models")
    return {"name": "omniroute", "ok": ok, "detail": detail, "critical": True,
            "remedy": "Fall back to local Ollama models; retry when the gateway is back."}


def probe_ollama():
    ok, detail = _http_ok(OLLAMA + "/api/tags")
    return {"name": "ollama", "ok": ok, "detail": detail, "critical": False,
            "remedy": "Cloud models still work; offline queue covers both being down."}


def probe_database():
    try:
        con = sqlite3.connect(DECK_DB, timeout=3)
        res = con.execute("pragma quick_check").fetchone()
        con.close()
        ok = bool(res) and res[0] == "ok"
        return {"name": "database", "ok": ok, "detail": res[0] if res else "no result", "critical": True,
                "remedy": "Re-run pragma integrity_check; keep a backup copy before writes."}
    except Exception as exc:  # noqa: BLE001
        return {"name": "database", "ok": False, "detail": str(exc)[:120], "critical": True,
                "remedy": "Recreate the schema (create table if not exists) on next open."}


def probe_workspace():
    try:
        test = os.path.join(WORKSPACE, ".selfcheck")
        with open(test, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.unlink(test)
        return {"name": "workspace", "ok": True, "detail": "writable", "critical": True, "remedy": "-"}
    except Exception as exc:  # noqa: BLE001
        return {"name": "workspace", "ok": False, "detail": str(exc)[:120], "critical": True,
                "remedy": "Recreate the workspace directory with os.makedirs(exist_ok=True)."}


def probe_disk():
    try:
        u = shutil.disk_usage(HERE)
        free_mb = u.free // (1024 * 1024)
        ok = free_mb > 100
        return {"name": "disk", "ok": ok, "detail": f"{free_mb} MB free", "critical": False,
                "remedy": "Rotate oversized logs in the app directory."}
    except Exception as exc:  # noqa: BLE001
        return {"name": "disk", "ok": False, "detail": str(exc)[:120], "critical": False, "remedy": "-"}


def _net_interfaces():
    """Physical interfaces from /sys/class/net (Termux may see only lo)."""
    try:
        return sorted(os.listdir("/sys/class/net"))
    except OSError:
        return []


def _interface_up(name):
    try:
        with open(os.path.join("/sys/class/net", name, "operstate"), encoding="utf-8") as fh:
            return fh.read().strip() == "up"
    except OSError:
        return None


def probe_network():
    """Wi-Fi/cellular interface state plus gateway reachability.

    'unknown' when the platform does not expose /sys/class/net (common in
    containers and when Android hides it); that is not a failure by itself.
    """
    interfaces = _net_interfaces()
    wifi = "unknown"
    for name in interfaces:
        if "wlan" in name or name == "eth0":
            state = _interface_up(name)
            if state is True:
                wifi = "up"
                break
            if state is False and wifi != "up":
                wifi = "down"
    online, detail = _http_ok(OMNI + "/v1/models", timeout=3)
    return {"name": "network", "ok": bool(online), "wifi": wifi, "interfaces": interfaces,
            "online": online, "detail": detail[:120], "critical": False,
            "remedy": "Queue the request; the offline retry queue will flush it."}


def probe_mobile_resilience():
    """Detect a dropped mobile link mid-session instead of failing silently.

    Not critical: when the gateway is unreachable the offline retry queue
    still covers the gap, so this reports a degraded state, not a dead app.
    """
    net = probe_network()
    omni_ok, omni_detail = _http_ok(OMNI + "/v1/models", timeout=3)
    uplink_known_up = (net["wifi"] == "up") or ("eth0" in net["interfaces"])
    uplink_unknown = (net["wifi"] == "unknown" and not net["interfaces"])
    ok = bool(omni_ok) and (uplink_known_up or uplink_unknown)
    if ok:
        detail = "gateway reachable" + (" on an active uplink" if uplink_known_up else " (uplink interface hidden by platform)")
    else:
        detail = f"online={omni_ok} wifi={net['wifi']} ifaces={net['interfaces'] or 'none'}"
        if omni_detail and omni_detail != detail:
            detail += " | " + omni_detail[:60]
    return {"name": "mobile_resilience", "ok": ok, "detail": detail[:140],
            "critical": False,
            "remedy": "Show a reconnect banner; queued requests flush on reconnect."}


def spend_snapshot(db_path=None, budget=None):
    """Today's OmniRoute usage against the daily token budget (read-only)."""
    db_path = db_path or OMNI_DB
    budget = int(budget or DAILY_TOKEN_BUDGET)
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=3)
        calls, tin, tout, cost = con.execute(
            "select count(*), coalesce(sum(tokens_input),0), coalesce(sum(tokens_output),0), "
            "coalesce(sum(calculated_cost_usd),0) from usage_history "
            "where timestamp >= date('now')").fetchone()
        con.close()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:160], "budget": budget,
                "tokens": 0, "calls": 0, "pct": 0.0, "status": "unknown"}
    tokens = int(tin) + int(tout)
    pct = round(100.0 * tokens / budget, 1) if budget else 0.0
    status = "over" if tokens >= budget else ("warn" if tokens >= 0.8 * budget else "ok")
    return {"ok": True, "date": time.strftime("%Y-%m-%d"), "calls": int(calls),
            "tokens_in": int(tin), "tokens_out": int(tout), "tokens": tokens,
            "cost_usd": round(float(cost or 0), 4), "budget": budget,
            "pct": pct, "status": status}


def probe_spend():
    s = spend_snapshot()
    ok = s.get("status") in ("ok", "warn")
    detail = (f"{s['tokens']:,}/{s['budget']:,} tokens ({s['pct']}%), {s['calls']} calls"
              if s.get("ok") else s.get("error", "unavailable"))
    return {"name": "spend", "ok": ok, "detail": detail[:140], "critical": False,
            "remedy": "Daily token budget reached: pause heavy sweeps or raise DAILY_TOKEN_BUDGET."}


def probe_docs():
    """The app verifies its own API docs against its routes."""
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "scripts", "check-api-docs.py")],
                           cwd=HERE, capture_output=True, text=True, timeout=30, check=False)
        out = ((r.stdout or "") + (r.stderr or "")).strip()
        last = out.splitlines()[-1][:120] if out else f"exit {r.returncode}"
        return {"name": "docs", "ok": r.returncode == 0, "detail": last, "critical": False,
                "remedy": "Update the README API tables to match server.py routes."}
    except Exception as exc:  # noqa: BLE001
        return {"name": "docs", "ok": False, "detail": str(exc)[:120], "critical": False, "remedy": "-"}


PROBES = [probe_omniroute, probe_ollama, probe_database, probe_workspace, probe_disk,
          probe_network, probe_mobile_resilience, probe_spend, probe_docs]


def check_all():
    checks = []
    t0 = time.time()
    for probe in PROBES:
        s = time.time()
        try:
            c = probe()
        except Exception as exc:  # noqa: BLE001 - a broken probe is a failed check
            c = {"name": getattr(probe, "__name__", "probe"), "ok": False, "detail": str(exc)[:120], "critical": False}
        c["ms"] = int((time.time() - s) * 1000)
        checks.append(c)
    crit_bad = [c for c in checks if not c["ok"] and c.get("critical")]
    any_bad = [c for c in checks if not c["ok"]]
    score = 100 - 30 * len(crit_bad) - 10 * (len(any_bad) - len(crit_bad))
    return {"ok": not any_bad, "score": max(0, min(100, score)),
            "checks": checks, "elapsed_ms": int((time.time() - t0) * 1000)}


# -------------------------------------------------------------- remedies ----

def _rotate_logs():
    rotated = []
    for name in os.listdir(HERE):
        if not name.endswith(".log"):
            continue
        p = os.path.join(HERE, name)
        try:
            if os.path.getsize(p) > 2 * 1024 * 1024:
                bak = p + ".old"
                shutil.move(p, bak)
                open(p, "w").close()
                rotated.append(name)
        except OSError:
            pass
    return {"ok": True, "rotated": rotated}


def _heal_database():
    try:
        con = sqlite3.connect(DECK_DB, timeout=3)
        res = con.execute("pragma integrity_check").fetchone()
        if not res or res[0] != "ok":
            bak = DECK_DB + ".corrupt-" + time.strftime("%Y%m%d-%H%M%S")
            con.close()
            shutil.copy2(DECK_DB, bak)
            return {"ok": False, "detail": "db corrupt - backup kept at " + bak}
        con.execute("create table if not exists messages (id integer primary key autoincrement, ts text default current_timestamp, role text, text text, via text, model text)")
        con.execute("create table if not exists queue (id integer primary key autoincrement, ts text default current_timestamp, payload text, status text default 'pending')")
        con.commit()
        con.close()
        return {"ok": True, "detail": "schema ensured"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)[:120]}


def _heal_workspace():
    try:
        os.makedirs(WORKSPACE, exist_ok=True)
        return {"ok": True, "detail": WORKSPACE}
    except OSError as exc:
        return {"ok": False, "detail": str(exc)[:120]}


def _retry_gateway():
    """One backoff + re-probe: a transient mobile drop often clears itself."""
    time.sleep(0.5)
    omni, omni_detail = _http_ok(OMNI + "/v1/models", timeout=3)
    return {"ok": bool(omni), "detail": ("gateway reachable after backoff"
                                        if omni else f"still unreachable: {omni_detail[:80]}")}


REMEDIES = {
    "database": _heal_database,
    "workspace": _heal_workspace,
    "disk": _rotate_logs,
    "network": _retry_gateway,
}


def run(auto=True):
    """Check everything, then apply the safe remedies for what failed."""
    before = check_all()
    probes = list(PROBES)
    mobile_watched = any(p in (probe_network, probe_mobile_resilience) for p in probes)
    if mobile_watched and not any(c["ok"] for c in before["checks"]
                                  if c["name"] in ("omniroute", "ollama",
                                                  "network", "mobile_resilience")):
        # Transient mobile drop: brief backoff, retry the gateway probes once
        # before declaring anything broken, and flag it for the reconnect hint.
        time.sleep(0.5)
        probe_omniroute()
        probe_ollama()
        probe_network()
        record_error("mobile_reconnect", "link dropped; retried gateway probes")
        before = check_all()
    actions = []
    for c in before["checks"]:
        if c["ok"]:
            continue
        fn = REMEDIES.get(c["name"])
        if not fn:
            actions.append({"check": c["name"], "applied": False,
                            "reason": c.get("remedy", "no automatic remedy")})
            continue
        if not auto:
            actions.append({"check": c["name"], "applied": False, "reason": "auto=False"})
            continue
        try:
            actions.append({"check": c["name"], "applied": True, "result": fn()})
        except Exception as exc:  # noqa: BLE001
            actions.append({"check": c["name"], "applied": False, "reason": str(exc)[:120]})
    after = check_all()
    return {"ok": after["ok"], "before": before, "after": after, "actions": actions,
            "healed": before["score"] != after["score"]}


# ---------------------------------------------------------- error ledger ----

RECTIFY_HINTS = {
    "model": "Retry with a fallback model (free fallback chain), then queue.",
    "stream": "Reconnect the SSE stream at the last offset; retry once, then queue.",
    "auth": "Check the provider key in the env file; use keyless/local meanwhile.",
    "pty": "Close the dead PTY session and reopen with the same host/mode.",
    "fs": "Verify the path stays inside the workspace; retry after listing.",
    "network": "Queue the request; the offline retry queue will flush it.",
    "mobile_reconnect": "Reconnect the device, then retry the last queued request once.",
}


def record_error(kind, detail=""):
    _ERRORS.append((time.strftime("%H:%M:%S"), kind, str(detail)[:200]))
    del _ERRORS[:-100]
    return {"hint": RECTIFY_HINTS.get(kind, "Inspect detail; retry or queue.")}


def recent_errors(n=20):
    return [{"ts": t, "kind": k, "detail": d, "hint": RECTIFY_HINTS.get(k, "")}
            for t, k, d in _ERRORS[-n:]][::-1]


# ------------------------------------------------------------- selfupdate ---

def version():
    return {"version": VERSION, "python": os.sys.version.split()[0],
            "pid": os.getpid(), "uptime_s": int(time.time() - STARTED),
            "app_dir": HERE}


def _bundle_version(name):
    m = __import__("re").search(r"(?:jarvis|agent-deck)-(\d+\.\d+\.\d+)\.tar\.gz$", name)
    return m.group(1) if m else None


def update_check():
    """Look for jarvis/agent-deck <ver>.tar.gz bundles in the workspace."""
    found = []
    try:
        for name in os.listdir(WORKSPACE):
            v = _bundle_version(name)
            if v:
                found.append({"file": name, "version": v,
                              "newer": _vtuple(v) > _vtuple(VERSION)})
    except OSError:
        pass
    return {"current": VERSION, "bundles": found,
            "update_available": any(b["newer"] for b in found)}


def _vtuple(v):
    return tuple(int(x) for x in v.split("."))


ALLOWED_SUFFIXES = (".py", ".html", ".js", ".webmanifest", ".svg", ".md", ".json", ".sh", ".css")


def update_apply(bundle_name, dest=None):
    """Verify and apply a bundle from the workspace. Returns a plan+result;
    the caller restarts the server afterwards."""
    dest = dest or HERE
    path = os.path.join(WORKSPACE, os.path.basename(bundle_name))
    if not os.path.isfile(path):
        return {"ok": False, "error": "bundle not found"}
    v = _bundle_version(path)
    if not v:
        return {"ok": False, "error": "bundle name must be jarvis-<x.y.z>.tar.gz (or legacy agent-deck-*)"}
    if _vtuple(v) <= _vtuple(VERSION):
        return {"ok": False, "error": "not newer"}
    plan = []
    try:
        with tarfile.open(path) as tf:
            members = tf.getmembers()
            for m in members:
                name = m.name
                if ".." in name.split("/") or name.startswith("/"):
                    return {"ok": False, "error": "unsafe member path: " + name}
                if not m.isfile():
                    if m.isdir():
                        continue
                    return {"ok": False, "error": "non-file member: " + name}
                if not name.endswith(ALLOWED_SUFFIXES):
                    return {"ok": False, "error": "disallowed file type: " + name}
                plan.append(name)
            backup = os.path.join(dest, "data", "backup-" + time.strftime("%Y%m%d-%H%M%S"))
            os.makedirs(backup, exist_ok=True)
            for m in members:
                if not m.isfile():
                    continue
                target = os.path.join(dest, m.name)
                if os.path.exists(target):
                    bdest = os.path.join(backup, m.name)
                    os.makedirs(os.path.dirname(bdest), exist_ok=True)
                    shutil.copy2(target, bdest)
            tf.extractall(dest, filter="data")
    except (tarfile.TarError, OSError) as exc:
        return {"ok": False, "error": str(exc)[:160]}
    return {"ok": True, "applied": plan, "from_version": VERSION, "to_version": v,
            "backup": backup, "restart_required": True}


def restart_argv():
    """The argv the server can re-exec to restart itself."""
    import sys
    return [sys.executable] + sys.argv


if __name__ == "__main__":
    print(json.dumps({"version": version(), "health": check_all()}, indent=1))
