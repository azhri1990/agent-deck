import os
import tempfile
import unittest

import crdt
import server


class CrdtPureTest(unittest.TestCase):
    def test_vector_clock_compare(self):
        self.assertEqual(crdt.vc_compare({"a": 1}, {"a": 2}), "lt")
        self.assertEqual(crdt.vc_compare({"a": 2}, {"a": 1}), "gt")
        self.assertEqual(crdt.vc_compare({"a": 1}, {"a": 1}), "eq")
        self.assertEqual(crdt.vc_compare({"a": 1}, {"b": 1}), "concurrent")
        self.assertEqual(crdt.vc_compare({}, {}), "eq")
        self.assertEqual(crdt.vc_merge({"a": 1}, {"a": 3, "b": 2}), {"a": 3, "b": 2})

    def test_mvreg_concurrent_keeps_both_happens_after_replaces(self):
        a = {"values": ["x"], "vc": {"dev-a": 1}}
        concurrent = crdt.mvreg_merge(a, {"values": ["y"], "vc": {"dev-b": 1}})
        self.assertEqual(sorted(concurrent["values"]), ["x", "y"])
        self.assertEqual(concurrent["vc"], {"dev-a": 1, "dev-b": 1})
        later = crdt.mvreg_merge(a, {"values": ["z"], "vc": {"dev-a": 2}})
        self.assertEqual(later["values"], ["z"])
        same = crdt.mvreg_merge(a, {"values": ["x"], "vc": {"dev-a": 1}})
        self.assertEqual(same["values"], ["x"])

    def test_orset_concurrent_add_survives_remove(self):
        s = crdt.orset_add({"elements": [], "tombstones": []}, "item", "dev-a:1")
        removed = crdt.orset_remove(s, "item")
        self.assertEqual(crdt.orset_members(removed), [])
        other = crdt.orset_add({"elements": [], "tombstones": []}, "item", "dev-b:1")
        merged = crdt.orset_merge(removed, other)
        self.assertEqual(crdt.orset_members(merged), ["item"])
        # removing after observing both tags removes for good
        gone = crdt.orset_remove(merged, "item")
        self.assertEqual(crdt.orset_members(crdt.orset_merge(gone, removed)), [])

    def test_state_key_and_clock(self):
        self.assertEqual(crdt.state_key("mvreg", "a:b").split(":", 2)[2], "a:b")
        self.assertEqual(crdt.state_clock("mvreg", {"vc": {"a": 2, "b": 3}}), 5)
        self.assertEqual(crdt.state_clock(
            "orset", {"elements": [1, 2], "tombstones": ["t"]}), 3)


class CrdtPersistTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = server.DECK_DB
        server.DECK_DB = os.path.join(self.tmp.name, "deck.db")
        self.saved_state = dict(server._CRDT_STATE)
        self.saved_loaded = server._CRDT_LOADED
        server._CRDT_STATE.clear()
        server._CRDT_LOADED = False

    def tearDown(self):
        server._CRDT_STATE.clear()
        server._CRDT_STATE.update(self.saved_state)
        server._CRDT_LOADED = self.saved_loaded
        server.DECK_DB = self.old_db
        self.tmp.cleanup()

    def _restart(self):
        server._CRDT_STATE.clear()
        server._CRDT_LOADED = False

    def test_mvreg_persisted_to_sync_state_and_rehydrated(self):
        r = server.crdt_merge({"mode": "mvreg", "origin": "dev-a", "changes": [
            {"key": "theme", "value": "dark", "vc": {"dev-a": 1}}]})
        self.assertTrue(r["applied"][0]["persisted"])
        r2 = server.crdt_merge({"mode": "mvreg", "origin": "dev-b", "changes": [
            {"key": "theme", "value": "light", "vc": {"dev-b": 1}}]})
        self.assertEqual(sorted(r2["applied"][0]["values"]), ["dark", "light"])
        st = server.sync_state()
        row = st["state"]["crdt:mvreg:theme"]
        self.assertEqual(row["clock"], 2)
        self.assertEqual(row["origin"], "dev-b")
        self.assertEqual(sorted(row["value"]["values"]), ["dark", "light"])
        # restart: in-memory state gone, DB hydration brings it back
        self._restart()
        again = server.crdt_state("theme")
        self.assertEqual(sorted(again["value"]["values"]), ["dark", "light"])
        # a later write after restart still merges against the hydrated reg
        r3 = server.crdt_merge({"mode": "mvreg", "origin": "dev-a", "changes": [
            {"key": "theme", "value": "solarized", "vc": {"dev-a": 2, "dev-b": 1}}]})
        self.assertEqual(r3["applied"][0]["values"], ["solarized"])

    def test_orset_persisted_and_rehydrated(self):
        r = server.crdt_merge({"mode": "orset", "origin": "dev-a", "changes": [
            {"key": "tags", "value": "red", "tag": "dev-a:1"},
            {"key": "tags", "value": "blue", "tag": "dev-a:2"}]})
        self.assertTrue(all(a["persisted"] for a in r["applied"]))
        server.crdt_merge({"mode": "orset", "origin": "dev-b", "changes": [
            {"key": "tags", "value": "red", "delete": True}]})
        st = server.sync_state()["state"]
        self.assertIn("crdt:orset:tags", st)
        self._restart()
        members = crdt.orset_members(server.crdt_state("tags")["value"])
        self.assertEqual(members, ["blue"])

    def test_persist_failure_never_fails_the_merge(self):
        server.DECK_DB = self.tmp.name  # a directory: sqlite cannot open it
        r = server.crdt_merge({"mode": "mvreg", "origin": "dev-a", "changes": [
            {"key": "theme", "value": "dark", "vc": {"dev-a": 1}}]})
        self.assertEqual(r["applied"][0]["values"], ["dark"])
        self.assertFalse(r["applied"][0]["persisted"])
        self.assertEqual(server.crdt_state("theme")["value"]["values"], ["dark"])


if __name__ == "__main__":
    unittest.main()
