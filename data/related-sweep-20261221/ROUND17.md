# ROUND17 (rerun 2026-12-23)

Status: merged. The 2026-12-22 audit had found no raw data; this rerun fetched a
fresh bounded set of channels/terms via `round17.py` (resumable, raw cached as
`raw/r17__*.json`).

## Channels fetched
- GitHub topics (paced 5 s, unauthenticated): agent-orchestration, local-llm, ai-companion (30 each)
- Hacker News Algolia: agent deck, termux, local llm (100 each)
- F-Droid search: agent, dashboard (20 each)
- Lemmy (lemmy.world v3): selfhosted, android (8 each)
- npm registry search: mcp-client, local-first (25 each)

## Registry after merge (before → after)
- repos: 3228 → 3278 (+50)
- stories: 905 → 1152 (+247)
- apps: 364 → 403 (+39)
- social: 1041 → 1057 (+16)
- packages: 1527 → 1575 (+48)
- models/spaces/papers/datasets/mcp_servers: unchanged

Errors: 0 (`errors-round17.json`). Backup of the pre-round registry:
`registry.json.bak-round17`. Nothing was deleted; entries are deduped by
(group, key) and merged (channels/keywords appended, max stars kept).
