#!/usr/bin/env python3
"""Round 17 sweep rerun (2026-12-23).

ROUND17.md audit found no raw data, so this reruns a bounded fresh set of
channels/terms not covered in round 16, caches raw responses per
channel__term.json, and merges new entries into registry.json without
deleting anything. Resumable: existing raw files are reused, not refetched.

Channels: github-topics (paced 5s), hn (Algolia), fdroid (search HTML),
lemmy (lemmy.world v3), npm (registry search).
"""
import json
import time
import urllib.parse
import urllib.request

HERE = __file__.rsplit("/", 1)[0]
RAW = HERE + "/raw"
UA = {"User-Agent": "agent-deck-sweep/1.0"}

GH_TOPICS = ["agent-orchestration", "local-llm", "ai-companion"]
HN_QUERIES = ["agent deck", "termux", "local llm"]
FDROID_QUERIES = ["agent", "dashboard"]
LEMMY_QUERIES = ["selfhosted", "android"]
NPM_QUERIES = ["mcp-client", "local-first"]


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def cached(name, fetch):
    path = f"{RAW}/r17__{name}.json"
    try:
        with open(path) as f:
            return json.load(f), False
    except FileNotFoundError:
        data = fetch()
        with open(path, "w") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        return data, True


def entry(group, key, name, url, stars=0, lang=None, desc=None, channel="", kw=""):
    return {"group": group, "key": key, "channels": [channel], "keywords": [kw],
            "name": name, "url": url, "stars": stars, "lang": lang, "desc": desc}


def ch_github_topics(summary, errors):
    for t in GH_TOPICS:
        def fetch(t=t):
            u = f"https://api.github.com/search/repositories?q=topic:{urllib.parse.quote(t)}&sort=stars&per_page=30"
            return json.loads(get(u)).get("items", [])
        try:
            items, fresh = cached(f"github-topics__{t}", fetch)
            if fresh:
                time.sleep(5)  # 10 req/min unauthenticated pacing
            summary["repos"] += [(t, [entry("git", r["full_name"], r["full_name"], r["html_url"],
                                            r.get("stargazers_count", 0), r.get("language"),
                                            (r.get("description") or "")[:200], "github-topics", t)
                                     for r in items], )]
            print(f"github-topics[{t}]: {len(items)} ({'fetched' if fresh else 'cached'})")
        except Exception as e:
            errors.append({"channel": "github-topics", "term": t, "error": str(e)})
            print(f"github-topics[{t}]: ERROR {e}")


def ch_hn(summary, errors):
    for q in HN_QUERIES:
        def fetch(q=q):
            u = f"https://hn.algolia.com/api/v1/search?query={urllib.parse.quote(q)}&tags=story&hitsPerPage=100"
            return json.loads(get(u)).get("hits", [])
        try:
            hits, fresh = cached(f"hn__{q}", fetch)
            summary["stories"] += [(q, [entry("hn", h.get("title") or "", h.get("title") or "",
                                              h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                                              h.get("points") or 0, None,
                                              f"{h.get('num_comments') or 0} comments", "hn", q)
                                       for h in hits if h.get("title")],)]
            print(f"hn[{q}]: {len(hits)} ({'fetched' if fresh else 'cached'})")
        except Exception as e:
            errors.append({"channel": "hn", "term": q, "error": str(e)})
            print(f"hn[{q}]: ERROR {e}")


def ch_fdroid(summary, errors):
    import re
    for q in FDROID_QUERIES:
        def fetch(q=q):
            html = get(f"https://search.f-droid.org/?q={urllib.parse.quote(q)}&lang=en")
            names = re.findall(r'class="package-name"[^>]*>([^<]+)<', html)
            pkgs = re.findall(r'/packages/([A-Za-z0-9._-]+)', html)
            seen, out = set(), []
            for p in pkgs:
                if p not in seen:
                    seen.add(p)
                    out.append({"package": p})
            return out
        try:
            items, fresh = cached(f"fdroid__{q}", fetch)
            summary["apps"] += [(q, [entry("app", it["package"], it["package"],
                                          f"https://f-droid.org/packages/{it['package']}/", 0, None,
                                          "F-Droid package", "fdroid", q) for it in items],)]
            print(f"fdroid[{q}]: {len(items)} ({'fetched' if fresh else 'cached'})")
        except Exception as e:
            errors.append({"channel": "fdroid", "term": q, "error": str(e)})
            print(f"fdroid[{q}]: ERROR {e}")


