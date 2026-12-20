#!/usr/bin/env python3
"""Merge every collected registry/library file into one data/all_registry.json.

Usage: python3 scripts/consolidate_registry.py   (from the agent-deck directory)
"""
import json
import os
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")

# every sweep output file; hosts.json is deliberately excluded (private host data)
FILES = {
    "github_gitlab_repos": "sweep_registry.json",
    "codeberg": "codeberg_harvest.json",
    "play_store": "play_lookup.json",
    "play_batch": "play_batch_20261220.json",
    "izzyondroid": "izzyondroid_hits.json",
    "fdroid_media_players": "fdroid-media-players.json",
    "build_sweep": "build_sweep.json",
    "registry": "registry.json",
}


def main():
    out = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "sources": {}}
    total = 0
    for key, fname in FILES.items():
        path = os.path.join(DATA, fname)
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            out["sources"][key] = {"file": fname, "error": str(exc)[:120]}
            continue
        if isinstance(data, dict):
            # registry files often wrap the list in a key - count the payload
            payload = next((v for v in data.values() if isinstance(v, list)), data)
            n = len(payload)
        elif isinstance(data, list):
            n = len(data)
        else:
            n = 1
        total += n
        out["sources"][key] = {"file": fname, "entries": n, "data": data}
        print(f"  {key:22} {fname:28} {n:6} entries")
    out["total_entries"] = total
    dest = os.path.join(DATA, "all_registry.json")
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(f"\nmerged {len(out['sources'])} sources, {total} entries -> {dest} ({os.path.getsize(dest)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
