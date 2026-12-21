#!/usr/bin/env python3
"""Verify every endpoint documented in README.md actually exists in the route modules.

Usage: python3 scripts/check-api-docs.py   (from the agent-deck directory)
"""
import re
import sys

ROUTE_MODULES = ("server.py", "api_routes.py", "api_companion.py",
                 "api_selfheal.py", "api_backup_restore.py")


def main():
    with open("README.md", encoding="utf-8") as fh:
        readme = fh.read()
    server = ""
    for name in ROUTE_MODULES:
        with open(name, encoding="utf-8") as fh:
            server += fh.read()

    docs = set(re.findall(r"\| (?:GET|POST|DELETE|\\\*) \| `([^`]+)` \|", readme))

    def norm(p):
        p = p.split("?")[0]
        p = re.sub(r"<[^>]+>", "", p)
        if p.endswith("*"):
            return p[:-1]
        return p

    missing = []
    for p in sorted(docs):
        n = norm(p)
        if n in ("", "/"):
            continue
        if n not in server:
            missing.append(p)

    print(f"documented endpoints: {len(docs)}")
    if missing:
        print("MISSING from route modules:", missing)
        return 1
    print("all documented endpoints exist in the route modules")

    documented = {norm(p) for p in docs}
    # static assets are documented in prose on the "### Static" line
    lines = readme.splitlines()
    si = next((i for i, ln in enumerate(lines) if ln.startswith("### Static")), None)
    static_line = " ".join(lines[si:si + 2]) if si is not None else ""
    documented |= set(re.findall(r"`([^`]+)`", static_line))
    documented.add("/")  # start URL
    served = set(re.findall(r'path == "([^"]+)"', server)) | set(re.findall(r'path\.startswith\("([^"]+)"\)', server))
    served -= {"/api/"}  # the auth scope check, not a route
    undocumented = sorted(p for p in served if p not in documented)
    if undocumented:
        print("UNDOCUMENTED in README.md:", undocumented)
        return 1
    print("all served endpoints are documented")
    return 0


if __name__ == "__main__":
    sys.exit(main())
