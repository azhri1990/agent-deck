# Mined: AI providers + LLM gateways (2026-12-23)

Requested: "mine all various sources in search for all related in this build
and AI PROVIDERS".
Method: GitHub topic sweep (llm-gateway, ai-gateway, llm-proxy,
openai-compatible, free-llm-api, llm-router, ai-provider; 30 each) + npm
(openai-compatible, llm-gateway), merged into the durable registry
(+116 repos, +28 packages, 0 errors; `ai_providers.py`).

## The build's provider stack (what this device actually runs)

| Layer | Provider | Notes |
| --- | --- | --- |
| Local gateway | **OmniRoute** (`cheaper-inference/OmniRoute`, 95.7k) | The backbone at 127.0.0.1:20128; provider fan-out, combos, call logs. |
| Local models | **Ollama** (127.0.0.1:11434) | 12 local models. |
| Paid/free gateways | **APInex** (`api.apinex.bond`), **Requesty** (`router.requesty.ai`), **FreeAPIAI** (`api.freeapiai.com`, keyless) | Wired in Agent Deck where a key exists; FreeAPIAI not wired (spam-flagged). |
| Upstream inside OmniRoute | GitHub Copilot routes, Kilo, OVH, AI Horde, Pollinations, G4F nodes, Cloudflare playground, no-think, DVA | See AGENTS.md routing notes. |

## Ecosystem signals (top repos per channel)

- **llm-gateway / ai-gateway**: litellm (65.5k, the reference OSS universal
  proxy), new-api (54k, OpenAI-compatible aggregator with UI), Kong (44.5k,
  API gateway + AI plugins), Bifrost (10.6k, Go LLM gateway), mnfst/llm-gateway
  (7.7k), langfuse (38.9k, LLM observability/tracing).
- **llm-router**: freellmapi (67.7k), Portkey gateway (13.5k), Haystack
  (27k), plano (7.2k, intent-aware routing), coai (9.3k).
- **free-llm-api (the free-provider lists)**: awesome-freellm-apis (7k),
  awesome-free-ai-apis (3.4k), ai-coding-welfare (1.7k), Free-LLM (1.4k),
  awesome-free-ai-coding (349), FreeLLM-API-KeyHub (313).
- **openai-compatible**: new-api, nanobot, Codewhale, Bifrost, apfel (6.7k,
  local Apple models), dsh-our-free-model (100.9k).
- npm: @ai-sdk/openai-compatible, holo provider SDKs, llm-gateway SDKs
  (Salesforce, nullplatform, krdn, nebulaos...).

## The common provider-stack architecture

OpenAI-compatible facade -> provider adapters -> routing/fallbacks ->
virtual keys + budgets -> usage logs/tracing -> optional caching and
guardrails. litellm is the canonical open implementation; new-api adds a
web UI; Portkey/Kong add enterprise governance; langfuse adds tracing.

## Agent Deck mapping

Have: `/api/providers` (omniroute always on; apinex/requesty need keys),
per-provider circuit breakers, `/api/usage` from OmniRoute sqlite,
set-provider-keys.sh, self-heal OmniRoute probe.

Candidates (not started):
1. **Provider catalog from the free-LLM lists**: import the awesome lists
   (provider URL, auth type, tier) into the registry and surface them in
   Agent Deck's provider view - the `free-models` skill already encodes the
   OmniRoute -> Pollinations -> Ollama chain.
2. **Spend/usage guard**: daily budget alert from OmniRoute aggregates.
3. **Tracing**: langfuse-style per-request trace view fed by OmniRoute
   call_logs (we already read the sqlite).
4. **OpenAI-compatible conformance check**: a small /v1/models + chat probe
   script to test any new provider before wiring it (like the Paris
   tool-call gate used earlier).
