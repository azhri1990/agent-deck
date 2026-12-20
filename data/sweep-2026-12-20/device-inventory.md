# Device inventory sweep — 2026-12-20

Platform: Android/Termux, aarch64. Read-only sweep; nothing installed, removed or modified (this report is the only write).
Secrets: not printed. SQLite not touched this sweep.

## 1. apt packages
- Installed: **762** packages (`dpkg -l` ii count).
- Upgradable: **2**
  - `opentofu` 1.13.11 → 1.13.12
  - `ruff` 0.17.7 → 0.17.8
- Notable installed: clang 21.1.8, cmake 4.5.1, fd 10.5.2, ffmpeg 9.1, git 2.56.1, imagemagick 7.1.2, jq 1.8.2, ripgrep 16.0.0, rust 1.100.1, sqlite 3.55.0.
- `nodejs-lts`: not installed via apt (Node comes from npm/standalone setup).

## 2. Global npm packages
- **55** global packages (`npm ls -g --depth=0`), npm 12.2.3 itself included.
- Outdated (from `npm outdated -g --json`):
  - `@ast-grep/cli` 0.51.3 → 0.51.4 (deliberately held: no Android build for 0.51.4)
  - `@getpaseo/cli` 0.22.0 → 0.22.1
  - `@modelcontextprotocol/server-everything` 2.4.1 → 2.5.0
  - `@modelcontextprotocol/server-filesystem` 2.4.3 → 2.5.0
  - `@modelcontextprotocol/server-memory` 2.2.3 → 2.2.4
  - `@modelcontextprotocol/server-sequential-thinking` 2.2.1 → 2.2.2
  - `@playwright/mcp` 0.0.87 → 0.0.88
  - `@upstash/context7-mcp` 4.9.14 → 4.9.15
  - `bla-agents` 3.10.13 → 3.10.16
  - `context-mode` 2.2.21 → 2.2.22
  - `ctx7` 0.13.5 → 0.13.6
  - `freebuff` 0.2.38 → 0.2.39 (held: no Android support)
  - `pnpm` 12.29.0 → 12.30.1
  - `typescript` 5.9.3 → 7.1.2 (held: TS7 has no android-arm64 binary)
- Notable globals: omniroute 3.8.55, @google/gemini-cli 0.74.1, @openai/codex 0.177.0, @qwen-code/qwen-code 0.30.6, @continuedev/cli 1.5.47, devin 3000.17.20, @mariozechner/pi-coding-agent 0.73.1, pi-subagents 0.90.0, task-master-ai 0.43.1.

## 3. Python
- `python3` = **3.14.10** (only interpreter: python3.14 in $PREFIX/bin).
- pip packages: 98 lines from `pip list` (≈96 packages). Notable: numpy 2.5.5, scipy 1.18.1, pandas 3.1.2, torch 2.15.0, portrait/pillow 13.0.0, fastapi 0.168.1, uvicorn 0.58.0, pydantic 2.14.4, requests 2.34.2, httpx 0.29.0, httpx2 2.18.1.
- uv tools: `fuck-data-brokers` 1.0.0.post202612172134, `pdfctx` 0.4.1, `specify-cli` 1.5.2.dev0.
- Virtualenvs:
  - `~/.venvs/markitdown`, `~/.venvs/pdfctx`
  - `~/my-aider-project/.venv` (Aider, system-site-packages over Termux python)

## 4. Other runtimes
| runtime | version |
|---|---|
| node | v26.15.0 |
| bun | 1.4.5 |
| deno | 2.9.9 |
| go | 1.27.5 android/arm64 |
| rustc / cargo | 1.100.1 |
| lua | 5.4.9 (plus lua5.1 and luajit present) |
| ruby | 4.0.10 (aarch64-linux-android) |
| php | 8.5.13 |

## 5. ~/.local/bin (39 entries)
Launcher scripts (all route agents through the local OmniRoute gateway):
- agent-deck, agent-deck-cli, agent-deck-mcp: Agent Deck app / CLI / MCP launchers
- agent-passthrough: run CLI AI agents keylessly through local OmniRoute
- aider-omni: Aider via OmniRoute (run inside a git repo)
- agy, agy-omni: Google Antigravity CLI / its OmniRoute wrapper
- alphacode: ELF aarch64 binary
- blockrun: keyless OpenAI-compatible CLI for BlockRun free models
- claude-mem: ELF aarch64 shared object (memory helper)
- claude-native-omni: Claude Code native musl build via OmniRoute
- claude-omni: Claude Code 2.1.350 inside proot Debian via OmniRoute
- cline-omni: Cline Termux port 3.0.76 via OmniRoute
- codex-omni / codex-exec-omni: Codex via OmniRoute (exec = headless, writable sandbox)
- crush, crush-omni: Crush v1.0.0 native / via OmniRoute
- cursor-agent, cursor-agent-proot, cursor-cli-byok, cursor-cli-byok-omni: Cursor CLI shims (proot / BYOK)
- dotenv, fastapi, uvicorn, meson, qr, ffp, freellmpool, mcp-probe, playlist-audit: python entrypoints from installed packages
- droid-omni, droid-proot: Factory Droid in proot Debian
- fuck-data-brokers, pdfctx, specify: uv tool shims
- goose, goose-omni, goose-session-omni: Goose binary / headless / interactive wrappers
- jcode: bash tool; lumo: Proton Lumo Code via proot Debian
- pi-omni: Pi coding agent via OmniRoute
- tuios: ELF aarch64 TUI multiplexer binary

