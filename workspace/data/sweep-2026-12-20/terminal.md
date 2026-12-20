# Terminal ecosystem sweep - 2026-12-20

Target: OpenCode AI agent in Termux/Android arm64 (bionic). No installs performed by this sweep.
Requested path: /data/data/com.termux/files/home/agent-deck/data/sweep-2026-12-20/terminal.md (deck_fs_write confined to workspace root agent-deck/workspace; file delivered at workspace/data/sweep-2026-12-20/terminal.md, same pattern as sibling socials.md - parent to collect/move).
Method note: librarian subagent had no shell (ctx_execute shell denied; Code-Mode fetch + file glob used). Local installed-check = glob of $PREFIX/bin, ~/.local/bin, python3.14 site-packages. Parent evidence in PROGRESS.md (same dir) overrides where noted.

## Local probe (glob, 2026-12-20)
FOUND in $PREFIX/bin (beyond brief list): fish, eza, starship, zoxide, atuin, yazi, lf, asciinema, procs, htop, dust, ncdu, tldr, direnv, lnav, tig, lazygit, difft, sd, hyperfine, entr, vhs, ttyd, runsv (runit), termux-clipboard-get/set, termux-notification, script. Claimed+found: tmux, zellij, mosh.
MISSING: zsh, nu/nushell, screen, abduco, dtach, xonsh, elvish, osh, oh-my-posh, pet, mcfly, vifm, joshuto, xplr, moar, gitui, gum, chezmoi, expect, unbuffer, ttyrec, dinit, s6-svscan, herdr, sesh, navi, broot, ranger, nnn, btop, btm/bottom, gdu, tealdeer (tldr present), carapace, pm2, tmuxp, murex, wezterm, alacritty, kitty, ghostty, agg, supervisord, sk, percol, dua, tailspin, multitail, most, fasd. socat: see conflict note.
Python sys-packages glob: pexpect, pyte, textual, xonsh NOT in python3.14 site-packages.
CONFLICT: PROGRESS.md line 13 says parent installed socat 1.8.1.3 (verified PATH) this turn; glob here finds no socat in $PREFIX/bin. Treat socat as handled/re-verify, not net-new.

## Sources swept (status from this subagent egress)
- GitHub search API topics: terminal (40676), terminal-emulator (1915), tui (23211), tmux (8064); search agent multiplexer terminal (351), rmux, umux (0). Sequential batches, no 403 observed.
- GitHub repos/releases: herdrdev/herdr v0.9.5, Helvesec/rmux v0.11.0, Gaurav-Gosain/tuios v0.13.3, joshmedeski/sesh (+release v2.38.0), agent-of-empires.
- GitLab API projects search terminal/tui: 200, low signal (cbonsai, distrobox, tuir, TermOne Plus mirror).
- npm registry: keyword searches (multiplexer, tui, prompt, recorder, tmux session) + specific metadata (node-pty, @xterm/xterm, pm2, wetty, mmux-cli, numux, openmux, hive, ccnest-cli).
- crates.io: keyword searches + specific (nushell, navi, broot, mcfly, xplr, atuin; carapace-bin crate 404).
- PyPI: asciinema, xonsh, textual, rich, prompt-toolkit, pexpect, pyte, libtmux, tmuxp, supervisor, ptpython, ipython, paramiko, fabric.
- F-Droid: search API /api/v1/search and /api/v1/apps/<id> return 404 (endpoint moved); HTML search 200 yielded ids (com.termoneplus, com.termux.*, com.rk.terminal, io.paperterm.app, com.terminator.app, com.thothterm.*).
- Termux apt: Packages.gz 200 but runtime lacks DecompressionStream; used termux-packages tree HEAD probes (46 pkgs) + raw build.sh versions (20 pkgs).
- Hacker News Algolia: terminal multiplexer / tmux alternative agent terminal / asciinema recorder.
- Reddit Arctic Shift: api subdomain DNS ENOTFOUND here; alt host works but query= intermittent 422; unfiltered latest fetched r/termux (no terminal titles latest 20), r/commandline (10 matched, tiny scores).
- Lemmy lemmy.world: UP 200, federated search low signal.
- Bluesky: 403 from subagent egress all routes; parent PROGRESS.md round 3 verifies searchPosts works from main session.
- dev.to API tag terminal/cli: 200 (umux 2.0 lead; tmux+Claude ping article).
- Product Hunt RSS developer-tools: 200, no terminal items in window.

