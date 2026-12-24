#!/usr/bin/env python3
"""Mega sweep wave 3 (2026-12-22): uncovered channels + remaining terms.

- Codeberg retry with exponential backoff (was HTTP 429).
- Reddit via PullPush keyword search and Arctic Shift subreddit listings.
- Lemmy via lemmy.world.
- GitHub targeted queries: bypass, IDE plugin, CLI tool, R-rated streaming,
  live TV web, MongoDB MCP, Requesty, APInex.
Merges repos into sweep_registry.json and appends signals to the mega file.
"""
import json
import time
import urllib.parse

import sweep_mega_20261222 as m

m.GH_KEYWORDS = [
    "bypass android", "ide plugin", "cli tool", "r-rated streaming",
    "live tv web", "mongodb mcp", "requesty", "apinex",
]
CB_KEYWORDS = ["mcp", "ai agent", "media player", "osint", "vpn", "android"]
REDDIT_KEYWORDS = ["android iptv", "ai companion", "osint android", "mcp server", "android tv"]
LEMMY_KEYWORDS = ["iptv", "ai agent", "osint", "android tv"]


def ch_codeberg_retry(reg, hits, known, summary):
    for kw in CB_KEYWORDS:
        for attempt in range(3):
            try:
                d = json.loads(m.get(
                    f"https://codeberg.org/api/v1/repos/search?q={urllib.parse.quote(kw)}&limit=25"))
                items = [m.entry("codeberg", r["full_name"], r.get("stars_count"),
                                 r.get("language"), r.get("description"), f"cb:{kw}",
                                 r.get("html_url", "")) for r in d.get("data", [])]
                m.add(reg, hits, known, items)
                summary.append(f"codeberg[{kw}]: +{len(items)} (attempt {attempt + 1})")
                break
            except Exception as e:
                if "429" in str(e) and attempt < 2:
                    time.sleep(20 * (attempt + 1))
                    continue
                summary.append(f"codeberg[{kw}]: BLOCKED {e}")
                break
        time.sleep(2)


def ch_reddit(hits, summary):
    for kw in REDDIT_KEYWORDS:
        try:
            d = json.loads(m.get(
                f"https://api.pullpush.io/reddit/search/submission/?q={urllib.parse.quote(kw)}&size=15"))
            posts = d.get("data", [])
            for x in posts:
                hits["signals"].append({
                    "source": "reddit-pullpush", "title": x.get("title"),
                    "url": "https://reddit.com" + (x.get("permalink") or ""),
                    "points": x.get("score"), "kw": kw,
                })
            summary.append(f"reddit-pp[{kw}]: {len(posts)} posts")
        except Exception as e:
            summary.append(f"reddit-pp[{kw}]: BLOCKED {e}")
        time.sleep(2)
    for sub in ["AndroidTV", "IPTV", "OSINT", "LocalLLaMA"]:
        try:
            d = json.loads(m.get(
                f"https://arctic-shift.photon-reddit.com/api/posts/search?subreddit={sub}&limit=10"))
            posts = d.get("data", [])
            for x in posts[:10]:
                hits["signals"].append({
                    "source": "reddit-arctic", "title": x.get("title"),
                    "url": "https://reddit.com" + (x.get("permalink") or ""),
                    "points": x.get("score"), "kw": f"r/{sub}",
                })
            summary.append(f"reddit-arctic r/{sub}: {len(posts)} posts")
        except Exception as e:
            summary.append(f"reddit-arctic r/{sub}: BLOCKED {e}")
        time.sleep(2)


def ch_lemmy(hits, summary):
    for kw in LEMMY_KEYWORDS:
        try:
            d = json.loads(m.get(
                f"https://lemmy.world/api/v3/search?q={urllib.parse.quote(kw)}&type_=All&limit=8"))
            posts = d.get("posts", []) if isinstance(d, dict) else []
            for p in posts[:8]:
                hits["signals"].append({
                    "source": "lemmy", "title": (p.get("post") or {}).get("name"),
                    "url": (p.get("post") or {}).get("url"), "points": p.get("counts", {}).get("score"),
                    "kw": kw,
                })
            summary.append(f"lemmy[{kw}]: {len(posts)} posts")
        except Exception as e:
            summary.append(f"lemmy[{kw}]: BLOCKED {e}")
        time.sleep(2)


def main():
    reg = m.load(m.REG, {"generated_at": "", "channels": {}, "repos": [], "seeds": {}})
    hits = m.load(m.OUT, {"date": "2026-12-22", "repos": [], "apps": [], "signals": []})
    known = {e["repo"].lower() for e in reg["repos"]}
    before = len(reg["repos"])
    summary = []
    m.ch_gh(reg, hits, known, summary)
    m.save(m.REG, reg)
    m.save(m.OUT, hits)
    ch_codeberg_retry(reg, hits, known, summary)
    ch_reddit(hits, summary)
    ch_lemmy(hits, summary)
    m.save(m.REG, reg)
    m.save(m.OUT, hits)
    print(f"registry: {before} -> {len(reg['repos'])} repos (+{len(reg['repos']) - before})")
    for line in summary:
        print(line)


if __name__ == "__main__":
    main()
