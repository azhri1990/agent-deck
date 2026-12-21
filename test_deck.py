import os
import sqlite3
import tempfile
import unittest

import companion
import selfheal
import server


class SafeUnderTest(unittest.TestCase):
    def test_inside(self):
        with tempfile.TemporaryDirectory() as d:
            p = server.safe_under(d, "a/b.txt")
            self.assertTrue(p.startswith(os.path.realpath(d)))

    def test_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(PermissionError):
                server.safe_under(d, "../outside")
            with self.assertRaises(PermissionError):
                server.safe_under(d, "/etc/passwd")


class ToolsTest(unittest.TestCase):
    def test_write_then_read(self):
        with tempfile.TemporaryDirectory() as d:
            text = ('ok\n```tool\n{"name": "write_file", "path": "notes/a.txt", "content": "hello"}\n```\n'
                    '```tool\n{"name": "read_file", "path": "notes/a.txt"}\n```')
            res = server.run_tools(text, root=d, approve=True)
            self.assertEqual(len(res), 2)
            self.assertIn("wrote 5 bytes", res[0])
            self.assertIn("hello", res[1])
            self.assertTrue(os.path.exists(os.path.join(d, "notes/a.txt")))

    def test_list(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "x.txt"), "w").close()
            res = server.run_tools('```tool\n{"name": "list_files", "path": "."}\n```', root=d)
            self.assertIn("x.txt", res[0])

    def test_search(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.txt"), "w") as fh:
                fh.write("hello world\nneedle here\n")
            os.makedirs(os.path.join(d, "sub"))
            with open(os.path.join(d, "sub", "b.txt"), "w") as fh:
                fh.write("another needle\n")
            res = server.run_tools('```tool\n{"name": "search_files", "path": ".", "pattern": "needle"}\n```', root=d)
            self.assertIn("a.txt:2", res[0])
            self.assertIn(os.path.join("sub", "b.txt") + ":1", res[0])
            res2 = server.run_tools('```tool\n{"name": "search_files", "path": ".", "pattern": "zzz"}\n```', root=d)
            self.assertIn("no matches", res2[0])
            res3 = server.run_tools('```tool\n{"name": "search_files", "path": ".", "pattern": "([bad"}\n```', root=d)
            self.assertIn("ERR", res3[0])

    def test_bad_json(self):
        self.assertEqual(server.run_tools("```tool\nnot json\n```"), ["tool: bad json"])

    def test_traversal_tool(self):
        with tempfile.TemporaryDirectory() as d:
            res = server.run_tools('```tool\n{"name": "read_file", "path": "../x"}\n```', root=d)
            self.assertIn("ERR", res[0])

    def test_xml_tool_call(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "y.txt"), "w").close()
            text = "<tool_call>\n<function=list_files>\n<parameter=path>\n.\n</parameter>\n</function>\n</tool_call>"
            res = server.run_tools(text, root=d)
            self.assertIn("y.txt", res[0])


class KeylessTest(unittest.TestCase):
    def test_filter(self):
        ids = ["cfp/x", "aho/y", "aihorde/z", "pln/a", "g4f/b", "github/c", "dva/d"]
        self.assertEqual(server.keyless_models(ids), ["cfp/x", "aho/y", "aihorde/z", "pln/a", "g4f/b"])

    def test_pick_one_per_family(self):
        ids = ["cfp/a", "cfp/b", "aho/x", "pln/z", "github/g", "aihorde/m"]
        self.assertEqual(server._pick_free(ids), ["cfp/a", "aho/x"])
        self.assertEqual(server._pick_free(ids, exclude={"cfp/a"}), ["cfp/b", "aho/x"])


class HistoryQueueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = server.DECK_DB
        server.DECK_DB = os.path.join(self.tmp.name, "sub", "deck.db")

    def tearDown(self):
        server.DECK_DB = self.old
        self.tmp.cleanup()

    def test_usage_top_models(self):
        server.save_message("assistant", "a", "omniroute", "m1")
        server.save_message("assistant", "b", "omniroute", "m1")
        server.save_message("assistant", "c", "omniroute", "m2")
        server.save_message("user", "no model")
        d = server.usage_top_models()
        self.assertTrue(d["ok"])
        self.assertEqual(d["models"][0], {"model": "m1", "messages": 2})
        self.assertEqual(d["models"][1], {"model": "m2", "messages": 1})

    def test_usage_daily(self):
        server.save_message("user", "hello")
        server.save_message("assistant", "world")
        d = server.usage_daily(7)
        self.assertTrue(d["ok"])
        self.assertEqual(d["days"][-1]["calls"], 2)

    def test_queue_clear(self):
        server.queue_add({"messages": [{"role": "user", "content": "a"}]}, "x")
        server.queue_add({"messages": [{"role": "user", "content": "b"}]}, "y")
        self.assertGreaterEqual(len(server.queue_list()), 2)
        r = server.queue_clear()
        self.assertTrue(r["ok"])
        self.assertGreaterEqual(r["cleared"], 2)
        self.assertEqual(server.queue_list(), [])

    def test_history_before_pagination(self):
        for i in range(5):
            server.save_message("user", f"msg {i}")
        page1 = server.list_history(limit=2)
        self.assertEqual([m["text"] for m in page1], ["msg 3", "msg 4"])
        page2 = server.list_history(limit=2, before=page1[0]["id"])
        self.assertEqual([m["text"] for m in page2], ["msg 1", "msg 2"])

    def test_history_search(self):
        server.save_message("user", "find the flux capacitor")
        server.save_message("assistant", "the flux capacitor is here")
        server.save_message("user", "unrelated message")
        hits = server.list_history(q="flux")
        self.assertEqual(len(hits), 2)
        self.assertTrue(all("flux" in h["text"] for h in hits))
        self.assertEqual(server.list_history(q="zzz-no-match"), [])
        self.assertEqual(len(server.list_history()), 3)

    def test_history_roundtrip(self):
        server.save_message("user", "hello")
        server.save_message("assistant", "hi", "omniroute", "m1")
        h = server.list_history()
        self.assertEqual([x["role"] for x in h], ["user", "assistant"])
        self.assertEqual(h[1]["via"], "omniroute")
        server.clear_history()
        self.assertEqual(server.list_history(), [])

    def test_queue_add_list(self):
        server.queue_add({"prompt": "x"}, "boom")
        q = server.queue_list()
        self.assertEqual(len(q), 1)
        self.assertEqual(q[0]["status"], "pending")
        self.assertEqual(q[0]["payload"]["payload"], {"prompt": "x"})


