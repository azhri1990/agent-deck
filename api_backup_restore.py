"""Database backup/restore for the Agent Deck control plane.

Extracted from server.py (backup_db / restore_db). Serves /api/backup and
/api/restore. Stdlib-only: works on deck.db (read for backup, written for
restore) and stores dated backups inside WORKSPACE with retention of 20.
"""

import os
import sqlite3
import time

HERE = os.path.dirname(os.path.abspath(__file__))

DECK_DB = os.environ.get("DECK_DB", os.path.join(HERE, "data", "deck.db"))
WORKSPACE = os.environ.get(
    "WORKSPACE", os.path.realpath(os.path.join(HERE, "workspace"))
)


def backup_restore_routes(handler, path, payload=None):
    """Handle /api/backup and /api/restore. Returns the response dict or None."""
    payload = payload or {}
    if path == "/api/backup":
        return backup_db()
    if path == "/api/restore":
        return restore_db(str(payload.get("path") or ""))
    return None


def safe_under(root, rel):
    """Resolve ``rel`` under ``root`` and reject anything escaping it."""
    root = os.path.realpath(root)
    p = os.path.realpath(os.path.join(root, rel or "."))
    if p != root and not p.startswith(root + os.sep):
        raise PermissionError("path outside workspace")
    return p


def backup_db(tag=""):
    """Consistent SQLite backup of deck.db into WORKSPACE.

    Returns {"ok": True, "path": name, "bytes": n, "kept": k} or
    {"ok": False, "error": ...} on failure. Never overwrites an existing
    backup; keeps the 20 newest by mtime.
    """
    try:
        base = "deck-backup-" + time.strftime("%Y%m%d-%H%M%S") + (("-" + tag) if tag else "")
        name = base + ".db"
        n = 1
        while os.path.exists(os.path.join(WORKSPACE, name)):  # never overwrite an existing backup
            n += 1
            name = f"{base}-{n}.db"
        dest_path = os.path.join(WORKSPACE, name)
        src = sqlite3.connect(DECK_DB, timeout=5)
        dst = sqlite3.connect(dest_path)
        with dst:
            src.backup(dst)
        src.close()
        dst.close()
        keep = 20
        others = [f for f in os.listdir(WORKSPACE)
                  if f.startswith("deck-backup-") and f.endswith(".db") and f != name]
        others.sort(key=lambda f: os.path.getmtime(os.path.join(WORKSPACE, f)))
        for old in others[:max(0, len(others) - (keep - 1))]:
            try:
                os.unlink(os.path.join(WORKSPACE, old))
            except OSError:
                pass
        return {"ok": True, "path": name, "bytes": os.path.getsize(dest_path), "kept": min(len(others) + 1, keep)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:160]}


def restore_db(name=""):
    """Restore deck.db from a WORKSPACE backup; the current state is snapshotted first.

    Returns {"ok": True, "restored": name, "safety_backup": path} or
    {"ok": False, "error": ...}. Rejects path traversal (basename mismatch).
    """
    try:
        if name:
            if os.path.basename(name) != name:
                raise ValueError("bad backup name")
            path = safe_under(WORKSPACE, name)
        else:
            cands = [(os.path.getmtime(os.path.join(WORKSPACE, f)), f)
                     for f in os.listdir(WORKSPACE) if f.startswith("deck-backup-") and f.endswith(".db")]
            if not cands:
                raise FileNotFoundError("no backup found in the workspace")
            path = os.path.join(WORKSPACE, max(cands)[1])
        if not os.path.isfile(path):
            raise FileNotFoundError("backup not found")
        src = sqlite3.connect(path, timeout=5)
        chk = src.execute("pragma quick_check").fetchone()
        if not chk or chk[0] != "ok":
            src.close()
            raise ValueError("backup is not a healthy sqlite database")
        safety = backup_db(tag="pre-restore")
        dst = sqlite3.connect(DECK_DB, timeout=5)
        with dst:
            src.backup(dst)
        src.close()
        dst.close()
        return {"ok": True, "restored": os.path.basename(path), "safety_backup": safety.get("path")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:160]}
