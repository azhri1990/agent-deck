#!/usr/bin/env python3
"""Resolve Play-library names to packages and pull their Play descriptions (resumable)."""
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(BASE, "play-library.txt")
OUT = os.path.join(BASE, "play_lookup.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")


def names():
    seen = set()
    for line in open(LIB, encoding="utf-8"):
        m = (re.match(r'^\d+\.\s+(.+?)\s+[–-]\s+[\d.]+ (?:MB|GB)$', line.strip())
             or re.match(r'^(.+?)\s+[\d.]+ (?:MB|GB)$', line.strip()))
        if m:
            n = m.group(1).strip()
            if n not in seen:
                seen.add(n)
    return sorted(seen)


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    data = {}
    if os.path.exists(OUT):
        data = json.load(open(OUT))
    todo = [n for n in names() if n not in data][:limit]
    for name in todo:
        rec = {"package": None, "title": None, "desc": None}
        try:
            s = get("https://play.google.com/store/search?" + urllib.parse.urlencode({"q": name, "c": "apps", "hl": "en"}))
            m = re.search(r'/store/apps/details\?id=([A-Za-z0-9._]+)', s)
            if m:
                rec["package"] = m.group(1)
                d = get("https://play.google.com/store/apps/details?" + urllib.parse.urlencode({"id": rec["package"], "hl": "en"}))
                dm = re.search(r'data-g-id="description"[^>]*>(.*?)</div>', d, re.S)
                desc = re.sub(r"<[^>]+>", " ", dm.group(1)) if dm else None
                rec["desc"] = html.unescape(re.sub(r"\s+", " ", desc)).strip()[:400] if desc else None
                ti = re.search(r"<title>(.*?)</title>", d, re.S)
                rec["title"] = html.unescape(ti.group(1)).strip()[:120] if ti else None
        except Exception as exc:  # noqa: BLE001 - keep going, record it
            rec["error"] = str(exc)[:120]
        data[name] = rec
        json.dump(data, open(OUT, "w"), indent=1)
        print(f"{name[:42]:42} -> {rec['package']} | {(rec['desc'] or rec.get('error') or '')[:70]}")
        time.sleep(0.4)
    print(f"reviewed {len(data)} / {len(names())} names")


if __name__ == "__main__":
    main()
