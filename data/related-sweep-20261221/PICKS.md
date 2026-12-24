# Curated picks: add-ons and replacements for this stack (2026-12-21)

Shortlist drawn from the multi-channel sweep (`registry.json`, `ADDONS.md`) and
the web findings (`web-findings.md`, `REPORT.md`). Stars as of the sweep.

## Packaging (PWA -> APK)
- **Already in this repo:** `android/` WebView shell - configurable server URL,
  uploads, downloads, `DeckNative` save bridge. Keep it for sideloading.
- **If Play Store distribution is wanted:** Bubblewrap / PWABuilder (Trusted Web
  Activity) - [GoogleChromeLabs/bubblewrap](https://github.com/GoogleChromeLabs/bubblewrap),
  [PWABuilder](https://www.pwabuilder.com/). TWA is the standard replacement for
  a hand-written WebView shell.
- WebView alternative: [trycua/pwa2apk](https://github.com/trycua/pwa2apk) (no TWA banner).
- Other wrappers: Capacitor (`@capgo/capacitor-webview-*` add-ons exist on npm), Cordova.

## OpenCode add-ons
- [awesome-opencode/awesome-opencode](https://github.com/awesome-opencode/awesome-opencode) (11.4k) - curated plugins/themes/agents.
- [awesome-market/awesome-opencode-plugins](https://github.com/awesome-market/awesome-opencode-plugins) - searchable radar.
- [mksglu/context-mode](https://github.com/mksglu/context-mode) (43.6k) - already in use here.
- npm: `@ai-sdk/harness-opencode`, `@2digits/opencode-plugin`, `opencode-mem`, `@workit-dev/opencode`.

## LLM gateway / router (OmniRoute alternatives)
- [BerriAI/litellm](https://github.com/BerriAI/litellm) - Python proxy, the usual comparison.
- [OpenRouter](https://openrouter.ai/) - hosted.
- [Portkey-AI/gateway](https://github.com/Portkey-AI/gateway), [maximhq/bifrost](https://github.com/maximhq/bifrost),
  [QuantumNous/new-api](https://github.com/QuantumNous/new-api), agentgateway.

## Self-heal / watchdog
- [superloglabs/superlog](https://github.com/superloglabs/superlog) (1.5k) - AI observability that self-heals.
- [aqstack/sentinel](https://github.com/aqstack/sentinel) - self-healing edge agent.
- [opencrabs/opencrabs](https://github.com/opencrabs/opencrabs) (1.1k), [usehelix/helix](https://github.com/usehelix/helix) (816),
  [distil-labs/distil-self-healing-agent](https://github.com/distil-labs/distil-self-healing-agent).
- [gavdalf/openclaw-watchdog](https://github.com/gavdalf/openclaw-watchdog) - OpenClaw-specific watchdog.

## Agent dashboards / control planes
- [deghosal-2026/hiveplane](https://github.com/deghosal-2026/hiveplane), [preloop/preloop](https://github.com/preloop/preloop),
  [boundflow/boundflow](https://github.com/boundflow/boundflow), [comet-ml/opik](https://github.com/comet-ml/opik).

## Companion orb / JARVIS UI
- [TheStack-ai/jarvis-orb](https://github.com/TheStack-ai/jarvis-orb) - orb + MCP server.
- [jincocodev/openclaw-jarvis-ui](https://github.com/jincocodev/openclaw-jarvis-ui) - Three.js orb HUD.
- [MOVI85/flightdeck](https://github.com/MOVI85/flightdeck) - voice ops deck + reactor HUD.
- [alimaandev/Friday](https://github.com/alimaandev/Friday), [open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis),
  [moeru-ai/airi](https://github.com/moeru-ai/airi), [csells/awesome-jarvis](https://github.com/csells/awesome-jarvis).

## MCP
- [IBM/mcp-context-forge](https://github.com/IBM/mcp-context-forge) (5.0k) - gateway/registry.
- [casdoor/casdoor](https://github.com/casdoor/casdoor) (15.1k) - agent IAM.
- [archestra-ai/archestra](https://github.com/archestra-ai/archestra), [oomol-lab/open-connector](https://github.com/oomol-lab/open-connector).

## Termux add-ons
- [niyazmft/droid-ai-toolkit](https://github.com/niyazmft/droid-ai-toolkit) - OpenClaw, Pi, n8n, Ollama, Hermes natively.
- [hongdp/termux-agent-kit](https://github.com/hongdp/termux-agent-kit) - coding agents operating the phone over local adb.
- [LucasCoraca/agentic-termux](https://github.com/LucasCoraca/agentic-termux) - Termux:API agent.
- [mithun50/openclaw-termux](https://github.com/mithun50/openclaw-termux), [antigem/antigem](https://github.com/antigem/antigem),
  [Anon4You/Termux-Ai](https://github.com/Anon4You/Termux-Ai).

## App stores
- F-Droid, Aurora Store, Accrescent, Obtainium, Zapstore, Aptoide.
- Play Store agent dashboards: Agent Works, Agent Watch, AgentBoard, Agentlens AI, OpenClaw, Delta Agents.

## Upstar momentum (week of 2026-12-21, data 13:57Z)
- `mcp`: 384 repos ranked; #1 DeskDive 4,796 (+4,795/7d); #2 shift 1,391; #3 AgentPhone skills 964.
- `coding-agents`: 410 ranked; #1 dsh-Go 68,329 (+14,755/7d); #2 101-percent-of-astra 1,473; #3 shift 1,391.
- `ai-agents`: 588 ranked; #1 freefall 37,745 (+1,859/24h).
- `self-hosted`: 565 ranked; #1 tailremote 12,754 (+467/24h).
