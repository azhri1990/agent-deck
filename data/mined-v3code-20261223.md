# Mined: V3Code + similar apps (2026-12-23)

Requested: "mine v3code and any app similar to it". Sources inspected live via
GitHub API (READMEs, trees, docs/architecture.md, MESH_CHANGES.md,
.v3code/mcp/v3code-mcp-bridge.mjs).

## Targets

| Repo | Stars | What it is |
| --- | --- | --- |
| [HeavenFYouMissed/V3Code](https://github.com/HeavenFYouMissed/V3Code) | 5 | Free Cursor alternative built on VS Code OSS + Void Editor. 40+ agents via ACP, memory + semantic index over MCP, voice agent, browser/computer use, BYOK, no telemetry. |
| [aGamingGod1234/v3code](https://github.com/aGamingGod1234/v3code) | 1 | Self-hosted multi-device fork of T3 Code: mesh of devices over a user-run server node, Google-based discovery, per-chat Docker "Cloud env" sandboxes. |
| [pingdotgg/t3code](https://github.com/pingdotgg/t3code) | 108772 | Upstream base: local web GUI brokering Codex/Claude agent sessions over WebSocket. |
| [voideditor/void](https://github.com/voideditor/void) | 28680 | Open-source AI editor that V3Code's editor layer builds on. |

## Patterns worth stealing (mapped to Agent Deck)

### 1. Stable MCP stdio→HTTP bridge over a live endpoint registry
`v3code-mcp-bridge.mjs`: the editor's HTTP port is per-process volatile
(7333, 7334, ...), so a stdio bridge re-reads the live endpoint registry on
every request, picks the editor serving the *client's workspace* by longest
path-prefix match, and never replays a failed call against another editor.
- **Agent Deck now**: fixed port 8099, `mcp_server.py` connects directly.
- **Idea**: same bridge shape for our MCP config - resolve the live server
  endpoint per request instead of caching a URL; workspace-scoped routing if
  multiple decks ever run.

### 2. Two deployment shapes from one codebase
Single-device (Electron in-process server, SQLite, nothing leaves the box)
vs server-node (standalone, Postgres, mode selected by CLI flag/env/config
file presence).
- **Agent Deck now**: single localhost mode only.
- **Idea**: keep the localhost default; if a "server node" mode is ever
  wanted, follow this mode-selection pattern rather than forking.

### 3. Device approval bootstrap rule
First device auto-approves; each later device needs an approval signal from
an already-approved, online device (`DeviceApprovalService.ts`).
- **Agent Deck now**: no auth on companion/mobile endpoints.
- **Idea**: apply this exact bootstrap rule if companion remote access is
  ever added - it avoids a pairing server and keeps trust user-owned.

### 4. Identity-based discovery instead of hardcoded URLs
Server URL + device list stored in the identity provider's app-data
(Google Drive `v3_config`), read on sign-in.
- **Agent Deck now**: saved servers in local prefs / `data/hosts.json`.
- **Idea**: local-first is right for us; only worth it for multi-device sync.

### 5. Token handling discipline
GitHub OAuth token AES-256-GCM encrypted at rest, never leaves the server;
containers get ephemeral per-container credentials via GitHub App auth.
- **Agent Deck now**: deliberately stores no secrets.
- **Idea**: if a token ever becomes unavoidable, copy this: encrypt at
  rest, keep it server-side, hand out ephemeral credentials.

### 6. Contracts at every protocol boundary
`packages/contracts` = Effect Schemas for every WS/HTTP boundary; shared
`client-runtime` consumed by both web and mobile (Capacitor).
- **Agent Deck now**: `api_routes.py` + Android WebView shell.
- **Idea**: keep one contract source for the JSON API and the shell's
  `getShellInfo`/bridge JSON shapes.

### 7. Memory + semantic index exposed to every agent via MCP
Any connected agent gets the editor's memory system and semantic index
through MCP, making external agents smarter inside the editor.
- **Agent Deck now**: companion prefs/events (SQLite) + context-mode index.
- **Idea**: expose companion memory as MCP tools to all agents, not only
  the companion UI.

### 8. ACP: many agents, one workspace, switchable mid-task
Agent Client Protocol runs 40+ agents in the same workspace.
- **Agent Deck now**: OpenCode agent roster + execsa delegation.
- **Idea**: our multi-agent story is already strong; ACP is just the
  transport convention if we ever integrate external editors.

### 9. Voice agent with memory/search control (JARVIS-like)
Voice agent controls the editor, feeds memory/search, drives the chat thread.
- **Agent Deck now**: `companion.py` is JARVIS-style but text-only.
- **Idea**: long-term - voice is the natural companion interface.

### 10. No telemetry / own your data
Both projects: no data collection, BYOK, self-hosted, no vendor lock-in.
- **Agent Deck**: same stance - keeps it.

### 11. Monorepo quality gates
Bun + Turbo: `fmt:check`, `lint`, `typecheck`, `test` before merge.
- **Agent Deck**: `py_compile` + 150 unittest + 42-endpoint smoke.

## Not transferable
- Cloud env (ephemeral Docker per chat): no Docker on Termux; proot is the
  closest analogue and is already used for other agents.
- Electron / Capacitor shells: our WebView APK is lighter and already works.
- Google sign-in: against the local-first, no-account design.
