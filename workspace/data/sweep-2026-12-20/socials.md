# Social/Community Sweep 2026-12-20 — OpenCode efficiency/reliability on Termux/Android V2

Date: 2026-12-20. No installs performed. Dedupe by URL/topic. Actionable key: YES / CONDITIONAL / NO for Termux + OpenCode V2 (bd-loser apt build on this device).

## Hacker News
STATUS: ok (via ctx_index fetch of hn.algolia.com; direct sandbox fetch initially ENOTFOUND, indexed fetch 200)
- OpenCode 2.0 — https://news.ycombinator.com/item?id=50094994 | https://anoma.ly/notes/opencode-2-0/ — 890 pts, 397 comments (2026-10-14); main V2 architecture discussion thread. Actionable: YES (background).
- OpenCode – Open source AI coding agent — https://news.ycombinator.com/item?id=47460525 | https://opencode.ai/ — 1274 pts, 618 comments (2026-03-20). Actionable: YES (background).
- Stop using OpenCode (warning thread) — https://wren.wtf/shower-thoughts/stop-using-opencode/ via HN search — dissent/reliability warning, read before recommending plugins blindly. Actionable: CONDITIONAL (caution).
- Termux (repo thread, 360 pts) — https://news.ycombinator.com/item?id=46854642 | https://github.com/termux/termux-app — baseline Termux app thread, not OpenCode-specific. Actionable: NO.
- Query "ai coding agent": Crush/Plandex surface as alternatives — https://news.ycombinator.com/item?id=44736176 — comparison context only. Actionable: NO.

## Reddit
STATUS: blocked direct (reddit.com/search.json = 403), ok fallback (api.pullpush.io = 200)
- How to install Opencode on Termux for Android — https://www.reddit.com/r/termux/comments/1t3glv7/how_to_install_opencode_on_termux_for_android — Termux install reports. Actionable: YES.
- OpenCode in Android / MeanderX/opencode-android — https://www.reddit.com/r/termux/comments/1ryt1b4/opencode_in_android | Termux+proot-distro installer/launcher/widget project cited. Actionable: CONDITIONAL (audit before use; prefer bd-loser apt on this device).
- For everyone running opencode from their phone with Termux + SSH + Tailscale — https://www.reddit.com/r/opencodeCLI/comments/1tu5tfz/for_everyone_running_opencode_from_their_phone — phone-as-client SSH pattern. Actionable: YES.
- I got OpenCode operating my Android phone's apps: free models, no account — https://reddit.com/r/opencode/comments/1x4ibo6/i_got_opencode_operating_my_android_phones_apps/ — on-phone app control, fresh PullPush hit. Actionable: CONDITIONAL.
- Honcho Support for OpenCode v2 — https://reddit.com/r/opencodeCLI/comments/1x4yngd/honcho_support_for_opencode_v2/ | https://github.com/plastic-labs/opencode-honcho — cross-session memory plugin for V2. Actionable: CONDITIONAL (evaluate vs local memory-lite/AGENTS.md).
- configlens: trace which Claude Code/OpenCode config value wins — https://reddit.com/r/programming/comments/1x4tnt3/github_ob4clconfiglens_trace_which_claude_code_or/ | https://github.com/ob4cl/configlens — offline read-only config-precedence tracer; fits this device's layered opencode.json. Actionable: YES (audit tool).
- I built agent synchronization system for all harnesses — https://reddit.com/r/opencode/comments/1x3gfkq/i_built_agent_synchronization_system_for_all/ — multi-harness sync. Actionable: CONDITIONAL.
- WARNING: Is Big Pickle down? — https://reddit.com/r/opencodeCLI/comments/1x4szz6/is_big_pickle_down/ — free-model outage reports. Actionable: YES (expect free-route flakiness).
- WARNING: DeepSeek 4.1 Flash 87 tok/s / GLM 7 tok/s on OpenCode Go — https://reddit.com/r/opencode/comments/1x4t6r7/deepseek_41_flash_only_hitting_87_toks_on/ — huge Go-route speed variance. Actionable: YES (benchmark route before committing).

