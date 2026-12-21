#!/usr/bin/env python3
"""Mega exploration sweep (2026-12-22): broad topic coverage for the goal.

Channels: GitHub repo search + trending, GitLab, Codeberg, F-Droid, Hacker News,
Bluesky. Repos merge into sweep_registry.json (deduped by owner/repo); all hits
also land in mega_sweep_20261222.json with the keyword that found them.
Resumable: checkpoints after the rate-limited GitHub channel.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

DATA = os.path.expanduser("~/agent-deck/data")
REG = os.path.join(DATA, "sweep_registry.json")
OUT = os.path.join(DATA, "mega_sweep_20261222.json")
UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
TIMEOUT = 25

GH_KEYWORDS = [
    "mcp server", "llm agent", "ai companion", "ai advisor", "ai therapist",
    "ai tutor", "ai coach", "osint tool", "dark web", "android pentest",
    "hacking tool", "wifi analyzer", "vpn android", "android browser",
    "movie streaming", "podcast android", "adult player", "proxy android",
    "cctv android", "agent harness", "ai memory", "knowledge base",
    "battery optimizer", "antivirus android", "firewall android", "requesty",
    "apinex", "omniroute", "mongodb mcp", "claude code",
]
GL_KEYWORDS = ["mcp server", "ai agent", "iptv", "android player", "osint", "vpn", "browser", "media server"]
CB_KEYWORDS = ["mcp", "ai agent", "media player", "osint", "vpn", "android"]
FD_KEYWORDS = ["mcp", "vpn", "browser", "podcast", "radio", "iptv", "osint", "security", "antivirus", "firewall", "music", "tracker"]
HN_KEYWORDS = ["mcp", "ai agent", "ai companion", "osint", "dark web", "vpn android", "browser android", "self-hosted media"]
BSKY_KEYWORDS = ["mcp", "ai companion", "osint", "android tv"]


def get(url, headers=None, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers=headers or UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def save(path, doc):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=0)
    os.replace(tmp, path)


def entry(source, name, stars, lang, desc, kw, url=""):
    return {"source": source, "repo": name, "stars": stars, "lang": lang,
            "desc": (desc or "")[:140], "kw": kw, "url": url}


def add(reg, hits, known, entries):
    for e in entries:
        key = e["repo"].lower()
        if key in known:
            continue
        known.add(key)
        reg["repos"].append(e)
        hits["repos"].append(e)


def ch_gh(reg, hits, known, summary):
    for kw in GH_KEYWORDS:
        try:
            q = urllib.parse.quote(f"{kw} in:name,description")
            d = json.loads(get(f"https://api.github.com/search/repositories?q={q}&sort=stars&order=desc&per_page=10"))
            items = [entry("github", r["full_name"], r["stargazers_count"], r.get("language"),
                           r.get("description"), f"gh:{kw}", r["html_url"]) for r in d.get("items", [])]
            add(reg, hits, known, items)
            summary.append(f"github[{kw}]: +{len(items)}")
        except Exception as e:
            summary.append(f"github[{kw}]: BLOCKED {e}")
        time.sleep(6.2)  # 10 req/min unauthenticated


def ch_trending(hits, summary):
    try:
        html = get("https://github.com/trending?since=daily", {"User-Agent": "Mozilla/5.0"})
        names = sorted(set(re.findall(r'href="/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)"', html)))
        names = [n for n in names if not n.split("/")[0] in {"topics", "collections", "trending", "login", "sponsors", "features", "about"}]
        for n in names[:30]:
            hits["repos"].append(entry("github-trending", n, None, None, "GitHub trending today", "trending", f"https://github.com/{n}"))
        summary.append(f"github trending: {len(names[:30])} repos")
    except Exception as e:
        summary.append(f"github trending: BLOCKED {e}")


def ch_gl(reg, hits, known, summary):
    for kw in GL_KEYWORDS:
        try:
            d = json.loads(get(f"https://gitlab.com/api/v4/projects?search={urllib.parse.quote(kw)}&order_by=star_count&sort=desc&per_page=20"))
            items = [entry("gitlab", p["path_with_namespace"], p["star_count"], None,
                           p.get("description"), f"gl:{kw}", p.get("web_url", "")) for p in d]
            add(reg, hits, known, items)
            summary.append(f"gitlab[{kw}]: +{len(items)}")
        except Exception as e:
            summary.append(f"gitlab[{kw}]: BLOCKED {e}")
        time.sleep(2)


def ch_cb(reg, hits, known, summary):
    blocked = 0
    for kw in CB_KEYWORDS:
        try:
            d = json.loads(get(f"https://codeberg.org/api/v1/repos/search?q={urllib.parse.quote(kw)}&limit=25"))
            items = [entry("codeberg", r["full_name"], r.get("stars_count"), r.get("language"),
                           r.get("description"), f"cb:{kw}", r.get("html_url", "")) for r in d.get("data", [])]
            add(reg, hits, known, items)
            summary.append(f"codeberg[{kw}]: +{len(items)}")
        except Exception as e:
            blocked += 1
            summary.append(f"codeberg[{kw}]: BLOCKED {e}")
        time.sleep(3 if blocked else 1)


def ch_fd(hits, summary):
    for kw in FD_KEYWORDS:
        try:
            html = get(f"https://search.f-droid.org/?q={urllib.parse.quote(kw)}&lang=en")
            pkgs = sorted(set(re.findall(r'class="package-name"[^>]*>([^<]+)<', html)))
            for p in pkgs:
                hits["apps"].append({"store": "fdroid", "package": p, "kw": kw,
                                     "url": f"https://f-droid.org/packages/{p}"})
            summary.append(f"fdroid[{kw}]: +{len(pkgs)} apps")
        except Exception as e:
            summary.append(f"fdroid[{kw}]: BLOCKED {e}")
        time.sleep(1)


def ch_hn(hits, summary):
    for kw in HN_KEYWORDS:
        try:
            d = json.loads(get(f"https://hn.algolia.com/api/v1/search?query={urllib.parse.quote(kw)}&tags=story&hitsPerPage=10"))
            for h in d.get("hits", [])[:10]:
                hits["signals"].append({"source": "hn", "title": h.get("title"), "url": h.get("url"),
                                        "points": h.get("points"), "kw": kw})
            summary.append(f"hn[{kw}]: {len(d.get('hits', []))} hits")
        except Exception as e:
            summary.append(f"hn[{kw}]: BLOCKED {e}")
        time.sleep(1)


def ch_bsky(hits, summary):
    for kw in BSKY_KEYWORDS:
        try:
            d = json.loads(get(f"https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?q={urllib.parse.quote(kw)}&limit=10"))
            posts = d.get("posts", [])
            for p in posts[:10]:
                rec = p.get("record", {})
                hits["signals"].append({"source": "bluesky", "title": (rec.get("text") or "")[:120],
                                        "url": p.get("uri"), "points": p.get("likeCount"), "kw": kw})
            summary.append(f"bluesky[{kw}]: {len(posts)} posts")
        except Exception as e:
            summary.append(f"bluesky[{kw}]: BLOCKED {e}")
        time.sleep(1)


def main():
    reg = load(REG, {"generated_at": "", "channels": {}, "repos": [], "seeds": {}})
    hits = load(OUT, {"date": "2026-12-22", "repos": [], "apps": [], "signals": []})
    known = {e["repo"].lower() for e in reg["repos"]}
    before = len(reg["repos"])
    summary = []
    ch_gh(reg, hits, known, summary)
    save(REG, reg)
    save(OUT, hits)  # checkpoint after the slow channel
    ch_trending(hits, summary)
    ch_gl(reg, hits, known, summary)
    ch_cb(reg, hits, known, summary)
    ch_fd(hits, summary)
    save(OUT, hits)
    ch_hn(hits, summary)
    ch_bsky(hits, summary)
    reg["generated_at"] = "2026-12-22"
    save(REG, reg)
    save(OUT, hits)
    print(f"registry: {before} -> {len(reg['repos'])} repos (+{len(reg['repos']) - before})")
    print(f"mega hits: repos={len(hits['repos'])} apps={len(hits['apps'])} signals={len(hits['signals'])}")
    for line in summary:
        print(line)


if __name__ == "__main__":
    main()
