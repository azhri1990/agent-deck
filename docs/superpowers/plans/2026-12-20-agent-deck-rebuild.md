# Agent Deck Rebuild Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild Agent Deck into a sleek, professional, mobile-first control plane with self-fix/rectify, self-update/self-upgrade, and a self-learning JARVIS/ULTRON AI companion/orb, preserving all existing working behavior.

**Architecture:** Keep the existing Python stdlib stack (server.py + selfheal.py + companion.py + mcp_server.py + cli.py). Do not restructure into packages; instead split the two largest unwieldy files (server.py ~2046 lines, index.html ~2496 lines) into focused, responsibility-bounded modules that import each other via clean interfaces. Add a modern mobile-first CSS/JS UI layer to index.html with animations, an orb companion, and dedicated self-heal/self-update views. Preserve the ~69 HTTP routes and all tests.

**Tech Stack:** Python 3 stdlib only (no new runtime deps), vanilla HTML/CSS/JS (no framework), OmniRoute gateway at localhost:20128, optional Ollama fallback, SQLite deck.db read-only aggregates.

**Spec:** `docs/superpowers/plans/2026-12-20-agent-deck-rebuild.md` (this plan); existing behavior captured by `test_deck.py`.

## Global Constraints

- Python stdlib only for all backend modules (no pip packages beyond what's already installed).
- index.html remains a single self-contained HTML file (CSS in `<style>`, JS in `<script>`).
- Do not print API keys/tokens/credentials/.env values anywhere (logs, responses, UI).
- Query deck.db read-only (`sqlite3.connect(..., uri=True)` with `mode=ro`); aggregates only.
- Existing `test_deck.py` `python3 -m unittest` suite must keep passing; add tests for new code.
- Mobile-first: touch-friendly controls, no hover-dependent UI, collapse to single column on narrow screens.
- No `find` under timeout on FUSE; Python `os.scandir` for any directory iteration.

## File Structure

Create/modify these files:

- `server.py` (modify): keep route surface ~69 endpoints; delegate route handling to new modules; keep `safe_under`, `run_tools`, auth, request tracking.
- New: `api_routes.py` — route dispatch helpers for chat/models/local/usage/fs/agent/remote/exec.
- New: `api_companion.py` — `/api/companion/*` routes delegating to companion.py.
- New: `api_selfheal.py` — `/api/selfheal/run`, `/api/selfupdate/*` delegating to selfheal.py.
- New: `api_backup_restore.py` — `/api/backup`, `/api/restore`.
- New: `static.py` — PWA static asset serving (`serve_static`), gzip-aware dispatch stays in `server.py`.
- New: `auth.py` — `_authorized`, token handling.
- New: `metrics.py` — request tracking, latency, error logging.

> Flat modules at repo root, not a `server/` package: a `server/` directory would shadow root `server.py` and break `import server` in `test_deck.py`/`mcp_server.py`/`cli.py`. Tasks 3–8 use the root-level paths above.
- `selfheal.py` (modify): keep `VERSION = "0.3.0"`; bump to "0.4.0"; add mobile-data-resilience probes (wifi/cellular toggle awareness via network interface checks), add rectify hint categories for mobile disconnect/reconnect.
- `companion.py` (modify): keep all existing methods; add `recommend_counsel()` JARVIS/ULTRON-style advisor output and `orb_state()` for the companion orb UI.
- `index.html` (modify): rewrite CSS/JS for mobile-first sleek design with animations, orb companion, companion/selfheal/terminal/chat/settings views; keep `closeSheet` fix.
- `sw.js` (modify): bump cache to `agent-deck-v8`; add offline UI shell fallback.
- `manifest.webmanifest` (modify): refresh icons/colors for professional mobile look.
- `test_deck.py` (modify): add tests for new modules and new companion/selfheal behaviors.
- New: `tests/test_api_routes.py`, `tests/test_companion_orb.py`, `tests/test_selfheal_mobile.py` (if subagent-driven uses separate test files; otherwise fold into test_deck.py).

## Review Focus

1. Mobile disconnect mid-request: `/api/chat` stream should not crash the SSE client; expect graceful fallback message.
2. Self-update bundle not newer than current VERSION: must return `{"ok": False, error: "not newer"}` without touching disk.
3. Path traversal on `/api/fs/*` via `..` or absolute paths: must raise PermissionError, return 403.
4. Companion memory import with malformed JSON: must return `{"ok": False}` without crashing server.
5. Deck DB read-only: any write path attempted against deck.db must fail safely (no silent corruption).

---

## Tasks

### Task 1: Scaffold tests dir and lock baseline

**Files:**
- Create: `tests/__init__.py`
- Modify: `test_deck.py` — add module imports for new test files (no behavior change).
- Test: `tests/test_baseline.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: `tests/test_baseline.py` with `test_suite_still_passes()` asserting `python3 -m unittest` exit code 0.

- [ ] **Step 1: Write the failing test**
Create `tests/test_baseline.py` importing `unittest` and asserting the current `test_deck.py` suite passes via `subprocess.run(["python3", "-m", "unittest", "discover", "tests"], capture_output=True)` returncode 0.
- [ ] **Step 2: Run test to verify it fails**
Run: `python3 -m unittest discover tests -v`
Expected: FAIL because `tests/` has no tests yet / `test_deck.py` not discovered under `tests/`.
- [ ] **Step 3: Implement**
Move `test_deck.py` into `tests/` (or keep it at root and add `tests/test_baseline.py` that imports and runs `test_deck`). Minimal: create `tests/test_baseline.py` that subprocess-calls `python3 -m unittest test_deck` from repo root and asserts returncode 0.
- [ ] **Step 4: Run test to verify it passes**
Run: `python3 -m unittest tests.test_baseline -v`
Expected: PASS.
- [ ] **Step 5: Commit**
```bash
git add tests/ test_deck.py
git commit -m "test: scaffold tests dir and lock baseline suite"
```

### Task 2: Split server.py — auth + metrics modules

**Files:**
- Create: `auth.py`
- Create: `metrics.py`
- Modify: `server.py` — extract `_authorized` and token logic into root-level `auth.py`; extract request tracking/latency/error logging into root-level `metrics.py`; import both.
- Test: `tests/test_auth_metrics.py`

**Interfaces:**
- `server/auth._authorized(handler) -> bool` — same signature/behavior as current inline `_authorized`.
- `server/metrics.track_latency(path, ms)`, `record_handler_error(kind, exc)`, `REQS` dict preserved.

- [ ] **Step 1: Write the failing test**
Create `tests/test_auth_metrics.py` with `test_authorized_rejects_missing_token()` and `test_metrics_records_latency()` using the extracted modules.
- [ ] **Step 2: Run test to verify it fails**
Run: `python3 -m unittest tests.test_auth_metrics -v`
Expected: FAIL (modules don't exist / functions missing).
- [ ] **Step 3: Implement**
Create root-level `auth.py` with `_authorized`; create root-level `metrics.py` with `REQS`, `track_latency`, `record_handler_error`; update `server.py` to import and use them, removing the inline copies.
- [ ] **Step 4: Run test to verify it passes**
Run: `python3 -m unittest tests.test_auth_metrics -v` and `python3 -m unittest test_deck -v`
Expected: both PASS.
- [ ] **Step 5: Commit**
```bash
git add auth.py metrics.py server.py tests/test_auth_metrics.py
git commit -m "refactor: split auth and metrics out of server.py"
```

### Task 3: Split server.py — static file serving module

**Files:**
- Create: `static.py`
- Modify: `server.py` — move `_static`, static-file branches of `do_GET` (`/`, `/index.html`, `/manifest.webmanifest`, `/sw.js`, icon) into `static.py`; import and delegate.
- Test: `tests/test_static.py`

**Interfaces:**
- `server.static.serve_static(handler, path) -> bool` — returns True if handled (wrote response), False otherwise; server.py calls it first in `_do_get`.

- [ ] **Step 1: Write the failing test**
`tests/test_static.py`: `test_static_serves_index()` and `test_static_returns_false_for_api_path()` using a fake handler.
- [ ] **Step 2: Run test to verify it fails**
Run: `python3 -m unittest tests.test_static -v`
Expected: FAIL.
- [ ] **Step 3: Implement**
Create `static.py` with `serve_static`; wire into `server.py`.
- [ ] **Step 4: Run test to verify it passes**
Run: `python3 -m unittest tests.test_static -v` and `python3 -m unittest test_deck -v`
Expected: PASS.
- [ ] **Step 5: Commit**
```bash
git add static.py server.py tests/test_static.py
git commit -m "refactor: split static file serving out of server.py"
```

### Task 4: Split server.py — API route modules

**Files:**
- Create: `api_routes.py`
- Create: `api_companion.py`
- Create: `api_selfheal.py`
- Create: `api_backup_restore.py`
- Modify: `server.py` — `do_GET`/`do_POST` delegate to these modules; keep route table (~69 endpoints) intact.
- Test: `tests/test_api_routes.py`

**Interfaces:**
- `server.api_routes.handle_get(handler, path, params) -> bool`
- `server.api_routes.handle_post(handler, path, payload) -> bool`
- `server.api_companion.companion_routes(handler, path, payload) -> dict | None`
- `server.api_selfheal.selfheal_routes(handler, path, payload) -> dict | None`
- `server.api_backup_restore.backup_restore_routes(handler, path, payload) -> dict | None`

- [ ] **Step 1: Write the failing test**
`tests/test_api_routes.py`: `test_handle_get_unknown_path_returns_false()`, `test_handle_post_companion_ask()` using a fake handler.
- [ ] **Step 2: Run test to verify it fails**
Run: `python3 -m unittest tests.test_api_routes -v`
Expected: FAIL.
- [ ] **Step 3: Implement**
Create the four API modules porting the existing `do_GET`/`do_POST` bodies; reduce `server.py` to a thin dispatcher.
- [ ] **Step 4: Run test to verify it passes**
Run: `python3 -m unittest tests.test_api_routes -v` and `python3 -m unittest test_deck -v`
Expected: PASS.
- [ ] **Step 5: Commit**
```bash
git add api_routes.py api_companion.py api_selfheal.py api_backup_restore.py server.py tests/test_api_routes.py
git commit -m "refactor: split API routes into focused modules"
```

## Progress checkpoint after Task 4

All existing ~69 routes still work, split across focused modules; `test_deck.py` baseline passes; new module tests pass. Ready for UI and self-heal feature work.

### Task 5: Self-heal — mobile data/Wi-Fi resilience probes

**Files:**
- Modify: `selfheal.py` — add `probe_network()` (Wi-Fi/cellular interface state via `/sys/class/net` or `os.scandir`), `probe_mobile_resilience()`; bump `VERSION = "0.3.0"` → `"0.4.0"`; add rectify hint categories for disconnect/reconnect.
- Test: `tests/test_selfheal_mobile.py`

**Interfaces:**
- `selfheal.probe_network() -> dict` — `{"wifi": up/down/unknown, "interfaces": [...], "online": bool}`
- `selfheal.check_all()` includes network score in overall health.
- `selfheal.run(auto=True)` applies safe remedies: retry OmniRoute/Ollama probes after brief backoff when network down; record rectify hint `"mobile_reconnect"`.

- [ ] **Step 1: Write the failing test**
`tests/test_selfheal_mobile.py`: `test_probe_network_returns_dict()` and `test_run_marks_offline_without_crash()` (monkeypatch network to down).
- [ ] **Step 2: Run test to verify it fails**
Run: `python3 -m unittest tests.test_selfheal_mobile -v`
Expected: FAIL.
- [ ] **Step 3: Implement**
Add `probe_network` and `probe_mobile_resilience` to `selfheal.py`; wire into `check_all`; add rectify hint for mobile disconnect; bump VERSION to "0.4.0".
- [ ] **Step 4: Run test to verify it passes**
Run: `python3 -m unittest tests.test_selfheal_mobile -v` and `python3 -m unittest test_deck -v`
Expected: PASS.
- [ ] **Step 5: Commit**
```bash
git add selfheal.py tests/test_selfheal_mobile.py
git commit -m "feat(selfheal): add mobile network resilience probes"
```

### Task 6: Companion — JARVIS/ULTRON counselor recommendations + orb state

**Files:**
- Modify: `companion.py` — add `recommend_counsel(prompt) -> dict` (JARVIS/ULTRON-style advisor output: tone, advice, actions, confidence) and `orb_state() -> dict` (orb pulse color/intensity/mood derived from recent events + digest).
- Test: `tests/test_companion_orb.py`

**Interfaces:**
- `companion.recommend_counsel(prompt: str) -> dict` — keys: `tone`, `advice`, `actions` (list), `confidence` (0–1), `source` ("companion").
- `companion.orb_state() -> dict` — keys: `mood`, `pulse`, `color`, `intensity` (0–1), `last_event`.

- [ ] **Step 1: Write the failing test**
`tests/test_companion_orb.py`: `test_recommend_counsel_shape()` and `test_orb_state_shape()`.
- [ ] **Step 2: Run test to verify it fails**
Run: `python3 -m unittest tests.test_companion_orb -v`
Expected: FAIL.
- [ ] **Step 3: Implement**
Add `recommend_counsel` and `orb_state` to `companion.py`, reusing existing `digest`, `mood`, `recent_events` internals; no new deps.
- [ ] **Step 4: Run test to verify it passes**
Run: `python3 -m unittest tests.test_companion_orb -v` and `python3 -m unittest test_deck -v`
Expected: PASS.
- [ ] **Step 5: Commit**
```bash
git add companion.py tests/test_companion_orb.py
git commit -m "feat(companion): add counselor recommendations and orb state"
```

### Task 7: UI rebuild — mobile-first sleek design with animations, orb, companion/selfheal/terminal/chat/settings views

**Files:**
- Modify: `index.html` — rewrite `<style>` and `<script>` for mobile-first sleek design: single column on narrow screens, touch-friendly controls, no hover-dependent UI, CSS animations for pulse/transition states, dedicated views for companion (orb + counsel), self-heal (health score, probes, rectify), terminal (SSE log stream), chat (OmniRoute stream), settings; keep `closeSheet` fix; no `window.<Class>` self-export globals and no `.on*` property handlers; only debug global is `window.__game`-equivalent (use `window.__deck`).
- Test: `tests/test_ui_shapes.py` (lightweight: parse `index.html` with `html.parser`, assert required view ids and script CSP compliance).
- No runtime deps: vanilla CSS/JS only.

**Interfaces:**
- DOM ids: `#view-companion`, `#view-selfheal`, `#view-terminal`, `#view-chat`, `#view-settings`, `#orb`, `#orb-pulse`, `#counsel-output`.
- JS functions: `switchView(id)`, `renderOrb(state)`, `renderCounsel(counsel)`, `renderHealth(score)`, `appendTerminalLine(text)`, `closeSheet()`.
- Inline scripts extracted to `public/` are forbidden (CSP meta in index.html forbids inline scripts); keep all JS in `<script>` within index.html.

- [ ] **Step 1: Write the failing test**
`tests/test_ui_shapes.py`: `test_index_has_required_views()` and `test_index_no_inline_event_handlers()` reading index.html source.
- [ ] **Step 2: Run test to verify it fails**
Run: `python3 -m unittest tests.test_ui_shapes -v`
Expected: FAIL (current index.html lacks new view ids / has inline handlers).
- [ ] **Step 3: Implement**
Rewrite index.html `<style>` (mobile-first media queries, orb pulse animation, card-based views) and `<script>` (view router, orb render, counsel render, health render, terminal SSE client, chat SSE client, settings form POST via fetch). Preserve existing behavior captured by test_deck.py.
- [ ] **Step 4: Run test to verify it passes**
Run: `python3 -m unittest tests.test_ui_shapes -v` and `python3 -m unittest test_deck -v`
Expected: PASS.
- [ ] **Step 5: Commit**
```bash
git add index.html tests/test_ui_shapes.py
git commit -m "feat(ui): mobile-first rebuild with orb, companion, selfheal views"
```

### Task 8: Self-update + service worker v8 + manifest refresh

**Files:**
- Modify: `sw.js` — bump cache to `agent-deck-v8`; add offline UI shell fallback (serve cached index.html when network fails); keep existing precaching/runtime caching behavior.
- Modify: `manifest.webmanifest` — refresh icons/colors for professional mobile look (theme_color, background_color, icons array).
- `selfheal.py` self-update (`/api/selfupdate/*` routes in root-level `api_selfheal.py`) already wired in Task 4; ensure `update_apply()` rejects bundles not newer than current VERSION with `{"ok": False, error: "not newer"}`.
- Test: `tests/test_selfupdate_guard.py` and `tests/test_sw_cache.py` (lightweight).

**Interfaces:**
- `sw.js` cache name `agent-deck-v8`; offline fallback responds with cached shell.
- `manifest.webmanifest` `theme_color`/`background_color` set to professional dark-slate palette; `icons` with 192/512.
- `selfheal.update_apply(bundle_path) -> dict` — returns `{"ok": False, error: "not newer"}` when bundle version <= current VERSION.

- [ ] **Step 1: Write the failing test**
`tests/test_selfupdate_guard.py`: `test_update_apply_rejects_not_newer()`; `tests/test_sw_cache.py`: `test_sw_cache_name_is_v8()` reading sw.js source.
- [ ] **Step 2: Run test to verify it fails**
Run: `python3 -m unittest tests.test_selfupdate_guard tests.test_sw_cache -v`
Expected: FAIL.
- [ ] **Step 3: Implement**
Update sw.js cache name + offline fallback; refresh manifest.webmanifest colors/icons; verify selfheal.update_apply guard (no code change needed if already correct).
- [ ] **Step 4: Run test to verify it passes**
Run: `python3 -m unittest tests.test_selfupdate_guard tests.test_sw_cache -v` and `python3 -m unittest test_deck -v`
Expected: PASS.
- [ ] **Step 5: Commit**
```bash
git add sw.js manifest.webmanifest selfheal.py tests/test_selfupdate_guard.py tests/test_sw_cache.py
git commit -m "feat(selfupdate): sw v8 offline shell + manifest refresh + not-newer guard"
```

---

## Progress checkpoint after Task 8

All ~69 routes preserved across focused server modules; test_deck.py baseline (89 tests) passes plus new module tests; index.html is mobile-first with orb/companion/selfheal views; selfheal.VERSION == "0.4.0"; sw.js cache is agent-deck-v8 with offline fallback; manifest.webmanifest refreshed for professional mobile look. Rebuild complete.