class EnvFileTest(unittest.TestCase):
    def test_load_env_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, ".env")
            with open(p, "w") as fh:
                fh.write("FAKE_DECK_KEY=abc123\nexport FAKE_DECK_KEY2='xyz'\n# comment\n")
            os.environ.pop("FAKE_DECK_KEY", None); os.environ.pop("FAKE_DECK_KEY2", None)
            self.assertTrue(server.load_env_file(p))
            self.assertEqual(os.environ.get("FAKE_DECK_KEY"), "abc123")
            self.assertEqual(os.environ.get("FAKE_DECK_KEY2"), "xyz")
            os.environ["FAKE_DECK_KEY"] = "keep"
            server.load_env_file(p)
            self.assertEqual(os.environ["FAKE_DECK_KEY"], "keep")
            os.environ.pop("FAKE_DECK_KEY", None); os.environ.pop("FAKE_DECK_KEY2", None)
        self.assertFalse(server.load_env_file(os.path.join(d, "missing.env")))


class SummarizeTest(unittest.TestCase):
    def test_summarize(self):
        captured = {}
        orig = server.chat

        def fake(payload, persist=True):
            captured.update(payload)
            return {"ok": True, "text": "- decision: ship it", "via": "test", "model": "m"}

        server.chat = fake
        try:
            r = server.summarize_chat([{"role": "user", "text": "hello"}, {"role": "assistant", "text": "hi"}])
        finally:
            server.chat = orig
        self.assertTrue(r["ok"])
        self.assertEqual(r["summary"], "- decision: ship it")
        self.assertIn("Summarize", captured["messages"][0]["content"])
        self.assertIn("user: hello", captured["messages"][1]["content"])
        self.assertFalse(server.summarize_chat([])["ok"])


class ModelTestTest(unittest.TestCase):
    def test_ping_ok_and_fail(self):
        orig = server.chat
        try:
            server.chat = lambda payload, persist=True: {"ok": True, "text": "OK", "via": "omniroute", "model": "auto/x"}
            r = server.model_test("auto/x")
            self.assertTrue(r["ok"])
            self.assertEqual(r["model"], "auto/x")
            self.assertEqual(r["via"], "omniroute")
            self.assertIn("ms", r)
            server.chat = lambda payload, persist=True: {"ok": False, "errors": ["boom"]}
            r2 = server.model_test("auto/y")
            self.assertFalse(r2["ok"])
            self.assertEqual(r2["error"], "boom")
        finally:
            server.chat = orig


class ProviderPassthroughTest(unittest.TestCase):
    def test_route_for_all_three(self):
        r = server.route_for("omniroute/auto/best-fast")
        self.assertEqual(r[0], server.OMNI)
        self.assertIsNone(r[1])
        self.assertEqual(r[2], "auto/best-fast")
        r2 = server.route_for("apinex/some/model")
        self.assertEqual(r2[0], server.EXTRA["apinex"][0])
        self.assertEqual(r2[2], "some/model")
        r3 = server.route_for("requesty/x/y")
        self.assertEqual(r3[0], server.EXTRA["requesty"][0])
        self.assertIsNone(server.route_for("auto/best-fast"))

    def test_providers_payload_lists_all(self):
        d = server.providers_payload(probe=False)
        self.assertTrue(d["ok"])
        for pid in ("omniroute", "apinex", "requesty"):
            self.assertIn(pid, d["providers"])
            self.assertIn("prefix", d["providers"][pid])
        self.assertTrue(d["providers"]["omniroute"]["configured"])


class ProvidersTest(unittest.TestCase):
    def test_no_keys_configured(self):
        saved = {}
        for k in ("APINEX_API_KEY", "REQUESTY_API_KEY"):
            saved[k] = os.environ.pop(k, None)
        try:
            ex = server.extra_providers(probe=False)
            self.assertFalse(ex["apinex"]["configured"])
            self.assertFalse(ex["requesty"]["configured"])
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v


