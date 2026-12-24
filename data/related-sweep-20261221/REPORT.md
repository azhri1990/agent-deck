# Wide related-ecosystem sweep - 2026-12-21

Scope: anything related to this session's domain - self-healing AI agent
control planes, JARVIS-style companions and orbs, local LLM routing
(OmniRoute), OpenCode/MCP tooling, Termux/Android agent apps, and open-source
app stores.

## Channels and volume

| Channel | Requests | Items |
| --- | --- | --- |
| GitHub search API | 10 keywords | 150 |
| GitLab API | 10 keywords | 130 |
| Hacker News (Algolia) | 10 keywords | 290 |
| F-Droid search | 13 queries | 27 |
| Lemmy (lemmy.world) | 10 keywords | 76 |
| Bluesky public search | 10 keywords | 192 |
| Reddit (PullPush + Arctic Shift) | 10 + 5 subs | 95 |
| Upstar momentum | 2 topics | top-5 each |
| Web search | 7 queries | grouped below |

After dedupe: **278 git repos, 284 HN stories, 26 F-Droid apps, 327 social
posts**. Registry: `registry.json` (raw responses in `raw/`, errors in
`errors.json`, web findings in `web-findings.md`).

Note: Reddit's PullPush endpoint timed out on 9/10 queries; the skill's
fallback (Arctic Shift, per-subreddit) filled 75 posts. Upstar data is as of
`2026-12-21T13:57:15Z`.

## 1. Agent control planes and self-healing