## Lemmy (lemmy.world)
STATUS: ok (200)
- OpenCode ditches Electron for native Rust: up to 100x faster, 40 MB RAM — https://lemmy.world/post/55819401 | https://opencode.ai/changelog/v2.6.0 — V2.6.0 release claim; verify against locally installed bd-loser build before assuming. Actionable: YES (release note).
- OpenCode – Degraded Performance — https://lemmy.world/post/55785822 | https://opencode.ai/status/ — status-page incident pointer. Actionable: YES (check status.opencode.ai on unexplained slowness).
- opencode-shield-bash: gates bash through a second-session judge — https://lemmy.world/post/55145892 | https://github.com/acramsay/opencode-shield-bash — plugin guardrail for autonomous bash. Actionable: CONDITIONAL (adds model calls/latency on Termux).
- Running Qwen 3.5 4B locally with Ollama and OpenCode — https://lemmy.world/post/55619943 — local-model harness notes. Actionable: CONDITIONAL (RAM-bound on phone).
- Pi vs OpenCode/maki discussion (tool-approval spam churn) — https://lemmy.world/post/55554041 (feddit.org link) — approval-fatigue warning: too-strict approvals cause rubber-stamping. Actionable: YES (tune permissions, do not blanket-allow).

## V2EX
STATUS: ok via web search + API latest (200); native search endpoint not used
- 请问各位大佬 OpenCode 和 ClaudeCode 功能上有什么区别？ — https://cn.v2ex.com/t/1195122 — comparison thread. Actionable: NO (background).
- Community consensus in threads: OpenCode + 「Oh My OpenAgent (OMO)」for agent enhancement + DeepSeek/GLM model-combo switching is the recommended open stack — https://v2ex.com/tag/OpenCode — Actionable: CONDITIONAL (OMO is heavy; test piecemeal on Termux).
- "agents.md 和知识库做的好，对 coding agent 就无感" — good AGENTS.md + knowledge base matters more than agent choice — https://v2ex.com/tag/OpenCode — Actionable: YES (already this device's model).
- Incidental (API latest): Herdr Ultimate Sidebar multi-agent pane manager — https://www.v2ex.com/t/1265991 | https://github.com/jwu/herdr-sidebar-mods — desktop/SSH multi-agent visibility, not Termux-native. Actionable: NO.

## Bluesky
STATUS: partial — searchActorsTypeahead ok (200), searchPosts blocked (403 Forbidden, unauthenticated)
- Official-ish account opencode.bsky.social (2024-11-25) found via typeahead — no post-level tips retrievable unauthenticated. Actionable: NO.

## Mastodon
STATUS: blocked/empty — mastodon.social/api/v2/search unauthenticated returned 200 with zero statuses/accounts/hashtags for "opencode". Recorded as no usable data. Actionable: NO.

## X / Twitter (web search only)
STATUS: ok via web search (site:x.com)
- OpenCode 2 deep-dive (陈成) — https://x.com/chenchengpro/status/2113567114544263591 — KEY V2 FACTS: single resident daemon for TUI/Web/desktop (one process, not per-session); inbox model with steer vs queue + client IDs for idempotent retry + sequenced replay on reconnect; Code Mode for MCP (tool list ~2000 tok, rest via search(), only return value enters context; read/edit/shell stay direct); background subagents/shell with ctrl+b to background a stuck foreground task; ~80 internal plugins hot-reloadable without restart or cache bust; SDK in-process (Cloudflare Durable Object / OpenCodeHarness). Actionable: YES — use ONE daemon, prefer Code Mode MCP, background long tasks with ctrl+b.
- Grok Bot + OpenCode + local model (Docker/Tailscale/webhook) — https://x.com/araysuter/status/2126417376769929259 | plugin https://github.com/araysuter/opencode-webhook — bot sends prompt, plugin pings on finish/failure (no polling); Docker confines agent to ~/code only. Actionable: CONDITIONAL (pattern YES: webhook-on-complete + container confinement; Docker/Grok specifics NO on Termux).
- Shared memory across Claude Code/Codex/Cursor/OpenCode (5-layer) — https://x.com/Arindam_1729/status/2112892916159111359 — AGENTS.md for rules + shared knowledge repo via MCP (openlore) for runbooks/decisions; built-in memory is machine-local per tool. Actionable: YES (matches local AGENTS.md + memory-lite approach).
- Andrew Ng AI Engineering Skills Map — https://x.com/AndrewYNg/article/2095890279865721217 — directing workflow, autonomy calibration, context capture, parallel agents, permissions. Actionable: YES (process, not config).

