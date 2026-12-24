#!/usr/bin/env python3
"""Multi-channel sweep round 3 (2026-12-21): broad competitor discovery.

Same channels and registry as sweep_streamhub_20261219.py, aimed at apps that
could outmatch StreamHub: media players, streaming, music/podcast/radio, OSINT,
hidden-camera detection, AI companions and Stremio-style addons.
Resumable: checkpoints the registry after the rate-limited GitHub channel.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

DATA = os.path.expanduser("~/agent-deck/data")
REG = os.path.join(DATA, "sweep_registry.json")
UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
TIMEOUT = 25

GH_KEYWORDS = [
    "android media player", "android streaming app", "android music player",
    "android podcast player", "android radio app", "android osint",
    "hidden camera detector", "android ai companion", "self hosted streaming client",
    "stremio addon",
]
GL_KEYWORDS = ["android media player", "streaming android"]
CB_KEYWORDS = ["media player", "android app"]
FD_KEYWORDS = ["media player", "music player", "podcast", "radio", "osint", "iptv"]
HN_KEYWORDS = ["android media player", "self-hosted streaming", "ai companion app"]


def get(url, headers=None, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers=headers or UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def load_reg():
    with open(REG) as f:
        return json.load(f)


def save_reg(reg):
    tmp = REG + ".tmp"
    with open(tmp, "w") as f:
        json.dump(reg, f, indent=0)
    os.replace(tmp, REG)


def norm(owner_repo, source, stars, lang, desc, kw, url=""):
    return {"source": source, "repo": owner_repo, "stars": stars,
            "lang": lang, "desc": (desc or "")[:140], "kw": kw, "url": url}


def add(reg, known, entries):
    added = 0
    for e in entries:
        key = e["repo"].lower()
        if key in known:
            continue
        known.add(key)
        reg["repos"].append(e)
        added += 1
    return added


def channel_gh(reg, known, summary):
    for kw in GH_KEYWORDS:
        try:
            q = urllib.parse.quote(f"{kw} in:name")
            d = json.loads(get(f"https://api.github.com/search/repositories?q={q}&sort=stars&order=desc&per_page=10"))
            items = [norm(r["full_name"], "github", r["stargazers_count"], r.get("language"),
                          r.get("description"), f"gh:{kw}", r["html_url"]) for r in d.get("items", [])]
            add(reg, known, items)
            summary.append(f"github[{kw}]: +{len(items)}")
        except Exception as e:
            summary.append(f"github[{kw}]: BLOCKED {e}")
        time.sleep(7)  # 10 req/min unauthenticated search limit


def channel_gl(reg, known, summary):
    for kw in GL_KEYWORDS:
        try:
            d = json.loads(get(f"https://gitlab.com/api/v4/projects?search={urllib.parse.quote(kw)}&order_by=star_count&sort=desc&per_page=20"))
            items = [norm(p["path_with_namespace"], "gitlab", p["star_count"], None,
                          p.get("description"), f"gl:{kw}", p.get("web_url", "")) for p in d]
            add(reg, known, items)
            summary.append(f"gitlab[{kw}]: +{len(items)}")
        except Exception as e:
            summary.append(f"gitlab[{kw}]: BLOCKED {e}")
        time.sleep(2)


def channel_cb(reg, known, summary):
    for kw in CB_KEYWORDS:
        try:
            d = json.loads(get(f"https://codeberg.org/api/v1/repos/search?q={urllib.parse.quote(kw)}&limit=25"))
            items = [norm(r["full_name"], "codeberg", r.get("stars_count"), r.get("language"),
                          r.get("description"), f"cb:{kw}", r.get("html_url", "")) for r in d.get("data", [])]
            add(reg, known, items)
            summary.append(f"codeberg[{kw}]: +{len(items)}")
        except Exception as e:
            summary.append(f"codeberg[{kw}]: BLOCKED {e}")
        time.sleep(2)


def channel_fd(reg, known, summary):
    for kw in FD_KEYWORDS:
        try:
            html = get(f"https://search.f-droid.org/?q={urllib.parse.quote(kw)}&lang=en")
            pkgs = sorted(set(re.findall(r'class="package-name"[^>]*>([^<]+)<', html)))
            items = [norm(f"fdroid/{p}", "fdroid", None, None, f"F-Droid app for '{kw}'",
                          f"fd:{kw}", f"https://f-droid.org/packages/{p}") for p in pkgs]
            add(reg, known, items)
            summary.append(f"fdroid[{kw}]: +{len(pkgs)} apps")
        except Exception as e:
            summary.append(f"fdroid[{kw}]: BLOCKED {e}")
        time.sleep(1)


def channel_hn(reg, known, summary):
    for kw in HN_KEYWORDS:
        try:
            d = json.loads(get(f"https://hn.algolia.com/api/v1/search?query={urllib.parse.quote(kw)}&tags=story&hitsPerPage=30"))
            titles = [h.get("title") or "" for h in d.get("hits", [])][:5]
            summary.append(f"hn[{kw}]: {len(d.get('hits', []))} hits, top: " + " | ".join(titles[:3]))
        except Exception as e:
            summary.append(f"hn[{kw}]: BLOCKED {e}")
        time.sleep(1)


def main():
    reg = load_reg()
    known = {e["repo"].lower() for e in reg["repos"]}
    before = len(reg["repos"])
    summary = []
    channel_gh(reg, known, summary)
    save_reg(reg)  # checkpoint after the slow, rate-limited channel
    channel_gl(reg, known, summary)
    channel_cb(reg, known, summary)
    channel_fd(reg, known, summary)
    save_reg(reg)
    channel_hn(reg, known, summary)
    reg["generated_at"] = "2026-12-21"
    save_reg(reg)
    print(f"registry: {before} -> {len(reg['repos'])} repos (+{len(reg['repos']) - before})")
    for line in summary:
        print(line)


if __name__ == "__main__":
    main()
