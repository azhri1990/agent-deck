# Broad mining — gateways / MCP aggregators / mobile agent decks / JARVIS (2026-12-25)

Scope: public GitHub/web surfaces + local reverse-API notes. No keys used, no auth bypass.

## A) Reverse-API engineered (public surface) — see companion report
- `data/reverse-api-apinex-requesty-freeapi-20261225.md`
- **Apinex = apinex.bond** (NOT .com/.ai): OpenAI/Anthropic-compatible gateway, base `https://api.apinex.bond/v1`, `sk-apx` bearer/x-api-key, 59 models (incl. `free/*`), tool APIs (web search/contents/research, twitter, solana rpc, captcha, translator, voice STT/TTS), `GET /v1/balance`, USD wallet/reservations, llms-full + per-doc .md mirrors.
- **Requesty = requesty.ai**: OpenAI-compatible router `https://router.requesty.ai/v1` (+ eu/us/ap) + management `https://api-v2.requesty.ai/v1/manage`. Public OpenAPI 3.0.3 (54 paths): chat/completions, responses, messages, embeddings, images, audio, video, decisions, models/*, manage apikey/group/org. Clerk-auth app.
- **FreeAPI (user said .ai) = freeapi.app** (hiteshchoudhary/apihub, ~9.9k★, JS, self-hostable Docker/Node/Mongo). `freeapi.ai` is an empty placeholder shell. Not an LLM gateway; good as self-hostable test API surface.

## B) LLM gateway / router candidates (OpenAI-compatible, self-hostable)
| Repo | ★ | Lang | Why relevant to Agent Deck |
|---|---:|---|---|
| BerriAI/litellm | 65803 | Python | De-facto OSS LLM proxy/gateway; OpenAI-compatible; routing/fallbacks/budgets/logging. Reference for provider routing/fallback semantics. |
| QuantumNous/new-api | 54171 | Go | Open-source AI gateway, self-hosted, OpenAI/Claude-compatible, multi-provider. Closest "one gateway" competitor/reference. |
| songquanpeng/one-api | 37619 | JS | Classic OpenAI-compatible distributor/gateway; historical reference. |
| Portkey-AI/gateway | 13563 | TS | Fast gateway with routing/guardrails/caching/observability; strong feature checklist. |
| CoaiDev/coai (chart/magitrickle context seen earlier) | 9343 | — | Multi-tenant AI one-stop (admin+billing). |
| rasonyang/ai-native-callcenter | 1049 | — | Self-hosted API-first AI call center (OpenAI-compatible gateway angle). |
| MyAPIsAI/starhub | 938 | — | Self-hosted AI API gateway OpenAI/Claude-compatible. |
| youssefvdel/qwengate | 225 | — | Drop-in OpenAI-compatible gateway for Qwen models. |
| majiayu000/litellm-rs | 131 | Rust | Self-hosted Rust LLM gateway, OpenAI-compatible, load balancing. |
| lioisme/hermes-router | 225 | Rust | Self-hosted OpenAI-compatible multi-provider AI gateway (Rust, fast). |
| Inebrio/Routerly | 113 | — | Routes requests across AI providers, self-hosted. |
| developingchet/zengate | 12 | — | Keyless OpenAI-compatible gateway for OpenCode Zen free models (directly relevant to "unlimited tokens"/free routing). |

## C) MCP aggregators / gateways (direct fit for Agent Deck "MCPs" panel)
| Repo | ★ | Notes |
|---|---:|---|
| openziti/mcp-gateway | 59 | Zero-trust gateway for MCP servers; aggregate/filter/secure access. |
| unrelated-ai/mcp-gateway | 30 | Transform HTTP endpoints into MCP servers; aggregate multiple MCPs. |
| MarimerLLC/mcp-aggregator | 29 | MCP aggregator gateway — lazy tool discovery, dual MCP+REST interfaces. |
| asashiki/mcp-switch | 24 | Self-hosted gateway aggregating local stdio + remote HTTP MCP servers. |
| zaber-dev/free-ai-gateway | 17 | Capability-driven AI routing engine/proxy gateway/MCP angle. |

## D) Mobile/desktop agent-deck-like projects (reference UX/architecture)
| Repo | ★ | Lang | Notes |
|---|---:|---|---|
| callstack/agent-device | 5885 | TS | Agent-driven device automation (mobile). |
| dzianisv/opencode-mobile | 389 | TS | OpenCode mobile client — direct reference. |
| p697/clawket | 375 | — | Agent/mobile project. |
| AIDotNet/Octopus | 307 | — | AI agent platform. |
| open-octo/octo-agent | 172 | — | Agent. |
| lyracode-app/Lyra-Code | 69 | — | Termux AI agent Android app. |
| aether-aiagent/aether | 67 | — | Termux/Android AI agent. |
| wuxiran/cc-pane | 571 | — | Desktop command center for parallel AI coding (Claude Code/Codex/...). |
| Peteroooooooo/remote-control | 823 | — | Account-free cross-platform remote desktop/terminal/AI agent control. |

## E) JARVIS / self-hosted assistant references
| Repo | ★ | Notes |
|---|---:|---|
| samukbg/Jarvis-Live | 21 | Open-source self-hosted JARVIS: real-time voice AI assistant. |
| lancejames221b/openjarvis | 11 | Open-source Discord voice/text AI assistant, self-hosted, extensible (tool-calling). |
| Kyosuke01/lucas | 1 | Local Unified Central Autonomous Self-hosted assistant. |

## F) Actionable add-ons for Agent Deck (mapped to objective)
1. **MCP panel (real)**: expose `/api/mcp` aggregating OpenCode MCP config + live status; panel shows servers, enabled/type, tool counts; actions enable/disable (careful, config write) + test ping. Reference: mcp-switch/mcp-aggregator patterns (lazy discovery, stdio+http).
2. **Providers/models panel**: unify `/api/providers` + `/api/models` + OmniRoute combos into one panel; show quota/cooldown, keyless-first ordering (`free-unlimited` fallback rule), and "test route" action.
3. **JARVIS panel**: wire existing `voice.py`/`wake_watch.py`/`companion.py` into a single JARVIS view (wake status, listen/transcribe, speak, command routing to agents) — leverage `samukbg/Jarvis-Live`/openjarvis only as UX reference, keep local.
4. **Gateway candidates (key-gated)**: add provider defs for Apinex (`https://api.apinex.bond/v1`, OpenAI-compatible) and confirm Requesty already wired; zengate-style keyless Zen proxy as optional keyless source (trust review needed).
5. **MCP-as-tool bridge**: expose Agent Deck's own MCP (`mcp_server.py`) tools list in UI; consider HTTP MCP bridge (unrelated-ai/mcp-gateway pattern) for non-stdio clients.
6. **Reliability**: fix `server.py:1817` unclosed hosts.json read (ResourceWarning); add `/api/panels` index endpoint listing registered panels; keep smoke gate green.
7. **Mining hygiene**: merge new candidates into `all_registry.json` via `scripts/consolidate_registry.py` (do not hand-mutate large registry blindly).

## G) Evidence
- GitHub API search JSON: `/data/data/com.termux/files/usr/tmp/opencode/gh_mining_20261225.json`
- Candidate metadata: `gh_candidates_20261225.json`, `gh_candidates2_20261225.json`
- Reverse-API report: `data/reverse-api-apinex-requesty-freeapi-20261225.md`
