#!/usr/bin/env python3
"""AI-assistant sweep (2026-12-23).

Mines AI assistant / companion / voice assistant projects into registry.json.
Resumable: raw responses cached as raw/aa__*.json and reused.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

HERE = __file__.rsplit("/", 1)[0]
RAW = HERE + "/raw"
UA = {"User-Agent": "agent-deck-sweep/1.0"}

GH_TOPICS = ["ai-assistant", "personal-assistant", "voice-assistant", "virtual-assistant",
             "jarvis", "chatbot", "ai-companion"]
FDROID_QUERIES = ["assistant", "chatbot"]
NPM_QUERIES = ["ai-assistant", "voice-assistant"]


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def cached(name, fetch):
    path = f"{RAW}/aa__{name}.json"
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


def main():
    os.makedirs(RAW, exist_ok=True)
    reg = json.load(open(HERE + "/registry.json"))
    batches = {"repos": [], "apps": [], "packages": []}
    errors = []

    for t in GH_TOPICS:
        def fetch(t=t):
            u = f"https://api.github.com/search/repositories?q=topic:{urllib.parse.quote(t)}&sort=stars&per_page=30"
            return json.loads(get(u)).get("items", [])
        try:
            items, fresh = cached(f"github-topics__{t}", fetch)
            if fresh:
                time.sleep(5)
            batches["repos"].append((t, [entry("git", r["full_name"], r["full_name"], r["html_url"],
                                               r.get("stargazers_count", 0), r.get("language"),
                                               (r.get("description") or "")[:200], "github-topics", t)
                                        for r in items]))
            print(f"github-topics[{t}]: {len(items)} ({'fetched' if fresh else 'cached'})")
        except Exception as e:
            errors.append({"channel": "github-topics", "term": t, "error": str(e)})
            print(f"github-topics[{t}]: ERROR {e}")

    for q in FDROID_QUERIES:
        def fetch(q=q):
            html = get(f"https://search.f-droid.org/?q={urllib.parse.quote(q)}&lang=en")
            seen, out = set(), []
            for p in re.findall(r'/packages/([A-Za-z0-9._-]+)', html):
                if p not in seen:
                    seen.add(p)
                    out.append({"package": p})
            return out
        try:
            items, fresh = cached(f"fdroid__{q}", fetch)
            batches["apps"].append((q, [entry("app", it["package"], it["package"],
                                             f"https://f-droid.org/packages/{it['package']}/", 0, None,
                                             "F-Droid package", "fdroid", q) for it in items]))
            print(f"fdroid[{q}]: {len(items)} ({'fetched' if fresh else 'cached'})")
        except Exception as e:
            errors.append({"channel": "fdroid", "term": q, "error": str(e)})
            print(f"fdroid[{q}]: ERROR {e}")

    for q in NPM_QUERIES:
        def fetch(q=q):
            u = f"https://registry.npmjs.org/-/v1/search?text={urllib.parse.quote(q)}&size=25"
            return json.loads(get(u)).get("objects", [])
        try:
            objs, fresh = cached(f"npm__{q}", fetch)
            batches["packages"].append((q, [entry("pkg", o["package"]["name"], o["package"]["name"],
                                                 o["package"].get("links", {}).get("npm") or f"https://npmjs.com/package/{o['package']['name']}",
                                                 0, None, (o["package"].get("description") or "")[:200], "npm", q)
                                          for o in objs]))
            print(f"npm[{q}]: {len(objs)} ({'fetched' if fresh else 'cached'})")
        except Exception as e:
            errors.append({"channel": "npm", "term": q, "error": str(e)})
            print(f"npm[{q}]: ERROR {e}")

    def merge(section, groups):
        lst = reg.setdefault(section, [])
        index = {(e.get("group"), e.get("key")): e for e in lst}
        added = 0
        for term, items in groups:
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
                else:
                    lst.append(it)
                    index[k] = it
                    added += 1
        return added

    added = {s: merge(s, b) for s, b in batches.items()}
    reg["generated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    for s in ("repos", "stories", "apps", "social", "packages"):
        reg["counts"][s] = len(reg[s])
    json.dump(reg, open(HERE + "/registry.json" if False else HERE + "/registry.json", "w"), ensure_ascii=False)
    json.dump(errors, open(HERE + "/errors-ai-assistants.json", "w"), indent=1)
    print("merged new entries:", added)
    print("counts:", reg["counts"])
    print("errors:", len(errors))


if __name__ == "__main__":
    main()
