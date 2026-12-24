# Mined: broad build-related sweep (2026-12-23)

Requested: "broad deep search in various sources on everything related to this
build, then mine them all".
Method: GitHub topic sweep over this build's core themes (mcp, mcp-server,
webview, android-webview, pwa, offline-first, local-first, self-healing,
observability, sqlite; 30 each) + npm (model-context-protocol, webview-bridge),
merged into the durable registry (+97 repos, +26 packages, 0 errors;
`broad_build_sweep.py`). Registry now 3755 repos.

## MCP (the tool boundary this build is built on)
mcp: morluto/rea (508k), affaan-m/ECC (327k), n8n (215k), AutoGPT (189k),
**Graphify-Labs/graphify (164k - installed on this device)**, dify (164k).
mcp-server: **punkpeye/awesome-mcp-servers (99.5k - vaulted on this device)**,
n8n, Scrapling, gemini-cli, worldmonitor.
npm: the official `@modelcontextprotocol/{sdk,server,client,core,express,node,inspector}`
family plus `@langchain/mcp-adapters`, `@better-auth/mcp`, `@paperclipai/mcp-server`.
- Mapping: Agent Deck already exposes `mcp_server.py` (stdio) with the live
  endpoint bridge; the official SDK is only relevant if we ever port it to TS.

## WebView / Android shell (this APK's foundation)
tauri (114k), **Pake (64.7k: web pages into small desktop apps)**, webview/webview
(14.4k), **AgentWeb (9.4k: Android WebView library)**, Android-AdvancedWebView
(2.4k), ChatGPT desktop wrapper (54.8k).
- Mapping: our MainActivity is a hand-rolled WebView shell (no library). The
  patterns worth borrowing: AgentWeb's file-chooser/permission plumbing and
  AdvancedWebView's lifecycle handling; we already cover configChanges and
  cleartext scoping.

## PWA / offline-first
lighthouse (31k), hoppscotch (81k), ionic (53k), devdocs (40k), yjs (23k),
gun (19k), memvid (17k), meetily (34k).
- Mapping: sw.js already does versioned cache + offline shell fallback;
  yjs-style sync is the reference for future multi-device mesh.

## Local-first data
siyuan (48k), logseq (46k), Trilium (40k), openhuman (43k), VoiceStudio.
- Mapping: SQLite-first local data is exactly our model (deck.db, memory
  blocks, session graph read-only readers).

## Self-healing
cloudnative-pg (9.8k), api-anything (4.6k), cruise-control for Kafka (3.1k),
opencrabs (1.1k), openclaw-guardian (571).
- Mapping: the operator pattern (probe -> score -> remediate -> ledger) is
  what selfheal.py implements; cloudnative-pg's reconciliation loop is the
  canonical reference if we ever harden it further.

## Observability
netdata (82k), **langfuse (38.9k)**, SigNoz (32.9k), sim (30k), mlflow (29k),
cilium (26k).
- Mapping: /api/traces + /api/spend read OmniRoute logs; langfuse is the
  reference if we add per-request tracing.

## SQLite (the storage spine)
**claude-mem (124k: persistent agent memory over sqlite)**, nocodb (66k),
memos (65k), dbeaver (53k), codebase-memory-mcp (50k), ARTEX.
- Mapping: our deck.db holds prefs, events, blocks; claude-mem is the pattern
  for richer agent memory if blocks grow beyond labeled sections.

## Next merge candidates (not started)
1. ~~AgentWeb-style WebView plumbing (file chooser, permissions) in the shell.~~
   Already implemented: `onShowFileChooser` + `onActivityResult` (incl. multi-select
   ClipData) exist in MainActivity; verified 2026-12-23. Only camera/mic
   `onPermissionRequest` remains unneeded (manifest holds no such permission).
2. yjs/mesh sync if multi-device ever becomes real.
3. langfuse-style trace detail on /api/traces.
4. claude-mem-style session memory for the companion.
