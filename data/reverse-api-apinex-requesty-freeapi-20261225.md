# Reverse API Engineering (public-surface) — 2026-12-25

Scope: public docs / OpenAPI / headers / HTML only. No auth bypass, no keys used.

## 1) Apinex (user said "apinex") — actual domain: `apinex.bond`
- Evidence: `apinex.com` -> 301 `https://www.apinex.com/` (Cloudflare) then Mod_Security "Not Acceptable!" (HTTP 200 body). `apinex.ai` did not resolve (curl exit 6). `apinex.bond` is the live product.
- Positioning (from `https://apinex.bond/llms-full.txt`, 239290 bytes): "Unified OpenAI- and Anthropic-compatible LLM + agent tools gateway (`https://api.apinex.bond/v1`). One `sk-apx...` API key. One USD token balance ($1 = 1,000,000 tokens)."
- Base/auth (public docs): base `https://api.apinex.bond/v1`; auth `Authorization: Bearer sk-apx…` (recommended) or `x-api-key: sk-apx…` (`/developers/auth.md`).
- Public machine-readable surfaces: `/llms.txt`, `/llms-full.txt`, `/for-ai`, `/for-ai.md`, `/agents.md`, `/pricing.md`, `/api/public/models` (live catalog JSON), per-model `/models/<slug>/llms.txt`, per-doc `.md` mirrors for all 24 developer sections.
- Core model endpoints (OpenAI/Anthropic compatible): `GET /v1/models`, `POST /v1/chat/completions`, `POST /v1/messages` (Anthropic Messages), `POST /v1/responses` (OpenAI Responses), `POST /v1/decisions` (typed classification/moderation/scoring, Jev Group), `POST /v1/images/generations`.
- Agent/tool endpoints (same key/balance, under `/v1/tools/*`): `POST /v1/tools/web/search` ($0.0006/call), `POST /v1/tools/web/contents` ($0.0002/page), `POST /v1/tools/web/research` ($0.001–$0.01), `* /v1/tools/twitter/*` (profiles/tweets/search/lists/trends/spaces), `POST /v1/tools/solana/rpc`, `POST /v1/tools/captcha/solve`, `POST /v1/tools/translator` (200 tokens/char), `* /v1/tools/voice/*` (STT/TTS), `GET /v1/balance`.
- Model catalog (from llms-full): 59 models advertised incl. `free/*` tier (e.g. `free/kimi-k3`, `free/gpt-6-luna`, `free/deepseek-v4.1-flash`, `free/glm-5.3-flash`, weights 2x-4x, 1M ctx) and paid models (GPT/Claude/Gemini/Grok/DeepSeek/GLM/Kimi/Muse/MiniMax/Mimo/Jev/Uncensored groups). Prices published per 1M tokens; free tier 15 RPM per account.
- Billing/risk model: USD wallet; model requests reserve max estimated cost before upstream; tools fixed per call/page. `GET /v1/balance` exposes balance/reservations/RPM.
- Extra product surfaces: APInex CLI, APInexGate open-source white-label reseller gateway (`https://github.com/Apinex-AI/APInexGate`), agent skills at `/skills/<name>/SKILL.md`.
- Integration shape: drop-in OpenAI SDK (`base_url=https://api.apinex.bond/v1`, model id from catalog). Also Claude Code / Codex / Responses compatible.

## 2) Requesty (requesty.ai)
- Evidence: `requesty.ai` 308 -> `https://www.requesty.ai/` (Vercel). `app.requesty.ai` 200 (Next.js/Vercel) CSP exposes `router.requesty.ai`, `api-v2.requesty.ai`, `router.eu.requesty.ai`, `router.us.requesty.ai`, `router.ap.requesty.ai`; auth via Clerk (`x-clerk-auth-status: signed-out` on probe).
- Public docs: `https://docs.requesty.ai/quickstart` (Mintlify). OpenAPI spec published: `https://docs.requesty.ai/api-reference/requesty_openapi.json` (468185 bytes, OpenAPI 3.0.3, "Requesty API 1.0.0", 54 paths).
- Servers (from OpenAPI): inference router `https://router.requesty.ai`; management API `https://api-v2.requesty.ai`. Regional routers also documented: `router.eu/us/ap.requesty.ai`.
- Inference endpoints (OpenAPI paths): `POST /v1/chat/completions`, `POST /v1/embeddings`, `POST /v1/decisions`, `POST /v1/systemone`, `POST /v1/images/generations`, `POST /v1/images/edits`, `POST /v1/videos`, `GET /v1/videos/{id}`, `GET /v1/videos/{id}/content`, `POST /v1/audio/speech`, `POST /v1/audio/transcriptions`, `POST /v1/messages` (Anthropic-compatible), `POST /v1/responses`.
- Model discovery: `GET /v1/models/all|models|chat|embedding|image|transcription|speech|video|decision|managed`.
- Management endpoints (`/v1/manage/...`): apikey CRUD/usage/limit/label/expiry/budget-unrestricted; group CRUD/budget/budget-per-user/label/member; org member list/delete; service-account/org endpoints (54 paths total in spec).
- Integration shape: OpenAI-compatible router (`https://router.requesty.ai/v1`), Anthropic messages at `/v1/messages`; management at `https://api-v2.requesty.ai/v1/manage`. API keys created at `app.requesty.ai/api-keys`.

## 3) FreeAPI (user said "freeapi.ai") — actual product: `freeapi.app` (open source)
- Evidence: `freeapi.ai` returns a 1599-byte placeholder shell (only CSS theme variables, no product/API content; Google Frontend/Express). `freeapi.app` 308 -> `https://freeapi.app/` (Vercel) is the real product.
- Identity (public): "FreeAPI.app" / API Hub by Hitesh Choudhary (`github.com/hiteshchoudhary/apihub`, ~9886 stars, JavaScript, homepage https://freeapi.app). Open-source, self-hostable (Docker/Node/MongoDB); local/dev oriented.
- Public API base shown on site: `https://api.freeapi.app/api/v1` (example: `/public/quotes/quote/random`). Also references an instacloud-edge compute URL in page source.
- Live probe: `https://api.freeapi.app/api/v1/healthcheck` and root did not connect from this device (curl exit 7) — public hosted endpoint may be down/blocked from here; repo is the authoritative API surface.
- Nature: learning/portfolio API hub (auth, todos, social-media-like resources etc. per project README) rather than an LLM gateway. Not the same as apinex/requesty.

## Relevance to Agent Deck / OmniRoute (actionable)
- Requesty & Apinex are OpenAI-compatible gateways (`/v1/chat/completions`, `/v1/models`, some Anthropic `/v1/messages`) — same shape OmniRoute already proxies; could be evaluated as providers only with explicit user keys/approval (no keys present).
- Apinex also exposes agent tools (web search/contents/research, twitter, solana rpc, captcha, translator, voice) behind one key — potential MCP/tool-source candidates, but requires account/key and trust review.
- FreeAPI.app is a self-hostable test API surface (good for integration/smoke tests), not an AI provider.

## Evidence artifacts (local)
- `/data/data/com.termux/files/usr/tmp/opencode/apinex_llms.txt` (llms-full)
- `/data/data/com.termux/files/usr/tmp/opencode/apinex_developers.md`, `apinex_auth.md`
- `/data/data/com.termux/files/usr/tmp/opencode/requesty_openapi.json` (OpenAPI 3.0.3)
- `/data/data/com.termux/files/usr/tmp/opencode/requesty_home.html`, `requesty_quickstart.html`
- `/data/data/com.termux/files/home/agent-deck/data/reverse-api-apinex-requesty-freeapi-20261225.md` (this report)
