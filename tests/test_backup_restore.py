"""Tests for root-level api_backup_restore.py: backup_db / restore_db.

Follows the server-level BackupTest in test_deck.py but exercises the
extracted module directly (monkeypatching its DECK_DB / WORKSPACE globals).
"""

import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import api_backup_restore  # noqa: E402


class BackupRestoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = api_backup_restore.DECK_DB
        self.old_ws = api_backup_restore.WORKSPACE
        api_backup_restore.DECK_DB = os.path.join(self.tmp.name, "deck.db")
        api_backup_restore.WORKSPACE = os.path.join(self.tmp.name, "ws")
        os.makedirs(api_backup_restore.WORKSPACE)

    def tearDown(self):
        api_backup_restore.DECK_DB = self.old_db
        api_backup_restore.WORKSPACE = self.old_ws
        self.tmp.cleanup()

    def _seed_db(self, text="backup me"):
        con = sqlite3.connect(api_backup_restore.DECK_DB)
        with con:
            con.execute("create table if not exists messages (text)")
            con.execute("insert into messages (text) values (?)", (text,))
        con.close()

    def _texts(self):
        con = sqlite3.connect(api_backup_restore.DECK_DB)
        rows = con.execute("select text from messages").fetchall()
        con.close()
        return [r[0] for r in rows]

    def test_backup_roundtrip(self):
        self._seed_db("backup me")
        r = api_backup_restore.backup_db()
        self.assertTrue(r["ok"], r)
        path = os.path.join(api_backup_restore.WORKSPACE, r["path"])
        self.assertTrue(os.path.exists(path))
        con = sqlite3.connect(path)
        rows = con.execute("select text from messages").fetchall()
        con.close()
        self.assertEqual(rows[0][0], "backup me")

    def test_backup_never_overwrites(self):
        r1 = api_backup_restore.backup_db(tag="same")
        r2 = api_backup_restore.backup_db(tag="same")
        self.assertTrue(r1["ok"]) and self.assertTrue(r2["ok"])
        self.assertNotEqual(r1["path"], r2["path"])

    def test_restore_roundtrip(self):
        self._seed_db("original")
        b = api_backup_restore.backup_db()
        self._seed_db("added later")
        r = api_backup_restore.restore_db(b["path"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(self._texts(), ["original"])

    def test_restore_latest_uses_mtime(self):
        self._seed_db("first")
        a = api_backup_restore.backup_db()
        self._seed_db("second")
        api_backup_restore.backup_db()
        import time

        future = time.time() + 100
        os.utime(os.path.join(api_backup_restore.WORKSPACE, a["path"]), (future, future))
        r = api_backup_restore.restore_db()  # newest by mtime is the older-named backup
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["restored"], a["path"])
        self.assertEqual(self._texts(), ["first"])

    def test_backup_retention(self):
        self._seed_db("x")
        for _ in range(25):
            self.assertTrue(api_backup_restore.backup_db()["ok"])
        files = [f for f in os.listdir(api_backup_restore.WORKSPACE) if f.startswith("deck-backup-")]
        self.assertLessEqual(len(files), 20)

    def test_restore_rejects_traversal(self):
        r = api_backup_restore.restore_db("../outside.db")
        self.assertFalse(r["ok"])

    def test_restore_absolute_path_rejected(self):
        r = api_backup_restore.restore_db("/etc/passwd")
        self.assertFalse(r["ok"])

    def test_restore_no_backup(self):
        r = api_backup_restore.restore_db()
        self.assertFalse(r["ok"])


if __name__ == "__main__":
    unittest.main()
