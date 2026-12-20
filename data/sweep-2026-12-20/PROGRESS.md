# Maximum upgrade sweep - progress log

Date: 2026-12-20. Objective: maximize Termux-OpenCode efficiency/reliability/stability/accuracy across web, OSS, app stores, socials, platforms, and this device.

## Registries (full research artifacts)
- `device-inventory.md` - local device audit (762 apt pkgs, 55 npm globals, processes, disk, caches, config counts).
- `opencode-ecosystem.md` - 295-row OpenCode ecosystem registry (ADD 19 / TEST 16 / SKIP 214 / REJECT 46).
- `termux-tooling.md` - Termux/Android tooling registry with bionic/glibc verdicts.
- `socials.md` - HN/Reddit/Lemmy/V2EX/dev.to/YouTube/X sweep with actionable tips.
- `doc-*.txt`, `phase-*.json` - raw official docs and channel data used for the above.

## Implemented and verified this turn
1. Installed apt tooling (all bionic, verified on PATH): rsync 3.5.2, socat 1.8.1.3, cronie 1.7.2 (crond), difftastic 0.72.0 (`difft`), git-absorb 0.9.0, gopls 0.25.0, marksman 2026.12.18, stylua 2.7.0, texlab 5.26.0.
2. Upgraded apt: opentofu 1.13.12, ruff 0.17.8, php 8.5.14, uv 0.14.0, vulkan-loader-generic 1.4.372.
3. Upgraded npm globals: @getpaseo/cli, @modelcontextprotocol/server-{everything,filesystem,memory,sequential-thinking}, @playwright/mcp, @upstash/context7-mcp, bla-agents, pnpm.
   Held deliberately: typescript (no Android TS7 build), @ast-grep/cli (no Android build), freebuff (no Android support).
   Deferred until next service restart: context-mode 2.2.22, ctx7 0.13.6 (live MCP processes in this session).
4. Cleared caches ~6.1 GB reclaimed (npm 2.9G->387M, uv 2.0G->7.5K, bun 1.6G->4K, pip 632M->100K). `/data` free 134G -> 140G.
5. Fixed duplicated `.local/bin` in PATH (conditional export in `.bashrc`; `.profile` also adds it).
6. Tuned compaction in opencode.json: `{"background":true,"keep":{"tokens":15000},"buffer":"20%"}`; reload OK, no config errors.
7. Enabled `"lsp": true`; set `OPENCODE_DISABLE_LSP_DOWNLOAD=true` in `.bashrc`. All 12 LSP binaries verified on PATH (pyright, gopls, rust-analyzer, clangd, lua-language-server, yaml-language-server, typescript-language-server, bash-language-server, vscode-json-language-server, marksman, texlab).
   Verification gap: a live Go-file session did not spawn gopls; the daemon predates the config change. Needs a service restart to prove (NOT done: would kill this session). Standalone test attempt failed with transport ECONNRESET.
8. Verified auto-resume is working in this session: it emitted an automatic stall notice ("attempt 1/3, idle 17m 47s") - live evidence.

## Blocked / needs user action
- Battery-optimization exemption + phantom-killer mitigation: adb has no device attached; needs Wireless debugging enabled. `termux-wake-lock` is available meanwhile.
- Service restart (to apply LSP config and context-mode/ctx7 updates) kills the current session; do it when idle.
- 3 leftover chromium processes (~59% CPU one) and 1.6G RAM across opencode+omniroute: not killed (unasked).
- Disk still heavy: .ollama-models 31G, .gradle 18G, android-sdk 13G, build-audit 11G.

## Next candidates (from registries, not yet acted on)
- TEST plugins: opencode-snip, @joe-broadhead/opencode-mem (0 deps), @bangbang93/opencode-aio, @geohar/opencode-mcp-combiner, @azumag/opencode-rate-limit-fallback, DCP (pick ONE memory/pruner vs context-mode).
- MCP schema tax audit: 18 enabled servers; configlens suggested on Reddit.
- opencode-pty daemon missing (`opencode-pty` binary not in PATH; 19k warnings) - either fix or retire the plugin.
- upstar MCP SSE disconnects ~1k warnings/day.