## Chinese communities (Juejin / SegmentFault / Zhihu via web search)
STATUS: ok via web search (Juejin + SegmentFault found; Zhihu sparse in results)
- OpenCode 进阶使用指南 第三章：MCP 集成 (Juejin) — https://juejin.cn/post/7615279476437221427 — MCP vs Skills concepts, integration walkthrough. Actionable: CONDITIONAL (Chinese tutorial; concepts transfer).
- OpenCode 插件生态完整指南：从零到生产力的配置方案 (SegmentFault) — https://segmentfault.com/a/1190000047603959 — full plugin-ecosystem production config guide. Actionable: CONDITIONAL (curate, do not bulk-install).
- 第14章 MCP 原生集成 (SegmentFault) — https://segmentfault.com/a/1190000048084177 — native MCP integration chapter. Actionable: CONDITIONAL.
- OpenCode 这 6 个核心工具技巧，让 AI 编码效率起飞 (SegmentFault) — https://segmentfault.com/a/1190000047900796 — six core-tool efficiency tips. Actionable: CONDITIONAL.

## dev.to
STATUS: ok (API 200, tag=opencode)
- Run opencode on Android: a working setup from five weeks on the phone — https://dev.to/theagentloop/run-opencode-on-android-a-working-setup-from-five-weeks-on-the-phone-2e5c (2026-10-02) — BEST Termux source: Termux+proot-distro Ubuntu, linux-arm64 binary fine, Node is only for surrounding MCPs; four gotchas = Node platform, RAM, background jobs, no systemd; opencode.json holds live keys (chmod 600, keep out of git; broken config wipes tool list — check config before reinstalling). Actionable: YES.
- Context Mode: 43% less peak context, 66% less tool output on Hono (measured) — https://dev.to/ishank-dev/context-mode-for-ai-coding-agents-i-measured-43-less-peak-context-on-a-real-repo-neo (2026-12-19) — bill did NOT drop (cache effects); already the pattern used on this device (ctx_execute). Actionable: YES (validated).
- OpenCode v2.4.4 benchmark index & production — https://dev.to/pyvrenblog/opencode-v244-terminal-coding-agent-benchmark-index-production-4cgl (2026-12-13) — token overhead/latency/MCP-schema costs vs vendor CLIs, real config + failure modes + when NOT to adopt. Actionable: YES (read before adding MCPs — schema tokens are the tax).
- On 8GB VRAM, prompt reading decided local-agent speed — https://dev.to/lowvramlab_official/on-8gb-vram-prompt-reading-decided-how-fast-my-local-coding-agent-was-idh — prompt/context size dominates prefill on small models. Actionable: CONDITIONAL (local models).
- DeepSeek BYOK vs OpenCode Go: would $10 cover 6,058 calls? — https://dev.to/aihubmix/deepseek-byok-vs-opencode-go-would-10-cover-6058-api-calls-efb (2026-12-18) — subscription-vs-BYOK cost math. Actionable: CONDITIONAL.
- Add DeepSeek V4 to OpenCode — https://dev.to/sunsiyuan/add-deepseek-v4-to-opencode-1h2i — /connect or manual provider block; image-input default caveat. Actionable: CONDITIONAL.

