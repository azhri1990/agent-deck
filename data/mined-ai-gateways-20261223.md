# Mined: AI gateways (OmniRoute, APInex, FreeAPIAI, Requesty + similar) - 2026-12-23

Requested: "mine omniroute, apinex, freeapiai, requesty and anything that is
similar in websites". Sources inspected live (homepages indexed via
context-mode; OmniRoute local install).

## The four named services

| Service | What it is | Endpoint / auth | Notes |
| --- | --- | --- | --- |
| **OmniRoute** (local, v3.8.55) | The gateway running on this device. 172 sqlite tables, 9 routing combos, 21k call logs; provider fan-out (Copilot, Kilo, OVH, no-think, DVA, AI Horde, Ollama, ...). | `http://127.0.0.1:20128/v1`, placeholder local key | Already the backbone: Agent Deck reads its sqlite read-only for `/api/usage` and probes it in self-heal. |
| **APInex** | OpenAI-compatible AI gateway reselling Claude/GPT/Gemini/DeepSeek/Qwen/GLM/Kimi/Grok; 51 models; free-tier category with daily token allowance (advertised 20M/day; requires account + one-time $5 top-up for the allowance; Telegram connect bonuses). | `https://api.apinex.bond/v1`, `Bearer sk-apx-...` | Already wired in Agent Deck as provider `apinex` (needs key). Has published guides on reselling free-tier LLMs. |
| **FreeAPIAI** | Keyless "unfiltered" AI API: no key, no account, no billing; `free-ai` model (any model name maps to it); OpenAI-compatible chat completions + plain `/ask?q=` + `/v1/completions` + `/v1/models` + `/health`; CORS open to all origins. | `https://api.freeapiai.com/v1` | **Caution:** the domain/mail appear on spam blacklists (728 sites for api@freeapiai.com). Not wired into Agent Deck. |
| **Requesty** | Enterprise AI gateway: 600+ models, routing policies (failover chain, weighted, latency; nestable; `model="policy/name"`), spend limits/alerts, governance, full observability (analytics, logs, audit), MCP gateway, prompt library, BYOK, groups, geo-based routing with data residency (EU/US/AP). 5% fee on top-ups; guardrails billed per scanned token; no seat fees. | `https://router.requesty.ai/v1` (EU: `router.eu.requesty.ai`), `Bearer <key>` | Already wired in Agent Deck as provider `requesty` (needs key). |

## Similar websites (the "AI gateway" category)

OpenRouter, LiteLLM (proxy), Portkey, Helicone, Vercel AI Gateway, Cloudflare
AI Gateway, Kilo Gateway (already a provider in OmniRoute), Martian /
Not Diamond (model routers), AWS Bedrock / Azure AI Foundry (hyperscaler
gateways).

## The common gateway feature checklist (what makes them "similar")

1. One OpenAI-compatible `/v1` endpoint in front of many providers
2. Routing: failover chains, weighted balance, latency-based, nested policies
3. Spend management: budgets, limits, alerts, per-key quotas
4. Observability: request logs, analytics, audit trail
5. Caching + guardrails
6. BYOK + provider credentials management
7. Governance: groups, policies, data residency
8. MCP gateway (newer entrants)

## How Agent Deck maps onto this

Have: `/api/providers` status, per-provider circuit breakers
(`PROVIDER_HEALTH`), omniroute always-on + apinex/requesty passthrough,
`/api/usage` from OmniRoute sqlite, self-heal OmniRoute probe/restart,
key storage via `scripts/set-provider-keys.sh` (hidden input, 600 env file).

Gaps vs the category: no spend limits/alerts, no per-request analytics of
our own (we read OmniRoute's), no routing policies above provider level,
no caching layer.

## Candidate ideas (not started)

- Add FreeAPIAI as a keyless provider: `freeapiai -> https://api.freeapiai.com/v1`,
  model `free-ai`, no key. Pros: zero-credential. Cons: spam-flag
  reputation + unfiltered output; needs explicit user decision.
- Surface Requesty-style routing policy hints in `/api/providers`
  (e.g. show which provider would serve a model prefix).
- Spend guard: read OmniRoute usage aggregates into a daily budget alert
  in selfheal.