## Registry - multiplexers and session managers
Format: name | source | version | Termux installability | improves | overlap with installed | verdict

- herdr | https://github.com/herdrdev/herdr | v0.9.5 | Rust; release asset herdr-linux-aarch64 (libc unstated) + documented cargo build --release / install.sh | agent-native multiplexer: persistent panes, agent-state awareness, socket API | tmux+zellij installed but neither agent-purpose | TEST (try aarch64 binary; cargo fallback)
- rmux | https://github.com/Helvesec/rmux | v0.11.0 | Rust; rmux-0.11.0-linux-aarch64.tar.gz + deb/rpm aarch64; cargo source | programmable multiplexer, typed SDK (Playwright-style) + Python SDK; drive CLI/TUI from code | tmux control-mode overlap, SDK differentiator | TEST
- sesh | https://github.com/joshmedeski/sesh | v2.38.0 | Go; sesh_Linux_arm64.tar.gz (GoReleaser static likely) / go install; not in termux apt | smart tmux session manager: fzf picker, zoxide jump, config sessions | tmux+fzf+zoxide installed; glue only | TEST
- tuios | https://github.com/Gaurav-Gosain/tuios | v0.13.3 | Go; Linux_arm64 tarballs sketch/tml/tplot/tuios-ghostty (static likely); brew path glibc | Go terminal window manager tracking agents: tiling, workspaces, sessions | tmux/zellij/herdr overlap | TEST
- agent-of-empires (aoe) | https://github.com/agent-of-empires/agent-of-empires | pushed 2026-12-20 | Rust; binary GLIBC>=2.28 only (install.sh enforces); cargo build required | TUI+web manager for many Claude/OpenCode agents, mobile access | OpenCode native sessions overlap | TEST (cargo only)
- tmuxp | https://pypi.org/project/tmuxp/ | 1.84.0 | pip pure python (tmux present); not in termux apt | YAML session layouts recreate agent fleets | tmux installed | TEST
- libtmux | https://pypi.org/project/libtmux/ | 0.70.0 | pip | programmatic tmux API (tmuxp foundation) | tmux installed | TEST (with tmuxp)
- mmux-cli | https://www.npmjs.com/package/mmux-cli | 0.13.23 | npm pure JS zero deps node>=16 | persistent multiplexer for AI agents/dev processes | tmux/herdr overlap; young unvetted, sandbox eval only | TEST (low priority)
- abduco | https://github.com/martanne/abduco via termux apt | 0.6 apt | BIONIC apt | minimal detachable PTY sessions without mux server | tmux/zellij overlap; lighter agent PTY plumbing | ADD
- dtach | termux apt | 0.9 apt | BIONIC apt | detach/reattach PTY via unix sockets | same as abduco | ADD
- herdr-annotate | https://github.com/plannotator/herdr-annotate | pushed 2026-12-17 | Rust herdr plugin | annotate terminal/agent text inside herdr | contingent on herdr | SKIP (contingent)
- nodeterm | https://github.com/eneskirca/nodeterm | release badge | Electron desktop AppImage/deb/dmg GLIBC GUI | tmux-backed agent terminal manager desktop | tmux installed | REJECT (GUI desktop)
- tty7 | https://github.com/l0ng-ai/tty7 | release badge | Rust native linux GUI build glibc likely | terminal outlives window; agents drive agents | tmux overlap + GUI | REJECT (headless Termux)
- ThinkTerm | https://github.com/RoversX/ThinkTerm | - | Rust wezterm fork heavy GUI cargo build | built-in mux sessions survive close; SSH/mosh | tmux/mosh overlap | REJECT (GUI weight)
- unpeel | https://unpeel.com | - | mac/win installer; linux assumes systemd --user | always-on agent mux server | tmux overlap; no systemd | REJECT
- cmux | https://github.com/manaflow-ai/cmux | pushed 2026-12-20 | macOS Swift/Ghostty | vertical tabs, agent notifications | none | REJECT (mac only)
- wmux | https://github.com/amirlehmam/wmux | - | Windows TypeScript | Windows terminal multiplexer for AI agents | none | REJECT (platform)
- omux | https://github.com/onurozcan/omux | - | macOS Swift | Mac multiplexer for coding agents | none | REJECT (platform)
- termio | https://github.com/termio-sh/termio | - | Swift terminal-first agentic dev env | build for CLI/TUI agents | none | REJECT (platform)
- Orca | https://github.com/stablyai/orca | pushed 2026-12-20 | TypeScript Electron desktop | run bot fleet on own subscriptions | OpenCode/agent-deck overlap | SKIP (desktop GUI)
- EternalTerminal | https://github.com/MisterTea/EternalTerminal | pushed 2026-12-15 | C++ source build possible | reconnectable roaming shell | mosh installed | SKIP
- numux | https://www.npmjs.com/package/numux | 2.20.0 | npm bun>=1 + @opentui/core native | mux with dependency orchestration | bun-android FFI friction | SKIP
- openmux | https://www.npmjs.com/package/openmux | 0.3.168 | npm bun + @opentui native | master-stack tiling mux | same friction | SKIP
- hive | https://www.npmjs.com/package/@codefrontlabs/hive | 0.6.2 | npm JS zero deps | multiplexer for AI coding agents | unvetted young | SKIP
- ccnest-cli | https://www.npmjs.com/package/ccnest-cli | 0.1.79 | npm JS | Claude-aware mux prefix-less splits | claude-centric young | SKIP
- aimux | https://www.npmjs.com/package/@brimveyn/aimux | 1.29.0 | npm | parallel AI CLIs side-by-side | tmux overlap | SKIP
- screen (GNU) | termux apt | 5.0.3 apt | BIONIC apt | legacy detachable sessions | tmux installed | SKIP