## Round 2 (2026-12-20, continued)
- **MCP schema tax: RESOLVED as non-issue on V2.** `codemode` defaults to `true` for every MCP server (official doc-mcp.txt), so the 763 tools across 22 connected servers are Code-Mode catalog entries, NOT injected schemas. No MCP trimming needed for context. Real 30-day usage from opencode-stable.db: ctx_* 7,291 calls; every other MCP tool combined = 2 calls. MCP servers are infrastructure, not tool surfaces.
- **Tool usage evidence (30d, 45,534 calls):** shell 18,275 (22.6% non-zero), edit 11,112, ctx_execute 5,683 (49% non-zero - mostly expected command failures), read 3,101, write 1,615, websearch 1,389, execute 1,147, grep 758, webfetch 283, subagent 178, glob 163, skill 120, question 60, background 36.
- **opencode-pty warnings: structural, not fixable.** @opencode/pty ships win32/darwin/linux-gnu/musl builds only - no android-arm64. Plugin retired test was falsified (warnings persisted), so opencode-pty-v2.js was RESTORED. Warnings are benign fallback, as AGENTS.md already says.
- **PATH duplicate: fixed.** Guarded the .local/bin export in both .bashrc and .profile. Verified: exactly 1 occurrence for bash -lc, -ic and -lic (was 2-3).
- **Instruction payload measured:** AGENTS.md 4.7KB + 28.1KB, skills catalog descriptions ~33KB (106 skills), 86 agents. ~16-18k tokens of static instructions per request - the next real efficiency lever if trimming is wanted.
- **Package updates:** apt opentofu/ruff/php/uv/vulkan-loader; npm globals @getpaseo/cli, MCP everything/filesystem/memory/sequential-thinking, @playwright/mcp, @upstash/context7-mcp, bla-agents, pnpm. Held: typescript, @ast-grep/cli, freebuff. Deferred: context-mode/ctx7 (live MCP).
- **Caches cleared:** ~6.1 GB (npm, uv, bun, pip). /data free 134G -> 140G.
- **Compaction tuned:** background true, keep 15k tokens, buffer 20%; reload clean.
- **LSP:** `"lsp": true` + OPENCODE_DISABLE_LSP_DOWNLOAD=true; 12 servers on PATH incl. texlab/marksman/gopls/stylua. UNVERIFIED: no gopls spawn observed in 3 live attempts (read without go.mod, standalone server, edit with go.mod; the last two runs hit the 150-170s timeout). The config is valid and reloads clean, but LSP behavior is not proven - needs a service restart and a fresh check before claiming it works.
- **auto-resume verified live:** automatic stall notice received mid-session.

## Round 3 (2026-12-20, continued)
- **Blocked channels unblocked (measured, from this device):** Reddit -> Arctic Shift API (verified real posts); Bluesky -> api.bsky.app xrpc searchPosts (verified real posts); Mastodon -> mastodon.social /api/v2/search returns accounts+hashtags unauth, per-instance public timelines on some instances; X -> api.fxtwitter.com/<user> for profiles/tweets (search still login-gated); Product Hunt -> RSS feed; Instagram still blocked (handles/Wayback only); Codeberg is rate limiting not a block; Lemmy/PullPush transient 000. Written into the multi-channel-sweep skill + socials.md.
- **apkmb.com explored:** modded-APK aggregator (premium unlocked/mod menus). REJECTED - pirated repackaged APKs, malware risk; nothing there improves OpenCode.
- **Skills audit:** 106 active skills, all with valid frontmatter (name+description), 0 duplicates, 0 broken. Vault-wide scan skipped: too large to walk on-device (one broken symlink seen: skill-vault/agentic-awesome-skills/skills/pdf).
- **Cron maintenance wired:** crond already running via termux-services; added ~/.local/bin/oc-maintenance at 04:15 daily - snapshots opencode.json into ~/.config/opencode/backups/ (keeps 14) and rotates the log when >40MB. Verified first run rc=0 + crontab -l.
- **LSP still UNVERIFIED** after service restart: no gopls spawn, no LSP log lines; the live run timed out at 300s. Do not claim LSP works until a fresh check proves it.
- **chrome-devtools-mcp processes** (2, 0-0.2% CPU) are normal MCP servers, not leftovers; nothing killed.

