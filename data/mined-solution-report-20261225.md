# Solution mining: paid/free AI provider access (2026-12-25)

## Legitimate paths already available on this device (no secrets)
- **OmniRoute** local gateway: http://127.0.0.1:20128 (health ok). OpenCode configured to use it.
- **Ollama local**: installed, 12 models present (local/offline, no API key).
- **OmniRoute model surface**: 534 models exposed locally via /v1/models (auto/* combos + provider models).
- **Pollinations keyless** route referenced in OpenCode config (`pln/openai-fast`, g4f-pollinations) - no key. Verified 2026-12-25: `GET https://text.pollinations.ai/openai/models` returned `openai-fast` (no key).
- **OpenCode free routes** per AGENTS.md: prefer verified Copilot routes when quota allows; fallback to `free-unlimited` (local-ollama-first), then `auto/best-fast` or `aihorde-gemma` when quota exhausted.
- **CLI/IDE agents installed locally**: opencode, aider-omni, codex-omni, goose-omni, pi-omni, cline (experimental), crush, droid-proot/cursor-agent-proot (auth-gated). These can use local OmniRoute.

## Open-source gateways/proxies mined (evaluate before use)
- cheaper-inference/OmniRoute (local), QuantumNous/new-api (54197★), maximhq/bifrost (10666★), BerriAI/litellm ecosystem, Portkey, TrustGate, OpenAver, etc. (see mined-oss-ai-provider-report/mined-openai-compat-provider).
- Free API aggregators/lists: mnfst/awesome-free-llm-apis (15817★), open-free-llm-api/awesome-freellm-apis (7019★), MrFadiAi/free-llm-gateway (215★).

## Named targets status
- **OmniRoute**: running locally; OSS ecosystem mined.
- **freeapi.ai**: placeholder; freeapi.app is apihub (self-hostable demo API), not LLM provider.
- **Apinex (apinex.bond)**: real OpenAI/Anthropic-compatible endpoint (59 models incl free/*) per prior mining; needs user-provided key to test; no key stored.
- **Requesty**: router.requesty.ai / api-v2.requesty.ai (OpenAPI 3.0.3) per prior mining; needs user-provided key; no key stored.
- **MongoDB**: official mongodb-js/mongodb-mcp-server (1176★) candidate; needs user-provided MongoDB URI/credentials.
- **CodeRabbit**: hosted MCP configured; local skills present; CLI binary not Termux-friendly.
- **DeepAI**: media/utility API (image/video), not chat-LLM provider; no key stored.

## Local target presence (2026-12-25, no secrets)
- mongosh: installed (mongo shell absent). hermes: installed. coderabbit/cr/openclaw: not installed as binaries.
- No local config dirs found for coderabbit/requesty/apinex/deepai/mongodb (~/.config/*).
- OpenCode skills count: 103.

## Safety / constraints
- No API keys/credentials for paid providers were found/used/stored. Do not guess or exfiltrate secrets.
- "Reverse API" / paid-access bypass repos may violate provider ToS or law; this report records public mining only and does NOT recommend unauthorized access. Use only accounts/keys you own and providers' permitted interfaces.
- Headroom-ai blocked on Termux (rust OOM).

## Verified local status (2026-12-25, via /api/provider-status)
- GitHub CLI (`gh`): installed and logged in to github.com (token redacted; scopes include repo/workflow/gist/read:org) — legitimate user-owned CLI for GitHub API/mining. **GitHub Models inference endpoint is a dead end now** (reported retired 2026-07-30; models.github.ai returns misleading 200/OK empty behavior per peerfinds; promptfoo notes retirement). Do not rely on models.github.ai as a free provider.
- OmniRoute: {"status":"ok"} at http://127.0.0.1:20128
- Ollama: installed, 12 models
- OpenCode: v2.6.7
- CLI agents detected on PATH: codex, goose, pi, cline, crush, droid-proot, cursor-agent-proot, gemini (aider is available via wrapper `aider-omni` in ~/.local/bin; wrapper check may differ)

## Live verification (2026-12-25)
- `omniroute simulate --combo smart-fast` showed github/kilo/omniroute candidates (quota column 100%, breaker CLOSED).
- Direct local call: `POST http://127.0.0.1:20128/v1/chat/completions` model=`auto/best-fast` -> routed to `koboldcpp/Llama-3.2-3B-Instruct-Q4_K_M` (AI Horde), reply `OK` (max_tokens=20). Working no-key inference confirmed.

## Actionable next steps (legitimate)
1. Use local Ollama + OmniRoute free/keyless routes for no-cost operation.
2. If user has their own Apinex/Requesty/MongoDB credentials, configure them explicitly (never in chat logs).
3. Evaluate open-source gateways (new-api/bifrost/litellm) only if self-hosting is desired.
4. Use installed CLI agents through OmniRoute (`codex-omni`, `aider-omni`, `goose-omni`, `pi-omni`).
