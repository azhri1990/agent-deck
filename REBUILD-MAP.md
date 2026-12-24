# Agent Deck Rebuild Map (merged from this chat)

Generated: 2026-12-22 (Termux/Android)
Scope: combine/mine/wire findings from Agent Deck + Termux OpenCode + mined social links.

## 1) Current live state (evidence)
- Agent Deck: `v0.4.0` (Python 3.14.10), health ok on `127.0.0.1:8099` (also seen on 8098 earlier).
- API: 68 routes (chat/models/usage/fs/remote/pty/companion/selfheal/backup/restore/oc passthrough/queue/history/logs/metrics/audit/docs/skills/settings).
- DB (`data/deck.db`): messages=42, queue=3, companion_prefs=59, companion_events=327, audit=818.
- Android shell: `deck.agent.app` v0.3.0 (300), minSdk 24 target 35, WebView -> configurable server URL (default 127.0.0.1:8099).
- MCP: `agent-deck-mcp` stdio server exposes 13 `deck_*` tools; OpenCode config registers it as local MCP.
- Termux OpenCode: v2.6.3 (bd-loser apt bionic), provider `omniroute` 648 models, 20 MCP servers (2 disabled), plugins (background-agents/graphify/termux-notify/opencode-pty-v2/execsa), zenox/execsa configured.

## 2) System wiring (what connects to what)
- OpenCode -> OmniRoute: provider base `127.0.0.1:20130/v1`, MCP `127.0.0.1:20128/api/mcp/stream`, plugin `omniroute-live`.
- OpenCode -> Agent Deck: MCP server `python3 ~/agent-deck/mcp_server.py` (deck_health/models/chat/fs/pty/remote/oc_get).
- Agent Deck -> OmniRoute: `OMNI_BASE=http://127.0.0.1:20128` (`/v1/models`, `/v1/chat/completions`), read-only usage DB `~/.omniroute/storage.sqlite`.
- Agent Deck -> Ollama: `http://127.0.0.1:11434` fallback.
- Agent Deck -> OpenCode local API: `/api/oc/*` proxy using `~/.local/state/opencode/service-stable.json` (password redacted).
- Agent Deck UI -> API: PWA/WebView; SW network-first for pages, API never cached.
- Companion -> memory: learns from chat/events into `companion_prefs/events`; gives route hints/advice/briefing.
- Self-heal -> reliability: probes (omniroute/ollama/db/workspace/disk/network/mobile_resilience/docs), safe remedies, error ledger, bundle self-update.

## 3) Reliability model (keep this)
- Chat fallback: route-specific provider -> OmniRoute -> keyless family fallback (cfp/aho/aihorde/pln/g4f, circuit breaker) -> Ollama -> queued.
- Circuit breaker: 3 failures opens 30s cooldown per provider family.
- Queue: pending stored in DB; flush retries and saves assistant message on success.
- PTY: fork+exec local/ssh/mosh; buffer base/offset; idle reaper 1800s; 60s reaper loop.
- Self-heal: 300s auto loop; mobile reconnect retry/backoff case; safe remedies only.
- Update: local `agent-deck-x.y.z.tar.gz` in workspace; strict validation; backup overwritten files; restart via re-exec.

## 4) Security/guardrails (keep this)
- FS sandbox `safe_under(WORKSPACE)`; MAX_FILE 200k; MAX_BODY 1M.
- Auth token constant-time (`X-Deck-Token` or `?token=`), open only when unset.
- Tool risk policy: low allow (list/read/search), medium ask (write/pty_start), high ask (remote_exec); every action audited.
- Remote exec validates host/port/key/command length; ssh BatchMode.
- Self-update validates bundle name/version/member paths/types; restore does quick_check + safety backup.
- Never print secrets/tokens/.env/credential values.