## Round 4 (2026-12-20): terminal / sandbox / editor / container category sweeps
Registries: `terminal.md`, `sandbox-container.md`, `editor.md` in this folder.
- **Kernel isolation measured on this device:** unprivileged `unshare --user/--mount/--pid/--net` ALL fail; CapEff=0; cgroups unwritable; no /dev/kvm. So bwrap/firejail/nsjail/minijail/runc/crun/podman/dockerd/lxc/distrobox are impossible on stock Android. **proot is the only isolation stack**; proot-distro debian verified (Debian 13 trixie, fake UID 0, rc=0).
- **Installed + verified:** udocker 1.3.17-5 (real OCI run test: busybox echo -> UDOCKER_OK, rc=0), qemu-user-x86-64/aarch64 11.1.4, cpulimit 0.2-2, zls 0.17.1, tinymist 0.15.14, helm-ls 0.5.5 (binary `helm_ls`), sourcekit-lsp 6.4.4, rumdl 0.4.2, dockerfile-language-server (`docker-langserver`, stdio server), sqlfluff 4.6.1 (uv tool), nushell 0.117.0, zsh 5.9.3, abduco 0.6, dtach 0.9, expect 5.45.4 (`unbuffer`), dvtm 0.15.
- **TEST candidates (need a decision or an audit):** GVX/rungvx gVisor systrap android-arm64 (only true syscall sandbox candidate; unproven on a physical device), Shizuku/rish (TUR; shell-UID probes), termux-containers, herdr/rmux/sesh/tuios agent muxes, mergiraf, readseek, kakoune+kakoune-lsp, oxlint/oxfmt, dprint, djlint, yamllint, astro/vue/svelte/prisma language servers, terraform-ls, phpactor, elixir-ls.

## Round 5 (2026-12-20): Alpine + GVX trial
- **Alpine installed** alongside Debian via proot-distro (OCI): verified `Alpine Linux`, aarch64, login OK. Use it as the disposable/light sandbox; Debian stays the daily one (glibc).
- **GVX/rungvx: SUCCESS via native android/arm64 source build.** gfire-sigs/gvx v0.41.10052026121400 cloned to ~/tools/gvx-build (72MB). The linux-arm64 CLI panics on /proc/sys/vm/mmap_min_addr (Android denies it), but the repo has an Android-specific mmap measurement path and officially supports android/arm64. Built natively: `go build ./cmd/rungvx` (go 1.27.5 android/arm64, CGO=1) -> 66MB binary installed at ~/tools/gvx/rungvx (symlink ~/.local/bin/rungvx). Verified: `rungvx version` OK; `rungvx run -bin=hello` printed GVX_BIN_OK inside sandbox; `rungvx run -workspace=... alpine:3.20 sh -c ...` ran an OCI container (GVX_CONTAINER_OK, Alpine Linux) and host /data/data/com.termux/files/home was NOT visible inside. Platform=systrap. This is the first true syscall-level isolation working on this device; keep concurrent guest processes low (Android 32-child phantom limit).
- **skill_sandbox.py wired to gVisor:** new `--gvisor` / `--gvisor-image` flags (default python:3.12-alpine) on top of the AST gate; `-net=none` unless `--allow-net`; RLIMIT_FSIZE dropped for the gVisor backend (systrap truncates a large memory file -> EFBIG otherwise). A/B verified 2026-12-20: hostread HOST_FILE_READABLE in subprocess jail vs HOST_FILE_BLOCKED under gVisor; host gateway reachable vs connection-refused; benign run rc=0; 60s sleep killed at 25s timeout (rc124). Workspace mounts at /workspace in the guest.

## Round 6 (2026-12-20): terminal TEST follow-ups + Instagram route + MuseAI-Skills
- **Installed/verified:** agg 1.9.0, navi 2.24.0, tmuxp 1.84.0 (uv tool, bundles libtmux 0.70.0), pexpect 4.9.0, pyte.
- **Instagram unblock discovered:** share links ARE readable - `/share/<code>/embed/` redirects to the canonical `/reel/<code>/` URL, and `r.jina.ai` renders the caption. Recorded in the multi-channel-sweep skill. Profile API/imginn remain blocked.
- **MuseAI-Skills (win4r, 1002 stars) explored:** snapshot of Muse AI's commercial runtime - 72 skills mostly bound to Muse connectors (Gmail, Spotify, Tesla, Plaid...). Transferable design patterns only (goals, forget/memory-cleanup, wide_research, artifact_testing). NOT imported; clone left in tmp.
- **Config overlap audit:** 3 duplicate model display names of 648; 5 unused MCP npm packages; stylua in ~/bin (2.6.0) shadows apt 2.7.0; gopls ~/bin 0.25.0 shadows apt devel build; legacy `plugin` key duplicates context-mode alongside `plugins` and the MCP entry.
