# JARVIS

A mobile-first control plane for this device's AI stack: OmniRoute as the cloud
gateway, Ollama as the local fallback, and a chat UI you can use from the phone or any
browser on the LAN.

## What it is

```
browser / phone PWA
   └── JARVIS server (python3 server.py --port 8099, stdlib only)
        ├── /api/models  → OmniRoute  http://127.0.0.1:20128/v1/models
        ├── /api/local   → Ollama     http://127.0.0.1:11434/api/tags
        ├── /api/usage   → ~/.omniroute/storage.sqlite (read-only aggregates)
        └── /api/chat    → OmniRoute /v1/chat/completions
                           ↳ on any failure: Ollama /api/chat (local model)
```

The "unlimited tokens" feeling is not a trick: cloud calls fall back to local GGUF
models on the device, so a request almost never fails visibly.

### v0.3 subsystems

- **Companion** (`companion.py`) - learns your preferences locally in SQLite, answers questions about the app, suggests a model while you type, orders quick prompts by what you do, and surfaces next-best actions. Endpoints: `/api/companion/{state,advice,route,prompts,profile,plan,events,export,import,learn,forget,forget-pref}`.
- **Self-heal** (`selfheal.py`) - subsystem probes with a 0-100 score and safe remedies, a 5-minute watchdog, an error ledger with hints, self-check (runs its own unit tests), verified self-update from workspace bundles and a restart endpoint. Endpoints: `/api/selfheal/{status,run,errors,last}`, `/api/selfupdate/{check,apply,restart}`, `/api/backup`, `/api/restore`, `/api/selfcheck`, `/api/metrics`, `/api/version`, `/api/providers`.
- **Mobile hardening** - offline outbox with automatic replay, mid-stream reconnect, gzip, HTTP keep-alive, 1 MB request-body limit, constant-time token check, idle-PTY reaper, storage-quota guard.
- **Android shell** (`android/`) - WebView APK with a configurable server URL, file uploads and downloads; build with `android/build.sh` (aapt2 + d8 + apksigner). The signed APK is copied to the phone's Download folder.

## Run

```bash
cd ~/jarvis
python3 server.py --port 8099
# open http://127.0.0.1:8099 (or http://<phone-lan-ip>:8099 from another device)
```

Env overrides: `OMNI_BASE`, `OLLAMA_BASE`, `OMNI_DB`, `DEFAULT_LOCAL_MODEL`.

### Android APK

The deck ships as an Android WebView shell (`android/`, package
`deck.agent.app`) around the same UI. The server URL is configurable from the
activity menu (default `http://127.0.0.1:8099/`), uploads use the system file
picker and downloads land in the phone's Download folder. The PWA remains
available in a browser.

Build and install on-device (no Gradle):

```bash
cd ~/jarvis/android
./build.sh                       # aapt2 + javac + d8 + apksigner
adb install -r build/jarvis.apk
adb shell am start -n deck.agent.app/.MainActivity
```

Requires the Termux packages `aapt2`, `d8`, `apksigner`, a JDK and an
`android.jar` at `~/android-sdk/platforms/android-35/android.jar`. Start the
server first; the shell's menu can point it at another host (for example a
LAN address).

## Wiring OmniRoute + APInex + Requesty

Researched 2026-12-19. **None of these routers can reach paid providers without
credentials** - anyone claiming otherwise is reselling someone else's keys. What *is*
credential-free is the local stack.

| Service | Endpoint | Auth | Credential-free? |
|---|---|---|---|
| OmniRoute (this device) | `http://127.0.0.1:20128/v1` | placeholder local key | **yes** - no-auth upstreams (AI Horde anonymous, Pollinations, G4F nodes, Cloudflare playground) + Ollama |
| Ollama (this device) | `http://127.0.0.1:11434` | none | **yes** - 12 local models, 35.8 GB |
| APInex | `https://api.apinex.bond/v1` | `Authorization: Bearer sk-apx-...` | no - account (Google/Telegram) + key; free tier exists (model `free/deepseek-v4.1-flash`, advertised 20M free tokens/day) |
| Requesty | `https://router.requesty.ai/v1` (EU: `https://router.eu.requesty.ai/v1`) | `Authorization: Bearer <requesty key>` | no - key from app.requesty.ai; 600+ models |

