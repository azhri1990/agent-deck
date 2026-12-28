# Targeted mining: AI providers / OmniRoute / freeapi.ai / apinex / requesty / mongodb / coderabbit / deepai (2026-12-25)

## OmniRoute (open-source AI gateway/provider router)
- Local status (this device): installed/running, health {"status":"ok"}, opencode v2.6.7 uses OmniRoute at http://127.0.0.1:20128.
- GitHub mined (query "omniroute ai gateway"): 47thtechcorner/RayCodes_OmniRoute-Explorer (86★), mrliumdfkk/OmniRoute-Android (14★), NFTHiKe/OmniRoute (12★), liudasheng/omniroute-rust (9★), 101xAnshu/OmniRoute (7★), mrmm/opencode-omniroute-plugin (5★), leandrogigi1210-ai/OmniRoute (5★).
- Also seen in provider mining: cheaper-inference/OmniRoute (96222★ listing in GitHub search snapshot) — verify before action.
- Actionable: keep OmniRoute as primary local gateway; evaluate omniroute-explorer/plugin/android forks for UI/Termux ideas.

## freeapi.ai / freeapi.app
- freeapi.ai: placeholder/domain-like result earlier (no real LLM gateway found).
- Real related project: freeapi.app = hiteshchoudhary/apihub (self-hostable test/demo API hub, not an LLM provider). Not a keyless LLM provider.

## Apinex (apinex.bond)
- Real provider: https://api.apinex.bond/v1 (OpenAI/Anthropic-compatible), key prefix sk-apx, 59 models incl. free/* (from prior mined report).
- No key tested/stored. Treat as candidate provider only; needs user-provided key to test.

## Requesty
- Inference: https://router.requesty.ai/v1 (+ eu/us/ap). Management: https://api-v2.requesty.ai. Public OpenAPI 3.0.3 (54 paths) previously saved.
- No key tested/stored. Candidate provider/gateway.

## MongoDB
- MongoDB MCP server (official): mongodb-js/mongodb-mcp-server (1176★) — MCP for MongoDB.
- Related MCP/DB ecosystem mined: googleapis/genai-toolbox (17361★), bytebase/dbhub (4191★), agentic-community/mcp-gateway-registry (1105★).
- Potential use: Agent Deck/OpenCode MCP integration for MongoDB-backed memory/state (needs user decision + credentials/instance).

## CodeRabbit
- Hosted MCP already configured in OpenCode (coderabbit). Local skills: coderabbit-review/autofix/config/secure in vault/skills.
- Mined repos: openqodex/openqodex (1688★), harlan-zw/pulld (7★), imtiyazakiwat/ownrabbit (1★, CodeRabbit-like concept), plus small review tools.
- Constraint: CodeRabbit CLI binary not Termux-friendly; use hosted MCP. No secrets printed.

## DeepAI
- Site: https://deepai.org (AI tools platform). Docs: https://deepai.org/docs. Pricing page exists (has free mentions).
- API base seen: https://api.deepai.org (endpoints: /api/text2img, /api/image-editor, /api/background-remover, /api/colorizer, /api/creative-upscale, /api/torch-srgan, /api/waifu2x, /video-api/text2video, /video-api/img2video, etc.).
- Not an OpenAI-chat-compatible LLM provider; it's media/AI utility API. Actionable only for image/video/tool features, not chat routing.

## Open-source AI provider/gateway candidates (actionable shortlist)
- cheaper-inference/OmniRoute (local gateway already used)
- QuantumNous/new-api (54197★), maximhq/bifrost (10666★), TykTechnologies/tyk (10916★), BerriAI/litellm ecosystem refs
- mozilla-ai/any-llm/otari (1146★ mined in gateway-py query), slive777/OpenAver (403★), labsai/EDDI (427★)
- krivera44/portkey-ai (241★), NeuralTrust/TrustGate (81★), sina2266/Gozar (130★), theguysudo/ENZO (127★)
- jcleng/opencode-free-provider (18★, OpenCode-relevant)
- mongodb-js/mongodb-mcp-server (1176★) for data/MCP plane.

## Risks / blockers
- No API keys/credentials provided for Apinex/Requesty/DeepAI/MongoDB; do not store or guess secrets.
- Some GitHub star counts can be noisy snapshots; verify before install.
- Headroom-ai remains uninstalled on Termux (rust OOM) — skipped.

## NPM packages mined (2026-12-25)
- omniroute: omniroute, @riskihajar/opencode-omniroute-auth, opencode-omniroute-auth, @omniroute/opencode-plugin, @omniroute/opencode-plugin-v2
- requesty: @requesty/ai-sdk, requesty-cli, @christiangalsterer/opencode-requesty-plugin, pi-requesty-discover
- deepai: deepai (npm), magpie-deepaicode, dsh-deepai-connector
- apinex: apinex-cli, pi-apinex-provider

## Local OpenCode provider refs (no secrets)
- mcp.servers.coderabbit.url = https://mcp.coderabbit.ai/
- provider.omniroute.name = OmniRoute
- models: pln/openai-fast (Pollinations GPT-6 Luna keyless), g4f-pollinations/openai-fast, g4f-pollinations/openai (Paris tool-call verified)
- No apinex/requesty/deepai/mongodb keys found in config.

## GitHub mined (this pass)
- apinex: Apinex-AI/APInexGate (60★), Apinex-AI/APInex-CLI (48★)
- freeapi llm: modesthub/dsh-sensenova-freeapi (4★), meta4m/freeapi (0★), qianai05233/dsh-freeapi-panel (0★)

## More provider/gateway mining (2026-12-25 pass 2)
- OpenRouter alternatives (open source/self-hosted): swarmclawai/swarmclaw (733★), aspasskiy/GoGogot (231★), gymcoach-app/gymcoach (215★), hmody1m/covo (28★).
- Free LLM API aggregators: MrFadiAi/free-llm-gateway (215★), Rescenix/Yosuri (89★), apimartin42neu/api-aggregator-free-tier (58★), alienz-dev/llm-router (11★), 320exh/freeai.today (4★).
- Pollinations/puter searches returned mostly noisy/irrelevant repos (low signal); local config already uses Pollinations keyless route (pln/openai-fast) and g4f-pollinations.
- DeepAI: media/utility API (text2img/image-editor/background-remover/colorizer/upscale/waifu2x/video); not OpenAI-chat-compatible; no key tested.
- MongoDB: official mongodb-js/mongodb-mcp-server (1176★) is actionable MCP candidate if user wants DB-backed memory; requires user-provided MongoDB URI/credentials.
