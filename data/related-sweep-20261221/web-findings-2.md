# Web findings round 2 - security / OSINT / agents (2026-12-21)

## OSINT tooling
- [jivoi/awesome-osint](https://github.com/jivoi/awesome-osint) - the classic curated list (1000+ tools).
- [edwardtay/awesome-OSINT](https://github.com/edwardtay/awesome-OSINT) - 360+ tools sorted by need, dead ones flagged.
- [Kirosh1n/awesome-osint](https://github.com/Kirosh1n/awesome-osint) - 250+ resources (email, phone, username...).
- [oryon-osint/awesome-osint-tools](https://github.com/oryon-osint/awesome-osint-tools) - repo-first catalogue incl. MCP servers and agentic integrations.
- [osint.dev](https://osint.dev/sources/awesome-osint) - hosted index.
- GitHub topic `osint-tools`: an OSINT agent - 21 public-source tools behind natural-language chat, MCP server + Claude Code plugin.

## GODSEYE (name resolves to several projects)
- [bitan-del/gods-eye](https://github.com/bitan-del/gods-eye) - personal AI assistant/agent: CLI + gateway + macOS app, skills marketplace, 3-layer Agent Firewall (input scanning, execution auditing). Architecturally closest to Agent Deck's companion/advisor idea.
- [Dhananjay70/gods_eye](https://github.com/Dhananjay70/gods_eye) - parallel web-recon screenshot tool with HTML reports.
- [Shajal-Kumar/Gods-Eye](https://github.com/Shajal-Kumar/Gods-Eye) - modular human-in-the-loop OSINT/recon framework.
- [ommengman-prog/god-eye](https://github.com/ommengman-prog/god-eye) - local AI subdomain analysis via Ollama.
- Also: msapgroup/Godseye (appliance-style service), GodsEye Missing Persons platform.

## Android security / WiFi / network apps (F-Droid)
- WiFiAnalyzer (com.vrem.wifianalyzer), WiFiScanner, WiFi Widget.
- Network Survey (cellular/WiFi/BT/GNSS logging), Spectre (cell/WiFi/BT details).
- WiGLE WiFi Wardriving FOSS - map APs and cell towers and upload to wigle.net.
- NetLens (network diagnostics), Vernet (port/service exposure), Network Scanner, DNS Resolver/firewall.
- F-Droid category: `network-analyzer`.

## MCP security (2026 state)
- Official: [MCP security best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices) - confused-deputy, token handling.
- [Blueprint scan data](https://bluerock.io/post/mcp-security-best-practices): 42% of scanned MCP servers have command-injection flaws.
- [Cloud Security Alliance agentic MCP guide](https://labs.cloudsecurityalliance.org/agentic/agentic-mcp-security-best-practices-v1/): 30+ CVEs filed against MCP servers/clients in early 2026.
- [NSA MCP security CSI (PDF)](https://media.defense.gov/2026/Jun/02/2003943289/-1/-1/0/CSI_MCP_SECURITY.PDF).
- CVE-2026-14540 in Google mcp-toolbox HTTP tool (SSRF to metadata endpoints).
- Recurring guidance: validate tool inputs, least-privilege per server, OAuth 2.1, sandboxing, pin server versions, audit tool changes.

## AI IDE / CLI / agent landscape 2026
- Comparisons: [essamamdani](https://essamamdani.com/blog/top-ai-development-tools-engineering-comparison-2026), [repowise](https://repowise.dev/blog/comparisons/best-ai-coding-agents), [codemyspec](https://codemyspec.com/blog/best-ai-coding-tools-2026), [encore.dev](https://encore.dev/articles/best-ai-coding-agents).
- Recurring leaders: Claude Code, OpenAI Codex (CLI+IDE+cloud), Cursor / Grok Build, GitHub Copilot, Gemini CLI, OpenCode (open source, own keys), Aider, Cline, Kilo CLI, OpenClaw, Copilot CLI.
- Trend: consolidation around agent harnesses; differentiators are permission models, sandboxing and MCP support rather than raw model quality.