Recommended wiring: keep **keys out of files** and add APInex/Requesty as
OpenAI-compatible provider nodes in OmniRoute (or as providers in OpenCode with the same
shape as the existing `omniroute` provider), reading keys from environment variables set
in your shell:

```bash
export APINEX_API_KEY="sk-apx-..."     # from apinex.bond dashboard
export REQUESTY_API_KEY="..."          # from app.requesty.ai
```

OpenAI-compatible client shape (works with curl, the OpenAI SDK, OmniRoute nodes):

```bash
curl https://api.apinex.bond/v1/chat/completions \
  -H "Authorization: Bearer $APINEX_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"free/deepseek-v4.1-flash","messages":[{"role":"user","content":"hi"}]}'

curl https://router.requesty.ai/v1/chat/completions \
  -H "Authorization: Bearer $REQUESTY_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"openai/gpt-5.6","messages":[{"role":"user","content":"hi"}]}'
```

Requesty publishes an OpenCode integration page (`docs.requesty.ai/integrations/opencode`).
APInex ships `Apinex-AI/APInexGate` (MIT self-hosted storefront), `APInex-CLI` and
`hermes-provider-apinex`.

## JARVIS landscape (GitHub, 2026-12-19)

The name is already a category: `asheshgoplani/jarvis` 1,419★ (terminal session
manager for AI coding agents), `brushknight/agents-deck` 483★, `puritysb/JARVIS` 314★
(local dashboards + physical controls), `vfarcic/dot-jarvis` 143★,
`a-streetcoder/jarvis` 128★, `MatsuriMW/obsidian-jarvis` 83★,
`Eric162/wezterm-jarvis` 75★. This build differs by being **mobile-first**, backed
by the device's own OmniRoute + Ollama instead of a desktop terminal.

## Roadmap

- Streaming responses (SSE pass-through).
- Session history persisted locally.
- Voice input and share-target (PWA manifest + service worker).
- SSH/Mosh remote agents (Conduit-style) for other portable devices.
- Skill/MCP browser fed by the local sweep data.

## v0.3.0 - companion + self-heal/self-update

- `companion.py` - JARVIS-style copilot: learns preferences from chats and app events into SQLite (`companion_prefs`, `companion_events`), knows every app feature, and returns recommendations/options/advice. Endpoints: `GET /api/companion/state`, `GET /api/companion/advice?q=`, `POST /api/companion/learn`, `POST /api/companion/forget`.
- `selfheal.py` - subsystem probes (omniroute, ollama, database, workspace, disk) with a 0-100 health score, safe automatic remedies, an error ledger with remediation hints, and verified self-update from `jarvis-<ver>.tar.gz` bundles (path traversal + file-type checks, backup before apply). Endpoints: `GET /api/selfheal/status`, `GET /api/selfheal/errors`, `POST /api/selfheal/run`, `GET /api/selfupdate/check`, `POST /api/selfupdate/apply`, `POST /api/selfupdate/restart` (restarts the server with the same argv).
- UI v0.3: glass design system, animated thinking orb, message/entrance animations, mobile bottom navigation, Companion tab (advice, learned preferences, recommendations, health, error ledger, update check). All existing features preserved.

## API reference

Every endpoint the server exposes (GET unless marked POST/DELETE). `*` = prefix route.

### Core
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/health` | App name/version, workspace, remote+mosh availability, request counters. |
| GET | `/api/version` | Running version, Python, PID, uptime. |
| GET | `/api/logs?lines=` | Tail of the app's own log (on-phone debugging). |
| GET | `/api/logs/stream?lines=` | SSE tail of the app log for the terminal view (bounded, disconnect-safe). |
| GET | `/api/settings` | UI preferences (theme, default model, system prompt). |
| POST | `/api/settings` | Merge and persist `{theme, model, system_prompt}`. |
| GET | `/api/audit?limit=` | Tool-action audit trail (tool, path, risk level, outcome). |
| GET | `/api/metrics` | Uptime, request counters, per-endpoint latency (SSE excluded), PTY sessions, queue size, model-cache state, last auto-heal, live device readings (RAM/battery/load). |

### Models & providers
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/models` | OmniRoute catalog grouped by family + keyless list (`?force=1` bypasses the 30 s cache; falls back to the cached catalog marked `stale` when the gateway is down). |
| GET | `/api/local` | Ollama models (20 s cache). |
| GET | `/api/providers` | Provider passthrough registry: omniroute, apinex, requesty (configured flag, base URL, key env, prefix, public model count). |