## Registry - shells, prompt, history, completions, clipboard

- nushell | https://github.com/nushell/nushell via termux apt | 0.117.0 apt | BIONIC apt (tree HEAD 200; crates.io nushell@0.0.0 is placeholder, ignore) | structured-data shell: typed pipelines/JSON output, carapace completions; strong for human+scripted agent shell work | bash+fish installed; keep bash as agent default, nu alongside | ADD
- zsh | https://www.zsh.org via termux apt | 5.9.3 apt | BIONIC apt | unlock zsh plugin ecosystem (autosuggestions, fzf-tab, atuin integration) | fish installed; bash default | ADD (apt, low risk)
- elvish | https://github.com/elves/elvish via termux apt | 0.21.0 apt | BIONIC apt | expressive eval shell with namespaces | bash/fish/nu cover needs | SKIP
- xonsh | https://xon.sh (PyPI xonsh) | 0.25.0 PyPI | pip pure-python; NOT in termux apt (tree 404), NOT in sys-packages glob | Python-powered shell: exec/python capture in shell scripts, handy for agent scripting | python 3.14 stack installed | TEST (pip, throwaway venv first)
- murex | https://github.com/murex/murex | - | Go source build possible; NOT in termux apt (tree 404) | structured shell | nushell covers | SKIP
- oil (osh) | https://github.com/oilshell/oil | - | Termux availability NOT probed in this sweep | bash-compat shell with strict mode/parsing | bash installed | SKIP (unprobed, niche)
- oh-my-posh | https://ohmyposh.dev via termux apt | 33.4.2 apt | BIONIC apt | cross-shell prompt themes/segments | starship installed | SKIP
- ohmyzsh | https://github.com/ohmyzsh/ohmyzsh | pushed 2026-12-16 | git clone, requires zsh (absent) | zsh framework, 600+ plugins | heavy; atuin+starship+fzf already | SKIP
- zsh-autosuggestions | https://github.com/zsh-users/zsh-autosuggestions | - | git clone zsh plugin (contingent on zsh ADD) | ghost-text fish-style suggestions | fish installed has this builtin | TEST (contingent zsh)
- fzf-tab | https://github.com/Aloxaf/fzf-tab | pushed 2026-06-04 | git clone zsh plugin (contingent on zsh) | replace zsh completion menu with fzf | fzf installed | TEST (contingent zsh)
- powerline | https://github.com/powerline/powerline | pushed 2026-03-11 | pip python | statusline/prompt for vim/shells | starship installed | SKIP
- tmux-powerline | https://github.com/erikw/tmux-powerline | pushed 2026-12-02 | bash scripts | hackable tmux statusbar segments | starship/tmux themes | SKIP
- catppuccin-tmux | https://github.com/catppuccin/tmux | pushed 2026-10-15 | tmux theme config | cosmetic tmux theme | none | SKIP
- gpakosz/.tmux | https://github.com/gpakosz/.tmux | pushed 2026-10-21 | shell config dotfiles | opinionated pretty tmux config | tmux installed | SKIP
- navi | https://github.com/denisidoro/navi via termux apt | 2.24.0 apt/crates | BIONIC apt | interactive cheatsheet snippets via fzf - reusable agent prompt/command library | fzf installed | TEST
- pet | https://github.com/knqyf263/pet via termux apt | 1.0.1 apt | BIONIC apt | snippet manager with fzf/editor sync | navi overlaps | TEST (minor, pick one of navi/pet)
- mcfly | https://github.com/cantino/mcfly (crates) | 0.9.4 crates | cargo source build | NN-ranked ctrl-r history search | atuin installed (found) | SKIP
- carapace | https://carapace-sh.github.io/carapace-bin/ via termux apt pkg carapace | 1.8.6 apt | BIONIC apt (carapace-bin tree 404; crates carapace-bin 404 - apt pkg is the binary) | multi-shell completions (bash/zsh/fish/nu/powershell) incl. subcommand completion for agent CLIs | fish/zsh builtin completions partial | TEST
- tmux-yank | https://github.com/tmux-plugins/tmux-yank | pushed 2024-03-24 | shell plugin (tpm/git clone) | copy tmux buffer to system clipboard (OSC52/termux-clipboard backend) | termux-clipboard-* installed directly | TEST (tiny)
- starship/atuin | already installed (glob FOUND) - not net-new | - | - | prompt/history already covered | - | SKIP (installed)

