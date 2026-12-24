# Round 7 - MCP registry and developer tooling (2026-12-22)

New source: the **official MCP registry** (`registry.modelcontextprotocol.io`,
Gitea-free JSON API with `search=` and cursor pagination) plus eight
developer-tooling GitHub topics.

Registry after merge: **1079 repos, 905 HN stories, 961 social, 626 npm
packages, 283 HF models, 88 Spaces, 166 papers, 83 datasets, 364 apps,
178 MCP servers**.

## MCP servers (178 unique, from 354 registry entries)
Queries: agent, osint, security, wifi, github, filesystem, memory, browser,
terminal, llm, mcp, self-heal, companion (30 per page).

Notable:
- **OSINT**: `ai.everydaysecurity/context` (traceable-evidence OSINT for
  domains, IPs, scams), `ai.agentapigate/global-backlinks-subdomains-seo`,
  `com.firmtape/geopolitical-osint` (sanctions, NOTAMs), `build.exascale/osint`
  (US power data).
- **Security**: `ai.selectd/security-brain` (CVE checks against your company),
  `app.lilysecurity/lily` (network/email/account watch), `ai.homouniversalis/
  a2a-agent2agent-mcp-symbiotic-b` (A2A bridge, macaroons, provenance).
- **Self-heal**: `io.github.CSOAI-ORG/self-healing-infrastructure-mcp` (node
  health, remediation), `com.usedailyai/cron-self-heal` (cron watcher).
- **WiFi/network**: `com.bestremotetools/qr-barcode-wifi-vcard-sepa`,
  `ai.retis/terminal`.
- **Memory/agent**: 93 servers, e.g. `ai.2kw/mcp-server` (EU-hosted LLM
  gateway), `ai.aarna/atars-mcp`, `ac.tandem/docs-mcp`.

## GitHub topics added
mcp-server, ai-agents, agent-skills, developer-tools, cli-tools, terminal,
editors, local-first (+105 repos; github-topics now 315 entries).

## Channel status
- Codeberg: HTTP 429 again (seventh attempt across rounds). Rate limited, not
  blocked; retry later.

Raw responses in `raw/`, merged data in `registry.json`.