### Chat & agents
| Method | Path | What it does |
| --- | --- | --- |
| POST | `/api/chat` | One completion: provider route → OmniRoute → free fallback chain → Ollama → offline queue. Optional `system`. |
| POST | `/api/chat/stream` | Same, streamed as SSE (`text`, then a `done` event with via/model/companion hint). |
| POST | `/api/models/test` | Ping one model with a tiny prompt; returns ok/via/latency. |
| POST | `/api/agent` | Tool loop (list_files, read_file, write_file, search_files) over the workspace. |

### Files (workspace-sandboxed)
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/fs/list?path=` | Directory listing (dirs first-class, sizes). |
| GET | `/api/fs/search?q=&path=` | Bounded text search across the workspace. |
| GET | `/api/fs/read?path=` | Read a file (200 KB cap). |
| POST | `/api/fs/write` | Write `{path, content}`. |
| POST | `/api/fs/mkdir` | Create `{path}` folders. |
| POST | `/api/fs/rename` | Rename/move `{from, to}`. |
| DELETE | `/api/fs?path=` | Delete a file or folder (never the workspace root). |

### Remote & terminals
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/remote/hosts` | Saved hosts, ssh-config aliases, known_hosts count. |
| POST | `/api/remote/hosts` | Save `{alias, host, user, port, key}`. |
| POST | `/api/remote/hosts/remove` | Remove `{alias}`. |
| POST | `/api/remote/exec` | Run `{host, command}` over SSH (BatchMode). |
| POST | `/api/remote/scp` | Transfer `{host, direction, local, remote}`. |
| POST | `/api/remote/mosh` | Build a mosh+tmux command for `{alias}`. |
| POST | `/api/remote/pty/start` | Open a PTY `{host, mode: ssh|mosh|local}`. |
| GET | `/api/remote/pty/stream?id=&offset=` | SSE stream of a PTY's output. |
| GET | `/api/remote/pty/read?id=&offset=` | Read buffered PTY output. |
| POST | `/api/remote/pty/input` | Send `{id, data}` (raw control sequences allowed). |
| POST | `/api/remote/pty/resize` | Resize `{id, cols, rows}`. |
| POST | `/api/remote/pty/close` | Close `{id}` (kills its process group). |

### History, queue & usage
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/history?limit=&q=&before=` | Local message history, searchable and paginated. |
| POST | `/api/history/clear` | Delete all history. |
| GET | `/api/queue` | Offline retry queue. |
| POST | `/api/queue/flush` | Retry pending items. |
| POST | `/api/queue/clear` | Discard pending items. |
| GET | `/api/work` | Projects, tasks and aggregate counts. |
| POST | `/api/work/create-project` | Create a project (`name`, `notes`). |
| POST | `/api/work/create-task` | Create a task (`project_id`, `title`, `status`, `priority`, `assignee`, `due`). |
| POST | `/api/work/update-task` | Update fields (`id` plus any of `project_id`, `title`, `notes`, `status`, `priority`, `assignee`, `due`). |
| POST | `/api/work/delete-task` | Delete a task (`id`). |
| POST | `/api/work/assign` | Assign a task (`task_id`, `assignee`). |
| GET | `/api/usage` | Today/all-time aggregate from the OmniRoute DB (read-only). |
| GET | `/api/usage/daily?days=` | Per-day message counts (sparkline). |
| GET | `/api/usage/models` | Busiest models from local history. |

### Companion
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/companion/state` | Mood, learned prefs, topics, recommendations. |
| GET | `/api/companion/advice?q=` | Answer about the app or general counsel. |
| GET | `/api/companion/route?q=` | Pre-send routing hint (learned model per topic when known). |
| GET | `/api/companion/prompts` | Quick-prompt shelf ordered by learned topics. |
| GET | `/api/companion/profile` | Top topics, favorite models, languages, activity span. |
| GET | `/api/companion/digest` | Short human summary of recent activity (what it noticed). |
| GET | `/api/companion/briefing` | Advisor-style paragraph: topics, go-to model, digest. |
| GET | `/api/companion/plan` | Next best actions (update / heal / queue / learn). |
| GET | `/api/companion/events?limit=` | Recently observed interactions. |
| GET | `/api/companion/export` | Portable memory dump. |
| GET | `/api/companion/blocks?label=` | List memory blocks, or one block by label (letta-style named memory sections). |
| GET | `/api/companion/memories?q=&limit=` | Search append-only session memories (claude-mem style). |
| POST | `/api/companion/summarize` | Summarize a conversation with a model (decisions, errors, open questions). |
| POST | `/api/companion/ask` | Answer an open question with a model, grounded in app knowledge. |
| POST | `/api/companion/counsel` | JARVIS-style tactical brief for `{q}`: tone, advice, next actions, confidence. |
| POST | `/api/companion/import` | Merge a memory dump. |
| POST | `/api/companion/learn` | Record `{kind, detail}`. |
| POST | `/api/companion/forget-pref` | Forget one `{key}`. |
| POST | `/api/companion/blocks` | Save a memory block `{label, value}` (slug label, 4000-char cap). |
| POST | `/api/companion/blocks/delete` | Delete a memory block `{label}`. |
| POST | `/api/companion/memories` | Remember a session memory `{session_id, title, detail}` (append-only, searchable). |
| POST | `/api/companion/forget` | Forget everything. |

