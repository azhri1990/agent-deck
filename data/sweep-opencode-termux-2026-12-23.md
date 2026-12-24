# Deep sweep: OPENCODE + TERMUX (2026-12-23)

Channels: GitHub API, GitLab API, Hacker News Algolia, F-Droid, Lemmy, Bluesky, Upstar, official docs (opencode.ai/docs, wiki.termux.com), web search. Reddit archive (PullPush) timed out twice - retry later. Raw JSON: sweep-opencode-termux-2026-12-23.json

## OPENCODE
- Canonical repo: anomalyco/opencode - 235.5k stars, Rust (v2 native rewrite; HN "OpenCode 2.0": ditched Electron for native Rust, up to 100x faster, 40 MB RAM). MIT.
- Older lineage: opencode-ai/opencode - 13.9k, Go, "powerful AI coding agent built for the terminal".
- Install: `curl -fsSL https://opencode.ai/v2/install | bash`; npm postinstall picks the native binary; Windows package managers unsupported.
- Ecosystem repos: awesome-opencode 11.4k; opencodex (provider proxy) 19.2k; opencode-antigravity-auth 11.2k; oh-my-opencode-slim 10.6k; dynamic-context-pruning 4.6k; opencode.nvim 3.9k; opencode-rune desktop 2.9k; opencode-openai-codex-auth 2.2k.
- HN history: launch 1274 pts; credentials-leak incident 977; 2.0 890; token overhead (7k vs Claude Code 33k) 706; Anthropic legal action 483; unauthenticated RCE 432 (cy.md/opencode-rce); "Annoying and alarming things" 420.
- Docs: config ~/.config/opencode/opencode.json(c) + project opencode.json/.opencode; schema opencode.ai/config.json; agents mode primary/subagent/all with ordered permission rules; policies (provider.use, tool.use, skill.use); skills from .claude/skills, .agents/skills, ~/.config/opencode/skills, project .opencode/skills, HTTP catalogs (index.json); MCP local/remote + OAuth (CIMD/DCR); {env:}/{file:} substitution; models from models.dev; Console + Go ($10/mo).
- GitLab: jekooo/opencode-infinite (69), nagyv/gitlab-opencode CI (59), ghavenga/opencode-memory MCP (17), gitlab-org/growth/ai/skills (7), vglafirov gitlab plugin/auth.

## TERMUX
- Core repos: termux/termux-app 67.7k (Java); termux-packages 17.6k; termux-x11 5.4k; termux-api 4.9k; proot-distro 3.7k; awesome-termux-hacking 5k; ZeroTermux fork 3.2k; Nethunter-in-Termux 3.2k; termux-desktop 2.9k.
- F-Droid: Termux + addons (:API, :Boot, :Float, :GUI, :Styling, :Tasker, :Widget), Termux Hub, Termux Vault, ReTerminal, Nix-on-Droid, Unexpected Keyboard, TermuC...
- Wiki: no FHS ($PREFIX), single-user, no setuid; server ports 8021/8080/8022; storage via termux-setup-storage (shared storage read-only, external-1 writable); cannot live on sdcard (needs ext4/f2fs); fake root = fakeroot/proot only; ps cannot see other apps (hidepid); metasploit/hydra/hashcat/sqlmap removed from repos; repo 403/404 -> termux-change-repo; >1000 packages; Android 7+; 500MB-5GB typical; `pkg` wrapper auto-switches mirrors; termux-keyring signs repos; wiki is deprecated and moving to GitHub wiki.
- GitLab: st42/termux-sudo (110), termux-mirror packages/app, proot/termux-proot.
- HN: "Termux no longer updated on Google Play" 362 pts; Android 10 execve saga 412; repo post 360.

## CROSSOVERS
- Bluesky chatter about getting OpenCode working in Termux; Upstar topic coding-agents ranks opencode among 405 repos this week.

## ROUND 2 (ecosystem widening)
### OpenCode, from opencode.ai + changelog
- Products: terminal TUI, desktop app (macOS/Windows/Linux), mobile app, web UI, SDK, Console (inference), Go subscription $10/mo. 200+ LLM providers via Models.dev incl. local models; free models need no account.
- Current line v2.6.x (v2.6.7 fix batch dated Dec 20 2026). Headline change: "Goodbye Electron: Native Desktop and Web on Rune" - Rust/Rune desktop+web, up to 100x faster, 40 MB CPU / 90 MB GPU, up to 40% smaller installers, auto-migration from v2.5.1.
- Breaking-change areas: SDK @opencode/ai, plugin host, OpenTUI; Web UI requires newer browsers; Nix flake CLI temporarily builds --skip-web-ui.
### Ecosystem repos found (GitHub)
- context-mode 44.1k (local plugin keeping tool output out of context; used on this device), wshobson/agents 44.1k (plugins for Claude Code/Codex/Cursor/OpenCode), cc-switch 163k, different-ai/openwork 24.9k ("open-source alternative to Claude Cowork, powered by opencode"), oc-plugin-rainbow 90, opencode-warcraft-notifications 67, dsh-opencode-palette 123, synthwave-themes 105.
- Termux+proot/X11 stack: DroidDesk 5.1k, tiny_container 4.5k, DSHA 4k (no-Termux Ubuntu), proot-distro 3.7k, Andronix 3.1k, AnLinux 2.4k, sabamdarif/termux-desktop 2.4k, LinuxDroidMaster/Termux-Desktops 2.3k, termux/x11-packages 657.
### Upstar coding-agents topic (week, 2026-12-23)
- Top movers include a native Rust coding-agent harness (CLI+Ratatui TUI+Tauri v2 desktop), Spanner Code Graph, Orca 207k-star bot-fleet repo, OpenAI Plugins 12.9k. opencode itself ranked in the topic (405 repos ranked this week).
### termux.dev/en front page
- Official blurb: Android terminal emulator + Linux environment, no root, APT packages. Sponsors/funders: GitHub Accelerator, GitHub Secure Open Source Fund, NLnet NGI Mobifree, Cloudflare.
### Reddit
- Both routes failed 2026-12-23: PullPush timeout, Arctic Shift HTTP 500 (their API). Retry on a later day.

