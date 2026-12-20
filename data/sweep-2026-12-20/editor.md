# Editor + code-tooling ecosystem sweep — 2026-12-20
Scope: net-new only vs already installed (vim/nvim/nano/micro/helix/emacs, tree-sitter-vim, lua-language-server,
marksman, texlab, gopls, rust-analyzer, clangd, pyright, yaml/typescript/bash/vscode-json LS, stylua, ruff,
biome, shfmt, gofmt, rustfmt, difftastic). Nothing installed during this sweep.

## Sources swept (and failures)
- GitHub search API (unauth): topics editor/neovim-plugin/file-manager/lsp/tree-sitter returned top hits
  (vscode, LazyVim, coc.nvim, yazi 44k stars, tree-sitter 27.8k, ast-grep 17.1k); subsequent queries hit
  `403 rate limit exceeded` (shared-IP unauth quota) -> fell back to websearch/webfetch for mergiraf,
  tinymist/zls, kakoune, ruby-lsp, kotlin-lsp, terraform-ls, readseek, djlint.
- GitLab API: editor/neovim/yazi/kakoune/language-server searches (low star counts; readseek lives here:
  gitlab.com/jarkkojs/readseek; mergiraf lives on Codeberg: codeberg.org/mergiraf/mergiraf).
- HN Algolia: neovim/helix/yazi/mergiraf/kakoune/zls/tinymist/ast-grep/lazygit queries (2024-2026 stories).
- Reddit Arctic Shift (`api.arctic-shift.photon-reddit.com/api/posts/search?subreddit=neovim`): attempted
  4x -> DNS failure `No address associated with hostname` on 2026-12-20; supplemented with websearch of r/neovim.
- Bluesky app.bsky.feed.searchPosts: neovim/helix/yazi/kakoune/tinymist/mergiraf (mostly noise; mergiraf
  adoption anecdotes, Neovim+AI-agent workflow posts).
- crates.io API: mergiraf, rumdl, broot, xplr, ast-grep, tinymist, dprint, readseek, tombi, mdsf, sqlfluff-lsp.
- npm registry (single-package /latest to avoid search 429): dockerfile-language-server-nodejs, astro/vue/
  svelte/prisma/sql language servers, oxlint, dprint, @tombi-toml/cli, prettierd (404).
- PyPI: sqlfluff 4.6.1, djlint 1.54.8 (2026-12-09), yamllint 1.38.0.
- Termux apt (local apt-cache, authoritative for BIONIC): zls, tinymist, helm-ls, sourcekit-lsp, kakoune,
  rumdl, oxlint/oxfmt, superhtml, asm-lsp, jq-lsp, neocmakelsp, selene, solidity-language-server, broot,
  cscope, nnn, ranger, vifm, mc, gitui, scc, nushell, typstfmt; no apt pkg for mergiraf/joshuto/terraform/nixd/sqlfluff.
- F-Droid: api/v1/search returned 404 (endpoint shape changed); website search used -> Acode IDE (GUI), Termux forks.
- Local inventory cross-checks: zig 0.17.1, dart 3.14.4 (android_arm64), swift 6.4.4, ruby 4.0.10+PRISM,
  php 8.5.14, elixir OTP29, gleam 1.19.2 (has `gleam lsp`), go 1.27.5 android/arm64, helm present,
  opentofu 1.13.12, deno 2.9.9, hadolint 2.16.1 + actionlint 1.7.12 + shellcheck 0.12.0 already installed,
  universal-ctags 6.2.1, ast-grep 0.51.3, tokei, glow, lazygit 0.68, tig, zellij 0.46.1, vale, nvim 0.13.0,
  helix 25.07.1, tree-sitter CLI 0.27.x; prettier only transitive via yaml-language-server (not a global bin);
  taplo 0.10.0, yazi 26.9.1, lf 42 already installed beyond the stated baseline; tmate absent from Termux apt;
  local kotlinc broken (`Failed to load native library: jansi... Linux/arm64`).

## Registry
Format: name | source URL | version | Termux installability | what it improves | overlap | verdict