def ch_lemmy(summary, errors):
    for q in LEMMY_QUERIES:
        def fetch(q=q):
            u = f"https://lemmy.world/api/v3/search?q={urllib.parse.quote(q)}&type_=All&limit=8"
            return json.loads(get(u)).get("posts", [])
        try:
            posts, fresh = cached(f"lemmy__{q}", fetch)
            summary["social"] += [(q, [entry("social", f"lemmy:{p['post']['name']}", p["post"]["name"],
                                             p["post"].get("url") or f"https://lemmy.world/post/{p['post']['id']}",
                                             p.get("counts", {}).get("score", 0), None,
                                             (p["post"].get("body") or "")[:200], "lemmy", q)
                                      for p in posts],)]
            print(f"lemmy[{q}]: {len(posts)} ({'fetched' if fresh else 'cached'})")
        except Exception as e:
            errors.append({"channel": "lemmy", "term": q, "error": str(e)})
            print(f"lemmy[{q}]: ERROR {e}")


def ch_npm(summary, errors):
    for q in NPM_QUERIES:
        def fetch(q=q):
            u = f"https://registry.npmjs.org/-/v1/search?text={urllib.parse.quote(q)}&size=25"
            return json.loads(get(u)).get("objects", [])
        try:
            objs, fresh = cached(f"npm__{q}", fetch)
            summary["packages"] += [(q, [entry("pkg", o["package"]["name"], o["package"]["name"],
                                               o["package"].get("links", {}).get("npm") or f"https://npmjs.com/package/{o['package']['name']}",
                                               0, None, (o["package"].get("description") or "")[:200], "npm", q)
                                        for o in objs],)]
            print(f"npm[{q}]: {len(objs)} ({'fetched' if fresh else 'cached'})")
        except Exception as e:
            errors.append({"channel": "npm", "term": q, "error": str(e)})
            print(f"npm[{q}]: ERROR {e}")


def merge(reg, section, batches):
    lst = reg.setdefault(section, [])
    index = {(e.get("group"), e.get("key")): e for e in lst}
    added = 0
    for term, items in batches:
        for it in items:
            k = (it["group"], it["key"])
            if k in index:
                ex = index[k]
                for c in it["channels"]:
                    if c not in ex["channels"]:
                        ex["channels"].append(c)
                for w in it["keywords"]:
                    if w and w not in ex["keywords"]:
                        ex["keywords"].append(w)
                if (it.get("stars") or 0) > (ex.get("stars") or 0):
                    ex["stars"] = it["stars"]
                for f in ("url", "lang", "desc"):
                    if not ex.get(f) and it.get(f):
                        ex[f] = it[f]
            else:
                lst.append(it)
                index[k] = it
                added += 1
    return added


def main():
    import os
    os.makedirs(RAW, exist_ok=True)
    reg = json.load(open(HERE + "/registry.json"))
    summary = {"repos": [], "stories": [], "apps": [], "social": [], "packages": []}
    errors = []
    ch_github_topics(summary, errors)
    ch_hn(summary, errors)
    ch_fdroid(summary, errors)
    ch_lemmy(summary, errors)
    ch_npm(summary, errors)

    added = {}
    for section, batches in summary.items():
        added[section] = merge(reg, section, batches)
    reg["generated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    reg["counts"] = {k: (len(reg[k]) if isinstance(reg.get(k), list) else reg["counts"].get(k, 0))
                     for k in reg["counts"]}
    for section in ("repos", "stories", "apps", "social", "packages"):
        reg["counts"][section] = len(reg[section])
    with open(HERE + "/registry.json", "w") as f:
        json.dump(reg, f, ensure_ascii=False)
    with open(HERE + "/errors-round17.json", "w") as f:
        json.dump(errors, f, indent=1)
    print("merged new entries:", added)
    print("counts:", reg["counts"])
    print("errors:", len(errors))


if __name__ == "__main__":
    main()
