# Termux/Android arm64 CLI tooling sweep - 2026-12-20 (net-new only)

Host: Termux Android arm64 (bionic), Node v26.15.0, OpenCode 2.6.3, OmniRoute localhost gateway.
Method (read-only, nothing installed): full $PREFIX/bin listing (2122 entries) + ~/.local/bin + sibling device-inventory.md (762 dpkg pkgs, Go 1.27.5 android/arm64, Rust 1.100.1, Python 3.14.10, sqlite 3.55.0). Candidate availability: termux-packages GitHub master build.sh probe for main/root/x11 repos (versions below are repo HEAD at sweep time). TUR probe paths returned nothing for all candidates - treat TUR as unconfirmed, not absent. adb-mcp: no device connected during sweep, so pm list packages could NOT be enumerated; Android-app items are marked verify-first.
Installability key: BIONIC = Termux apt pkg (aarch64-linux-android) proven class. STATIC = Go/Rust static linux-arm64 (usually runs on bionic, must smoke-test). BUILD = cargo/go/pip source build on device (cargo 1.100.1 + cmake 4.5.1 present). GLIBC-ONLY = reject for Termux native (proot only).

## 1. Process/terminal
| rsync 3.5.2 | Termux main | BIONIC | Incremental sync/backup scripting for agent-deck + repo mirrors; surprisingly absent | none (rclone is cloud-only) | ADD |
| socat 1.8.1.3 | Termux main | BIONIC | Socket relay/forwards for adb-tunnel and MCP debugging | nc/ncat present but limited | ADD |
| screen 5.0.3 | Termux main | BIONIC | - | tmux + zellij installed | REJECT |
| abduco 0.6 | Termux main | BIONIC | - | tmux/zellij | REJECT |
| dtach 0.9 | Termux main | BIONIC | - | tmux/zellij | REJECT |
| sshfs 3.7.7 | Termux root repo | ROOT+FUSE | - | Android non-root has no usable /dev/fuse for Termux | REJECT |
| unison (no main pkg found) | upstream/TUR-unconfirmed | BUILD (OCaml, heavy) | Folder sync semantics | syncthing+rclone installed | TEST |

Installed already: tmux 3.8a, zellij 0.46.1, mosh 1.4.0, autossh, lf, yazi (<- see dedupe appendix).

## 2. Supervision/automation
| cronie 1.7.2 (crond+atd) | Termux main | BIONIC | Real cron/at for OmniRoute/agent-deck maintenance jobs; wire as a termux-services (runit) service - runit+sv already installed | entr/watchexec installed but are watchers, not schedulers | ADD |
| s6 | not in main/root/x11 | BUILD | - | runit (termux-services 0.13) already supervises | REJECT |
| supervisor | not in Termux repos (pip-able) | BUILD/pip | - | runit covers it with less overhead | REJECT |
| watchdog | root-class, /dev/watchdog | ROOT | - | no root | REJECT |

Installed already: termux-services/runsv/sv, entr, watchexec (both inotify-capable on Termux fs).

## 3. Search/navigation
| ugrep 7.8.5 | Termux main | BIONIC | - | rg 16 + rga + ast-grep installed | REJECT |
| cscope 15.9 | Termux main | BIONIC | - | ast-grep/tree-sitter/ctags/codegraph installed | REJECT |
| broot 1.63.0 | Termux main | BIONIC | - | yazi/lf/eza/fd installed | REJECT |
| joshuto | not in main | BUILD (cargo) | - | yazi installed | REJECT |
| fzf-tab | zsh plugin | n/a | - | no zsh on box; fish+fzf installed | REJECT |

Installed already: ripgrep-all (rga), ast-grep (sg) 0.51.3 held (0.51.4 has no Android build), tree-sitter CLI, universal-ctags (ctags), fd, fzf, eza.

## 4. Data
| qsv | not in main/TUR-confirmed | BUILD (cargo, feature-heavy) | CSV toolkit (join/dedup) | miller 6.24 + duckdb cover most | TEST |
| visidata | pip | BUILD/pip (BIONIC-safe pure python) | Interactive CSV/TSV TUI for data audits | none installed (csvlens absent too) | TEST |
| csvlens | not in main | BUILD (cargo) | - | visidata would fill same niche | REJECT |
| xsv | not in main | BUILD (cargo) | - | miller/duckdb/qsv | REJECT |

Installed already: sqlite3 - PRESENT ($PREFIX/bin/sqlite3, pkg sqlite 3.55.0; AGENTS.md 'sqlite3 CLI missing' note is STALE), duckdb (binary present), miller (mlr) 6.24.0, jq 1.8.2, yq, dasel, jless. Note: duckdb/sqlite pkg names did not resolve in the main-repo probe (likely renamed/TUR/release-sourced) but binaries are on-device.

