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