## Registry - file managers, process/log viewers, pagers, recorders

- broot | https://github.com/Canop/broot via termux apt | 1.63.0 apt/crates | BIONIC apt | fuzzy tree navigation with verbs | yazi+lf installed | SKIP
- nnn | https://github.com/jarun/nnn via termux apt | 5.3 apt | BIONIC apt | tiny unorthodox file manager, plugins | yazi+lf installed | SKIP
- ranger | termux apt | apt version not fetched | BIONIC apt | python curses file manager | yazi+lf installed | SKIP
- vifm | termux apt | apt version not fetched | BIONIC apt | vi-like dual-pane manager | yazi+lf installed | SKIP
- superfile | https://github.com/yorukot/superfile | pushed 2026-12-07 | Go source build | fancy modern terminal file manager, hotkeys/panels | yazi installed | SKIP
- xplr | https://github.com/sayanarijit/xplr (crates) | 1.2.2 crates | cargo source; NOT in termux apt (tree 404) | hackable minimal FM with lua modes | yazi installed | SKIP
- btop | https://github.com/aristocratos/btop | - | NOT in termux apt (tree 404); C++ source build | pretty resource monitor | htop+procs installed | SKIP
- bottom (btm) | https://github.com/ClementTsang/bottom | - | NOT in termux apt (tree 404); cargo source | cross-platform process/widget monitor | htop+procs installed | SKIP
- witr | https://github.com/pranshuparmar/witr | pushed 2026-12-19 | Go source build (bionic-src probable) | why-is-this-running: trace process/port/container/file to ancestry - agent debugging aid | procs installed (partial overlap: port-to-pid) | TEST
- goaccess | https://goaccess.io via termux apt | 1.13.1 apt | BIONIC apt | real-time web access-log analyzer TUI (vs generic log view) | lnav installed (different job) | TEST
- multitail | termux apt | apt version not fetched | BIONIC apt | multi-pane log tailing | lnav installed | SKIP
- tailspin | https://github.com/loichyan/tailspin | version unverified (crates search noise) | cargo source | colorized/highlighted tail streaming | lnav+rg installed | SKIP
- moar | https://github.com/walles/moar | - | NOT in termux apt (tree 404); Go source build | less replacement with syntax paging | bat+less installed | SKIP
- most | termux apt | apt version not fetched | BIONIC apt | pager with multi-window | less installed | SKIP
- dua | https://github.com/Byron/dua-cli via termux apt | 3.2.0 apt | BIONIC apt | disk usage explorer TUI | dust+ncdu installed | SKIP
- gitui | https://github.com/gitui-org/gitui via termux apt | 0.28.1 apt | BIONIC apt | fast Rust git TUI | lazygit+tig installed | SKIP
- dive | https://github.com/wagoodman/dive | pushed 2026-12-07 | Go build | explore docker image layers TUI | tangential to terminal-shell core | SKIP
- agg | https://github.com/asciinema/agg via termux apt | 1.9.0 apt | BIONIC apt (Rust) | asciinema cast to SVG/GIF for docs/reports - single-purpose, no ffmpeg chain | asciinema+vhs installed (agg lighter/faster for stills) | TEST
- ttyrec | termux apt | apt version not fetched | BIONIC apt | legacy tty recorder/player | asciinema+script installed | SKIP
- svg-term-cli | https://www.npmjs.com/package/svg-term-cli | 2.1.1 npm | npm JS | terminal session to animated SVG | agg overlaps | SKIP
- terminalizer | https://www.npmjs.com/package/terminalizer | 0.12.0 npm | npm JS | record terminal to GIF/web player | agg/vhs overlap | SKIP
- asciinema-player | https://www.npmjs.com/package/asciinema-player | 3.19.0 npm | npm web library | embed cast player in web pages | agent-deck web UI dev only | SKIP
- extra-asciinema | https://www.npmjs.com/package/extra-asciinema | 1.3.2 npm | npm JS | programmatic asciinema generation | asciinema installed | SKIP