### ADD — clean BIONIC/apt/npm/gem, no installed equivalent
| zls (Zig LSP) | https://github.com/zigtools/zls (apt: zls) | 0.17.1 | BIONIC apt | Zig goto/completion matching installed zig 0.17.1 | none (zig present, no LSP) | ADD |
| tinymist (Typst LSP) | https://github.com/Myriad-Dreamin/tinymist | 0.15.14-1 apt (crate 0.15.2) | BIONIC apt | Typst LSP + format/preview for installed typst 0.15.1 | texlab is LaTeX only | ADD |
| helm-ls | https://github.com/mrzach/herhelm-ls / apt helm-ls | 0.5.5 | BIONIC apt | Helm chart LSP; helm binary present | none | ADD |
| sourcekit-lsp | apt sourcekit-lsp (depends swift = 6.4.4) | 6.4.4 | BIONIC apt | Swift/C-family LSP matching installed swift 6.4.4 | clangd covers C/C++ only | ADD |
| rumdl | https://github.com/rvben/rumdl / apt rumdl (crates.io rumdl) | 0.4.2 | BIONIC apt | Markdown lint + format (rules/fix) | marksman = LSP/navigation only, no lint/fmt | ADD |
| dockerfile-language-server-nodejs | https://www.npmjs.com/package/dockerfile-language-server-nodejs | 0.15.0 | npm (pure JS) | Dockerfile hover/completion/diagnostics in-editor | hadolint installed = CLI lint only | ADD |
| sqlfluff | https://pypi.org/project/sqlfluff/ | 4.6.1 | pip (pure Python) | SQL lint + fix/format; no SQL tooling installed | tree-sitter-sql grammar only | ADD |
| ruby-lsp (Shopify) | https://github.com/Shopify/ruby-lsp / rubygems ruby-lsp | 0.26.11 | gem (ruby >=3.0) | Ruby LSP for installed ruby 4.0.10+PRISM | none | ADD |
| gleam lsp (wire-only) | built into installed gleam 1.19.2 (`gleam lsp`) | 1.19.2 | BIONIC (already present) | Gleam LSP in hx/nvim with zero install | none | ADD |
| dart analysis server (wire-only) | built into installed dart 3.14.4 (`dart language-server`) | 3.14.4 | BIONIC (already present) | Dart/Flutter LSP with zero install | none | ADD |

