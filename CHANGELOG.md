# Changelog

## v0.3.0

The companion, self-healing and mobile-polish release.

### Companion (JARVIS-style assistant)
- Local preference memory in SQLite (`companion_prefs`, `companion_events`): learns from chat prompts, models used, tabs, files, skills, exports, favorites and errors.
- Knows every feature of the app and answers questions about it; produces recommendations, next-best actions and routing hints.
- Profile summary (top topics, favorite models, languages, activity span), events view, export/import of memory, forget-one/all.
- Inline chat suggestions after each reply, a pre-send routing chip while typing, and a remediation insight when a reply fails.
- Action sheet on suggestion chips: use model / put in prompt / ask companion.

### Self-heal, self-rectify, self-update
- Subsystem probes (OmniRoute, Ollama, database, workspace, disk) with a 0-100 health score, safe automatic remedies and a 5-minute background watchdog.
- Error ledger with remediation hints; handler-level error net turning unexpected exceptions into JSON 500s.
- Verified self-update: build a bundle (`scripts/make-update-bundle.sh <ver>`), apply over HTTP with backup and auto-restart.
- Self-check endpoint that runs the app's own unit tests; restart endpoint; data backup/restore (retention: 20 snapshots).

### UI/UX (single-file PWA)
- Glass design system, animated thinking orb (idle/thinking/alert), message and view animations, reduced-motion support, light/dark theme.
- Mobile bottom navigation, safe areas, auto-growing composer with draft autosave and token estimate, message timestamps, delete, copy, regenerate, stop, export, rename.
- Model picker with filter, favorites and recent models; quick-prompt shelf; offline outbox, mid-stream retry, retry queue; haptics; storage-quota guard.
- History search, recent-files shelf, file create/delete, recent-models restore per tab.

### More (late v0.3 additions)
- Consent gate for the agent tool loop (risk policy allow/ask/deny, `approve` flag, "allow writes" toggle).
- Tool audit trail (`/api/audit`) with risk levels, plus model capability metadata (ctx/tools/vision/reasoning), capability filter chips and a model ping.
- Provider circuit breakers in the fallback chain; stale model-catalog fallback; unified provider passthrough (`/api/providers`).
- OpenCode session controls from the phone: prompt, interrupt, shell, model, fork, compact, permission list.
- Files: workspace text search (binary-safe), rename, breadcrumbs, recent shelf, backup/restore of the database.
- Reliability: per-endpoint latency metrics, log tail, graceful shutdown, idle-PTY reaper, storage-quota guard, per-tab drafts and scroll, prompt recall, keyboard shortcuts.

### Platform
- HTTP/1.1 keep-alive, gzip for text responses, 30 s model-list cache, 1 MB request-body limit, timing-safe token check.
- Android shell (APK) with configurable server URL, file upload chooser and downloads via DownloadManager; versionCode/versionName set.
- 48 unit tests, ruff-clean.