### Self-heal, update & data
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/selfheal/status` | Probe every subsystem, 0-100 score. |
| POST | `/api/selfheal/run` | Check and apply safe remedies. |
| POST | `/api/selfheal/gateway` | Explicitly restart the OmniRoute gateway and report before/after health. |
| GET | `/api/selfheal/errors` | Error ledger with hints. |
| GET | `/api/selfheal/last` | Last automatic watchdog result. |
| GET | `/api/selfupdate/check` | Find update bundles in the workspace. |
| POST | `/api/selfupdate/apply` | Apply `{bundle}` (verified, backed up). |
| POST | `/api/selfupdate/restart` | Restart the server `{confirm: true}`. |
| GET | `/api/selfcheck` | Run the app's own unit tests. |
| POST | `/api/backup` | Snapshot the database into the workspace. |
| POST | `/api/restore` | Restore `{path}` (or the newest backup). |

### Skills & OpenCode passthrough
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/skills?q=` | Search installed skills. |
| GET | `/api/docs?name=` | The app's own documentation (README, CHANGELOG, REBUILD-MAP, MINING-* reports). |
| GET | `/api/mining` | Mining artifacts: report list + sweep-registry summary (counts, channels). |
| GET | `/api/mining/sources` | Mining source inventory (per-file source list/counts). |
| GET | `/api/mining/summary` | Mining summary (top sources/categories; `?limit=`). |
| GET | `/api/mining/targets` | Mining target suggestions derived from mined data. |
| GET | `/api/provider-status` | Provider availability/status snapshot used by the deck UI. |
| GET | `/api/mcp` | MCP servers from the official MCP registry (cached local snapshot, count + names). |
| GET | `/api/agents` | Agent CLIs installed on this device with their versions (cached; `?force=1` to refresh). |
| GET | `/api/traces?limit=` | Recent OmniRoute call logs (read-only trace view: model, provider, status, duration, tokens) plus stats (calls, errors, avg ms, top models). |
| GET | `/api/spend` | Today's token usage vs the daily budget (status ok/warn/over; `DAILY_TOKEN_BUDGET`, default 60M). |
| GET | `/api/sessions/graph?limit=` | Recent OpenCode sessions as a parent/child graph (agent, model, cost, tokens; no content). |
| GET | `/api/voice/status` | Voice companion pipeline stages and their current backends. |
| GET | `/api/mobile-bar` | State of the 8-action cross-genre command bar (`/mobile-bar.html`): focus, structure, combo, cooldowns, points/heat, history. |
| GET | `/api/crdt` | CRDT state beyond LWW/tombstones (MVReg multi-value registers + OR-Sets), persisted in `sync_state` under `crdt:<mode>:<key>`; panel at `/crdt.html`. Optional `?key=` filter. |
| POST | `/api/crdt/merge` | Merge CRDT values `{mode, origin, changes}` (mvreg or orset); each applied change is persisted to `sync_state` and reported with `persisted: true/false`. |
| POST | `/api/mobile-bar` | Perform one of the 8 mined actions `{action, dt?, ctx?}` (takedown, hack, interrogate, strike, salvage, bankDrift, bulletTime, recover) on the deck's companion, self-heal, mining registry and sync journal. |
| GET | `/avatar.js` | Companion avatar overlay (`AvatarOverlay.mount(el)`): canvas orb whose mood/color/pulse/intensity follow `/api/companion/state`; mounted on `/voice.html`. |
| GET | `/api/sync?since=&limit=` | Pull logged changes after a cursor from the append-only sync journal (mesh-sync base). |
| GET | `/api/sync/state` | The merged state (`key -> {value, clock, origin}`) after LWW conflict resolution. |
| GET | `/api/voice/wake-watch` | Continuous wake-word watcher state (`/wake-watch.html`): listening, triggers/suppressed/captures, armed command window, history. |
| POST | `/api/voice/wake-watch` | Drive the watcher `{action: start|stop|reset|feed|tick|status, transcript?, dt?}`; a wake fires the companion effect and arms the command window. |
| POST | `/api/voice/wake-watch/feed-audio` | Feed one recorded audio chunk `{audio_b64, format, dt?}` (or `{audio}` wav path / `{text}`) to the watcher: VAD+STT via whisper.cpp, then the same wake/cooldown/armed logic. This is the input a background mic service would stream to. |
| POST | `/api/voice/turn` | One voice-companion turn `{text, or audio (wav path), or audio_b64+format (recorded mic audio, ffmpeg->wav), model, tts_mode}` through VAD -> STT -> LLM -> TTS (whisper.cpp STT, espeak/termux TTS when installed, stubs otherwise). |
| POST | `/api/voice/wake` | Wake-word detection over a transcript `{text}`: matches hey deck / hey agent / agent deck / jarvis and returns the command after it. |
| POST | `/api/sync` | Append changes `{origin, changes: [{kind, payload}]}` to the sync journal; returns the new head cursor. |
| POST | `/api/sync/merge` | CRDT-style LWW merge `{origin, changes: [{key, value, clock, delete?}]}`; losers are reported as rejected, deletes leave tombstones. |
| GET | `/api/skills/<name>` | Read one skill's SKILL.md. |
| \* | `/api/oc/*` | Passthrough to the local OpenCode server (GET/POST/DELETE). |