### TEST — plausible on Termux, needs a smoke build/install check
| mergiraf | https://codeberg.org/mergiraf/mergiraf | 0.20.0 (2026-09-26) | cargo (Rust+tree-sitter; prebuilt linux binaries likely GLIBC/MUSL -> build on Bionic) | Syntax-aware 3-way git merge driver; resolves conflicts difftastic cannot | difftastic installed = diff viewer, not a merge driver | TEST |
| readseek | https://gitlab.com/jarkkojs/readseek (crates.io readseek) | 0.9.13 | cargo | Structural digest with stable LINE:HASH anchors, symbol maps, AST search for coding agents — directly complements OpenCode reads; PDF/image support may pull heavy deps | overlaps ast-grep/ctags partially; agent-anchor angle is distinct | TEST |
| kakoune + kakoune-lsp | https://github.com/mawww/kakoune | kakoune 2026.05.21-1 apt; kakoune-lsp 22.0.0 apt | BIONIC apt | Selection-first modal editing; different muscle model from helix/nvim, useful cross-check editor | helix/nvim/micro already cover daily editing; learning cost | TEST |
| broot | https://github.com/Canop/broot (apt broot, crates 1.63.0) | 1.63.0 | BIONIC apt / cargo | Tree-style directory navigation + fuzzy size search | yazi 26.9.1 + lf 42 installed (file managers) | TEST |
| xplr | https://github.com/sayanarijit/xplr (crates xplr 1.2.2) | 1.2.2 | cargo | Lua-extensible terminal file-manager toolkit | yazi overlap high | TEST (low priority) |
| oxlint + oxfmt | https://github.com/oxc-project/oxc (npm oxlint 1.98.0 has binding-android-arm64; apt oxlint/oxfmt 1.98.0) | 1.98.0 | BIONIC apt or npm (android-arm64 binding verified) | Faster JS/TS lint (oxlint) + format (oxfmt) than biome | biome 2.6.11 installed covers JS lint/fmt | TEST |
| tombi | https://github.com/tombi-toml/tombi (npm @tombi-toml/cli 1.12.1) | 1.12.1 | cargo only — npm ships linux/darwin/win + linux-musl binaries, NO android-arm64 binding (would fail on Bionic) | TOML formatter/linter/LSP with stricter rules | taplo 0.10.0 installed (TOML LSP/toolkit) | TEST (cargo build only) |
| dprint | https://github.com/dprint/dprint (crates/npm 0.67.1; npm has @dprint/android-arm64) | 0.67.1 | npm (android-arm64 verified) or cargo | Pluggable formatter platform (many languages incl. TOML/SQL/markdown plugins) | biome/prettier(transitive)/deno fmt overlap | TEST |
| djlint | https://pypi.org/project/djlint/ | 1.54.8 (2026-12-09) | pip | HTML-template (Jinja/Django/Nunjucks/Go templates) lint+format | superhtml (below) overlaps in HTML space | TEST |
| yamllint | https://pypi.org/project/yamllint/ | 1.38.0 | pip | Opinionated YAML lint rules/fix | yaml-language-server installed (LSP, no strict lint) | TEST |
| terraform-ls | https://github.com/hashicorp/terraform-ls | 0.39.1 (2026-10-28) | go install (go 1.27.5 android/arm64 present; release linux-arm64 binaries likely static but go-install is the safe path) | Terraform/HCL LSP for installed opentofu 1.13.12 | none; tofu binary has no LSP | TEST |
| sqls (alt: sql-language-server npm 1.7.1) | https://github.com/sqls-server/sqls | latest via go install | go install / npm | SQL LSP with DB schema completion | sqlfluff (lint) complementary, not overlapping | TEST (pick one) |
| elixir-ls | https://github.com/elixir-lsp/elixir-ls | 0.31.0 (2026-06-09, Elixir 1.20/OTP29) | build from source with mix (Elixir/OTP29 installed) | Elixir LSP + debugger | none | TEST (build time) |
| phpactor | https://github.com/phpactor/phpactor | 2026.11.22.0 | phar/PHP (php 8.5.14 installed; phpactor.phar is pure PHP) | PHP LSP/indexing/rename | none (intelephense is proprietary) | TEST |
| superhtml | apt superhtml | 0.7.1 | BIONIC apt | HTML templating (Alpine/htmx) LSP + formatter/linter | djlint overlaps HTML templates | TEST (pick per stack) |
| asm-lsp / jq-lsp / neocmakelsp / selene / solidity-language-server | apt asm-lsp 0.10.1-1, jq-lsp 0.1.19-1, neocmakelsp 0.12.0, selene 0.33.0, solidity-language-server 0.1.38 | as listed | BIONIC apt | Niche LSPs: asm, jq, CMake, Lua lint (selene complements stylua+lua-ls), Solidity | none installed for these languages | TEST (bundle, low cost) |
| astro/vue/svelte/prisma language servers | npm @astrojs/language-server 2.17.4; @vue/language-server 3.4.3; svelte-language-server 0.19.2; @prisma/language-server 31.13.0 | as listed | npm (pure JS) | Framework LSPs for web stacks (StreamHub/SG-Streets JS/TS work) | typescript-language-server covers plain TS only | TEST |
| nvim AI/modal plugins: snacks.nvim, flash.nvim, oil.nvim, trouble.nvim; avante.nvim / codecompanion.nvim | https://github.com/folke/snacks.nvim etc.; https://github.com/avante-corp/avante.nvim; https://github.com/olimorris/codecompanion.nvim | rolling (Pure Lua; avante needs native lib build) | npm-free Lua plugins (lazy.nvim) | Snacks/flash/oil/trouble = navigation/diagnostics UX; avante/codecompanion = in-editor AI sidebars | OpenCode TUI already the primary AI agent; avante overlaps heavily, snacks/flash overlap is UX-only | TEST (snacks/flash/oil first; avante last) |
| missing tree-sitter grammars (zig, nix, typst, gleam, elixir, ruby...) | helix/nvim runtime grammar builds; apt provides only 23 tree-sitter-* grammars | rolling | gcc build via editor runtime (tree-sitter CLI 0.27 installed) | Highlighting/indentation for ADD-list languages | tree-sitter-vim installed covers vimscript only | TEST (grammar-only, no new binary) |
| mdsf | https://github.com/hougesen/mdsf (crates mdsf 0.12.1) | 0.12.1 | cargo | Formats code fences inside markdown | rumdl covers md lint/fmt but not fence bodies | TEST (low priority) |