## 6. Running processes (top by CPU / by RSS)
CPU:
1. node PID 687 — 139% CPU (transient; exited before inspection)
2. chromium PID 16536 — 58.8% CPU, 31 MB
3. opencode PID 8533 — 16.4% CPU, 755 MB RSS
4. chromium PID 16618 / 16482
5. omniroute PID 12404 — 399 MB RSS

RSS:
1. opencode PID 8533 — **755 MB**
2. opencode PID 12401 — 442 MB
3. omniroute (v16.4.6) PID 12404 — 399 MB
4. chromium (3 processes) PIDs 16618/16482/16536
5. node PID 10813, python3 PID 25264

Observations (no action taken):
- Three **chromium** processes are alive, one burning ~59% CPU — likely a leftover Playwright/Chrome DevTools MCP browser. Candidate for manual close if idle.
- Two opencode server processes (755 MB + 442 MB) plus omniroute (399 MB) are the main memory consumers (~1.6 GB combined).
- Transient node at 139% CPU was the npm/outdated tree and has exited.

## 7. Disk
- `/data` (= `$PREFIX` mount, /dev/block/dm-26): **459 G total, 326 G used, 134 G free, 71%**.
- Top-level in `$HOME` (largest first):
  - .ollama-models 31 G · .gradle 18 G · android-sdk 13 G · build-audit-2026-12-11 11 G · .local 11 G · tools 7.1 G · .cache 5.9 G · projects 5.2 G · .config 4.1 G · .cargo 3.5 G · .npm 2.8 G · bin 2.6 G · vms-mobile 2.5 G · .hermes 2.1 G · .omniroute 1.7 G · .bun 1.6 G · go 1.2 G · archive-old-indexes 974 M · streamhub-next 904 M · ai-agents-study 659 M · .context-mode 636 M · .claude 572 M · sitemap-derived.json 520 M · my-aider-project 471 M · builder-index-v13.json 401 M · .jcode 384 M · .m2 348 M · .sandbox 265 M · refs 186 M · .venvs 173 M

## 8. OpenCode state
- Version: **opencode v2.6.3**.
- `~/.config/opencode/opencode.json` top-level keys: `$schema, mcp, plugin, plugins, provider, skills`.
  - `plugin`: 1 entry; `plugins`: 4 entries.
  - `provider`: 1 provider block.
  - MCP servers: **20 total, 18 enabled, 2 disabled** (`gitlab`, `deepwiki`).
    Enabled: adb-mcp, agent-deck, chrome-devtools, coderabbit, context-mode, context7, docsy, fdb, fetch, git, gitdiagram, github, godot, omniroute, pdfctx, playwright, upstar, zword.
  - `agent`: no inline agent entries.
  - `skills`: 1 explicit path (skill-vault/coderabbit-skills/skills).
- Directory contents:
  - `~/.config/opencode/agents`: **86** agent definitions
  - `~/.config/opencode/skills`: **107** entries
  - `~/.config/opencode/skill-vault`: **56** entries (incl. several `.bak-20261217` dirs)
  - `~/.config/opencode/plugins`: background-agents.js, execsa/, graphify.js, opencode-pty-v2.js, termux-notify.js
  - `~/.config/opencode/commands`: 1

## 9. Large / stale caches
| cache | size | last modified |
|---|---|---|
| ~/.npm (2.5 G _cacache) | 2.8 G | 2026-12-13 |
| ~/.cache/uv | 2.0 G | 2026-12-18 |
| ~/.bun | 1.6 G | — |
| ~/.cargo/registry | 1.6 G | — |
| ~/.cache/pip (576 M http-v2) | 632 M | 2026-12-12 |
| ~/.cache/opencode | 422 M | **2026-12-08** (stale) |
| ~/.local/share/uv | 92 M | — |
| ~/.codex | 93 M | — |
| apt lists | 3.5 M | — |
| ~/.cache/ms-playwright | 32 K | — |

## 10. Duplicates / conflicts
- **PATH contains `/data/data/com.termux/files/usr/bin` twice**, so `which -a` reports every tool twice. Cosmetic but causes double matches in tool discovery.
- No competing node/python installations: single `python3.14`, single `node` ($PREFIX/bin). No nvm/volta dirs. Bun and Deno coexist as alternative JS runtimes.
- Multiple Lua flavors coexist: lua5.1, lua5.4 (default `lua` → 5.4.9), luajit.
- Ruby ships bundler/bundler-audit; PHP ships php-cgi/phpdbg/phpize (normal for the packages).
- No shadowed binaries beyond the duplicated PATH entry.