### Static
`/` and `/index.html`, `/manifest.webmanifest`, `/sw.js`, `/icon.svg`.

## Security model

What this server actually does (audited 2026-12-20):

- **Network scope** - binds 127.0.0.1 by default. `--host 0.0.0.0` prints a warning and should only be used with `--token`.
- **Auth** - optional bearer-style token (`--token` / `DECK_TOKEN`, header `X-Deck-Token` or `?token=`), compared in constant time (`hmac.compare_digest`). Static assets stay public; every `/api/` route is covered.
- **Workspace sandbox** - all file operations resolve through `safe_under()` (12 call sites): anything outside the workspace realpath is rejected, including symlinks and `..` traversal. The workspace root itself cannot be deleted or renamed.
- **Input limits** - 1 MB request bodies (413 beyond), 200 KB file writes, 20k-character PTY writes, clamped `max_tokens`, regex-validated skill names and remote paths.
- **No shell interpolation** - no `os.system`, `eval`, `exec`, `shell=True` or `pickle` in the app code; SSH/SCP run as argv arrays with `BatchMode=yes`.
- **Updates** - self-update bundles must be named `jarvis-<x.y.z>.tar.gz` with a version newer than the running one, may contain only allowlisted file types, reject absolute paths and `..`, and the current files are backed up before extraction.
- **Secrets** - no keys are stored in the repository; provider keys live only in `~/.jarvis.env` (mode 600) written by `scripts/set-provider-keys.sh` with hidden input. The OmniRoute API key is never printed (only masked).
- **When you share a link** - this app's `README` notes the exact limits; treat any content fetched from the internet as untrusted data.

The companion and self-heal modules are imported defensively: a missing or broken module degrades the feature, never the server.
