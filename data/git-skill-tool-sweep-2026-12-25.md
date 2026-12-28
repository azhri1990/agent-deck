# Git-site sweep: skills / tools / MCP / LLM / CLI / API (2026-12-25)
Sources mined so far: GitHub search (20+ queries), GitLab API (5 queries), Upstar search (mcp server, agent skills, llm gateway). Codeberg not deeply mined (rate-limit/backoff needed). Status: IN PROGRESS (keep mining until user says stop).

## Already present locally (skip/reuse)
- Skills: context-mode (ctx-*) , skill-scout, multi-channel-sweep, mcp-builder, mcp-passthrough, memory-engineering, audit-prompt-caching, omni-* etc. (see ~/.config/opencode/skills)
- Vaulted: agentic-awesome-skills (sickn33), awesome-mcp-servers (punkpeye), anthropics-office, pi-subagents-*, omniroute-api/cli, ecc-cherrypicks, harness-engineering, etc.
- MCP already configured (per opencode): coderabbit, context-mode, context7, deepwiki, docsy, fdb, fetch, git, gitdiagram, github, pdfctx, playwright, upstar, zword, etc.

## High-signal candidates (relevant to Termux + OpenCode + OmniRoute)

### Agent skills / skill tooling
- agent-sh/agnix (Rust, 531★, 2026-12-25) https://github.com/agent-sh/agnix — linter/LSP for CLAUDE.md/AGENTS.md/SKILL.md/hooks/MCP. Useful to validate our skills/agents. INSTALL CANDIDATE (check Rust binary/aarch64 release).
- awesome-opencode/awesome-opencode (11.4k★) https://github.com/awesome-opencode/awesome-opencode — curated OpenCode plugins/themes/agents/resources. REFERENCE (mine for installs).
- wshobson/agents (44k★) https://github.com/wshobson/agents — plugin/agent/skill marketplace for Claude/Codex/Cursor/OpenCode/Antigravity. REFERENCE; cherry-pick only.
- vercel-labs/agent-skills (36k★) https://github.com/vercel-labs/agent-skills — official Vercel agent skills. REVIEW (may overlap).
- googlecreativelab/agent-skills (279★, +279/wk on Upstar) https://github.com/googlecreativelab/agent-skills — fast-rising creative agent skills. REVIEW.
- supabase/agent-skills (3.3k★) https://github.com/supabase/agent-skills — Supabase-focused skills. NICHE.
- apify/agent-skills (2.5k★) https://github.com/apify/agent-skills — Apify actor skills. NICHE.
- janestreet/agent_skills (21.6k★, +1229/wk) https://github.com/janestreet/agent_skills — fast-rising. REVIEW.
- open-kitty/spec-kitty (1.8k★) https://github.com/open-kitty/spec-kitty — spec-driven dev CLI for AI coding agents (specs/plans/work packages/reviews). INTERESTING workflow tool.
- gitlab-org/growth/ai/skills (7★) https://gitlab.com/gitlab-org/growth/ai/skills — OpenCode agent skills for GitLab workflows.
- agent-skill lint/inspect: Krusty84/SKILL.md-Inspector (VSCode), christiananagnostou/skillbox (CLI manager for SKILL.md). skillbox MAY be useful.

### OpenCode plugins / ecosystem
- mksglu/context-mode (44k★) https://github.com/mksglu/context-mode — ALREADY in stack (ctx-* skills present).
- YishenTu/claudian (16k★) https://github.com/YishenTu/claudian — Obsidian plugin embedding Claude/Codex agents. NICHE (not Termux).
- purocean/yn (6.8k★) https://github.com/purocean/yn — extensible markdown editor w/ AI copilot. NICHE.
- can1357/oh-my-pi (42k★) https://github.com/can1357/oh-my-pi — coding agent fork w/ IDE wiring. REFERENCE.
- 1jehuang/jcode (24k★, Rust) https://github.com/1jehuang/jcode — high-perf coding agent harness in Rust. WATCH (heavy).
- graykode/abtop (3.9k★, Rust) https://github.com/graykode/abtop — htop for AI coding agents (Claude/Codex sessions/tokens/context). GOOD FIT for monitoring; check aarch64 build.
- r3bl-org/r3bl-open-core (491★, Rust) https://github.com/r3bl-org/r3bl-open-core — async TUI engine for agent CLIs. REFERENCE.

### MCP servers (candidates to add)
- Aas-ee/open-webSearch (2.0k★, TS) https://github.com/Aas-ee/open-webSearch — multi-engine web search MCP, no API key. STRONG CANDIDATE (we rely on websearch tools; this gives self-hosted fallback).
- nickclyde/duckduckgo-mcp-server (1.6k★, Py) https://github.com/nickclyde/duckduckgo-mcp-server — DDG search MCP. CANDIDATE but DDG 418s noted on this host.
- sonirico/mcp-shell (116★, Go) https://github.com/sonirico/mcp-shell — secure auditable shell MCP. CANDIDATE (but we have shell/execsa; maybe redundant/risky).
- dwmkerr/shellwright (47★, TS) https://github.com/dwmkerr/shellwright — MCP for terminal recording/automation (Playwright-for-shell). INTERESTING.
- strelov1/freehire (4.2k★, Go) https://github.com/strelov1/freehire — job search engine + MCP server. NICHE.
- fastcrw/crw (1.4k★, Rust) https://github.com/fastcrw/crw — lightweight web scraper/crawler/search API + MCP. CANDIDATE (Rust binary).
- yokingma/one-search-mcp (149★, TS) https://github.com/yokingma/one-search-mcp — web search+scrape+extract MCP. CANDIDATE.
- marcopeocchi/mcp-server-serper (172★) / exa-labs/exa-mcp-server (5.4k★) / firecrawl/firecrawl-mcp-server (8.1k★) — need API keys.
- github/github-mcp-server (35k★, Go) — ALREADY have github MCP.
- idosal/git-mcp (8.6k★) https://github.com/idosal/git-mcp — remote MCP for any GitHub project docs. MAY complement context7.
- zereight/gitlab-mcp (2.2k★) https://github.com/zereight/gitlab-mcp — GitLab MCP. CANDIDATE if GitLab used.
- amsavarthan/android-tools-mcp (29★, Kotlin) https://github.com/amsavarthan/android-tools-mcp — Android Studio plugin exposing Gemini tools as MCP. NICHE (needs Android Studio).
- radres/call-me (59★) https://github.com/radres/call-me — phone-call MCP. NICHE.

