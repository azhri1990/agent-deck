#!/usr/bin/env python3
"""Multi-channel sweep for StreamHub-related projects (2026-12-19, round 2).

Channels: GitHub, GitLab, Codeberg, F-Droid, Hacker News, Lemmy, PullPush.
Merges into ~/agent-deck/data/sweep_registry.json, deduping by owner/repo.
Prints a compact per-channel summary; raw hits stay in the registry.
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

GH_KEYWORDS = ["iptv", "m3u playlist", "music assistant", "android tv player", "ai assistant android", "self update android"]
GL_KEYWORDS = ["iptv", "m3u", "music assistant"]
CB_KEYWORDS = ["iptv", "m3u"]
FD_KEYWORDS = ["iptv", "music assistant", "ai assistant"]
HN_KEYWORDS = ["iptv android", "music assistant"]
LEMMY_KEYWORDS = ["iptv", "music assistant"]
PULLPUSH_KEYWORDS = ["iptv android app"]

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
    got = 0
    for kw in GH_KEYWORDS:
        try:
            q = urllib.parse.quote(f"{kw} in:name")
            d = json.loads(get(f"https://api.github.com/search/repositories?q={q}&sort=stars&order=desc&per_page=10"))
            items = [norm(r["full_name"], "github", r["stargazers_count"], r.get("language"), r.get("description"), f"gh:{kw}", r["html_url"]) for r in d.get("items", [])]
            got += add(reg, known, items)
            summary.append(f"github[{kw}]: +{len(items)}")
        except Exception as e:
            summary.append(f"github[{kw}]: BLOCKED {e}")
        time.sleep(7)  # 10 req/min unauthenticated search limit
    return got

def channel_gl(reg, known, summary):
    got = 0
    for kw in GL_KEYWORDS:
        try:
            d = json.loads(get(f"https://gitlab.com/api/v4/projects?search={urllib.parse.quote(kw)}&order_by=star_count&sort=desc&per_page=20"))
            items = [norm(p["path_with_namespace"], "gitlab", p["star_count"], None, p.get("description"), f"gl:{kw}", p.get("web_url", "")) for p in d]
            got += add(reg, known, items)
            summary.append(f"gitlab[{kw}]: +{len(items)}")
        except Exception as e:
            summary.append(f"gitlab[{kw}]: BLOCKED {e}")
        time.sleep(2)
    return got

def channel_cb(reg, known, summary):
    got = 0
    for kw in CB_KEYWORDS:
        try:
            d = json.loads(get(f"https://codeberg.org/api/v1/repos/search?q={urllib.parse.quote(kw)}&limit=25"))
            items = [norm(r["full_name"], "codeberg", r.get("stars_count"), r.get("language"), r.get("description"), f"cb:{kw}", r.get("html_url", "")) for r in d.get("data", [])]
            got += add(reg, known, items)
            summary.append(f"codeberg[{kw}]: +{len(items)}")
        except Exception as e:
            summary.append(f"codeberg[{kw}]: BLOCKED {e}")
        time.sleep(2)
    return got

def channel_fd(reg, known, summary):
    got = 0
    for kw in FD_KEYWORDS:
        try:
            html = get(f"https://search.f-droid.org/?q={urllib.parse.quote(kw)}&lang=en")
            pkgs = sorted(set(re.findall(r'class="package-name"[^>]*>([^<]+)<', html)))
            items = [norm(f"fdroid/{p}", "fdroid", None, None, f"F-Droid app for '{kw}'", f"fd:{kw}", f"https://f-droid.org/packages/{p}") for p in pkgs]
            got += add(reg, known, items)
            summary.append(f"fdroid[{kw}]: +{len(pkgs)} apps")
        except Exception as e:
            summary.append(f"fdroid[{kw}]: BLOCKED {e}")
        time.sleep(1)
    return got

def channel_hn(reg, known, summary):
    for kw in HN_KEYWORDS:
        try:
            d = json.loads(get(f"https://hn.algolia.com/api/v1/search?query={urllib.parse.quote(kw)}&tags=story&hitsPerPage=30"))
            titles = [h.get("title") or "" for h in d.get("hits", [])][:5]
            summary.append(f"hn[{kw}]: {len(d.get('hits', []))} hits, top: " + " | ".join(titles[:3]))
        except Exception as e:
            summary.append(f"hn[{kw}]: BLOCKED {e}")
        time.sleep(1)

def channel_lemmy(reg, known, summary):
    for kw in LEMMY_KEYWORDS:
        try:
            d = json.loads(get(f"https://lemmy.world/api/v3/search?q={urllib.parse.quote(kw)}&type_=All&limit=8"))
            n = len(d.get("posts", d.get("results", [])) if isinstance(d, dict) else [])
            summary.append(f"lemmy[{kw}]: {n} posts")
        except Exception as e:
            summary.append(f"lemmy[{kw}]: BLOCKED {e}")
        time.sleep(1)

def channel_pullpush(reg, known, summary):
    for kw in PULLPUSH_KEYWORDS:
        try:
            d = json.loads(get(f"https://api.pullpush.io/reddit/search/submission/?q={urllib.parse.quote(kw)}&size=25"))
            subs = [x.get("title") or "" for x in d.get("data", [])][:4]
            summary.append(f"pullpush[{kw}]: {len(d.get('data', []))} submissions, top: " + " | ".join(subs[:2]))
        except Exception as e:
            summary.append(f"pullpush[{kw}]: BLOCKED {e}")
        time.sleep(1)

def main():
    reg = load_reg()
    known = {e["repo"].lower() for e in reg["repos"]}
    before = len(reg["repos"])
    summary = []
    channel_gh(reg, known, summary)
    save_reg(reg)  # resumable: checkpoint after the slow channel
    channel_gl(reg, known, summary)
    channel_cb(reg, known, summary)
    channel_fd(reg, known, summary)
    save_reg(reg)
    channel_hn(reg, known, summary)
    channel_lemmy(reg, known, summary)
    channel_pullpush(reg, known, summary)
    reg["generated_at"] = "2026-12-19"
    save_reg(reg)
    print(f"registry: {before} -> {len(reg['repos'])} repos (+{len(reg['repos']) - before})")
    for line in summary:
        print(" ", line)

if __name__ == "__main__":
    main()