## Registry - PTY/daemon plumbing, libraries, GUI terminals, Android apps, unverified leads

- expect | https://core.tcl-lang.org/expect via termux apt | 5.45.4 apt | BIONIC apt (ships unbuffer) | drive interactive CLIs over PTY, unbuffered output capture - core agent-shell reliability | tmux capture-pane alternative; script installed | ADD
- socat | https://www.dest-unreach.org/socat/ via termux apt | 1.8.1.3 apt | BIONIC apt | socket/PTY/file/process plumbing and bridges | CONFLICT: parent PROGRESS.md claims installed+verified; glob here absent - re-verify | SKIP (handled/conflict)
- pexpect | https://pexpect.readthedocs.io/ (PyPI) | 4.9.0 PyPI | pip pure python (not in sys-packages) | spawn/drive expect-style PTY automation from Python agent scripts | expect apt overlaps; python-native wins in agent code | TEST
- pyte | https://github.com/selectel/pyte (PyPI) | 0.8.2 PyPI | pip pure python | headless VT100 screen model - scrape pane/PTY output as structured screen | tmux capture-pane overlaps | TEST
- node-pty | https://www.npmjs.com/package/node-pty | 1.1.0 npm | npm native build on bionic (node-gyp; slow, may need python/make - both present) | PTY for Node web-terminal/agent-deck-class projects | agent-deck already uses python pty server-side | TEST (dev only)
- supervisor | https://supervisord.org (PyPI) | 4.3.0 PyPI | pip | python daemon process manager (runit-style groups) | runsv(runit)+cronie present per PROGRESS | TEST (minor; only if runit ergonomics insufficient)
- pm2 | https://www.npmjs.com/package/pm2 | 7.1.4 npm | npm (native deps risk on bionic) | Node process manager/cluster | runit/supervisor overlap | SKIP
- dinit | https://github.com/davmac314/dinit | - | NOT in termux apt (tree 404); C++ source build possible | modern service manager (PID1-grade) | runit present; Termux has no PID1 role for it | SKIP
- s6 | https://skarnet.org/software/s6/ | - | NOT in termux apt (tree 404); execline IS in apt alone | supervised service tree (s6-svscan etc.) | runsv present; offline-build friction | SKIP
- runit/termux-services | already present (runsv glob FOUND; crond per PROGRESS) | - | BIONIC installed | daemon supervision backbone | - | SKIP (installed)
- wetty | https://www.npmjs.com/package/wetty | 5.1.0 npm | npm JS | web+TTY browser terminal | ttyd installed | SKIP
- ratatui | https://github.com/ratatui/ratatui (crates) | 0.30.2 crates | cargo library | Rust TUI framework (build-time only) | rust stack present | SKIP (library)
- textual | https://github.com/Textualize/textual (PyPI) | 8.2.8 PyPI | pip (not in sys-packages) | Python TUI app framework | rich/python stack | SKIP (library)
- rich | https://github.com/Textualize/rich (PyPI) | 15.0.0 PyPI | pip (likely present via venvs) | terminal formatting library | - | SKIP (library)
- bubbletea | https://github.com/charmbracelet/bubbletea | pushed 2026-12-16 | Go module | Go TUI framework | go stack present | SKIP (library)
- ink | https://www.npmjs.com/package/ink | 8.0.0 npm | npm JS | React for CLI TUIs | node stack present | SKIP (library)
- @xterm/xterm | https://www.npmjs.com/package/@xterm/xterm | 6.0.0 npm | npm JS | browser terminal frontend | agent-deck web UI consideration | SKIP (library)
- terminal-kit / blessed | https://www.npmjs.com/package/terminal-kit https://www.npmjs.com/package/blessed | 3.1.4 / 0.1.81 npm | npm JS | legacy Node TUI libs | ink/@opentui newer | SKIP (library)
- reedline | https://github.com/nushell/reedline (crates) | 0.54.0 crates | cargo (nushell line editor) | Rust readline | inside nushell | SKIP (library)
- wezterm | https://github.com/wezterm/wezterm | pushed 2026-12-18 | Rust GPU terminal+mux; linux builds glibc/GUI | GPU terminal emulator with built-in mux | tmux installed; no display in Termux agent | REJECT (GUI/glibc)
- alacritty | https://github.com/alacritty/alacritty | pushed 2026-12-10 | Rust OpenGL terminal; linux glibc binaries | GPU terminal | same | REJECT (GUI/glibc)
- kitty | https://github.com/kovidgoyal/kitty | - | glibc/GPU desktop binary | GPU terminal w/ kittens | same | REJECT (GUI/glibc)
- ghostty | https://github.com/ghostty-org/ghostty | - | Zig desktop builds | native GPU terminal | same | REJECT (GUI/platform)
- rio | https://github.com/raphamorim/rio | pushed 2026-12-20 | Rust GPU desktop/browser terminal | hardware-accelerated terminal | same | REJECT (GUI)
- Tabby | https://github.com/Eugeny/tabby | pushed 2026-12-18 | Electron TypeScript desktop | SSH/terminal workspace | same | REJECT (GUI desktop)
- Warp | https://github.com/warpdotdev/warp | pushed 2026-12-19 | Rust agentic desktop env (mac/linux GUI) | AI-native terminal IDE | OpenCode overlap; GUI | REJECT (GUI/product)
- TermOne Plus (F-Droid) | https://f-droid.org/en/packages/com.termoneplus (GitLab termapps/termoneplus) | F-Droid listing | Android GUI app | alternative Android terminal with plugin support | Termux app is the environment itself | SKIP (GUI alternative, not shell tooling)
- rk-terminal/paperterm/terminator/thothterm (F-Droid) | https://f-droid.org/en/packages/com.rk.terminal https://f-droid.org/en/packages/io.paperterm.app https://f-droid.org/en/packages/com.terminator.app https://f-droid.org/en/packages/com.thothterm.debian | F-Droid listings | Android GUI apps | distro/terminal GUI apps | Termux app covers | SKIP
- umux 2.0 | https://dev.to/crystalplatforms/umux-20-agents-view-unread-markers-the-livebar-4j2n | 2.0 claimed | UNVERIFIED: GitHub search umux in:name agents = 0 results | agents-view multiplexer w/ unread markers | herdr/rmux leads cover | SKIP (unverified lead)
- Corgi | https://news.ycombinator.com/item?id=50214373 (HN 2026-10-23) | - | UNVERIFIED in this sweep (no repo fetched) | agent+terminal multiplexer | herdr lead | SKIP (HN lead only)
- Boo | https://news.ycombinator.com/item?id=48496250 (HN 2026-06-11) | - | libghostty-based; zig build heavy | screen-style multiplexer on libghostty | screen/tmux | SKIP (HN lead, heavy build)
- Rmux alternate (salesforce/rmux Go redis mux, lassejlv tiny rust) | https://github.com/salesforce/rmux | - | name collision | unrelated redis/tiny muxes | Helvesec/rmux is the relevant rmux | SKIP (name collision)
- Gitunia / unnamed Rust terminal / DatabaseTUI / easyli | Reddit r/commandline via Arctic Shift 2026-12-16/17 (scores 0-1) | - | unverified repos | git TUI / terminal emulator / SQL IDE+MCP / Debian toolkit | lazygit/DB tools; newborn posts | SKIP (leads, tiny scores)

