# Round 4 - channel expansion (2026-12-22)

New channels this round: Mastodon search, Product Hunt RSS, eight more GitHub
topics, Codeberg retry. Registry after merge:

- channels: bluesky 634, fdroid 27, github-topics 210, github 495, gitlab 424,
  hf 283, hn 942, lemmy 271, mastodon 49, npm 647, reddit 95
- unique: **1011 repos, 905 HN stories, 961 social, 626 npm packages,
  283 HF models, 26 F-Droid apps**

## Channel outcomes
- **Mastodon** - 49 accounts/hashtags across osint, mcp, agent, termux, selfheal
  (statuses need auth; accounts and hashtags are public).
- **GitHub topics added** - osint, security, hacking, wifi, pwa, webview,
  android-app, self-healing (8 x 15 repos).
- **Codeberg** - retried the Gitea search API: HTTP 429 Too Many Requests.
  Rate limiting, not a block; retry later.
- **Product Hunt RSS** - feed fetched, 0 items matched the AI/dev keyword
  filter this time.

## Upstar momentum (week of 2026-12-21, data 13:57Z)
- `security` (341 ranked): #1 OpenHack 3,757 (+3,254/7d) pentest harness;
  #2 AdvisoryGuard 1,214; #3 robotic 807; #4 Decepticon 21,599 (+7,828/7d)
  autonomous red-team agent.
- `editors` (51 ranked): #1 rscode 14,405 (+6,223/7d) VS Code rebuilt in Rust;
  #2 passenger 2,413; #3 Winc 5,482.
- `android` (550 ranked): #1 joyride 779; #2 apksim 671 (run APKs on Apple
  Silicon); #3 dsh-Go 68,594 (+14,690/7d); #4 iDroid 18,144.

Raw channel responses remain in `raw/` (resumable); merged data in
`registry.json`.
