#!/usr/bin/env python3
"""Mega sweep wave 2 (2026-12-22): the remaining objective topics.

Reuses the round-4 channel code with a second GitHub keyword set: weather,
dashboard, godseye, voice, speech-to-text, IP scanner, device tracker, tube,
self-healing/repair, research, coding, customization, offline maps, camera
viewer, adult IPTV, file organizer.
"""
import sweep_mega_20261222 as m

m.GH_KEYWORDS = [
    "weather app android", "dashboard android", "godseye",
    "voice assistant android", "speech to text android", "ip scanner android",
    "device tracker", "youtube client android", "self healing agent",
    "research agent", "coding agent", "ui customization android",
    "offline maps android", "camera viewer android", "xxx iptv player",
    "file organizer android",
]


def main():
    reg = m.load(m.REG, {"generated_at": "", "channels": {}, "repos": [], "seeds": {}})
    hits = m.load(m.OUT, {"date": "2026-12-22", "repos": [], "apps": [], "signals": []})
    known = {e["repo"].lower() for e in reg["repos"]}
    before = len(reg["repos"])
    summary = []
    m.ch_gh(reg, hits, known, summary)
    m.save(m.REG, reg)
    m.save(m.OUT, hits)
    print(f"registry: {before} -> {len(reg['repos'])} repos (+{len(reg['repos']) - before})")
    for line in summary:
        print(line)


if __name__ == "__main__":
    main()