### SKIP / REJECT — overlap, wrong platform, or not net-new
| Lapce / Zed / VS Code / MarkText / AFFiNE | GUI editors | GLIBC-ONLY (GUI, linux/glibc builds) | overlap Termux terminal flow entirely | REJECT |
| intelephense (PHP LSP) | proprietary npm server | npm but closed-source licence | phpactor is the free alternative | REJECT |
| kotlin-lsp (JetBrains) / fwcd kotlin-language-server | https://github.com/Kotlin/kotlin-lsp | v262.x | GLIBC/JVM-IntelliJ heavyweight; fwcd deprecated upstream; local kotlinc already broken on arm64 (jansi native lib) | SKIP |
| nixd / nil (Nix LSP) | https://github.com/nix-community/nixd | rolling | No nix available in Termux apt; nixd is heavy C++/Meson | SKIP (revisit if nix work starts) |
| joshuto / nnn 5.3 / ranger 1.9.4 / vifm 0.14.5 / mc 4.8.33 | file managers (apt/cargo) | BIONIC apt / cargo | yazi + lf + broot(TEST) saturate terminal file management | SKIP |
| gitui 0.28.1 apt / tig | git TUIs | BIONIC apt | lazygit 0.68 + tig 2.6.1 already installed | SKIP |
| scc 4.1.0 apt | code counter | BIONIC apt | tokei 15.0.0 installed | SKIP |
| cscope 15.9-2 apt | code browser | BIONIC apt | universal-ctags 6.2.1 installed and superior; ast-grep covers structural search | SKIP |
| typstfmt 0.2.10-1 apt | Typst formatter | BIONIC apt | tinymist (ADD) includes formatting | SKIP |
| nushell 0.117 apt | shell | BIONIC apt | shell, not editor tooling; zellij/bash already in flow | SKIP |
| tmate | pair-programming tmux fork | not in Termux apt (checked) | zellij 0.46.1 installed covers multiplexer/pair workflows | SKIP |
| Acode IDE (F-Droid com.foxdebug.acode) | https://f-droid.org/en/packages/com.foxdebug.acode | rolling | Android GUI IDE app, separate from Termux/OpenCode agent flow | SKIP |
| SpaceVim / LazyVim / coc.nvim | nvim distros/LSP clients (GitHub topics rankers) | Lua/npm | nvim 0.13 + nvim-lspconfig + OpenCode already cover; distro swaps are churn | SKIP |
| prettierd | npm lookup 404 (2026-12-20) | n/a | biome + dprint(TEST) + deno fmt cover formatting | SKIP |
| aider / crush / codex / gemini-cli et al. | editor-adjacent AI agents | already installed/wired via OmniRoute (see AGENTS.md) | duplicates OpenCode agent role | SKIP (already in stack) |
| sqlfluff-lsp crate 0.6.1 | crates.io | cargo | sqlfluff pip (ADD) is the canonical tool; crate is a thin wrapper | SKIP |

## Notes
- No installs performed. Versions are as reported by apt/crates/npm/PyPI/web on 2026-12-20; GitHub API was rate-limited after 4 unauthenticated search calls (403) and Reddit Arctic Shift DNS failed repeatedly — both noted above rather than silently dropped.
- Local surprises worth recording: hadolint/actionlint/shellcheck/taplo/yazi/lf/ast-grep were already present beyond the stated baseline; gleam and dart ship their LSPs in-binary (zero-install ADDs); kotlinc is broken on-device (jansi native lib) which kills kotlin-lsp enthusiasm; tombi and oxlint differ sharply on Android support (tombi npm: no android-arm64 binding; oxlint npm: binding-android-arm64 present).