class CompanionTest(unittest.TestCase):
    def test_learn_topics_and_recommend(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_from_message("fix this python bug in my code", model="auto/best-fast",
                                         via="omniroute", db_path=db)
            self.assertIn("code", companion.top_topics(db))
            rec = companion.recommend(db)
            self.assertTrue(rec["ok"])
            self.assertTrue(any("code" in (r.get("title", "") + r.get("detail", "")).lower()
                                for r in rec["recommendations"]))
            snap = companion.snapshot(db)
            self.assertTrue(snap["ok"])
            self.assertEqual(snap["mood"], "idle")

    def test_answer_recommends_model(self):
        r = companion.answer("which model should i use for a python code bug?")
        self.assertTrue(r["ok"])
        self.assertEqual(r["about"], "models")
        self.assertIn("code", r["answer"])

    def test_answer_covers_new_features(self):
        cases = [("how does the offline outbox work", "offline"),
                 ("what is the self check", "selfheal"),
                 ("how do i regenerate a reply", "chat"),
                 ("what are favorites", "models"),
                 ("can i use voice input", "voice"),
                 ("how do i switch theme", "theme")]
        for q, about in cases:
            r = companion.answer(q)
            self.assertTrue(r["ok"])
            self.assertEqual(r["about"], about, q)

    def test_answer_knows_the_app(self):
        r = companion.answer("how do I use ssh from this app?")
        self.assertTrue(r["ok"])
        self.assertEqual(r["about"], "remote")
        r2 = companion.answer("what can this app do?")
        self.assertTrue(r2["ok"])

    def test_forget_and_mood(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_event("error", "boom", db_path=db)
            self.assertEqual(companion.mood(db), "alert")
            self.assertTrue(companion.forget(db)["ok"])
            self.assertEqual(companion.prefs(db), [])

    def test_snapshot_folds_panel_data(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_from_message("fix python code", model="auto/best-fast", db_path=db)
            snap = companion.snapshot(db)
            self.assertTrue(snap["ok"])
            for key in ("profile", "digest", "briefing", "events", "recommendations", "prefs", "topics"):
                self.assertIn(key, snap)
            self.assertIn("code", snap["briefing"]["topics"])

    def test_digest(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_event("tab", "remote", db_path=db)
            companion.learn_event("tab", "files", db_path=db)
            companion.learn_from_message("fix python code", model="auto/best-fast", db_path=db)
            dg = companion.digest(db)
            self.assertTrue(dg["ok"])
            self.assertIn("tab", dg["counts"])
            self.assertIn("Recently:", dg["summary"])
            self.assertIn("code", dg["topics"])
            self.assertTrue(dg["models"])

    def test_briefing(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_from_message("fix python code", model="auto/best-fast", db_path=db)
            b = companion.briefing(db)
            self.assertTrue(b["ok"])
            self.assertIn("code", b["topics"])
            self.assertIn("auto/best-fast", b["briefing"])
            self.assertIn("Good to see you", b["briefing"])

    def test_profile_summary(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_from_message("fix this python code bug", model="auto/best-fast", via="omniroute", db_path=db)
            pr = companion.profile(db)
            self.assertTrue(pr["ok"])
            self.assertTrue(any(x["topic"] == "code" for x in pr["topics"]))
            self.assertTrue(any(x["model"] == "auto/best-fast" for x in pr["models"]))
            self.assertGreaterEqual(pr["events"], 1)

    def test_forget_pref(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_event("tab", "remote", db_path=db)
            companion.learn_event("tab", "files", db_path=db)
            res = companion.forget_pref("tab:remote", db)
            self.assertTrue(res["ok"])
            self.assertEqual(res["removed"], 1)
            keys = {p["key"] for p in companion.prefs(db, 50)}
            self.assertNotIn("tab:remote", keys)
            self.assertIn("tab:files", keys)

    def test_quick_prompts_ordered_by_learning(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            plain = companion.quick_prompts(db)
            self.assertTrue(plain["ok"])
            self.assertEqual(len(plain["prompts"]), 6)
            companion.learn_from_message("fix this python code bug", db_path=db)
            learned = companion.quick_prompts(db)
            self.assertIn("code", learned["topics"])
            self.assertEqual(learned["prompts"][0]["tags"][0], "code")

    def test_quick_prompts_include_humanize(self):
        ids = [q["id"] for q in companion.QUICK_PROMPTS]
        self.assertIn("humanize", ids)

    def test_recent_events(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_event("tab", "remote", db_path=db)
            ev = companion.recent_events(db, 5)
            self.assertTrue(ev)
            self.assertEqual(ev[0]["kind"], "tab")
            self.assertEqual(ev[0]["detail"], "remote")

    def test_export_import_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            db1, db2 = os.path.join(d, "a.db"), os.path.join(d, "b.db")
            companion.learn_from_message("fix python code", model="auto/best-fast", db_path=db1)
            data = companion.export_memory(db1)
            self.assertTrue(data["ok"])
            self.assertTrue(data["prefs"])
            res = companion.import_memory(data, db2)
            self.assertTrue(res["ok"])
            self.assertGreaterEqual(res["imported_prefs"], 1)
            keys2 = {p["key"] for p in companion.prefs(db2, 50)}
            self.assertIn("topic:code", keys2)
            bad = companion.import_memory({"prefs": "nonsense"}, db2)
            self.assertIn("ok", bad)

    def test_learned_model_in_route(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_from_message("fix python code", model="auto/best-coding", db_path=db)
            r = companion.suggest_for_prompt("another code question", db_path=db)
            self.assertEqual(r["hints"][0].get("model"), "auto/best-coding")
            r2 = companion.suggest_for_prompt("code question", db_path=os.path.join(d, "empty.db"))
            self.assertNotIn("model", r2["hints"][0])

    def test_suggest_for_prompt(self):
        r = companion.suggest_for_prompt("fix this python bug in my code")
        self.assertTrue(r["ok"])
        self.assertIn("code", r["topics"])
        self.assertTrue(any(h["family"] == "coding" for h in r["hints"]))
        self.assertFalse(companion.suggest_for_prompt("")["ok"])

    def test_prefs_limit_is_keyword_safe(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_event("tab", "x", db_path=db)
            self.assertTrue(companion.prefs(db, limit=5))
            self.assertEqual(companion.prefs(5), [])  # an int as db_path is a no-op, never a crash

    def test_preference_decay(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_event("tab", "x", db_path=db)  # establishes the schema
            con = sqlite3.connect(db)
            con.execute("insert or replace into companion_prefs(key,value,confidence,hits,updated) "
                        "values('topic:code','',0.9,5,'2000-01-01 00:00:00')")
            con.execute("insert or replace into companion_prefs(key,value,confidence,hits,updated) "
                        "values('topic:files','',0.9,5,current_timestamp)")
            con.commit()
            con.close()
            by = {p["key"]: p["confidence"] for p in companion.prefs(db, 10)}
            self.assertLess(by["topic:code"], by["topic:files"])
            self.assertGreater(by["topic:files"], 0.85)  # a fresh preference keeps its strength

    def test_never_raises_on_bad_db(self):
        # a directory path can never be opened as sqlite - must return defaults, not raise
        self.assertEqual(companion.prefs("/nonexistent-dir/x.db"), [])
        self.assertEqual(companion.top_topics("/nonexistent-dir/x.db"), [])


class SelfhealTest(unittest.TestCase):
    def test_version(self):
        v = selfheal.version()
        self.assertRegex(v["version"], r"^\d+\.\d+\.\d+$")
        self.assertIn("pid", v)

    def test_check_all_scores(self):
        saved = selfheal.PROBES
        selfheal.PROBES = [
            lambda: {"name": "good", "ok": True, "detail": "x", "critical": True},
            lambda: {"name": "bad", "ok": False, "detail": "y", "critical": True},
        ]
        try:
            r = selfheal.check_all()
            self.assertFalse(r["ok"])
            self.assertEqual(r["score"], 70)
            self.assertEqual(len(r["checks"]), 2)
        finally:
            selfheal.PROBES = saved

    def test_run_heals_missing_workspace(self):
        with tempfile.TemporaryDirectory() as d:
            saved_ws, saved_probes = selfheal.WORKSPACE, selfheal.PROBES
            selfheal.WORKSPACE = os.path.join(d, "ws")
            selfheal.PROBES = [selfheal.probe_workspace]
            try:
                r = selfheal.run(auto=True)
                self.assertTrue(os.path.isdir(selfheal.WORKSPACE))
                self.assertTrue(r["after"]["ok"])
                self.assertTrue(r["actions"] and r["actions"][0]["applied"])
            finally:
                selfheal.WORKSPACE, selfheal.PROBES = saved_ws, saved_probes

    def test_docs_probe(self):
        c = selfheal.probe_docs()
        self.assertEqual(c["name"], "docs")
        self.assertTrue(c["ok"], c)
        self.assertIn("remedy", c)

    def test_errors_ledger(self):
        selfheal.record_error("stream", "upstream died")
        errs = selfheal.recent_errors()
        self.assertTrue(errs)
        self.assertEqual(errs[0]["kind"], "stream")
        self.assertTrue(errs[0]["hint"])

    def test_update_rejects_and_accepts(self):
        import tarfile
        with tempfile.TemporaryDirectory() as d:
            saved_ws = selfheal.WORKSPACE
            selfheal.WORKSPACE = d
            try:
                self.assertFalse(selfheal.update_check()["update_available"])
                src = os.path.join(d, "payload.txt")
                with open(src, "w") as fh:
                    fh.write("hi")
                good = os.path.join(d, "agent-deck-9.9.9.tar.gz")
                with tarfile.open(good, "w:gz") as tf:
                    tf.add(src, arcname="NOTES.md")
                self.assertTrue(selfheal.update_check()["update_available"])
                bad = os.path.join(d, "agent-deck-9.9.8.tar.gz")
                with tarfile.open(bad, "w:gz") as tf:
                    tf.add(src, arcname="../evil.py")
                self.assertFalse(selfheal.update_apply(os.path.basename(bad), dest=d)["ok"])
                old = os.path.join(d, "agent-deck-0.0.1.tar.gz")
                with tarfile.open(old, "w:gz") as tf:
                    tf.add(src, arcname="NOTES.md")
                self.assertFalse(selfheal.update_apply(os.path.basename(old), dest=d)["ok"])
                res = selfheal.update_apply(os.path.basename(good), dest=d)
                self.assertTrue(res["ok"])
                self.assertTrue(os.path.exists(os.path.join(d, "NOTES.md")))
            finally:
                selfheal.WORKSPACE = saved_ws


class UiWiringTest(unittest.TestCase):
    def test_chat_has_inline_suggestions(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        for marker in ('id="suggest"', "refreshSuggestions", "/api/companion/state", "className = 'chip'", "function mdLite", "updateRouteChip", "/api/companion/route",
                       'id="modelFilter"', 'aria-live="polite"', "aria-label=\"views\"", 'id="updateApply"', 'id="updateRestart"',
                       'id="regen"', "function regenerate", 'id="exportChat"', "Rename chat", 'id="sheet"', "function openSheet",
                       'role="dialog"', "Escape", "deckView", 'id="stop"', "currentAbort", 'id="theme"', "body.light", "deckTheme",
                       "del-msg", "className = 'ts'", 'id="favModel"', "deckFavModels", 'id="toast"', "function toast", 'id="compEvents"', "r.events",
                       "maybeInsight", "className = 'insight'", "copyDiagnostics", 'id="copyDiag"', 'id="agRun"', "'/api/agent'", 'id="ptyKeys"', "KEY_SEQ",
                       'id="mic"', "webkitSpeechRecognition", "function parentPath", "deckOutbox", "outboxFlush", "deck-backup-"):
            self.assertIn(marker, html)

    def test_recommendation_shape_for_chips(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "c.db")
            companion.learn_from_message("write some python code", db_path=db)
            recs = companion.recommend(db)["recommendations"]
            self.assertTrue(recs)
            for r in recs:
                self.assertIn("title", r)
                self.assertIn("detail", r)


class ModelsCacheTest(unittest.TestCase):
    def test_ttl_cache(self):
        calls = []
        orig = server.http_json
        server.http_json = lambda *a, **k: (calls.append(1), {"data": [{"id": "auto/x"}, {"id": "auto/y"}]})[1]
        server.MODELS_CACHE.update(at=0.0, payload=None)
        try:
            a = server.models_payload()
            b = server.models_payload()          # served from cache
            self.assertEqual(len(calls), 1)
            self.assertEqual(a["count"], b["count"])
            server.models_payload(force=True)    # bypasses the cache
            self.assertEqual(len(calls), 2)
        finally:
            server.http_json = orig
            server.MODELS_CACHE.update(at=0.0, payload=None)


    def test_stale_fallback_when_gateway_dies(self):
        calls = {"n": 0}

        def fake(*a, **k):
            calls["n"] += 1
            if calls["n"] == 1:
                return {"data": [{"id": "auto/x"}]}
            raise RuntimeError("gateway down")

        orig = server.http_json
        server.http_json = fake
        server.MODELS_CACHE.update(at=0.0, payload=None)
        try:
            a = server.models_payload(force=True)
            self.assertTrue(a["ok"])
            b = server.models_payload(force=True)
            self.assertFalse(b["ok"])
            self.assertTrue(b.get("stale"))
            self.assertEqual(b["count"], 1)
            self.assertIn("gateway down", b["error"])
        finally:
            server.http_json = orig
            server.MODELS_CACHE.update(at=0.0, payload=None)


class EnrichRouteTest(unittest.TestCase):
    def test_capability_preference(self):
        old = dict(server.MODELS_CACHE)
        server.MODELS_CACHE["payload"] = {"meta": {
            "auto/plain": {"ctx": 1000, "tools": False, "vision": False},
            "auto/vision": {"ctx": 1000, "tools": False, "vision": True},
            "auto/tools": {"ctx": 1000, "tools": True, "vision": False}}, "families": {}}
        try:
            out = server.enrich_route([{"topic": "image", "family": "vision"}], used=["auto/plain"])
            self.assertEqual(out[0]["model"], "auto/vision")
            out2 = server.enrich_route([{"topic": "code", "family": "coding"}], used=["auto/plain"])
            self.assertEqual(out2[0]["model"], "auto/tools")
            out3 = server.enrich_route([{"topic": "docs", "family": "best-chat"}], used=["auto/plain"])
            self.assertEqual(out3[0]["model"], "auto/plain")
            server.MODELS_CACHE["payload"] = {"meta": {}, "families": {}}
            out4 = server.enrich_route([{"topic": "code"}], used=["auto/plain"])
            self.assertEqual(out4[0]["model"], "auto/plain")
        finally:
            server.MODELS_CACHE.clear()
            server.MODELS_CACHE.update(old)


class ModelsMetaTest(unittest.TestCase):
    def test_meta_from_catalog(self):
        orig = server.http_json
        server.http_json = lambda *a, **k: {"data": [
            {"id": "auto/x", "context_length": 1050000, "capabilities": {"tool_calling": True},
             "input_modalities": ["text", "image"]},
            {"id": "auto/y"}]}
        server.MODELS_CACHE.update(at=0.0, payload=None)
        try:
            p = server.models_payload(force=True)
            self.assertEqual(p["meta"]["auto/x"]["ctx"], 1050000)
            self.assertTrue(p["meta"]["auto/x"]["tools"])
            self.assertTrue(p["meta"]["auto/x"]["vision"])
            self.assertEqual(p["meta"]["auto/y"]["ctx"], 0)
        finally:
            server.http_json = orig
            server.MODELS_CACHE.update(at=0.0, payload=None)


class HandlerErrorNetTest(unittest.TestCase):
    def test_error_recorded_with_hint(self):
        captured = {}

        def fake(kind, detail=""):
            captured["kind"] = kind
            captured["detail"] = detail
            return {"hint": "retry with fallback"}

        orig = selfheal.record_error
        selfheal.record_error = fake
        try:
            body = server.record_handler_error("get", ValueError("boom"))
        finally:
            selfheal.record_error = orig
        self.assertFalse(body["ok"])
        self.assertEqual(captured["kind"], "get")
        self.assertIn("boom", captured["detail"])
        self.assertEqual(body["hint"], "retry with fallback")


class SelfCheckTest(unittest.TestCase):
    def test_parses_success(self):
        r = server.selfcheck(test_cmd=["sh", "-c", "echo 'Ran 7 tests in 0.1s' >&2; echo OK; exit 0"])
        self.assertTrue(r["ok"])
        self.assertEqual(r["tests"], 7)

    def test_parses_failure(self):
        r = server.selfcheck(test_cmd=["sh", "-c", "echo 'Ran 3 tests' >&2; echo FAILED >&2; exit 1"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["tests"], 3)


class DocReadTest(unittest.TestCase):
    def test_readme_served_and_unknown_rejected(self):
        r = server.read_doc("README")
        self.assertTrue(r["ok"])
        self.assertIn("Agent Deck", r["content"])
        with self.assertRaises(ValueError):
            server.read_doc("../../etc/passwd")
        with self.assertRaises(ValueError):
            server.read_doc("server")


class SkillReadTest(unittest.TestCase):
    def test_read_skill_sandboxed(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "demo-skill"))
            with open(os.path.join(d, "demo-skill", "SKILL.md"), "w") as fh:
                fh.write("# Demo\nhello skill")
            old = server.SKILLS_DIR
            server.SKILLS_DIR = d
            try:
                r = server.read_skill("demo-skill")
                self.assertTrue(r["ok"])
                self.assertIn("hello skill", r["content"])
                with self.assertRaises(ValueError):
                    server.read_skill("../etc")
                with self.assertRaises(FileNotFoundError):
                    server.read_skill("missing-skill")
            finally:
                server.SKILLS_DIR = old


class AuthAndLimitsTest(unittest.TestCase):
    def test_token_ok(self):
        self.assertTrue(server.token_ok("abc", "abc"))
        self.assertFalse(server.token_ok("abc", "abd"))
        self.assertFalse(server.token_ok("", "abc"))
        self.assertTrue(server.token_ok("", ""))          # no token configured = open
        self.assertTrue(server.token_ok(None, ""))

    def test_metrics_shape(self):
        m = server.metrics_payload()
        self.assertTrue(m["ok"])
        for key in ("requests", "uptime_s", "pty_sessions", "queue_pending", "models_cached", "models_cache_age_s", "version", "device"):
            self.assertIn(key, m)

    def test_device_stats_shape(self):
        d = server.device_stats()
        self.assertIsInstance(d, dict)
        self.assertIn("mem_total_mb", d)
        self.assertGreater(d["mem_total_mb"], 0)


class FsSearchTest(unittest.TestCase):
    def test_search(self):
        with tempfile.TemporaryDirectory() as d:
            old = server.WORKSPACE
            server.WORKSPACE = d
            try:
                with open(os.path.join(d, "a.txt"), "w") as fh:
                    fh.write("hello\nNEEDLE here\n")
                os.makedirs(os.path.join(d, "sub"))
                with open(os.path.join(d, "sub", "b.md"), "w") as fh:
                    fh.write("another needle\n")
                r = server.fs_search("needle")
                self.assertTrue(r["ok"])
                self.assertEqual(len(r["hits"]), 2)
                self.assertTrue(all("needle" in h["text"].lower() for h in r["hits"]))
                with open(os.path.join(d, "bin.dat"), "wb") as fh:
                    fh.write(b"\x00\x01needle")
                r2 = server.fs_search("needle")
                self.assertTrue(all(not h["path"].endswith(".dat") for h in r2["hits"]))
                with self.assertRaises(ValueError):
                    server.fs_search("")
            finally:
                server.WORKSPACE = old


class FsRenameTest(unittest.TestCase):
    def test_rename(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "a.txt"), "w").close()
            r = server.fs_rename("a.txt", "sub/b.txt", root=d)
            self.assertTrue(r["ok"])
            self.assertTrue(os.path.exists(os.path.join(d, "sub", "b.txt")))
            with self.assertRaises(FileNotFoundError):
                server.fs_rename("missing.txt", "x.txt", root=d)
            with self.assertRaises(PermissionError):
                server.fs_rename("sub/b.txt", "../out.txt", root=d)
            open(os.path.join(d, "c.txt"), "w").close()
            with self.assertRaises(FileExistsError):
                server.fs_rename("sub/b.txt", "c.txt", root=d)


class CompanionAskTest(unittest.TestCase):
    def test_ask_grounds_and_calls_model(self):
        captured = {}
        orig = server.chat

        def fake(payload, persist=True):
            captured.update(payload)
            return {"ok": True, "text": "Use the Files tab.", "via": "test", "model": "m1"}

        server.chat = fake
        try:
            r = server.companion_ask("where do i edit files?")
        finally:
            server.chat = orig
        self.assertTrue(r["ok"])
        self.assertEqual(r["answer"], "Use the Files tab.")
        self.assertIn("Deck Companion", captured["messages"][0]["content"])
        self.assertEqual(captured["messages"][1]["content"], "where do i edit files?")
        self.assertFalse(server.companion_ask("")["ok"])


class AgentSystemTest(unittest.TestCase):
    def test_agent_forwards_system_prompt(self):
        captured = {}
        orig = server.chat

        def fake(payload, persist=True):
            captured.update(payload)
            return {"ok": True, "text": "done", "via": "test", "model": "m"}

        server.chat = fake
        try:
            r = server.agent({"prompt": "hi", "system": "be terse"})
        finally:
            server.chat = orig
        self.assertTrue(r["ok"])
        self.assertEqual(captured["messages"][0], {"role": "system", "content": "be terse"})
        self.assertEqual(captured["messages"][1]["content"][:30], server.AGENT_SYSTEM[:30])


class ConsentTest(unittest.TestCase):
    def test_medium_requires_approval(self):
        with tempfile.TemporaryDirectory() as d:
            text = '```tool\n{"name": "write_file", "path": "x.txt", "content": "hi"}\n```'
            res = server.run_tools(text, root=d)
            self.assertIn("DENIED", res[0])
            self.assertFalse(os.path.exists(os.path.join(d, "x.txt")))
            res2 = server.run_tools(text, root=d, approve=True)
            self.assertIn("wrote", res2[0])
            self.assertTrue(os.path.exists(os.path.join(d, "x.txt")))

    def test_low_risk_always_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "a.txt"), "w").close()
            res = server.run_tools('```tool\n{"name": "list_files", "path": "."}\n```', root=d)
            self.assertIn("a.txt", res[0])

    def test_policy_map(self):
        self.assertEqual(server.tool_decision("write_file"), "deny")
        self.assertEqual(server.tool_decision("write_file", approve=True), "allow")
        self.assertEqual(server.tool_decision("read_file"), "allow")


class AuditTrailTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = server.DECK_DB
        server.DECK_DB = os.path.join(self.tmp.name, "deck.db")

    def tearDown(self):
        server.DECK_DB = self.old
        self.tmp.cleanup()

    def test_tool_actions_are_audited_with_risk(self):
        with tempfile.TemporaryDirectory() as ws:
            server.run_tools('```tool\n{"name": "write_file", "path": "a.txt", "content": "hi"}\n```', root=ws)
            server.run_tools('```tool\n{"name": "list_files", "path": "."}\n```', root=ws)
        rows = server.audit_list()
        self.assertGreaterEqual(len(rows), 2)
        self.assertEqual(rows[0]["tool"], "list_files")
        self.assertEqual(rows[0]["risk"], "low")
        self.assertEqual(rows[1]["tool"], "write_file")
        self.assertEqual(rows[1]["risk"], "medium")


class AuditRetentionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = server.DECK_DB
        server.DECK_DB = os.path.join(self.tmp.name, "deck.db")

    def tearDown(self):
        server.DECK_DB = self.old
        self.tmp.cleanup()

    def test_old_rows_are_pruned(self):
        old_keep = server.AUDIT_KEEP
        server.AUDIT_KEEP = 3
        try:
            for i in range(6):
                server.audit_tool("read_file", f"f{i}.txt", "ok")
            rows = server.audit_list(10)
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]["path"], "f5.txt")
        finally:
            server.AUDIT_KEEP = old_keep


class GatewayRemedyTest(unittest.TestCase):
    def setUp(self):
        self.old_wait = server.GATEWAY_WAIT
        server.GATEWAY_WAIT = 0

    def tearDown(self):
        server.GATEWAY_WAIT = self.old_wait

    def test_restart_reports_before_after(self):
        import subprocess as sp
        orig_probe = selfheal.probe_omniroute
        orig_run = sp.run
        selfheal.probe_omniroute = lambda: {"name": "omniroute", "ok": False, "detail": "down"}

        class R:
            returncode = 0
            stdout = "restarted"
            stderr = ""

        sp.run = lambda *a, **k: R()
        try:
            r = server.gateway_remedy("omniroute")
        finally:
            selfheal.probe_omniroute = orig_probe
            sp.run = orig_run
        self.assertIn("before", r)
        self.assertIn("after", r)
        self.assertEqual(r["exit"], 0)

    def test_unknown_gateway(self):
        self.assertFalse(server.gateway_remedy("nginx")["ok"])


class RemoteAuditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = server.DECK_DB
        server.DECK_DB = os.path.join(self.tmp.name, "deck.db")

    def tearDown(self):
        server.DECK_DB = self.old
        self.tmp.cleanup()

    def test_remote_exec_is_audited(self):
        import subprocess as sp

        class Fake:
            returncode = 0
            stdout = "ok"
            stderr = ""

        orig = sp.run
        sp.run = lambda *a, **k: Fake()
        try:
            code, body = server.remote_exec({"host": "127.0.0.1", "command": "uname -a"})
        finally:
            sp.run = orig
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        rows = server.audit_list()
        self.assertTrue(any(x["tool"] == "remote_exec" and x["risk"] == "high" for x in rows))


class CircuitBreakerTest(unittest.TestCase):
    def setUp(self):
        server.PROVIDER_HEALTH.clear()

    def tearDown(self):
        server.PROVIDER_HEALTH.clear()

    def test_trip_and_cooldown(self):
        import time
        now = time.time()
        self.assertTrue(server.cb_ok("cfp", now))
        for _ in range(server.CB_THRESHOLD):
            server.cb_record("cfp", False, now)
        self.assertFalse(server.cb_ok("cfp", now + 1))
        self.assertEqual(server.metrics_payload()["provider_breakers"].get("cfp"), "open")
        self.assertTrue(server.cb_ok("cfp", now + server.CB_COOLDOWN + 1))

    def test_success_resets(self):
        now = 1000.0
        for _ in range(server.CB_THRESHOLD - 1):
            server.cb_record("aho", False, now)
        server.cb_record("aho", True, now)
        server.cb_record("aho", False, now)
        self.assertTrue(server.cb_ok("aho", now + 1))  # not tripped after the reset


class LatencyTest(unittest.TestCase):
    def test_track_and_metrics(self):
        server.LAT.clear()
        try:
            server.track_latency("/api/x?a=1", 100)
            server.track_latency("/api/x", 50)
            self.assertEqual(server.LAT["/api/x"], [2, 150.0])
            m = server.metrics_payload()
            self.assertEqual(m["latency"]["/api/x"]["n"], 2)
            self.assertEqual(m["latency"]["/api/x"]["avg_ms"], 75.0)
            server.track_latency("/api/chat/stream", 99999)   # SSE must not be recorded
            self.assertNotIn("/api/chat/stream", server.LAT)
        finally:
            server.LAT.clear()


class ClampTest(unittest.TestCase):
    def test_clamp(self):
        self.assertEqual(server.clamp_int("50", 1, 1, 10), 10)
        self.assertEqual(server.clamp_int("x", 7, 1, 10), 7)
        self.assertEqual(server.clamp_int(None, 5, 1, 10), 5)
        self.assertEqual(server.clamp_int(-3, 5, 1, 10), 1)
        self.assertEqual(server.clamp_int(4, 5, 1, 10), 4)


class ContentTextTest(unittest.TestCase):
    def test_flatten(self):
        self.assertEqual(server.content_text("plain"), "plain")
        self.assertEqual(server.content_text(None), "")
        parts = [{"type": "text", "text": "look at this"}, {"type": "image_url", "image_url": {"url": "data:..."}}]
        self.assertEqual(server.content_text(parts), "look at this")


class SystemPromptTest(unittest.TestCase):
    def test_with_system(self):
        msgs = [{"role": "user", "content": "hi"}]
        self.assertEqual(server.with_system(msgs, ""), msgs)
        out = server.with_system(msgs, "be terse")
        self.assertEqual(out[0], {"role": "system", "content": "be terse"})
        self.assertEqual(out[1]["content"], "hi")
        self.assertEqual(len(msgs), 1)  # the input list is not mutated


class LocalCacheTest(unittest.TestCase):
    def test_local_ttl_cache(self):
        calls = []
        orig = server.http_json
        server.http_json = lambda *a, **k: (calls.append(1), {"models": [{"name": "m1"}, {"name": "m2"}]})[1]
        server.LOCAL_CACHE.update(at=0.0, payload=None)
        try:
            a = server.local_payload()
            b = server.local_payload()
            self.assertEqual(len(calls), 1)
            self.assertEqual(a["count"], 2)
            self.assertEqual(b["count"], 2)
            server.local_payload(force=True)
            self.assertEqual(len(calls), 2)
        finally:
            server.http_json = orig
            server.LOCAL_CACHE.update(at=0.0, payload=None)


class GzipTest(unittest.TestCase):
    def test_gzip_only_when_useful(self):
        import gzip as gz
        small = b"x" * 100
        self.assertEqual(server.maybe_gzip(small, "text/html", "gzip"), (small, None))
        big = b"x" * 5000
        body, enc = server.maybe_gzip(big, "text/html", "gzip, deflate")
        self.assertEqual(enc, "gzip")
        self.assertLess(len(body), len(big))
        self.assertEqual(gz.decompress(body), big)
        self.assertEqual(server.maybe_gzip(big, "text/html", ""), (big, None))
        self.assertEqual(server.maybe_gzip(big, "image/png", "gzip"), (big, None))
        self.assertEqual(server.maybe_gzip(big, "application/json", "gzip")[1], "gzip")


class AutoHealTest(unittest.TestCase):
    def test_cycle_records_result(self):
        saved = selfheal.PROBES
        selfheal.PROBES = [lambda: {"name": "good", "ok": True, "detail": "x", "critical": True}]
        old = server.AUTO_HEAL["last"]
        try:
            out = server.auto_heal_cycle()
            self.assertTrue(out["ok"])
            self.assertEqual(out["score"], 100)
            self.assertIs(server.AUTO_HEAL["last"], out)
            self.assertIn("interval", out)
        finally:
            selfheal.PROBES = saved
            server.AUTO_HEAL["last"] = old


class CompanionPlanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = server.DECK_DB
        server.DECK_DB = os.path.join(self.tmp.name, "deck.db")

    def tearDown(self):
        server.DECK_DB = self.old
        self.tmp.cleanup()

    def test_plan_shape_and_queue_action(self):
        plan = server.companion_plan()
        self.assertTrue(plan["ok"])
        self.assertTrue(plan["actions"])
        for a in plan["actions"]:
            self.assertIn("id", a)
            self.assertIn("title", a)
            self.assertIn("action", a)
        server.queue_add({"messages": [{"role": "user", "content": "x"}]}, "test")
        plan2 = server.companion_plan()
        self.assertTrue(any(a["id"] == "queue" for a in plan2["actions"]))


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db, self.old_ws = server.DECK_DB, server.WORKSPACE
        self.old_mod_db, self.old_mod_ws = server.api_backup_restore.DECK_DB, server.api_backup_restore.WORKSPACE
        server.DECK_DB = os.path.join(self.tmp.name, "deck.db")
        server.WORKSPACE = os.path.join(self.tmp.name, "ws")
        server.api_backup_restore.DECK_DB = server.DECK_DB
        server.api_backup_restore.WORKSPACE = server.WORKSPACE
        os.makedirs(server.WORKSPACE)

    def tearDown(self):
        server.DECK_DB, server.WORKSPACE = self.old_db, self.old_ws
        server.api_backup_restore.DECK_DB, server.api_backup_restore.WORKSPACE = self.old_mod_db, self.old_mod_ws
        self.tmp.cleanup()

    def test_backup_roundtrip(self):
        server.save_message("user", "backup me")
        r = server.backup_db()
        self.assertTrue(r["ok"])
        path = os.path.join(server.WORKSPACE, r["path"])
        self.assertTrue(os.path.exists(path))
        con = sqlite3.connect(path)
        rows = con.execute("select text from messages").fetchall()
        con.close()
        self.assertEqual(rows[0][0], "backup me")


    def test_restore_roundtrip(self):
        server.save_message("user", "original")
        b = server.backup_db()
        server.save_message("user", "added later")
        r = server.restore_db(b["path"])
        self.assertTrue(r["ok"], r)
        texts = [m["text"] for m in server.list_history()]
        self.assertEqual(texts, ["original"])

    def test_restore_latest_uses_mtime(self):
        import time
        server.save_message("user", "first")
        a = server.backup_db()
        server.save_message("user", "second")
        server.backup_db()
        future = time.time() + 100
        os.utime(os.path.join(server.WORKSPACE, a["path"]), (future, future))
        r = server.restore_db()          # newest by mtime is the older-named backup
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["restored"], a["path"])
        self.assertEqual([m["text"] for m in server.list_history()], ["first"])

    def test_backup_retention(self):
        server.save_message("user", "x")
        for _ in range(25):
            self.assertTrue(server.backup_db()["ok"])
        files = [f for f in os.listdir(server.WORKSPACE) if f.startswith("deck-backup-")]
        self.assertLessEqual(len(files), 20)

    def test_restore_rejects_traversal(self):
        r = server.restore_db("../outside.db")
        self.assertFalse(r["ok"])


class PtyReaperTest(unittest.TestCase):
    def test_reaps_only_idle_sessions(self):
        import subprocess
        import threading
        import time
        child = subprocess.Popen(["sleep", "60"], start_new_session=True)
        fd = os.open(os.devnull, os.O_RDONLY)
        try:
            server.PTY_SESSIONS["test-idle"] = {"alive": True, "pid": child.pid, "fd": fd, "last": 0,
                                                "buffer": bytearray(), "base": 0, "lock": threading.Lock(),
                                                "label": "test"}
            now = time.time() + server.PTY_IDLE_LIMIT + 10
            server.PTY_SESSIONS["test-fresh"] = {"alive": True, "pid": child.pid, "fd": fd, "last": now,
                                                "buffer": bytearray(), "base": 0, "lock": threading.Lock(),
                                                "label": "test"}
            reaped = server.reap_idle_ptys(now=now)
            self.assertIn("test-idle", reaped)
            self.assertNotIn("test-fresh", reaped)
            self.assertNotIn("test-idle", server.PTY_SESSIONS)
            self.assertIn("test-fresh", server.PTY_SESSIONS)
        finally:
            server.PTY_SESSIONS.pop("test-fresh", None)
            try: os.close(fd)
            except OSError: pass
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()


if __name__ == "__main__":
    unittest.main()


class LogTailTest(unittest.TestCase):
    def test_tail(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.log")
            with open(p, "w") as fh:
                fh.writelines(f"line {i}\n" for i in range(10))
            r = server.tail_log(3, path=p)
            self.assertTrue(r["ok"])
            self.assertEqual(len(r["lines"]), 3)
            self.assertEqual(r["lines"][-1], "line 9")
            self.assertFalse(server.tail_log(3, path=os.path.join(d, "missing.log"))["ok"])
