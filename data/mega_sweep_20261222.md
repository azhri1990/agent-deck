# Mega exploration sweep - 2026-12-22

Goal: wide, broad exploration of web/git/socials/open-source/app stores for
anything useful across agents+companions+coaches, MCP/LLM/API/IDE/CLI, OSINT/
dark web/security/hacking, WiFi/VPN/browser/proxy/CCTV, movies/music/podcast/
radio/adult, AI models/providers/OmniRoute/Requesty/APInex/MongoDB, voice/
memory/knowledge, battery/optimization/antivirus/firewall, harness/detector/
tracker/dashboard/weather.

## Channels run

| Channel | Queries | New results |
|---|---|---|
| GitHub repo search | 30 | 300 + 19 trending |
| GitLab | 8 | 160 |
| Codeberg | 6 | BLOCKED (HTTP 429, retry later) |
| F-Droid | 12 | 178 apps |
| Hacker News (Algolia) | 8 | 80 signals |
| Bluesky | 4 | 39 signals |

Registry: `~/agent-deck/data/sweep_registry.json` (880 -> 1280 repos).
Raw hits: `~/agent-deck/data/mega_sweep_20261222.json` (397 repos, 178 apps,
119 signals - the repo list includes trending entries not merged into the
registry).

## Top findings per theme (by stars)

- Agents/companions/coaches: affaan-m/ECC (326k, agent harness performance
  optimization: skills, instincts, memory), stablyai/orca (201k, bot fleets),
  Graphify-Labs/graphify (163k, codebase -> knowledge graph).
- MCP & dev tooling: punkpeye/awesome-mcp-servers (99k),
  koala73/worldmonitor (95k, global intelligence dashboard + MCP),
  headroomlabs-ai/headroom (82k, compress tool output before the LLM).
- OSINT/security: trimstray/the-book-of-secret-knowledge (267k),
  Z4nzu/hackingtool (82k), fighting41love/funNLP (85k).
- Network/device: yuliskov/SmartTube (37k, Android TV), brave/brave-browser
  (24k), MatsuriDayo/NekoBoxForAndroid (23k, sing-box proxy).
- Media/entertainment: AntennaPod/AntennaPod (8.4k podcast manager),
  truelockmc/streambert (7.6k Electron movie/TV streamer),
  mesamirh/MovieBox-Tui (3k movie/TV/live-TV TUI).
- Knowledge/memory/optimization: toeverything/AFFiNE (83k),
  mem0ai/mem0 (70k, memory layer for AI agents),
  MemPalace/mempalace (61k, AI memory system).

## AI models/providers (local OmniRoute gateway)

`~/agent-deck/data/ai_provider_inventory_20261222.json`: 516 models across 27
providers. Largest: aihorde 122, dva 110, github 43, gh 41, auto 39,
no-think 35, aho 26, cfp 20, zw 11, zai-web 11.

## Notable signals (HN/Bluesky)

- HN 2346: "An AI agent published a hit piece on me"
- HN 1467: "AI agent bankrupted their operator while trying to scan DN42"
- HN 1274: "OpenCode - Open source AI coding agent"
- HN 1036: "My AI agents found an unmapped Maya site?"
- HN 953: "AI agent opens a PR to shame the maintainer who closes it"

## App-store coverage

- F-Droid: 178 apps across mcp 13, vpn/browser/podcast/radio/security/firewall/
  music/tracker 20 each, iptv 4, osint 1, antivirus 0.
- Play Store: requires web search (no API); covered by the Play batches in
  `~/agent-deck/data/play_batch*.json` and the family merge
  (`play_families.json`, 280 families / 358 ids).

## Blocked / next

- Codeberg rate-limited (429): retry the 6 queries later.
- Reddit/PullPush and Lemmy were flaky on this host in earlier rounds.
- Next: mine the new registry for StreamHub slices (Android TV focus, mpv
  fallback, background audio, MCP/assistant integrations) and update the
  redesign brief with any outmatching app found.