## 5. Diff/merge/history
| difftastic 0.72.0 | Termux main | BIONIC | Structural diff - big readability win for agent-generated code review | delta (line diff) installed, complements it | ADD |
| git-absorb 0.9.0 | Termux main | BIONIC | Auto fixup commits - perfect for multi-agent fixup workflow | git present | ADD |
| mergiraf | upstream (cargo) | BUILD (cargo 1.100.1 on device) | Syntax-aware 3-way merge driver for parallel agent worktrees (conflict pain point) | delta/difftastic do not merge | TEST |
| git-filter-repo | pip (single-file script) | BIONIC-safe | History rewrite / secret purge in local clones | none | TEST |
| git-sizer 1.6.0 | Termux main | BIONIC | Repo-bloat audit (device carries many large repos) | none | TEST |
| trufflehog | Go linux-arm64 static upstream | STATIC (probable) | - | gitleaks installed; keep scanners local either way | REJECT (overlap) |

Installed already: delta, gitleaks, git 2.56.1, git-lfs, lazygit, tig.

## 6. Snapshot/backup/sync
| kopia | Go linux-arm64 static upstream | STATIC (verify on bionic: version + tmp repo init) | Content-addressed snapshots w/ GUI-less CLI; alternative to restic/borg | restic 0.20 + borg 1.4.5 installed - only if kopia deduplication/incremental-file listing is wanted | TEST |
| zpaq 7.15 | Termux main | BIONIC | - | borg/restic cover | REJECT |

Installed already: restic 0.20.0, borgbackup 1.4.5, rclone 1.76.1, syncthing 2.2.0.

## 7. Perf/profiling/observability
| bottom (btm) | not in main/TUR-confirmed | BUILD (cargo) | Richer host monitor than htop (graphs, net, temp) | htop+procs installed - marginal | TEST |
| bandwhich | not in main/TUR-confirmed | BUILD (cargo) | Per-connection bandwidth; on Android unprivileged pcap likely limited to own/loopback traffic - falsify quickly | none | TEST |
| gping 1.21.0 | Termux main | BIONIC | Graphical ping for gateway/latency checks | ping present | TEST |
| ltrace 1:0.8.1 | Termux main | BIONIC | Library-call tracing of own processes | strace installed (syscalls); ltrace adds little | TEST |
| iftop | not in main | ROOT-class | - | needs raw-socket privileges | REJECT |
| nethogs 0.9.0 | Termux root repo | ROOT | - | non-root device path | REJECT |
| iotop | not in main | ROOT/kernel | - | Android kernel lacks task IO accounting for unpriv | REJECT |
| perf | linux-tools | GLIBC/kernel perf_event | - | perf_event_open blocked non-root on Android | REJECT |
| heaptrack | not in Termux repos | GLIBC-only desktop | - | valgrind present; proot-only at best | REJECT |
| smem | pip-able | needs /proc smaps rollup | - | procs installed | REJECT |

Installed already: hyperfine, htop, procs, dust, ncdu, lsof, strace, iperf3, valgrind.

## 8. Networking
| curlie 1.8.2 | Termux main | BIONIC | curl flags + httpie-style output | xh installed (same niche) - only if curl-compat needed | TEST |
| grpcurl 1.9.4 | Termux main | BIONIC | gRPC debugging | OmniRoute is REST; low frequency | TEST |
| httpie 3.2.4 | Termux main | BIONIC | - | xh + python httpx installed | REJECT |

Installed already: mosh, autossh, socat-see-1 (net-new), nc/ncat/netcat, websocat, xh, curl, wget (wcurl), nmap/nping, iperf3.

## 9. Shell/DX
| carapace-bin | not in main/TUR-confirmed | BUILD (cargo) | Multi-shell completions (fish/bash) for the many CLIs on this box | fish built-in completions partial | TEST |
| dotenv-linter | not in main/TUR-confirmed | BUILD (cargo, small) | .env linting - catches leaked/misnamed keys before commit (security-adjacent) | shellcheck/shfmt installed | TEST |
| nushell 0.117.0 | Termux main | BIONIC | Structured-data interactive shell | agents must stay POSIX; fish installed - interactive only | TEST |
| taskwarrior (task) | not probed in main | - | - | task-master-ai installed; different workflow | REJECT |

Installed already: atuin, starship, fish, zoxide, direnv, just, mise, shellcheck, shfmt, bun/deno/go/rust toolchains.

