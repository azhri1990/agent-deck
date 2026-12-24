# Consolidated mining index - everything named in this chat (2026-12-23)

Requested: "search various sources for everything in this chat and mine them all".
Method: 91 chat entities compiled and checked against the durable registry
(83 already mined by the earlier sweeps in this chat); the 8 gaps were
resolved via GitHub search (`chat_entities.py`, resumable, raw cached as
`raw/cn__*.json`), wrong top-hits corrected with owner-targeted searches.
Registry now: 3542 repos (was 3228 before this chat's mining series).

## Per-topic reports already written in this chat
| Topic | Report |
| --- | --- |
| V3Code / T3 Code / Void | data/mined-v3code-20261223.md |
| OmniRoute / APInex / FreeAPIAI / Requesty / gateways | data/mined-ai-gateways-20261223.md |
| Editors + terminals | data/mined-editors-terminals-20261223.md |
| AI assistants | data/mined-ai-assistants-20261223.md |
| AI agents | data/mined-ai-agents-20261223.md |

## Entity resolution detail (the 8 gaps)
- APInex -> Apinex-AI/APInexGate (58) [official-ish; gateway itself is SaaS at api.apinex.bond]
- Requesty -> requestyai/requestyai-python (20) [official org; gateway is SaaS at router.requesty.ai]
- Kilo Gateway -> Kilo-Org/kilocode [already known; tagged]
- Vercel AI Gateway -> vercel/ai (28694) [AI SDK; gateway is a Vercel product]
- Windows Terminal -> microsoft/terminal (105737)
- FreeAPIAI -> no official repo (website-only service, api.freeapiai.com)
- Cloudflare AI Gateway -> no official repo (Cloudflare product; only third-party profiles exist)
- Helicone -> Helicone/helicone (6325) [observability platform for LLM apps]

Corrections: five wrong GitHub top-hits (for Requesty, Kilo, Vercel, Cloudflare,
FreeAPIAI) were removed minutes after being added and replaced with the
correct official repos; nothing else was deleted.

## What this chat's registry now covers
Gateways (OmniRoute, APInex, Requesty, FreeAPIAI, OpenRouter, LiteLLM,
Portkey, Helicone, Kilo, Vercel AI Gateway, Cloudflare AI Gateway), editors
and terminals (V3Code, Void, VS Code, Zed, Lapce, Neovim, Helix, Termux,
Acode, code-server, xterm.js, node-pty, web terminals), assistants and
companions (airi, Open-LLM-VTuber, Duix-Mobile, CopilotKit, pipecat,
Mycroft, Dicio, leon, lobehub, Home Assistant), agents and frameworks
(hermes-agent, Agent-Reach, ECC, Ponytail, learn-claude-code, dify, autogen,
letta, AutoGPT, OpenHands, MetaGPT, ruflo, deer-flow, haystack, agentscope,
nanobot, TradingAgents, career-ops, paperclip, pentagi, worldmonitor,
deepseek-harness, DeepSeek-Reasonix) and the local infra (OmniRoute, OpenCode,
context-mode, CodeRabbit, Agent Deck).

## Caveats
- Star counts are point-in-time snapshots from the GitHub API.
- Some entities are SaaS products: the registry entry is the closest
  official repo, not the product itself (noted above).
- Registry entries are evidence, not endorsements; quality varies wildly.
