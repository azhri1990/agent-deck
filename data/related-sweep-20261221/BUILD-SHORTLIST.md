# Build shortlist - what to mine/adopt for Agent Deck (2026-12-22)

Mined from the multi-channel sweep: **1,236 git repos, 317 MCP servers, 626 npm
packages, 364 apps, 283 HF models, 88 Spaces, 166 papers, 83 datasets**
(`registry.json`; raw channel cache in `raw/`).

Channels covered: GitHub, GitLab, GitHub topics, Hacker News, F-Droid,
IzzyOnDroid, Product Hunt, MCP registry, npm, Hugging Face (models, Spaces,
datasets), arXiv, Lemmy, Bluesky, Mastodon, Reddit (Arctic Shift). Codeberg has
been rate-limited (HTTP 429) on every retry.

## Companion memory & learning
| Pick | Stars | Use for |
| --- | --- | --- |
| [DeusData/codebase-memory-mcp](https://github.com/DeusData/codebase-memory-mcp) | 50k | Local code-intelligence memory over MCP - pattern for indexing the workspace. |
| [usememos/memos](https://github.com/usememos/memos) | 65k | Lightweight self-hosted notes - UX reference for the companion's memory panel. |
| MCP `ai.brainmemory/brain`, `ai.alexein/memory`, `ai.chipp/chipp-memory` | - | Drop-in persistent agent memory servers. |
| Papers: *AICompanionBench*, *AI Companions Reduce Loneliness* | - | Safety/evaluation framing for companion behavior. |

## Self-heal & resilience
| Pick | Stars | Use for |
| --- | --- | --- |
| [alibaba/Sentinel](https://github.com/alibaba/Sentinel) | 23k | Flow control / circuit breaking concepts for the health score. |
| [App-vNext/Polly](https://github.com/App-vNext/Polly) | 14k | Retry/backoff/circuit-breaker policy model to mirror in Python. |
| [sony/gobreaker](https://github.com/sony/gobreaker), [connor4312/cockatiel](https://github.com/connor4312/cockatiel), [nodeshift/opossum](https://github.com/nodeshift/opossum) | 1.7-3.7k | Minimal breaker implementations worth copying. |
| MCP `CSOAI-ORG/self-healing-infrastructure-mcp`, `cron-self-heal` | - | Existing self-heal MCP servers to compare probes/remedies. |

## Orb, voice & UI
| Pick | Stars | Use for |
| --- | --- | --- |
| [ggml-org/whisper.cpp](https://github.com/ggml-org/whisper.cpp) | 56k | On-device speech-to-text for the mic button. |
| [coqui-ai/TTS](https://github.com/coqui-ai/TTS) | 46k | Local text-to-speech for the companion voice. |
| [OpenBMB/VoxCPM](https://github.com/OpenBMB/VoxCPM) | 44k | Modern multilingual TTS alternative. |
| [pmndrs/react-three-fiber](https://github.com/pmndrs/react-three-fiber) | 34k | Orb/3D patterns (we stay vanilla, but shader ideas transfer). |
| [TheStack-ai/jarvis-orb](https://github.com/TheStack-ai/jarvis-orb), [cyber1443/jarvis-ai-orb-web-animation](https://github.com/cyber1443/jarvis-ai-orb-web-animation) | - | Direct orb references (mood states, MCP). |
| MCP `ae.easyvoice/tts` | - | Hosted TTS server. |

## Local LLM serving & routing
| Pick | Stars | Use for |
| --- | --- | --- |
| [ollama/ollama](https://github.com/ollama/ollama) | 191k | Already the local backend. |
| [open-webui/open-webui](https://github.com/open-webui/open-webui) | 162k | UI feature reference (model picker, chats, RAG). |
| [BerriAI/litellm](https://github.com/BerriAI/litellm) | 65k | Closest comparison to OmniRoute; fallback/router semantics. |
| [lidge-jun/opencodex](https://github.com/lidge-jun/opencodex) | 19k | Universal provider proxy for Codex/Claude - same niche as OmniRoute wiring. |
| HF `adaptive-classifier/llm-router`, `CobuildX-AI/cbx-llm-router-17M` | - | Tiny router classifiers worth benchmarking. |
| Paper: *Dynamic LLM Routers are Often Misguided* | - | Known failure modes of router heuristics. |

## Offline PWA & APK shell
| Pick | Stars | Use for |
| --- | --- | --- |
| [tauri-apps/tauri](https://github.com/tauri-apps/tauri) | 114k | Alternative native shell if the WebView shell outgrows its needs. |
| [ionic-team/capacitor](https://github.com/ionic-team/capacitor) | 17k | Plugin-rich WebView wrapper (uploads/downloads/notifications). |
| [vite-pwa/vite-plugin-pwa](https://github.com/vite-pwa/vite-plugin-pwa), [shadowwalker/next-pwa](https://github.com/shadowwalker/next-pwa) | 4k | Workbox patterns for the service worker. |
| [GoogleChromeLabs/bubblewrap](https://github.com/GoogleChromeLabs/bubblewrap) | - | TWA path if Play Store distribution is wanted. |
| This repo's `android/` | - | Current WebView shell: server URL menu, uploads, downloads, DeckNative. |

## Termux & Android integration
| Pick | Stars | Use for |
| --- | --- | --- |
| [termux/termux-app](https://github.com/termux/termux-app) | 68k | The host environment. |
| [termux/termux-api](https://github.com/termux/termux-api) | 5k | Battery, sensors, notifications, clipboard from the deck. |
| [termux/termux-x11](https://github.com/termux/termux-x11) | 5k | GUI apps when needed. |
| [niyazmft/droid-ai-toolkit](https://github.com/niyazmft/droid-ai-toolkit), [hongdp/termux-agent-kit](https://github.com/hongdp/termux-agent-kit), [LucasCoraca/agentic-termux](https://github.com/LucasCoraca/agentic-termux) | - | Existing Termux AI harnesses to compare. |

## Agent skills & OpenCode add-ons
| Pick | Stars | Use for |
| --- | --- | --- |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | 326k | Agent harness optimization (skills, memory, security). |
| [anomalyco/opencode](https://github.com/anomalyco/opencode) | 235k | The host agent. |
| [anthropics/skills](https://github.com/anthropics/skills) | 211k | Official skill patterns. |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | 126k | Production-grade engineering skills. |
| [mksglu/context-mode](https://github.com/mksglu/context-mode) | 44k | Already installed here. |
| [awesome-opencode/awesome-opencode](https://github.com/awesome-opencode/awesome-opencode) | 11k | Plugin index. |

## MCP infrastructure & capability servers
| Pick | Stars | Use for |
| --- | --- | --- |
| [casdoor/casdoor](https://github.com/casdoor/casdoor) | 15k | Agent-first IAM for MCP/LLM. |
| [IBM/mcp-context-forge](https://github.com/IBM/mcp-context-forge) | 5k | MCP gateway + registry. |
| [archestra-ai/archestra](https://github.com/archestra-ai/archestra) | 4.5k | MCP registry, gateway, orchestrator. |
| Registry capability hits | - | sqlite, shell, fetch, sequential-thinking, voice, image, screenshot, git, time, notifications, backup, memory (317 servers stored). |

## Momentum (Upstar, week of 2026-12-21)
- `local-llm` (130 ranked): magnitude 23.8k (+4k/7d), Atomic-Chat 4.2k.
- `llm-serving` (174): dubias 6.2k, magnitude.
- `agent-skills` (665): cinetic 8.5k, popost 8k, opentv, blender-anything.
- `security` (341): Decepticon 21.6k (+7.8k/7d), OpenHack 3.8k.
- `editors` (51): rscode 14.4k (+6.2k/7d).
- `mcp` (384): DeskDive 4.8k.
- `coding-agents` (410): dsh-Go 68.6k (+14.7k/7d).

## Round 9 additions (topic expansion)
| Pick | Stars | Use for |
| --- | --- | --- |
| [n8n-io/n8n](https://github.com/n8n-io/n8n), [Significant-Gravitas/AutoGPT](https://github.com/Significant-Gravitas/AutoGPT) | 100k+ | MCP-client/workflow patterns for deck automations. |
| [lobehub/lobehub](https://github.com/lobehub/lobehub), [leon-ai/leon](https://github.com/leon-ai/leon) | 60k / 15k | Personal-assistant UX and skill architecture. |
| [Mintplex-Labs/anything-llm](https://github.com/Mintplex-Labs/anything-llm), [ItzCrazyKns/Vane](https://github.com/ItzCrazyKns/Vane) | 50k+ | Self-hosted AI workspaces; RAG and file handling. |
| [megadose/holehe](https://github.com/megadose/holehe), [kaifcodec/user-scanner](https://github.com/kaifcodec/user-scanner) | 8k+ | Account-existence OSINT for the security view. |
| [bettercap/bettercap](https://github.com/bettercap/bettercap) | 15k | WiFi/network recon reference. |
| [usestrix/strix](https://github.com/usestrix/strix), [Hack-with-Github/Awesome-Hacking](https://github.com/Hack-with-Github/Awesome-Hacking) | 20k / 15k | Security-testing agents and the canonical hacking index. |
| [microsoft/autogen](https://github.com/microsoft/autogen), [HKUDS/nanobot](https://github.com/HKUDS/nanobot), [bytedance/deer-flow](https://github.com/bytedance/deer-flow) | 40k+ | Multi-agent/agent-framework architecture references. |
| [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent), [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach) | - | Agent harness and the multi-platform reader skill used here. |
| [plateaukao/einkbro](https://github.com/plateaukao/einkbro) | 1k+ | Lightweight WebView browser patterns. |
| [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute) | - | The gateway this build runs (appeared in the llm-gateway topic). |

## Round 10 additions (depth topics)
| Pick | Stars | Use for |
| --- | --- | --- |
| [browser-use/browser-use](https://github.com/browser-use/browser-use) | 40k+ | Computer-use agent patterns for the deck's browser view. |
| [mobile-next/mobile-mcp](https://github.com/mobile-next/mobile-mcp), [droidrun/mobilerun](https://github.com/droidrun/mobilerun) | 3k+ | Android automation over MCP (tap/read UI). |
| [mozilla-ai/llamafile](https://github.com/mozilla-ai/llamafile), [AlexsJones/llmfit](https://github.com/AlexsJones/llmfit) | 20k+ | Single-file local inference and model/hardware fit. |
| [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify) | - | Knowledge-graph/RAG pipeline over a codebase. |
| [meilisearch/meilisearch](https://github.com/meilisearch/meilisearch) | 50k+ | Fast full-text search if the workspace index outgrows SQLite FTS. |
| [supabase/supabase](https://github.com/supabase/supabase) | 80k+ | pgvector/embeddings reference. |
| [langgenius/dify](https://github.com/langgenius/dify), [Significant-Gravitas/AutoGPT](https://github.com/Significant-Gravitas/AutoGPT) | 100k+ | Agent workflow canon. |
| [jundot/omlx](https://github.com/jundot/omlx), [Michael-A-Kuykendall/shimmy](https://github.com/Michael-A-Kuykendall/shimmy) | - | Local inference servers (OpenAI-compatible). |
| [f/prompts.chat](https://github.com/f/prompts.chat), [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) | 100k+ / 1k+ | Prompt library and the "laziest working solution" skill. |

## Round 11 additions (devtools / security / privacy)
| Pick | Stars | Use for |
| --- | --- | --- |
| [ChromeDevTools/chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp) | - | Browser DevTools as MCP — lets the deck inspect its own WebView. |
| [voideditor/void](https://github.com/voideditor/void) | - | Local-first editor with AI; UI/reference for a code pane in deck. |
| [wezterm/wezterm](https://github.com/wezterm/wezterm) | 22k+ | Terminal emulator reference; termux-style local terminal in deck. |
| [smicallef/spiderfoot](https://github.com/smicallef/spiderfoot) | 10k+ | OSINT automation engine — feeds the deck's security/OSINT tab. |
| [cugu/awesome-forensics](https://github.com/cugu/awesome-forensics), [Hack-with-Github/Awesome-Hacking](https://github.com/Hack-with-Github/Awesome-Hacking) | - | Canonical indexes for the forensics/hacking view. |
| [NationalSecurityAgency/ghidra](https://github.com/NationalSecurityAgency/ghidra) | 38k+ | Reverse-engineering reference for the reverse-engineering tab. |
| [ente/ente](https://github.com/ente/ente), [Zackriya-Solutions/meetily](https://github.com/Zackriya-Solutions/meetily) | 10k+ | Privacy-first sync/notes patterns for on-device data. |
| [n8n-io/n8n](https://github.com/n8n-io/n8n), [Significant-Gravitas/AutoGPT](https://github.com/Significant-Gravitas/AutoGPT) | 100k+ | Workflow automation canon for the companion automations. |
| [cactus-compute/cactus](https://github.com/cactus-compute/cactus), [Edge0-AI/Edge0](https://github.com/Edge0-AI/Edge0) | - | On-device AI inference patterns (local LLM on device). |

## Round 12 additions (homelab / remote / web-terminal / PWA / local-AI)
| Pick | Stars | Use for |
| --- | --- | --- |
| [tsl0922/ttyd](https://github.com/tsl0922/ttyd) | 7k+ | Web terminal over websocket — reference for deck terminal/PTY streaming. |
| [butlerx/wetty](https://github.com/butlerx/wetty) / [huashengdun/webssh](https://github.com/huashengdun/webssh) | - | Web SSH terminals — UX patterns for remote tab. |
| [lollipopkit/ServerBox](https://github.com/lollipopkit/serverbox) | 6k+ | Mobile server/SSH monitor app — direct competitor/reference for agent-deck mobile UX. |
| [Justson/AgentWeb](https://github.com/Justson/AgentWeb) / [delight-im/Android-AdvancedWebView](https://github.com/delight-im/Android-AdvancedWebView) | 9k+/5k+ | Android WebView wrappers — hardening patterns for the APK shell. |
| [open-webui/open-webui](https://github.com/open-webui/open-webui) | 100k+ | Local LLM control plane — feature/reference benchmark (chat, models, tools). |
| [ollama/ollama](https://github.com/ollama/ollama) | 100k+ | Local model runtime integration target. |
| [ggml-org/whisper.cpp](https://github.com/ggml-org/whisper.cpp) | 40k+ | On-device STT for voice companion. |
| [Picovoice/porcupine](https://github.com/Picovoice/porcupine) | 4k+ | Wake-word for hands-free companion. |
| [chromeos/pwa-play-billing](https://github.com/chromeos/pwa-play-billing) / TWA tooling | - | PWA→Android distribution patterns (complements existing WebView APK). |
| [files-community/Files](https://github.com/files-community/Files) / [sxyazi/yazi](https://github.com/sxyazi/yazi) | 35k+/25k+ | File manager UX references for Files tab. |

## Round 13 additions (observability / MCP / termux / offline / RAG / voice UI)
| Pick | Stars | Use for |
| --- | --- | --- |
| [louislam/uptime-kuma](https://github.com/louislam/uptime-kuma) | 70k+ | Self-hosted status/uptime patterns — fits self-heal/health dashboard. |
| [netdata/netdata](https://github.com/netdata/netdata) | 75k+ | Real-time monitoring reference for device/gateway health. |
| [termux/termux-app](https://github.com/termux/termux-app) | 40k+ | Termux ecosystem anchor; Android terminal constraints/patterns. |
| [mswjs/msw](https://github.com/mswjs/msw) / [GoogleChrome/workbox](https://github.com/GoogleChrome/workbox) | 17k+/12k+ | Service worker/offline patterns for PWA resilience. |
| [localForage/localForage](https://github.com/localForage/localForage) | 25k+ | Offline storage for chat/outbox/settings. |
| [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify) | - | Local knowledge graph for companion memory/RAG. |
| [KnowifyLab/Understand-Anything](https://github.com/KnowifyLab/Understand-Anything) | - | Knowledge-base UI patterns. |
| [Picovoice/rhino](https://github.com/Picovoice/rhino) / voice-ui picks | 1k+ | On-device voice intent UI for companion. |
| [djunekz/termux-app-store](https://github.com/djunekz/termux-app-store) / android-terminal picks | - | Termux/Android terminal UX references. |

## Round 14 additions (sync/backup/dashboard/notes/file-sharing)
| Pick | Stars | Use for |
| --- | --- | --- |
| [rclone/rclone](https://github.com/rclone/rclone) | 50k+ | Sync/backup backend patterns (cloud/local) for workspace backups. |
| [restic/restic](https://github.com/restic/restic) | 30k+ | Encrypted backup model for deck data. |
| [gethomepage/homepage](https://github.com/gethomepage/homepage) / [glanceapp/glance](https://github.com/glanceapp/glance) | 25k+/30k+ | Self-hosted dashboard UX references (widgets, status). |
| [localsend/localsend](https://github.com/localsend/localsend) / [9001/copyparty](https://github.com/9001/copyparty) | 60k+/30k+ | Local file sharing patterns (pairs with Files tab). |
| [karakeep-app/karakeep](https://github.com/karakeep-app/karakeep) / [linkwarden/linkwarden](https://github.com/linkwarden/linkwarden) | 18k+/15k+ | Bookmark/knowledge capture for companion memory. |
| [foambubble/foam](https://github.com/foambubble/foam) / notes-app picks | 16k+ | Markdown notes/knowledge-base patterns. |
| [p0deje/Maccy](https://github.com/p0deje/Maccy) / [hluk/CopyQ](https://github.com/hluk/CopyQ) | 15k+/10k+ | Clipboard manager UX ideas. |

## Round 15 additions (app shells / bots / tunnels / LLM UI)
| Pick | Stars | Use for |
| --- | --- | --- |
| [fatedier/frp](https://github.com/fatedier/frp) / [anderspitman/awesome-tunneling](https://github.com/anderspitman/awesome-tunneling) | 90k+/19k+ | Tunnel/remote-access options for reaching deck outside LAN. |
| [ionic-team/capacitor](https://github.com/ionic-team/capacitor) / [tauri-apps/tauri](https://github.com/tauri-apps/tauri) | 13k+/90k+ | Alternative app shells (if moving beyond WebView). |
| [songquanpeng/one-api](https://github.com/songquanpeng/one-api) / [Kong/kong](https://github.com/Kong/kong) | 25k+/41k+ | LLM/API gateway patterns (complements OmniRoute). |
| [open-webui/open-webui](https://github.com/open-webui/open-webui) / [LibreChat-AI/LibreChat](https://github.com/LibreChat-AI/LibreChat) | 100k+/30k+ | AI chat UI reference for deck chat UX. |
| [jaywcjlove/linux-command](https://github.com/jaywcjlove/linux-command) | 35k+ | Command reference for terminal/agent helpers. |
| [telegram-bot](https://github.com/python-telegram-bot/python-telegram-bot) / discord bot ecosystems | 27k+ | Remote control channel ideas (bot -> deck). |

## Round 16 additions (storage / sync / auth / scheduler / search)
| Pick | Stars | Use for |
| --- | --- | --- |
| [localForage/localForage](https://github.com/localForage/localForage) / sqlite-wasm | 25k+ | Offline-first local storage for PWA (drafts/outbox/settings). |
| [yjs/yjs](https://github.com/yjs/yjs) / [automerge/automerge](https://github.com/automerge/automerge) | 18k+/20k+ | CRDT sync for multi-device deck state. |
| [better-auth/better-auth](https://github.com/better-auth/better-auth) / [authelia/authelia](https://github.com/authelia/authelia) | 15k+/24k+ | Auth patterns (if remote access is exposed). |
| [meilisearch/meilisearch](https://github.com/meilisearch/meilisearch) / [lucaong/minisearch](https://github.com/lucaong/minisearch) | 50k+/5k+ | Local/full-text search for history/docs/skills. |
| [xuxueli/xxl-job](https://github.com/xuxueli/xxl-job) / [OptimalBits/bull](https://github.com/OptimalBits/bull) | 28k+/16k+ | Job scheduler patterns for automations/health checks. |
| [thedotmack/claude-mem](https://github.com/thedotmack/claude-mem) | - | Memory/persistence pattern for companion. |

## Gaps
- Codeberg: HTTP 429 on every attempt (rate limited, not blocked).
- Accrescent: `/apps` 404; PyPI search is client-rendered.