- [deghosal-2026/hiveplane](https://github.com/deghosal-2026/hiveplane) - Kubernetes-like control plane for agent fleets (budgets, permissions, routing).
- [preloop/preloop](https://github.com/preloop/preloop) - open-source AI agent control plane / software factory.
- [boundflow/boundflow](https://github.com/boundflow/boundflow) - policy lifecycle, approvals, durable execution, audit receipts.
- [usehelix/helix](https://github.com/usehelix/helix) - 816 stars, self-healing infra for agent payments, 90.3% auto-recovery.
- [superloglabs/superlog](https://github.com/superloglabs/superlog) - 1541 stars, AI-agent observability that self-heals software.
- [aqstack/sentinel](https://github.com/aqstack/sentinel) - self-healing edge agent with predictive failure detection.
- [distil-labs/distil-self-healing-agent](https://github.com/distil-labs/distil-self-healing-agent) - routes crash logs to owning tools.
- [huanchong-99/SoloDawn](https://github.com/huanchong-99/SoloDawn) - repairs AI hallucinations through quality gates.

## 2. JARVIS / companion / orb

- [moeru-ai/airi](https://github.com/moeru-ai/airi) - 52.5k stars, self-hosted companion.
- [open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis) - 23.1k stars, personal AI on personal devices.
- [TheStack-ai/jarvis-orb](https://github.com/TheStack-ai/jarvis-orb) - 3D orb that visualizes agent reasoning; MCP server.
- [cyber1443/jarvis-ai-orb-web-animation](https://github.com/cyber1443/jarvis-ai-orb-web-animation) - Three.js orb with state-driven moods (closest to the Deck orb).
- [samukbg/jarvis-live](https://github.com/samukbg/jarvis-live) - self-hosted voice JARVIS delegating to coding agents.
- [alimaandev/Friday](https://github.com/alimaandev/Friday) - JARVIS-class desktop AI with Zen orb.
- [Companion-Inc/feynman](https://github.com/Companion-Inc/feynman) - 10.2k stars, open AI research agent.
- [clawdbot/clawdbot](https://github.com/clawdbot/clawdbot) - 405 HN points, open-source personal AI assistant.

## 3. Same-name collisions: "agent-deck"

- [asheshgoplani/agent-deck](https://github.com/asheshgoplani/agent-deck) - **1430 stars**, terminal session manager for AI coding agents (Claude, Gemini, OpenCode, Codex).
- [puritysb/AgentDeck](https://github.com/puritysb/AgentDeck) - **318 stars**, local dashboards + physical controls for agents.
- [iamneilroberts/agent-deck](https://github.com/iamneilroberts/agent-deck) - phone-friendly control for local coding agents.
- [breakstring/agent-deck](https://github.com/breakstring/agent-deck) - hardware-console bridge (MiraBox).
- Smaller: ihloff/agent-deck, Gynius84/agent-deck, mohaiminul-sust/agent-deck, afrIOkaner/agent-deck.

The name is contested; a package/release should include an owner prefix.

## 4. LLM routers and gateways

- [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute) - the gateway this device runs; `@omniroute/opencode-provider` on npm.
- [QuantumNous/new-api](https://github.com/QuantumNous/new-api) - 53.9k stars, self-hosted LLM gateway.
- [Portkey-AI/gateway](https://github.com/Portkey-AI/gateway) - 13.5k stars, routes to 1600+ models.
- [maximhq/bifrost](https://github.com/maximhq/bifrost) - 10.6k stars, LLM/MCP gateway.
- [TykTechnologies/tyk](https://github.com/TykTechnologies/tyk) - 10.9k stars, API/AI gateway.
- [BlockRunAI/ClawRouter](https://github.com/BlockRunAI/ClawRouter) - 6.7k stars, agent-native LLM router.
- [lm-sys/RouteLLM](https://github.com/lm-sys/RouteLLM) - 5.8k stars, router research framework.
- [ChrisCompton/omniroute](https://github.com/ChrisCompton/omniroute) - unrelated same-name gateway.

## 5. MCP ecosystem

- [IBM/mcp-context-forge](https://github.com/IBM/mcp-context-forge) - MCP/A2A gateway and registry (5.0k stars).
- [casdoor/casdoor](https://github.com/casdoor/casdoor) - agent-first IAM for MCP/LLM (15.1k stars).
- [oomol-lab/open-connector](https://github.com/oomol-lab/open-connector) - auth gateway to 1700+ SaaS for agents (6.4k).
- [archestra-ai/archestra](https://github.com/archestra-ai/archestra) - MCP registry + gateway + orchestrator.
- [ascending-llc/jarvis-registry](https://github.com/ascending-llc/jarvis-registry) - enterprise tool registry for copilots.

## 6. Termux / Android agent apps

- [DSH-APP/DSHA](https://github.com/DSH-APP/DSHA) - 4.0k stars, DeepSeek harness with bundled Ubuntu, no root.
- [skalesapp/skales](https://github.com/skalesapp/skales) - 2.3k stars, personal agent harness across Android/iOS/desktop.
- [mithun50/openclaw-termux](https://github.com/mithun50/openclaw-termux) - 1.8k stars, run OpenClaw gateway on Android.
- [JMAN730/opendroid](https://github.com/JMAN730/opendroid) - 1.4k stars, self-planning Android agent.
- [antigem/antigem](https://github.com/antigem/antigem) - mobile IDE wrapping opencode/codex/claude CLIs.
- [Anon4You/Termux-Ai](https://github.com/Anon4You/Termux-Ai) - 20+ providers, tool calling.
- Play Store: Agent Works, Agent Watch, AgentBoard, Agentlens AI, OpenClaw dashboard, Delta Agents.

## 7. OpenCode ecosystem and discussion

- [awesome-opencode/awesome-opencode](https://github.com/awesome-opencode/awesome-opencode), [awesome-market/awesome-opencode-plugins](https://github.com/awesome-market/awesome-opencode-plugins), [opencode.fyi/mcp](https://opencode.fyi/mcp).
- [mksglu/context-mode](https://github.com/mksglu/context-mode) - 43.6k stars, the output-offloading plugin this session uses.
- Top HN stories: OpenCode launch (1274 pts), "OpenCode Hacked: credentials leaked" (977), OpenCode 2.0 (890), token-overhead comparison vs Claude Code (706), Anthropic legal action (483), unauthenticated RCE (432), critique (420).

## 8. Open-source app stores

F-Droid, Aurora Store, Accrescent, Obtainium, Zapstore, Aptoide, Droid-ify/Neo Store.
[2113apps/verified-android-apps](https://github.com/2113apps/verified-android-apps) hosts
signature-checked APKs scanned for trackers. This project releases via GitHub
releases + Obtainium.

## 9. Upstar momentum (week of 2026-12-21)

- `ai-agents`: 588 repos ranked. #1 [freefall](https://upstar.dev/r/walidboulanouar/freefall) 37,745 stars (+1,859/24h); #2 opensky 6,898; #3 NVIDIA/NOCA.
- `self-hosted`: 565 ranked. #1 tailremote 12,754 (+467/24h); #2 opentick 1,180; #3 a multi-tenant knowledge-graph SaaS.
- Also available as topics: `coding-agents`, `agent-skills`, `mcp`, `llm`, `local-llm`, `llm-serving`, `local-first`.

## Gaps / follow-ups

- Reddit PullPush remains flaky; Arctic Shift is the working route.
- F-Droid search is literal: generic queries ("ai assistant") find far more
  than project-name queries.
- No public project in this sweep matches this device's exact
  agent-deck feature set (self-heal + orb companion + PWA + OmniRoute + Termux);
  nearest neighbours are asheshgoplani/agent-deck (sessions) and
  iamneilroberts/agent-deck (mobile control), plus jarvis-orb for the orb.
