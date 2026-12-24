"""Tests for letta-style companion memory blocks (SQLite + API + MCP tool)."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import companion
import mcp_server


class MemoryBlocksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db = self.tmp.name

    def tearDown(self):
        try:
            os.unlink(self.db)
        except OSError:
            pass

    def test_set_get_list_delete(self):
        self.assertTrue(companion.block_set("user", "Prefers terse answers.", db_path=self.db)["ok"])
        self.assertTrue(companion.block_set("project", "Agent Deck on Termux.", db_path=self.db)["ok"])
        blk = companion.block_get("user", db_path=self.db)
        self.assertEqual(blk["value"], "Prefers terse answers.")
        blocks = companion.block_list(db_path=self.db)
        self.assertEqual([b["label"] for b in blocks], ["project", "user"])
        self.assertEqual(blocks[1]["chars"], len("Prefers terse answers."))
        self.assertEqual(companion.block_delete("user", db_path=self.db)["deleted"], 1)
        self.assertIsNone(companion.block_get("user", db_path=self.db))

    def test_set_replaces_in_place(self):
        companion.block_set("user", "old", db_path=self.db)
        companion.block_set("user", "new", db_path=self.db)
        self.assertEqual(companion.block_list(db_path=self.db)[0]["value"], "new")

    def test_label_validation_and_value_cap(self):
        self.assertFalse(companion.block_set("Bad Label!", "x", db_path=self.db)["ok"])
        self.assertFalse(companion.block_set("", "x", db_path=self.db)["ok"])
        out = companion.block_set("big", "x" * 10000, db_path=self.db)
        self.assertEqual(out["chars"], companion.BLOCK_MAX_CHARS)

    def test_missing_block_is_none(self):
        self.assertIsNone(companion.block_get("nope", db_path=self.db))

    def test_session_memories_remember_and_search(self):
        self.assertFalse(companion.memory_remember("", "", db_path=self.db)["ok"])  # title required
        r1 = companion.memory_remember("ses_1", "Built the terminal page", "xterm.js + PTY bridge", db_path=self.db)
        r2 = companion.memory_remember("ses_2", "Fixed provider catalog", "parsed awesome list", db_path=self.db)
        self.assertTrue(r1["ok"] and r2["ok"])
        allm = companion.memory_search(db_path=self.db)
        self.assertEqual([m["title"] for m in allm], ["Fixed provider catalog", "Built the terminal page"])
        hit = companion.memory_search("terminal", db_path=self.db)
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["session_id"], "ses_1")
        self.assertEqual(companion.memory_search("zzz", db_path=self.db), [])
        capped = companion.memory_remember("ses_3", "big", "x" * 5000, db_path=self.db)
        self.assertTrue(capped["ok"])
        self.assertEqual(len(companion.memory_search("big", db_path=self.db)[0]["detail"]),
                         companion.MEMORY_MAX_CHARS)

    def test_session_memory_mcp_tool(self):
        names = [t[0] for t in mcp_server.TOOLS]
        self.assertIn("deck_session_memory", names)

    def test_mcp_tool_registered_and_dispatches(self):
        names = [t[0] for t in mcp_server.TOOLS]
        self.assertIn("deck_memory_blocks", names)
        calls = []

        def fake_call(method, path, payload=None, timeout=120):
            calls.append((method, path, payload))
            return {"ok": True}

        orig = mcp_server.call
        mcp_server.call = fake_call
        try:
            mcp_server.handle("deck_memory_blocks", {"action": "set", "label": "user", "value": "hi"})
            mcp_server.handle("deck_memory_blocks", {"action": "list"})
            mcp_server.handle("deck_memory_blocks", {"action": "delete", "label": "user"})
        finally:
            mcp_server.call = orig
        self.assertEqual(calls[0], ("POST", "/api/companion/blocks", {"label": "user", "value": "hi"}))
        self.assertEqual(calls[1][:2], ("GET", "/api/companion/blocks"))
        self.assertEqual(calls[2], ("POST", "/api/companion/blocks/delete", {"label": "user"}))


if __name__ == "__main__":
    unittest.main()