## 10. Local AI/inference
| whisper.cpp | not in main/TUR-confirmed | BUILD (cmake 4.5.1 present; build w/ GGML native off, smoke-test speed on phone CPU) | Offline STT (assistant voice pipeline) | termux-speech-to-text (Google recognizer via Termux:API) installed; llama-tts present | TEST |
| MLC-LLM | TVM build | heavy BUILD | - | llama.cpp + ollama installed | REJECT |

Installed already: llama-cpp (llama-cli/llama-server/llama-tts etc. in $PREFIX/bin), ollama 0.40.24 pkg (binary in $PREFIX/bin - BIONIC-proven on this device), onnxruntime (bin + torch 2.15.0 pip), Termux:API TTS/STT commands.

## 11. Android-specific
| Shizuku + rish | F-Droid (moe.shizuku.privileged.api) + rish shell script | Android app | adb-shell-from-phone without PC/wireless-adb pairing - this sweep itself was blocked by 'no devices' | adb-mcp wireless (intermittent) | TEST (verify not already installed - pm unavailable this sweep) |
| Termux:API app (com.termux.api) | F-Droid/GitHub APK | Android app | Powers all termux-* commands (battery/location/notifications for agent self-awareness) | termux-api pkg installed (commands in bin) - app presence UNVERIFIED (pm unavailable); test with termux-battery-status inside Termux | TEST-verify |
| scrcpy 5.1 | Termux x11 repo | BIONIC (X11) | - | Desktop->device tool; on-device agent value near zero vs adb-mcp/screencap | REJECT |
| droidcam | Play/F-Droid app pairing | Android app | - | no agent use case | REJECT |
| tsu | root pkg | ROOT | - | device path is non-root; plain su shim present in bin, no tsu binary found | REJECT |

Installed already: termux-api pkg (40+ termux-* commands in bin incl. battery/location/notification/speech), termux-am, adb + fastboot, adb-mcp wireless stack. pm-based app enumeration was impossible this sweep (adb: no devices/emulators found).

## 12. LSP/formatters (OpenCode accuracy)
| gopls 0.25.0 | Termux main | BIONIC | Go LSP - go 1.27.5 present but NO gopls binary found; biggest LSP gap for Go projects | none | ADD |
| marksman 2026.12.18 | Termux main | BIONIC | Markdown LSP (headings/links) for this box'+s heavy md corpus | vscode-markdown-language-server present (partial) | ADD |
| stylua 2.7.0 | Termux main | BIONIC | Lua formatter (lua 5.4 + luajit present; game-script repos) | lua-language-server installed (LSP only) | ADD |
| texlab 5.26.0 | Termux main | BIONIC | LaTeX LSP | only if LaTeX docs authored here | TEST |
| rumdl | not in main/TUR-confirmed | BUILD (cargo) | Markdown linting rules | marksman (LSP) overlaps half; biome does JS/TS | TEST |
| prettier | npm (absent globally) | npm | - | biome installed covers JS/TS/CSS/JSON formatting | REJECT |
| black | pip (absent) | pip | - | ruff 0.17.x installed (formatter-compatible) | REJECT |

Installed already: pyright, rust-analyzer, clangd (clang 21), lua-language-server, biome, ruff, bash-language-server, typescript-language-server, vscode-json/css/html-language-servers, yaml-language-server, taplo.

## Dedupe appendix - already on device (do not re-report)
tmux, zellij, mosh, autossh, bat, eza, fd, fzf, ripgrep, ripgrep-all, ast-grep, tree-sitter, universal-ctags, jq, yq, dasel, jless, miller, duckdb, sqlite3, git, delta, gitleaks, lazygit, tig, restic, borg, rclone, syncthing, hyperfine, htop, procs, dust, ncdu, lsof, strace, entr, watchexec, atuin, starship, fish, zoxide, direnv, just, mise, shellcheck, shfmt, xh, websocat, curl, wget, nmap, lf, yazi, broot-no, llama.cpp, ollama, onnxruntime, termux-api (pkg), termux-am, adb, pyright, rust-analyzer, clangd, lua-language-server, biome, ruff.
Stale-note fix: sqlite3 CLI is NOT missing (sqlite 3.55.0, $PREFIX/bin/sqlite3) - update AGENTS.md when next editing it.
Residual unknowns: Shizuku/com.termux.api app presence (needs pm via live adb or in-Termux termux-battery-status probe); TUR availability for bottom/bandwhich/qsv/mergiraf/carapace-bin/rumdl/whisper-cpp (probe inconclusive - cargo/pip routes given instead).