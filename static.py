"""Static file serving for the Agent Deck control plane.

Serves the small shell of static assets (index.html, manifest, service
worker, icon) so server.py can stay focused on routing. Gzip/content
encoding is delegated to the handler's ``_send`` (which uses
:func:`server.maybe_gzip`), so this module stays stdlib-only and knows
nothing about HTTP framing.
"""

import os

HERE = os.path.dirname(os.path.abspath(__file__))

_ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/sw.js": ("sw.js", "text/javascript"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/jarvis-orb.js": ("jarvis-orb.js", "text/javascript"),
    # Embedded terminal (xterm.js frontend over the PTY bridge).
    "/term.html": ("term.html", "text/html; charset=utf-8"),
    "/term.js": ("term.js", "text/javascript"),
    "/vendor/xterm.js": ("vendor/xterm.js", "text/javascript"),
    "/vendor/xterm.css": ("vendor/xterm.css", "text/css"),
    "/vendor/addon-fit.js": ("vendor/addon-fit.js", "text/javascript"),
    # Voice capture UI (mic -> /api/voice/turn).
    "/voice.html": ("voice.html", "text/html; charset=utf-8"),
    "/voice.js": ("voice.js", "text/javascript"),
    # Companion avatar overlay (canvas orb driven by /api/companion/state).
    "/avatar.js": ("avatar.js", "text/javascript"),
    # 8-action mobile command bar (cross-genre mining merge).
    "/mobile-bar.html": ("mobile-bar.html", "text/html; charset=utf-8"),
    "/mobile-bar.js": ("mobile-bar.js", "text/javascript"),
    # Continuous wake-word watcher (stateful half of wake-word support).
    "/wake-watch.html": ("wake-watch.html", "text/html; charset=utf-8"),
    "/wake-watch.js": ("wake-watch.js", "text/javascript"),
    # CRDT panel (MVReg / OR-Set state + merges).
    "/crdt.html": ("crdt.html", "text/html; charset=utf-8"),
    "/crdt.js": ("crdt.js", "text/javascript"),
    # Companion/orb panel (mood, prefs, recent events, model-grounded ask).
    "/companion.html": ("companion.html", "text/html; charset=utf-8"),
    "/companion.js": ("companion.js", "text/javascript"),
    # Sync dashboard (merged state + change journal + push/merge).
    "/sync.html": ("sync.html", "text/html; charset=utf-8"),
    "/sync.js": ("sync.js", "text/javascript"),
    # Trace dashboard (OmniRoute call logs).
    "/traces.html": ("traces.html", "text/html; charset=utf-8"),
    "/traces.js": ("traces.js", "text/javascript"),
    # Usage / spend dashboard.
    "/usage.html": ("usage.html", "text/html; charset=utf-8"),
    "/usage.js": ("usage.js", "text/javascript"),
    # Providers dashboard.
    "/providers.html": ("providers.html", "text/html; charset=utf-8"),
    "/providers.js": ("providers.js", "text/javascript"),
    "/mcp.html": ("mcp.html", "text/html; charset=utf-8"),
    "/mcp.js": ("mcp.js", "text/javascript"),
    # Sessions graph dashboard.
    "/sessions.html": ("sessions.html", "text/html; charset=utf-8"),
    "/sessions.js": ("sessions.js", "text/javascript"),
    # Skills dashboard.
    "/skills.html": ("skills.html", "text/html; charset=utf-8"),
    "/skills.js": ("skills.js", "text/javascript"),
    # Agents dashboard.
    "/agents.html": ("agents.html", "text/html; charset=utf-8"),
    "/agents.js": ("agents.js", "text/javascript"),
    # History dashboard.
    "/history.html": ("history.html", "text/html; charset=utf-8"),
    "/history.js": ("history.js", "text/javascript"),
    # Queue dashboard.
    "/queue.html": ("queue.html", "text/html; charset=utf-8"),
    "/queue.js": ("queue.js", "text/javascript"),
    # Logs dashboard.
    "/logs.html": ("logs.html", "text/html; charset=utf-8"),
    "/logs.js": ("logs.js", "text/javascript"),
    # Settings dashboard.
    "/settings.html": ("settings.html", "text/html; charset=utf-8"),
    "/settings.js": ("settings.js", "text/javascript"),
    # Metrics dashboard.
    "/metrics.html": ("metrics.html", "text/html; charset=utf-8"),
    "/metrics.js": ("metrics.js", "text/javascript"),
    # Audit dashboard.
    "/audit.html": ("audit.html", "text/html; charset=utf-8"),
    "/audit.js": ("audit.js", "text/javascript"),
    # Selfcheck dashboard.
    "/selfcheck.html": ("selfcheck.html", "text/html; charset=utf-8"),
    "/selfcheck.js": ("selfcheck.js", "text/javascript"),
    # Local (Ollama) dashboard.
    "/local.html": ("local.html", "text/html; charset=utf-8"),
    "/local.js": ("local.js", "text/javascript"),
    # Models catalog dashboard.
    "/models.html": ("models.html", "text/html; charset=utf-8"),
    "/models.js": ("models.js", "text/javascript"),
    # Docs browser.
    "/docs.html": ("docs.html", "text/html; charset=utf-8"),
    "/docs.js": ("docs.js", "text/javascript"),
    # Mining report browser.
    "/mining.html": ("mining.html", "text/html; charset=utf-8"),
    "/mining.js": ("mining.js", "text/javascript"),
    # Filesystem browser.
    "/fs.html": ("fs.html", "text/html; charset=utf-8"),
    "/fs.js": ("fs.js", "text/javascript"),
    # Remote hosts/exec/mosh.
    "/remote.html": ("remote.html", "text/html; charset=utf-8"),
    "/remote.js": ("remote.js", "text/javascript"),
    # Agent dispatch.
    "/agent.html": ("agent.html", "text/html; charset=utf-8"),
    "/agent.js": ("agent.js", "text/javascript"),
    # Voice pipeline status.
    "/voice.html": ("voice.html", "text/html; charset=utf-8"),
    "/voice.js": ("voice.js", "text/javascript"),
    # Model test.
    "/modelstest.html": ("modelstest.html", "text/html; charset=utf-8"),
    "/modelstest.js": ("modelstest.js", "text/javascript"),
    # OpenCode passthrough.
    "/oc.html": ("oc.html", "text/html; charset=utf-8"),
    "/oc.js": ("oc.js", "text/javascript"),
    # Mobile bar.
    "/mobilebar.html": ("mobilebar.html", "text/html; charset=utf-8"),
    "/mobilebar.js": ("mobilebar.js", "text/javascript"),
    # Voice turn.
    "/voiceturn.html": ("voiceturn.html", "text/html; charset=utf-8"),
    "/voiceturn.js": ("voiceturn.js", "text/javascript"),
    # Wake watch.
    "/wakewatch.html": ("wakewatch.html", "text/html; charset=utf-8"),
    "/wakewatch.js": ("wakewatch.js", "text/javascript"),
    # Chat panel (POST /api/chat + GET /api/history).
    "/chat.html": ("chat.html", "text/html; charset=utf-8"),
    "/chat.js": ("chat.js", "text/javascript"),
    # Context Pack panel (skill context + plan preview before execution).
    "/context.html": ("context.html", "text/html; charset=utf-8"),
    "/context.js": ("context.js", "text/javascript"),
    # Hub landing panel (read-only health / usage / agents / queue).
    "/hub.html": ("hub.html", "text/html; charset=utf-8"),
    "/hub.js": ("hub.js", "text/javascript"),
    # Work board panel (GET /api/work).
    "/work.html": ("work.html", "text/html; charset=utf-8"),
    "/work.js": ("work.js", "text/javascript"),
    # Spend panel (GET /api/spend: today's token usage vs daily budget).
    "/spend.html": ("spend.html", "text/html; charset=utf-8"),
    "/spend.js": ("spend.js", "text/javascript"),
    # Usage models panel (GET /api/usage/models: top models by message count).
    "/usagemodels.html": ("usagemodels.html", "text/html; charset=utf-8"),
    "/usagemodels.js": ("usagemodels.js", "text/javascript"),
    # Usage daily panel (GET /api/usage/daily: per-day message counts).
    "/usagedaily.html": ("usagedaily.html", "text/html; charset=utf-8"),
    "/usagedaily.js": ("usagedaily.js", "text/javascript"),
    # Companion digest panel (GET /api/companion/digest).
    "/companiondigest.html": ("companiondigest.html", "text/html; charset=utf-8"),
    "/companiondigest.js": ("companiondigest.js", "text/javascript"),
    # Companion briefing panel (GET /api/companion/briefing).
    "/companionbriefing.html": ("companionbriefing.html", "text/html; charset=utf-8"),
    "/companionbriefing.js": ("companionbriefing.js", "text/javascript"),
    # SelfHeal errors panel (GET /api/selfheal/errors).
    "/selfhealerrors.html": ("selfhealerrors.html", "text/html; charset=utf-8"),
    "/selfhealerrors.js": ("selfhealerrors.js", "text/javascript"),
    # SelfHeal status panel (GET /api/selfheal/status).
    "/selfhealstatus.html": ("selfhealstatus.html", "text/html; charset=utf-8"),
    "/selfhealstatus.js": ("selfhealstatus.js", "text/javascript"),
    # Version panel (GET /api/version).
    "/version.html": ("version.html", "text/html; charset=utf-8"),
    "/version.js": ("version.js", "text/javascript"),
    # SelfHeal last panel (GET /api/selfheal/last).
    "/selfheallast.html": ("selfheallast.html", "text/html; charset=utf-8"),
    "/selfheallast.js": ("selfheallast.js", "text/javascript"),
    # Companion profile panel (GET /api/companion/profile).
    "/companionprofile.html": ("companionprofile.html", "text/html; charset=utf-8"),
    "/companionprofile.js": ("companionprofile.js", "text/javascript"),
    # SelfUpdate check panel (GET /api/selfupdate/check).
    "/selfupdatecheck.html": ("selfupdatecheck.html", "text/html; charset=utf-8"),
    "/selfupdatecheck.js": ("selfupdatecheck.js", "text/javascript"),
}


def serve_static(handler, path):
    """Serve a static asset for ``path``.

    Returns True when the path was a known static asset and a response was
    sent (200 with the file contents, or 404 ``{"error": name + " missing"}``
    when the asset file cannot be read). Returns False when ``path`` is not a
    static asset, so the caller can fall through to API routing.
    """
    entry = _ASSETS.get(path)
    if entry is None:
        return False
    name, ctype = entry
    try:
        with open(os.path.join(HERE, name), "rb") as fh:
            handler._send(200, fh.read(), ctype)
    except OSError:
        handler._send(404, {"error": name + " missing"})
    return True