## 5) Gaps / drift to fix (rebuild targets)
- [x] Version sync: Android manifest/server/selfheal/sw/api_routes now aligned (verified through v0.4.97/497).
- [x] `data/settings.json` missing (defaults only); server auto-bootstraps defaults on load (verified).
- [x] `mobile_resilience` probe reports wifi unknown/ifaces none on Termux — probe now treats hidden Termux uplink as non-fatal when gateway reachable (verified).
- [x] MCP config duplication: context-mode appeared as mcp.servers + plugin. Removed the legacy `mcp.servers["context-mode"]` entry (plugin is the official OpenCode install) on 2026-12-23; config validated, ctx_doctor D3/D4 still PASS. Backup: ~/.config/opencode/opencode.json.bak-20261223-035738 (restore + restart OpenCode if ctx_* tools vanish after restart).
- [x] Dirty worktree/runtime data churn (db/log/pycache/backups) — separated runtime state from source: `.gitignore` added and 30 tracked runtime files (pycache, android/build outputs, deck.db, deck.log, workspace backups) untracked via `git rm --cached` + commit 5b25b93 (2026-12-23); files remain on disk.
- [x] Sweep round 17 merged/doc'd (2026-12-23 rerun via data/related-sweep-20261221/round17.py; +50 repos, +247 stories, +39 apps, +16 social, +48 packages, 0 errors; see ROUND17.md).
- [x] Auto-heal visibility: `/api/health` exposes `auto_heal` + `/api/selfheal/last`; Android shell now surfaces last auto-heal timestamp in status and adds self-heal last-run links/actions (v0.4.97).
- [x] Android cleartext: intentionally enabled (base-config) for arbitrary user-configured localhost/LAN servers; documented 2026-12-23 in network_security_config.xml + REBUILD-MAP (cannot be scoped to a domain allowlist by design; hardcoded remote endpoints stay HTTPS).