## Notes
- Parent PROGRESS.md (same dir) records: socat+cronie+rsync installed round 1; opencode-pty has NO android-arm64 build (win32/darwin/linux-gnu/musl only) so its warnings are structural - node-pty TEST above is the npm-side PTY option, not a fix for opencode-pty.
- Daemon landscape on device already: runit (runsv found) + cronie (per PROGRESS) + termux-services. That is why dinit/s6/supervisor/pm2 mostly SKIP.
- Clipboard path already complete: termux-clipboard-get/set found in $PREFIX/bin; tmux-yank TEST is only about capturing from inside tmux buffers.
- GUI terminals (wezterm/alacritty/kitty/ghostty/rio/Tabby/Warp/Hyper/eDEX-UI/oxideterm/pebrel/ratty) all REJECT for this target: AGENT runs headless in Termux; only Termux:X11/proot paths exist and they cost more than tmux/zellij/herdr-class muxes return.
- Young npm agent-mux packages (mmux-cli TEST low, hive/ccnest/aimux/numux/openmux SKIP) are supply-chain-unvetted; prefer Rust/Go muxes above.

## Verdict counts (computed at concat)
Registry rows approx: 122 | ADD: 5 | TEST: 22 | SKIP: 61 | REJECT: 15
Build parts terminal-p*.md in this dir are concat sources (stubbed after merge).
