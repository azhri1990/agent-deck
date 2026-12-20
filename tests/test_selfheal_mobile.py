import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import selfheal


class NetworkProbeTest(unittest.TestCase):
    def test_probe_network_returns_dict(self):
        net = selfheal.probe_network()
        self.assertIsInstance(net, dict)
        self.assertEqual(net.get("name"), "network")
        self.assertIn(net["wifi"], ("up", "down", "unknown"))
        self.assertIsInstance(net["interfaces"], list)
        self.assertIsInstance(net["online"], bool)
        self.assertIn("detail", net)

    def test_probe_mobile_resilience_shape(self):
        res = selfheal.probe_mobile_resilience()
        self.assertEqual(res["name"], "mobile_resilience")
        self.assertIsInstance(res["ok"], bool)
        self.assertIn("remedy", res)
        self.assertFalse(res["critical"])

    def test_check_all_includes_network_check(self):
        saved = selfheal.PROBES
        selfheal.PROBES = [selfheal.probe_network, selfheal.probe_mobile_resilience]
        try:
            r = selfheal.check_all()
            names = [c["name"] for c in r["checks"]]
            self.assertIn("network", names)
            self.assertIn("mobile_resilience", names)
            self.assertIn("score", r)
            self.assertIsInstance(r["ok"], bool)
        finally:
            selfheal.PROBES = saved

    def test_run_marks_offline_without_crash(self):
        saved_probes, saved_ok = selfheal.PROBES, selfheal._http_ok

        def down(url, timeout=4):
            return False, "connection refused"

        selfheal.PROBES = [selfheal.probe_network, selfheal.probe_mobile_resilience]
        selfheal._http_ok = down
        try:
            r = selfheal.run(auto=False)
            self.assertFalse(r["ok"])
            self.assertFalse(r["after"]["ok"])
            names = {a["check"] for a in r["actions"]}
            self.assertEqual(names, {"network", "mobile_resilience"})
            self.assertTrue(all(a["applied"] is False for a in r["actions"]))
        finally:
            selfheal.PROBES = saved_probes
            selfheal._http_ok = saved_ok

    def test_rectify_hint_for_mobile_reconnect(self):
        rec = selfheal.record_error("mobile_reconnect", "test")
        self.assertIn("reconnect", rec["hint"].lower())
        recent = selfheal.recent_errors(1)
        self.assertEqual(recent[0]["kind"], "mobile_reconnect")
        self.assertIn("reconnect", recent[0]["hint"].lower())


if __name__ == "__main__":
    unittest.main()