## 6) ECC / agent-system pattern mapping (from mined links)
Source signals:
- repopicks reel (end): "Meet ECC: the operating system for Claude Code, Codex, Cursor & beyond..." (plans before building, verifies with tests, remembers what matters; 72 agents, 329 skills, memory, hooks, security scanning).
- rahuliyer.ai reel: specialized agents, reusable skills, persistent memory ("ECC").
- meow.codes: reduce copy/paste context friction into LLMs.
- gitfordesign: Coolify self-hosting/deploy workflow control plane.
- githubrepo.cloud: DNS/privacy blocklists.
- aiforsavages: GPU/perf claim (needs verification).
- pushpendra.tech: tool discovery list (needs verification).
- V3Code (v3code.dev, mined 2026-12-23): free Cursor alternative on VS Code OSS + Void; 40+ agents via ACP; memory + semantic index exposed over MCP; voice agent; BYOK; no telemetry.
- V3 Code (T3 Code fork, mined 2026-12-23): mesh multi-device over a user-run server node; two deployment shapes from one codebase (SQLite single-device vs Postgres server-node); device-approval bootstrap (first device auto-approves, later ones need an approved device); stable MCP stdio->HTTP bridge over a live endpoint registry with workspace matching. Full report: data/mined-v3code-20261223.md.
- AI gateways (mined 2026-12-23): OmniRoute (local backbone, v3.8.55), APInex (free-tier gateway, wired), FreeAPIAI (keyless, spam-flagged, not wired), Requesty (enterprise routing/governance/observability, wired). Category checklist: one OpenAI-compatible endpoint, routing policies, spend limits, observability, caching, BYOK, governance, MCP gateway. Full report: data/mined-ai-gateways-20261223.md.
- Editors + terminals (mined 2026-12-23): universal architecture is xterm.js frontend + PTY backend (node-pty/pty.fork/VTE) over WS/SSE; Android stack: Termux family, Acode, Xed; npm: @xterm/*, node-pty incl. android-arm64 bionic forks, web-terminal servers (dinotty/ovis/termbeam). Full report: data/mined-editors-terminals-20261223.md.
- AI assistants (mined 2026-12-23): architectures are voice pipeline (wake word->VAD->STT->LLM->TTS: Mycroft, Dicio offline Android, pipecat, Open-LLM-VTuber), companion persona (avatar+memory+emotion: airi 52k, Duix-Mobile Android digital human), in-app copilot (CopilotKit 39k), skill-based assistant (leon, Home Assistant), claw-style self-improving agents (zeroclaw/nanoclaw). Full report: data/mined-ai-assistants-20261223.md.
- AI agents (mined 2026-12-23): architectures are the agent loop (plan/tool/observe + harness), MCP as the tool boundary, sandboxed runtimes (OpenHands/pentagi), multi-agent topologies (MetaGPT/deer-flow/ruflo), memory-centric agents (letta), domain agents (TradingAgents/career-ops). Already on this device: hermes-agent, Agent-Reach, ECC cherrypicks, Ponytail, learn-claude-code. Full report: data/mined-ai-agents-20261223.md.
- Consolidated chat mining (2026-12-23): 91 named entities from this chat checked against the registry; 83 already mined, 8 gaps resolved/corrected. Index: data/mined-chat-consolidated-20261223.md.
- AI providers/gateways (mined 2026-12-23): OmniRoute upstream is cheaper-inference/OmniRoute (95.7k); litellm (65.5k) is the reference OSS proxy; new-api (54k), Kong (44.5k), Bifrost (10.6k), Portkey (13.5k), langfuse (38.9k) tracing; free-LLM awesome lists (7k/3.4k/1.7k/1.4k) map the keyless provider ecosystem. Full report: data/mined-ai-providers-20261223.md.
- Broad build sweep (mined 2026-12-23): MCP (official @modelcontextprotocol SDKs; graphify 164k and awesome-mcp-servers 99.5k already on this device), WebView shells (tauri 114k, Pake 64.7k, AgentWeb 9.4k), PWA/offline-first (lighthouse 31k, yjs 23k), local-first (siyuan/logseq/Trilium), self-healing operators (cloudnative-pg), observability (netdata 82k, langfuse 38.9k), sqlite memory (claude-mem 124k). Full report: data/mined-broad-build-20261223.md.

Map to Agent Deck/OpenCode:
- Agents -> OpenCode 86 agents + zenox roster + Agent Deck agent tab.
- Skills -> OpenCode 107 skills + 56 vault dirs + Agent Deck skills view.
- Memory -> Agent Deck companion prefs/events + OpenCode session/instruction memory.
- Verification -> inspector/local-reviewer/skillspector/check-api-docs/smoke-endpoints/tests.
- Hooks -> execsa/graphify/termux-notify/background-agents/flowgraph plugin.
- Security -> risk policy/audit/skillspector/coderabbit/local-secure-triage.
- Control plane -> Agent Deck UI/CLI/MCP/Android shell.
- Candidate ideas from V3Code mining (not started): MCP bridge resolving the live endpoint per request; device-approval bootstrap if companion goes remote; companion memory exposed as MCP tools to all agents.
- Candidate ideas from AI-gateway mining (not started): FreeAPIAI as keyless provider (needs explicit decision - spam-flag reputation); provider routing hints in /api/providers; daily spend guard from OmniRoute aggregates.
- Candidate ideas from editors/terminals mining (not started): embedded terminal in the Android shell (xterm.js + PTY bridge, use the pty-harness skill); Termux RUN_COMMAND intent integration; reconnect/mobile input patterns from dinotty/termbeam; floating terminal (com.termux.window) in the companion overlay.
- Candidate ideas from AI-assistant mining (not started): voice companion (offline STT+TTS, pipecat-shaped pipeline; Dicio proves offline Android voice); avatar overlay (Duix-Mobile/Live2D); companion chat embedded in every shell page (CopilotKit-style); leon-style skill manifests for the companion; Termux-side wake-word service.
- Candidate ideas from AI-agent mining (not started): agent session graph (ruflo/MetaGPT-style topology view over subagent/execsa sessions); letta-style memory blocks for companion exposed as MCP tools; per-agent sandbox (OpenHands-style, proot+worktrees); autonomous goal loop with verification; installed-agent registry view with versions.

## 7) Rebuild sequence (safe, evidence-first)
1. Backup: `cp data/deck.db workspace/deck-backup-manual-$(date +%Y%m%d-%H%M%S).db` and keep workspace backup.
2. Verify code/docs: `python3 scripts/check-api-docs.py`; `python3 -m py_compile server.py api_routes.py api_companion.py api_selfheal.py api_backup_restore.py companion.py selfheal.py mcp_server.py cli.py metrics.py auth.py static.py`.
3. Run tests: `python3 -m unittest -q` in `~/agent-deck` (or project test command used by release).
4. Smoke running server: `python3 scripts/smoke-endpoints.py http://127.0.0.1:8099`.
5. Fix drift (small PR-sized changes): version sync Android/server, settings bootstrap, probe tuning, MCP dedupe.
6. Rebuild Android: `cd android && bash build.sh` (debug keystore local); verify APK hash.
7. Self-update bundle: `bash scripts/make-update-bundle.sh 0.4.1` (when version bumped).
8. Release only with explicit user approval: signed APK/AAB, release notes, checksums.

## 9) APK rebuild pass (0.4.2) — completed
- First-run server setup: when no server URL is saved, app prompts for URL (non-cancelable) before loading.
- Connection test: menu "Test connection" fetches `<server>/api/health` (4s timeout) and shows HTTP/body summary.
- Error page wired: "Change server" link uses `agentdeck://set-server` handled by WebViewClient -> opens URL dialog.
- Host allowlist rewired: configured server host is always allowed in WebView; LAN localhost/private ranges/.local still allowed.
- Version sync: APK/server/selfheal/SW/health metadata bumped to 0.4.2 (402).
- Evidence: py_compile OK; `python3 -m unittest -q` 150 OK; smoke 42/42; `bash android/build.sh` OK (37414 bytes); health reports version 0.4.2.

## 8) APK rebuild (0.4.1) — completed
- Manifest: `deck.agent.app` v0.4.1 (401), minSdk 24, target 35, launchMode singleTask, configChanges handled.
- Permissions: INTERNET, ACCESS_NETWORK_STATE.
- Theme: `Theme.AgentDeck` (Material NoActionBar, dark #0B1220, accent #60D394, status/nav bars matched).
- Network: `network_security_config.xml` allows cleartext for local/LAN control plane (localhost/Termux).
- Icon: redesigned vector (deck grid + connectors + status node).
- MainActivity rewired:
  - WebView hardened settings (DOM/storage on, file access off, mixed content compat, UA suffix AgentDeckAPK/0.4.1).
  - Progress bar (top).
  - Offline/error fallback page with Retry/Local default + server start tip.
  - Menu: Reload, Server URL, Copy URL, Open in browser.
  - URL normalization/validation (http/https), reset-default option.
  - File chooser + download handling + JS bridge (`DeckNative.getServerUrl/getAppVersion/saveFile`).
  - Render-process crash recovery (`onRenderProcessGone` -> recreate).
- Build: `android/build.sh` (aapt2+d8+apksigner, debug keystore). APK built and copied to Download.
- Evidence:
  - `python3 -m py_compile server.py selfheal.py api_routes.py` OK
  - `bash android/build.sh` OK (APK 33318 bytes)
  - `/api/health` version 0.4.1, `/api/version` 0.4.1
  - APK contains manifest/resources/classes/META-INF

## 8) What NOT to do automatically
- No destructive git reset/cleanup of dirty runtime files without approval.
- No secret/token printing.
- No release/push/tag/signing-key changes without explicit approval.
- No deleting sweep/registry data; it's mining evidence.
