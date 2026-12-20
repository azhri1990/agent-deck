"""Token auth shared by the HTTP handler (extracted from server.py).

The token lives here so every check sees one value; server.py mirrors it into
its module global for backwards compatibility with the public surface.
"""
import hmac
import os
import urllib.parse

TOKEN = os.environ.get("DECK_TOKEN", "")


def token_ok(supplied, expected):
    """Constant-time token comparison (no timing leak on the auth check)."""
    if not expected:
        return True
    return hmac.compare_digest(str(supplied or ""), str(expected))


def _authorized(handler):
    """True when the request may reach an /api/ endpoint.

    No token configured means open. The token may arrive in the X-Deck-Token
    header or as ?token= (hand-opened links and bookmarks).
    """
    if not TOKEN or not handler.path.startswith("/api/"):
        return True
    supplied = handler.headers.get("X-Deck-Token") or ""
    if not supplied:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(handler.path).query)
        supplied = (qs.get("token") or [""])[0]
    return token_ok(supplied, TOKEN)