## Product Hunt / Blogs (Wayback fallback not needed; web search ok)
STATUS: ok via web search
- OpenCode on Product Hunt (opencode-zen launch, 4.9★, 57 reviews) — https://www.producthunt.com/products/opencode?launch=opencode-zen — Zen launch page. Actionable: NO (marketing; dev.to/HN have the substance).
- The OpenCode Config That Actually Works (and Ships) — https://crushingcode.nisrulz.com/blog/the-opencode-config-that-actually-works-and-ships — ACTIONABLE CONFIG: compaction {auto:true, prune:true, reserved:6400}; DCP plugin "@tarquinen/opencode-dcp@latest" with dcp.jsonc {compress{permission:allow, maxContextLimit:70%, minContextLimit:35%, protectUserMessages:true, nudgeForce:strong}, turnProtection{enabled, turns:3}, strategies{purgeErrors{turns:3}}}. Actionable: YES (test DCP on Termux; watch CPU/RAM cost).
- Official compaction docs (blog/GitHub source) — https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/compaction.mdx — V2 defaults: auto:true, background:true (pre-write summary 60k tok before threshold, swap in at threshold), keep.tokens=15000, buffer="15%" (>=16k); manual: /compact, leader+c, or opencode api post /api/session/<id>/compact; V1 /summarize alias NOT in V2 TUI. Actionable: YES.
- Can I run agentic AI from my Android phone? Part 1 (Lemon Tree Cloud) — https://lemontreecloud.com/en/blog/ltc-labs-3/can-i-run-agentic-ai-from-my-android-phone-part-1-installing-opencode-67 — pkg install proot-distro tmux; one task per session (/new) because every turn resends history (2M input tok example); exclude Termux from battery optimisation + tmux + termux-wake-lock; AGENTS.md in /root/.config/opencode/; sessions in opencode.db; sandbox missing ip//proc/net/route is normal on Android. Actionable: YES.
- OpenCode on Android: 4 Real Ways (Cosyra) — https://cosyra.com/guides/opencode-on-android.html — plain Termux npm launcher misdetects arch (#21043, hands x64 binary to arm64); guysoft/opencode-termux native build lags upstream badly (1.17.9 vs 1.19.5, stale 4 months); Android 12+ phantom process killer = signal 9 even under proot. Actionable: YES (use bd-loser apt here; do NOT npm-install opencode in plain Termux).
- Running OpenCode in Termux on Android (jonathansblog) — https://jonathansblog.co.uk/running-opencode-in-termux-on-android — generate+commit AGENTS.md first for portable context. Actionable: YES.

## YouTube (titles/links only, via web search)
STATUS: ok via web search
- OpenCode Full Tutorial: Free Models, Skills & MCPs (Eric Tech, 2026-07-07) — https://www.youtube.com/watch?v=0xKE1UHpSfk — effort level, multi-session, share/export, Plan vs Build, AGENTS.md. Actionable: CONDITIONAL.
- OpenCode Tutorial for Beginners: Setup, Agents, Skills & MCP (Leon van Zyl, 2026-05-05) — https://www.youtube.com/watch?v=uZGDO0L-Dr4 — subagents for context-window protection, Playwright MCP auto-testing chapter. Actionable: CONDITIONAL (Playwright already tuned headless-direct on this device).
- OpenCode course from scratch: Commands, Agents, Saving tokens (midudev, 2026-05-01) — https://www.youtube.com/watch?v=ZZq4TpNgnvg — token-saving chapter at 16:53, shell mode 20:10. Actionable: CONDITIONAL.
- OpenCode Complete Guide Terminal/VSCode/Desktop (Fazt, 2026-09-11) — https://www.youtube.com/watch?v=O_OkQL7Z908 — broad feature tour. Actionable: NO.

## Cross-channel synthesis (deduped, most actionable first)
1. CONTEXT: built-in compaction (keep 15k, buffer 15-20%, background pre-summary) + optional DCP aggressive pruning (70%/35% thresholds, protect last 3 turns + user messages) + Context Mode sandboxing (-43% peak measured). One-task-one-session (/new) on quota routes.
2. TERMUX SURVIVAL: tmux + termux-wake-lock + battery-opt exclusion; phantom killer (signal 9) is the top stability risk; never npm-install opencode-ai in plain Termux (arch misdetect #21043) — bd-loser apt / proot only.
3. MCP TAX: every MCP schema is resent per turn; Code Mode (~2000 tok tool list + search()) is V2's mitigation — prefer few, direct-binary MCP servers (already done for Playwright here).
4. V2 ARCHITECTURE: one daemon, steer/queue inbox, ctrl+b backgrounding, hot-reload plugins — exploit instead of spawning per-session processes.
5. MEMORY: AGENTS.md (rules) + shared knowledge/MCP (decisions/runbooks) beats any single agent's built-in memory; Honcho plugin is the V2-native candidate.
6. WARNINGS: free Go routes swing 7-87 tok/s and Big Pickle outages recur; opencode-termux (guysoft) is stale; approval spam -> rubber-stamping; opencode.json holds live keys (600, never in git).
