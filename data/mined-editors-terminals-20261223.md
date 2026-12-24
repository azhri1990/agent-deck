# Mined: code editors + software/apps with a terminal (2026-12-23)

Requested: "mine all code editors, software/app that has a terminal".
Method: GitHub topic sweep (code-editor, ide, terminal, terminal-emulator,
web-terminal, tui, text-editor; 30 each) + F-Droid (terminal, editor) + npm
(xterm, node-pty, web-terminal), merged into the durable registry
(+112 repos, +39 apps, +54 packages, 0 errors;
`editors_terminals.py`, raw extract `et-report-raw.txt`).

## Category map (top signals)

### Code editors / AI editors
lapce (39k, Rust), CodeEdit (23k, macOS), IntelliJ community (20k),
openidea (16k, Rust IDEA clone), terax-ai (9.5k, terminal-first agentic dev
env), **Acode (8.3k, Android/iOS code editor)**, lite-xl, react-ace.
Prior mining: V3Code, Void, Zed, VS Code OSS.

### IDEs (terminal-bearing)
**coder/code-server (80k: VS Code in the browser)**, cline (72k), VSCodium
(34k), Tabby (34k, self-hosted AI coding assistant), serena (32k, MCP
toolkit for coding), Bruno (API IDE).

### Terminal emulators / terminals
stablyai/orca (204k), ohmyzsh (191k), **microsoft/terminal (105k)**, lazygit
(84k), tabby (75k), **termux/termux-app (67k: terminal emulator for
Android)**, alacritty (66k), warp (66k), wezterm (30k), rio (7.8k), Kaku
(6.3k, AI-friendly Mac terminal), tuios (7k: terminal window manager that
knows what agents are doing), Guake, pebrel, ratty (inline 3D).

### Web terminals (browser terminal servers)
jquery.terminal (3.2k), **ovis (2.4k: coding agents on desktop, phone and
browser)**, yuindex (2.1k), **dinotty (742: multi-device terminal server for
AI coding agents, server-side VTE)**, docker-ssh, Termino.js.

### TUI frameworks
rich (58k), bubbletea (46k), textual (37k), herdr (56k: runtime your coding
agents live on), yazi (44k), dive.

### Text editors
neovim (104k), zed (97k), helix (47k), vim (41k), micro (30k, terminal
editor), lime, microsoft/edit.

### Android apps (F-Droid)
com.termux, **com.termux.window (floating terminal)**, com.termux.styling,
com.termux.gui, com.termoneplus, com.rk.terminal, io.paperterm.app,
com.thothterm.{ubuntu,arch,debian} (distro terminals), **com.rk.xededitor
(Xed code editor)**, com.foxdebug.acode, org.godotengine.editor.v3.

### npm building blocks
**@xterm/xterm + @xterm/addon-fit + @xterm/headless** (browser terminal),
**node-pty** (pseudoterminals in Node) and prebuilt forks incl.
**@mmmbuto/node-pty-android-arm64 (Android/Termux-only, bionic)** and
@qwqo/node-pty-android-arm64, web-terminal servers (nterminal, webtun,
termbeam, mobitty, vue-web-terminal).

## The dominant architecture

Every terminal-bearing app is the same two-layer stack:
**frontend terminal emulator (xterm.js in web contexts) + backend PTY
(node-pty / pty.fork / VTE)**, with a WebSocket/SSE bridge between them
(VS Code, code-server, Theia, Che, dinotty, webtun, ...).
Mobile variant: same stack, touch-first UI, reconnect offsets, resize
handling (termbeam, mobitty, ovis, dinotty).

## Agent Deck mapping

Have: WebView Android shell; `pty-harness` skill already covers server-side
pty.fork, resize, bounded buffers, SSE streaming with reconnect offsets,
input injection and process-group cleanup; server.py on 8099; execsa for
command delegation.

Candidates (not started):
1. **Embedded terminal in the Android shell**: xterm.js page + PTY bridge
   endpoint in server.py following the pty-harness skill. On Termux,
   `@mmmbuto/node-pty-android-arm64` exists if a Node PTY is needed;
   otherwise python `pty.fork` needs no dependency.
2. **Termux intent integration** instead of embedding: com.termux.window is
   installed-capable; RUN_COMMAND intent could hand a command from Agent
   Deck to Termux.
3. **Multi-device terminal server ideas** from dinotty/ovis/termbeam:
   reconnect offsets, mobile input, session sharing - matches the mesh
   ideas mined from V3 Code.
4. **Floating terminal** (com.termux.window) pairs naturally with the
   companion overlay concept.
