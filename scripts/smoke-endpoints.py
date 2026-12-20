#!/usr/bin/env python3
"""Live smoke test: hit every documented GET endpoint on a running Agent Deck.

Usage: python3 scripts/smoke-endpoints.py [base_url]
Exit code 0 when nothing answered 5xx or failed to connect.
"""
import re
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099").rstrip("/")
SKIP = {"/api/remote/pty/stream", "/api/remote/pty/read"}  # need a live PTY id / long-lived SSE


def fetch(url, timeout=25):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "smoke/1.0"}), timeout=timeout) as r:
        return r.status


def first_skill():
    try:
        with urllib.request.urlopen(BASE + "/api/skills", timeout=15) as r:
            import json
            d = json.load(r)
            skills = d.get("skills") or []
            return skills[0]["name"] if skills else "x"
    except Exception:  # noqa: BLE001
        return "x"


def main():
    with open("README.md", encoding="utf-8") as fh:
        readme = fh.read()
    rows = re.findall(r"\| GET \| `([^`]+)` \|", readme)
    results, skill = [], None
    for path in rows:
        if path in SKIP or path.endswith("*"):
            results.append((path, "SKIP"))
            continue
        url_path = path
        if "<name>" in url_path:
            skill = skill or first_skill()
            url_path = url_path.replace("<name>", skill)
        if "?" in url_path:
            base, qs = url_path.split("?", 1)
            parts = []
            for part in qs.split("&"):
                name = part.split("=")[0]
                val = {"limit": "5", "days": "7", "q": "test", "offset": "0", "path": ".", "name": "README"}.get(name, "")
                parts.append(f"{name}={val}")
            url_path = base + "?" + "&".join(parts)
        try:
            results.append((path, fetch(BASE + url_path)))
        except urllib.error.HTTPError as exc:
            results.append((path, exc.code))
        except Exception as exc:  # noqa: BLE001
            results.append((path, "ERR " + str(exc)[:40]))
    # safe POST endpoints (never destructive ones like restart/restore/queue-clear)
    import json as _json
    safe_posts = {
        "/api/companion/learn": {"kind": "smoke", "detail": "endpoint test"},
        "/api/backup": {},
        "/api/queue/flush": {},
    }
    for path, payload in safe_posts.items():
        try:
            req = urllib.request.Request(BASE + path, data=_json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=60) as r:
                results.append(("POST " + path, r.status))
        except urllib.error.HTTPError as exc:
            results.append(("POST " + path, exc.code))
        except Exception as exc:  # noqa: BLE001
            results.append(("POST " + path, "ERR " + str(exc)[:40]))
    bad = [r for r in results if not (isinstance(r[1], int) and r[1] < 500)]
    for path, st in results:
        print(f"  {st!s:>6}  {path}")
    print(f"\n{len(results) - len(bad)}/{len(results)} answered without a 5xx/connection error")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
