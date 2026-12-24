#!/usr/bin/env python3
"""Build data/provider-catalog.json from the awesome-freellm-apis directory.

Fetches the upstream README (the free-LLM provider directory), parses it with
server.parse_provider_directory(), and writes the durable catalog Agent Deck
serves under /api/providers -> "catalog". Re-runnable; keeps the previous file
when the fetch fails.
"""
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

URL = "https://api.github.com/repos/open-free-llm-api/awesome-freellm-apis/readme"
OUT = os.path.join(HERE, "data", "provider-catalog.json")


def main():
    import server  # noqa: E402 - after sys.path setup

    req = urllib.request.Request(URL, headers={
        "Accept": "application/vnd.github.raw",
        "User-Agent": "agent-deck-catalog/1.0",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        md = r.read().decode("utf-8", "replace")
    providers = server.parse_provider_directory(md)
    if not providers:
        raise SystemExit("no providers parsed; keeping the previous catalog")
    catalog = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source": "open-free-llm-api/awesome-freellm-apis",
        "count": len(providers),
        "providers": providers,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(catalog, fh, ensure_ascii=False, indent=1)
    print(f"wrote {OUT}: {len(providers)} providers, tiers:",
          sorted({p["tier"] for p in providers if p.get("tier")}))


if __name__ == "__main__":
    main()