### LLM CLI / coding agent tools (Termux-feasible?)
- sigoden/aichat (10.7k★, Rust) https://github.com/sigoden/aichat — all-in-one LLM CLI (shell assistant, REPL, RAG, tools/agents). STRONG CANDIDATE (Rust; check aarch64/android/termux build).
- gptme/gptme (4.6k★, Py) https://github.com/gptme/gptme — terminal agent w/ local tools. CANDIDATE (pip).
- jmuncor/tokentap (812★, Py) https://github.com/jmuncor/tokentap — intercept LLM API traffic & visualize token usage in terminal. VERY RELEVANT to OmniRoute debugging; CANDIDATE.
- mufeedvh/code2prompt (7.8k★, Rust) https://github.com/mufeedvh/code2prompt — codebase->LLM prompt. CANDIDATE.
- tirth8205/code-review-graph (33k★, Py) https://github.com/tirth8205/code-review-graph — local code intelligence graph MCP/CLI. INTERESTING; heavy.
- appleboy/CodeGPT (1.5k★, Go) https://github.com/appleboy/CodeGPT — git commit/review CLI. CANDIDATE.
- tomasz-tomczyk/crit (1.5k★, Go) https://github.com/tomasz-tomczyk/crit — review agent plans/diffs in browser. INTERESTING.
- wainmann/agent-manager (746★, Go) https://github.com/wainmann/agent-manager — terminal session manager for AI coding agents. INTERESTING.
- helvesec/rmux (2.7k★, Rust) https://github.com/Helvesec/rmux — universal multiplexer with typed SDK. INTERESTING.

### LLM gateways / proxies / routers
- dievops/9router / luqman-v1/9router-go / yanstd888/9routerx — self-hosted LLM gateway (Go) with many providers. OVERLAPS OmniRoute; reference.
- maximhq/bifrost (10.7k★, Go) https://github.com/maximhq/bifrost — high-perf AI gateway + MCP gateway. REFERENCE.
- ENTERPILOT/GoModel (1.5k★, Go) https://github.com/ENTERPILOT/GoModel — unified OpenAI-compatible gateway. REFERENCE.
- NadirRouter/NadirClaw (666★, Py) https://github.com/NadirRouter/NadirClaw — cost optimizer/router (simple->cheap/local, complex->premium). INTERESTING idea (we already have combos).
- Mirrowel/LLM-API-Key-Proxy (570★, Py) https://github.com/Mirrowel/LLM-API-Key-Proxy — universal gateway, multi-provider translation. REFERENCE.
- tashfeenahmed/freellmapi (69k★, TS) https://github.com/tashfeenahmed/freellmapi — free LLM provider aggregator. RISKY/verify; but interesting.
- trefeon/freelane (294★, Go) https://github.com/trefeon/freelane — keyless free-AI gateway. INTERESTING (aligns with free-models goal).
- MrFadiAi/free-llm-gateway (215★, Py) https://github.com/MrFadiAi/free-llm-gateway — free LLM gateway. REFERENCE.
- QuantumNous/new-api (54k★) https://github.com/QuantumNous/new-api — self-hosted LLM gateway. REFERENCE.

### Prompt cache / context / cost
- flipcyde101/kvdiff (9★, TS) https://github.com/flipcyde101/kvdiff — find exact byte that broke LLM prompt cache; local proxy for Claude/Codex/Gemini/CLI. VERY RELEVANT to audit-prompt-caching.
- cnighswonger/claude-code-cache-fix (451★) — Claude Code cache regression fix. REFERENCE.
- skyndr/prompt-cache (431★, Go) — semantic cache proxy. REFERENCE.
- 255308153/CtxGuard (167★, Py) — context governance/prompt cache guard gateway. REFERENCE.

### Termux/Android specific
- DevCoreXOfficial/core-termux (546★) https://github.com/DevCoreXOfficial/core-termux — turn Termux into dev workstation w/ AI agents. REVIEW (may conflict with our setup).
- yuga-hashimoto/and-code (605★, Kotlin) — native Android GUI for AI coding agents. NICHE.
- niki914/zafiro (443★, Kotlin) — BYOK AI agent on Android. NICHE.
- MiForge/MiTool (732★, Py) — Xiaomi unlock/flash CLI (not relevant).

## Next search targets (not yet mined)
- Codeberg deep search (agent-skills, mcp, llm, termux)
- More GitHub: "opencode plugin" ecosystem (awesome-opencode contents), "mcp server android termux", "llm eval cli", "local-first ai tools", "sqlite vector mcp", "obsidian mcp", "tmux mcp", "docker mcp termux alternatives"
- npm/pypi/crates package names that fit Termux aarch64
- Specific repos to inspect: agnix, open-webSearch, tokentap, aichat, kvdiff, skillbox, abtop
- Upstar: topic rankings for mcp, cli, ai-agents, developer-tools
