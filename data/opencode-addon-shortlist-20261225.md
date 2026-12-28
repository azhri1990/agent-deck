# OpenCode Add-on Shortlist (mined 2026-12-25)

Scope: Termux/Android-safe, no secrets, no bulk installs. Based on this chat's mining + reverse-API work.

## Already installed/configured this chat
- MCP (global npm, added to `~/.config/opencode/opencode.json`): `@modelcontextprotocol/server-memory@2.2.4`, `@modelcontextprotocol/server-sequential-thinking@2.2.2`.
- Backup: `~/.config/opencode/backups/opencode.json.bak-20261225-143024`.
- Rollback: restore backup; `npm rm -g @modelcontextprotocol/server-memory @modelcontextprotocol/server-sequential-thinking`.
- Pending at time of note: `uv tool install headroom-ai` (check completion; rollback `uv tool uninstall headroom-ai`).

## High-value candidates (evaluate before install)

### Context/token efficiency (high fit for Termux/OpenCode)
- `headroomlabs-ai/headroom` / PyPI `headroom-ai` (0.46.0) — compress tool outputs/logs/RAG before LLM calls. Good fit for long tool output. Verify Termux deps first.
- `mksglu/context-mode` — plugin to keep tool output out of context window (sandbox+SQL). Check OpenCode/Termux compatibility.

### MCP servers (pick 1-2, Termux-friendly)
- Official MCP servers (npm, stdio): memory ✅, sequential-thinking ✅, filesystem, git (already have), fetch (already have), sqlite (if needed). Prefer stdio/local, no secrets.
- `modelcontextprotocol/inspector` — test/debug MCP servers (dev tool).
- `fastapi_mcp` / `fastmcp` — build custom MCP servers quickly (Python).

### Agent/skills frameworks (reference / selective adoption)
- `obra/superpowers` (343k★) — agentic skills framework/methodology; mine patterns, don't bulk-import.
- `affaan-m/ECC` (328k★) — agent harness/skills/memory/security; selective only.
- `mvanhorn/last30days-skill` — research skill pattern.
- `earendil-works/pi` (129k★) — agent toolkit/CLI; evaluate Termux install.

### Gateways/providers (future, needs keys/config in OmniRoute — no secrets here)
- **Apinex** real base `https://api.apinex.bond/v1` (OpenAI-compatible, 59 models incl. `free/*`, 15 RPM free tier). Auth `Authorization: Bearer <sk-apx-…>` or `x-api-key`. Add only with user-supplied key.
- **Requesty** router `https://router.requesty.ai/v1` (+ eu/us/ap), management `https://api-v2.requesty.ai` (OpenAPI 3.0.3, 54 paths). Add only with user-supplied key.
- `BerriAI/litellm` — self-hosted gateway/proxy (heavier).

### Data/scraping tools (MCP/tool candidates)
- `unclecode/crawl4ai`, `D4Vinci/Scrapling` — web scraping for agents; check Termux deps.
- `tadata-org/fastapi_mcp` — expose FastAPI endpoints as MCP tools.

## Mined artifacts (local)
- `agent-deck/data/reverse-api-apinex-requesty-freeapi-20261225.md`
- `agent-deck/data/mcp_registry.json` (634 servers) + Agent Deck `/api/mcp`
- `agent-deck/data/awesome_mcp_lists_20261225.json` (5399 links, noisy)
- `agent-deck/data/all_registry.json` (12 sources, 3720 entries)
- `agent-deck/data/git_sites_mining_20261225.json`, `more_mining_20261225.json`, `hf_mining_20261225.json`

## Not useful / blocked
- `apinex.com` dead; `freeapi.ai` placeholder. FreeAPI.app is test API only.
- Instagram share links unrecoverable publicly.
- Codeberg 429 rate-limited; Bitbucket/PyPI/F-Droid simple API mining limited.

## Safe install rule
Before any install: name exact package, check Termux compatibility, backup touched config, state rollback, no secrets, verify after.
