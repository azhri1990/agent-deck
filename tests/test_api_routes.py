"""Dispatch tests for the split API modules (fake handler, no sockets)."""

import os
import unittest
import unittest.mock

import api_backup_restore
import api_companion
import api_routes
import api_selfheal
import companion
import selfheal
import server

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FakeHandler:
    def __init__(self):
        self.sent = []

    def _send(self, code, body, ctype=None):
        self.sent.append((code, body))


class DispatchTest(unittest.TestCase):
    def test_handle_get_unknown_path_returns_false(self):
        h = FakeHandler()
        self.assertFalse(api_routes.handle_get(h, "/api/definitely-not-a-route", {}))
        self.assertEqual(h.sent, [])

    def test_handle_post_unknown_path_returns_false(self):
        h = FakeHandler()
        self.assertFalse(api_routes.handle_post(h, "/api/definitely-not-a-route", {}))
        self.assertEqual(h.sent, [])

    def test_mining_payload_has_reports_and_registry(self):
        d = server.mining_payload()
        self.assertTrue(d["ok"])
        self.assertIn("MINING-INDEX", d["reports"])
        self.assertIn("MINING-PROVIDERS", d["reports"])
        self.assertIn("repos", d["registry"]["counts"])
        self.assertGreater(d["registry"]["counts"]["repos"], 3000)

    def test_read_doc_serves_mining_report(self):
        d = server.read_doc("MINING-PROVIDERS")
        self.assertTrue(d["ok"])
        self.assertIn("AI providers", d["content"])

    def test_mining_route_dispatches(self):
        h = FakeHandler()
        self.assertTrue(api_routes.handle_get(h, "/api/mining", {}))
        self.assertEqual(h.sent[0][0], 200)
        self.assertTrue(h.sent[0][1]["ok"])

    def test_agents_payload_reports_installed_clis(self):
        with unittest.mock.patch.object(server.shutil, "which", side_effect=lambda c: "/usr/bin/" + c if c == "opencode" else None):
            with unittest.mock.patch.object(server.subprocess, "run",
                                            return_value=__import__("subprocess").CompletedProcess([], 0, "opencode 9.9.9\n", "")):
                server.AGENTS_CACHE.update(at=0, payload=None)
                d = server.agents_payload(force=True)
        self.assertTrue(d["ok"])
        by = {a["name"]: a for a in d["agents"]}
        self.assertTrue(by["opencode"]["installed"])
        self.assertEqual(by["opencode"]["version"], "opencode 9.9.9")
        self.assertFalse(by["hermes"]["installed"])

    def test_traces_payload_reads_call_logs(self):
        import sqlite3
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".db") as tf:
            con = sqlite3.connect(tf.name)
            con.execute("create table call_logs (id integer primary key, timestamp text, method text, path text, "
                        "status integer, model text, provider text, account text, connection_id text, duration integer, "
                        "tokens_in integer, tokens_out integer, tokens_cache_read integer, tokens_cache_creation integer, "
                        "tokens_reasoning integer, tokens_compressed integer, cache_source text, request_type text, source_format text)")
            con.execute("insert into call_logs (timestamp, method, path, status, model, provider, duration, tokens_in, tokens_out, tokens_cache_read) "
                        "values ('2026-12-23T00:00:00', 'POST', '/v1/chat/completions', 200, 'auto/best-fast', 'omniroute', 120, 10, 5, 0)")
            con.execute("insert into call_logs (timestamp, method, path, status, model, provider, duration, tokens_in, tokens_out, tokens_cache_read) "
                        "values ('2026-12-23T00:01:00', 'POST', '/v1/chat/completions', 502, 'auto/best-fast', 'omniroute', 80, 0, 0, 0)")
            con.commit()
            con.close()
            with unittest.mock.patch.object(server, "DB", tf.name):
                d = server.traces_payload(5)
        self.assertTrue(d["ok"])
        self.assertEqual(d["count"], 2)
        self.assertEqual(d["traces"][0]["model"], "auto/best-fast")
        self.assertEqual(d["stats"]["calls"], 2)
        self.assertEqual(d["stats"]["errors"], 1)
        self.assertEqual(d["stats"]["top_models"][0], {"model": "auto/best-fast", "calls": 2})

    def test_spend_snapshot_statuses(self):
        import sqlite3
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".db") as tf:
            con = sqlite3.connect(tf.name)
            con.execute("create table usage_history (timestamp text, tokens_input integer, "
                        "tokens_output integer, calculated_cost_usd real)")
            con.execute("insert into usage_history values (datetime('now'), 90, 10, 0)")
            con.commit()
            con.close()
            s = selfheal.spend_snapshot(db_path=tf.name, budget=1000)
            self.assertTrue(s["ok"])
            self.assertEqual(s["tokens"], 100)
            self.assertEqual(s["status"], "ok")
            self.assertEqual(selfheal.spend_snapshot(db_path=tf.name, budget=110)["status"], "warn")
            self.assertEqual(selfheal.spend_snapshot(db_path=tf.name, budget=100)["status"], "over")

    def test_parse_provider_directory(self):
        md = """# Awesome
## Something Else
### Not the directory
| Provider | Free Models |
|---|---|
| Nope | 1 |
## Provider Directory
### Permanent Free Tiers
| Provider | Free Models | Credit Card? | Max Context | Modalities | Get API Key |
|---|---|---|---|---|---|
| NVIDIA NIM | 83 | Phone verification | 1M | Multimodal | <a href="https://build.nvidia.com/settings/api-keys">link</a> |
### Renewable Credits
| Provider | Free Models | Credit Model | Max Context | Modalities | Get API Key |
|---|---|---|---|---|---|
| Some AI | 5 | $10/month | 128K | Text | - |
"""
        ents = server.parse_provider_directory(md)
        self.assertEqual([e["name"] for e in ents], ["NVIDIA NIM", "Some AI"])
        self.assertEqual(ents[0]["free_models"], 83)
        self.assertEqual(ents[0]["key_url"], "https://build.nvidia.com/settings/api-keys")
        self.assertEqual(ents[1]["signup"], "$10/month")

    def test_provider_catalog_cached_file(self):
        cat = server.provider_catalog()
        self.assertEqual(cat.get("source"), "open-free-llm-api/awesome-freellm-apis")
        self.assertGreaterEqual(cat.get("count", 0), 10)

    def test_terminal_static_assets_served(self):
        for path in ("/term.html", "/term.js", "/vendor/xterm.js", "/vendor/xterm.css",
                     "/vendor/addon-fit.js", "/voice.html", "/voice.js", "/avatar.js",
                     "/mobile-bar.html", "/mobile-bar.js",
                     "/wake-watch.html", "/wake-watch.js",
                     "/crdt.html", "/crdt.js"):
            h = FakeHandler()
            self.assertTrue(api_routes.handle_get(h, path, {}))
            self.assertEqual(h.sent[0][0], 200, path)
            self.assertTrue(h.sent[0][1], path)

    def test_context_page_wires_skill_context_and_plan_preview(self):
        h = FakeHandler()
        api_routes.handle_get(h, "/context.js", {})
        body = h.sent[0][1].decode("utf-8", "replace")
        for needle in ("/api/skills", "/api/chat", "data-action", "pointerdown",
                       "preview", "contextText"):
            self.assertIn(needle, body)
        h2 = FakeHandler()
        self.assertTrue(api_routes.handle_get(h2, "/context.html", {}))
        self.assertEqual(h2.sent[0][0], 200)

    def test_spend_page_wires_spend_endpoint(self):
        h = FakeHandler()
        api_routes.handle_get(h, "/spend.js", {})
        body = h.sent[0][1].decode("utf-8", "replace")
        for needle in ("/api/spend", "data-action", "pointerdown", "refresh",
                        "statusClass", "budget-bar", "spend-detail"):
            self.assertIn(needle, body)
        h2 = FakeHandler()
        self.assertTrue(api_routes.handle_get(h2, "/spend.html", {}))
        self.assertEqual(h2.sent[0][0], 200)

    def test_hub_page_wires_health_usage_agents_queue_endpoints(self):
        h = FakeHandler()
        api_routes.handle_get(h, "/hub.js", {})
        body = h.sent[0][1].decode("utf-8", "replace")
        for needle in ("/api/health", "/api/usage", "/api/agents", "/api/queue",
                       "data-action", "pointerdown", "refresh", "orb"):
            self.assertIn(needle, body)
        h2 = FakeHandler()
        self.assertTrue(api_routes.handle_get(h2, "/hub.html", {}))
        self.assertEqual(h2.sent[0][0], 200)

    def test_chat_page_wires_chat_and_history_endpoints(self):
        h = FakeHandler()
        api_routes.handle_get(h, "/chat.js", {})
        body = h.sent[0][1].decode("utf-8", "replace")
        for needle in ("/api/chat", "/api/history", "/api/history/clear",
                       "data-action", "pointerdown", "setInterval"):
            self.assertIn(needle, body)
        h2 = FakeHandler()
        self.assertTrue(api_routes.handle_get(h2, "/chat.html", {}))
        self.assertEqual(h2.sent[0][0], 200)

    def test_crdt_page_wires_merge_endpoints(self):
        h = FakeHandler()
        api_routes.handle_get(h, "/crdt.js", {})
        body = h.sent[0][1].decode("utf-8", "replace")
        for needle in ("/api/crdt", "/api/crdt/merge", "data-action",
                       "pointerdown", "mvreg", "orset"):
            self.assertIn(needle, body)

    def test_terminal_page_wires_the_pty_bridge(self):
        h = FakeHandler()
        api_routes.handle_get(h, "/term.js", {})
        body = h.sent[0][1].decode("utf-8", "replace")
        for needle in ("/api/remote/pty/start", "/api/remote/pty/stream",
                       "/api/remote/pty/input", "/api/remote/pty/resize", "/api/remote/pty/close"):
            self.assertIn(needle, body)
        self.assertIn("offset", body)  # reconnect resumes from the last offset

    def test_sessions_graph_parent_child(self):
        import sqlite3
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".db") as tf:
            con = sqlite3.connect(tf.name)
            con.execute("create table session_v2 (id text primary key, parent_id text, title text, agent text, "
                        "model text, cost real, tokens_input integer, tokens_output integer, time_created integer)")
            con.execute("insert into session_v2 values ('root1', null, 'Root', 'build', 'm', 0.5, 100, 10, 3)")
            con.execute("insert into session_v2 values ('child1', 'root1', 'Child', 'explorer', 'm', 0.1, 50, 5, 2)")
            con.execute("insert into session_v2 values ('orphan1', 'gone', 'Orphan', 'general', 'm', 0, 0, 0, 1)")
            con.commit()
            con.close()
            with unittest.mock.patch.object(server, "OC_DB", tf.name):
                d = server.sessions_graph(10)
        self.assertTrue(d["ok"])
        self.assertEqual(d["count"], 3)
        self.assertEqual(d["roots"], 1)
        self.assertEqual(d["children"], 2)
        self.assertEqual(d["edges"], [{"from": "root1", "to": "child1"}])  # orphan edge dropped
        by = {n["id"]: n for n in d["nodes"]}
        self.assertTrue(by["orphan1"]["orphan"])
        self.assertEqual(by["root1"]["tokens_in"], 100)

    def test_sync_journal_push_pull(self):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".db") as tf:
            with unittest.mock.patch.object(server, "DECK_DB", tf.name):
                p = server.sync_push({"origin": "phone", "changes": [
                    {"kind": "block", "payload": {"label": "user", "value": "hi"}},
                    {"kind": "memory", "payload": {"title": "t1"}}]})
                self.assertTrue(p["ok"])
                self.assertEqual(p["pushed"], 2)
                head = p["head"]
                pull = server.sync_pull(0)
                self.assertEqual(len(pull["changes"]), 2)
                self.assertEqual(pull["cursor"], head)
                self.assertEqual(pull["changes"][1]["kind"], "memory")
                self.assertEqual(server.sync_pull(head)["changes"], [])
                server.sync_push({"changes": [{"kind": "note", "payload": "after"}]})
                tail = server.sync_pull(head)
                self.assertEqual(len(tail["changes"]), 1)
                self.assertEqual(tail["changes"][0]["kind"], "note")

    def test_sync_merge_lww_converges(self):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".db") as tf:
            with unittest.mock.patch.object(server, "DECK_DB", tf.name):
                a = server.sync_merge({"origin": "phone", "changes": [{"key": "theme", "value": "dark", "clock": 5}]})
                self.assertEqual([c["key"] for c in a["applied"]], ["theme"])
                # older clock loses
                b = server.sync_merge({"origin": "laptop", "changes": [{"key": "theme", "value": "light", "clock": 4}]})
                self.assertEqual(b["applied"], [])
                self.assertEqual(b["rejected"][0]["winner_clock"], 5)
                # same clock: origin tie-break (phone > laptop)
                c = server.sync_merge({"origin": "laptop", "changes": [{"key": "theme", "value": "light", "clock": 5}]})
                self.assertEqual(c["applied"], [])
                d = server.sync_merge({"origin": "tablet", "changes": [{"key": "theme", "value": "blue", "clock": 5}]})
                self.assertEqual([x["key"] for x in d["applied"]], ["theme"])
                st = server.sync_state()
                self.assertEqual(st["state"]["theme"]["value"], "blue")
                self.assertEqual(st["state"]["theme"]["clock"], 5)
                # tombstone: a delete wins by LWW and hides the key
                dl = server.sync_merge({"origin": "phone", "changes": [{"key": "theme", "clock": 9, "delete": True}]})
                self.assertTrue(dl["applied"][0]["deleted"])
                self.assertNotIn("theme", server.sync_state()["state"])
                # an older set must not resurrect it
                old = server.sync_merge({"origin": "laptop", "changes": [{"key": "theme", "value": "red", "clock": 8}]})
                self.assertEqual(old["applied"], [])
                self.assertNotIn("theme", server.sync_state()["state"])

    def test_voice_turn_audio_b64_converts_and_cleans(self):
        import base64
        import subprocess as sp
        import voice
        calls = {}

        def fake_run(cmd, **kw):
            calls["cmd"] = cmd
            with open(cmd[-1], "wb") as fh:  # simulate ffmpeg writing the wav
                fh.write(b"RIFF")
            return sp.CompletedProcess(cmd, 0, "", "")

        def fake_turn(utterance, llm=None, tts_mode="synth"):
            calls["utterance"] = utterance
            calls["wav_existed"] = os.path.exists(utterance["audio"])
            return {"ok": True, "transcript": "hi", "reply": "yo", "stages": []}

        with unittest.mock.patch.object(server.subprocess, "run", side_effect=fake_run), \
             unittest.mock.patch.object(voice, "run_turn", side_effect=fake_turn):
            out = server.voice_turn({"audio_b64": base64.b64encode(b"fake-audio").decode(),
                                     "format": "audio/webm", "tts_mode": "none"})
        self.assertTrue(out["ok"])
        self.assertEqual(calls["cmd"][0], "ffmpeg")
        self.assertIn("-ar", calls["cmd"])
        self.assertTrue(calls["utterance"]["audio"].endswith(".wav"))
        self.assertTrue(calls["wav_existed"])
        self.assertFalse(os.path.exists(calls["utterance"]["audio"]))  # temp files cleaned up

    def test_voice_turn_bad_audio_b64(self):
        with unittest.mock.patch.object(server.subprocess, "run", side_effect=RuntimeError("ffmpeg broke")):
            out = server.voice_turn({"audio_b64": "aGVsbG8=", "format": "audio/webm"})
        self.assertFalse(out["ok"])
        self.assertIn("could not decode", out["error"])

    def test_agents_route_dispatches(self):
        server.AGENTS_CACHE.update(at=server.time.time(),
                                   payload={"ok": True, "agents": [], "installed": 0})
        h = FakeHandler()
        self.assertTrue(api_routes.handle_get(h, "/api/agents", {}))
        self.assertEqual(h.sent[0][0], 200)
        self.assertIn("agents", h.sent[0][1])

    def test_companion_state_exposes_orb_for_avatar(self):
        h = FakeHandler()
        out = api_companion.companion_routes(h, "/api/companion/state", params={})
        if out is None:
            out = h.sent[0][1]
        self.assertTrue(out.get("ok"))
        orb = out.get("orb") or {}
        self.assertIn(orb.get("mood"), ("idle", "thinking", "alert"))
        for field in ("color", "pulse", "intensity"):
            self.assertIn(field, orb)

    def test_companion_unknown_path_returns_none(self):
        h = FakeHandler()
        self.assertIsNone(api_companion.companion_routes(h, "/api/companion/nope", params={}))
        self.assertIsNone(api_companion.companion_routes(h, "/api/companion/nope", {}))

    def test_handle_post_companion_ask(self):
        old = server.companion_ask
        server.companion_ask = lambda q, model: {"ok": True, "q": q, "model": model}
        try:
            out = api_companion.companion_routes(FakeHandler(), "/api/companion/ask",
                                                 {"q": "hello", "model": "m1"})
        finally:
            server.companion_ask = old
        self.assertEqual(out, {"ok": True, "q": "hello", "model": "m1"})

    def test_companion_counsel_route(self):
        old = companion.recommend_counsel
        companion.recommend_counsel = lambda q: {"ok": True, "echo": q}
        try:
            out = api_companion.companion_routes(FakeHandler(), "/api/companion/counsel", {"q": "hi"})
        finally:
            companion.recommend_counsel = old
        self.assertEqual(out, {"ok": True, "echo": "hi"})

    def test_selfheal_version_and_restart_guard(self):
        out = api_selfheal.selfheal_routes(FakeHandler(), "/api/version", params={})
        self.assertEqual(out["version"], selfheal.VERSION)
        out = api_selfheal.selfheal_routes(FakeHandler(), "/api/selfupdate/restart", {"confirm": False})
        self.assertEqual(out["_status"], 400)
        self.assertFalse(out["ok"])

    def test_selfheal_unknown_returns_none(self):
        self.assertIsNone(api_selfheal.selfheal_routes(FakeHandler(), "/api/selfheal/nope", params={}))
        self.assertIsNone(api_selfheal.selfheal_routes(FakeHandler(), "/api/selfheal/nope", {}))

    def test_backup_restore_dispatch(self):
        old = api_backup_restore.backup_db
        api_backup_restore.backup_db = lambda: {"ok": True, "path": "stub.db"}
        try:
            out = api_backup_restore.backup_restore_routes(FakeHandler(), "/api/backup", {})
        finally:
            api_backup_restore.backup_db = old
        self.assertEqual(out, {"ok": True, "path": "stub.db"})
        self.assertIsNone(api_backup_restore.backup_restore_routes(FakeHandler(), "/nope", {}))

    def test_server_is_thin_dispatcher(self):
        with open(os.path.join(HERE, "server.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn("api_routes.handle_get", src)
        self.assertIn("api_routes.handle_post", src)
        self.assertNotIn('path == "/api/companion/state"', src)
        self.assertNotIn('path == "/api/selfheal/status"', src)


if __name__ == "__main__":
    unittest.main()
