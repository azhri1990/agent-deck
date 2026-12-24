import unittest

import mobile_bar as mb
import server


class MobileBarTest(unittest.TestCase):
    def test_eight_mined_actions_and_genres(self):
        self.assertEqual(len(mb.TOUCH_ACTIONS), 8)
        self.assertEqual(mb.ACTIONS["takedown"]["genre"], "Hitman/Manhunt")
        self.assertEqual(mb.ACTIONS["hack"]["genre"], "Watch Dogs")
        self.assertEqual(mb.ACTIONS["interrogate"]["genre"], "Punisher")
        self.assertEqual(mb.ACTIONS["strike"]["genre"], "Sleeping Dogs/Yakuza")
        self.assertEqual(mb.ACTIONS["salvage"]["genre"], "Tomb Raider/Uncharted")
        self.assertEqual(mb.ACTIONS["bankDrift"]["genre"], "Need for Speed")
        self.assertEqual(mb.ACTIONS["bulletTime"]["genre"], "Matrix/Max Payne")
        self.assertEqual(mb.ACTIONS["recover"]["genre"], "Sifu")

    def test_pure_helpers(self):
        self.assertEqual(mb.sight_factor({"time": "night", "disguised": True}), 0.3)
        self.assertEqual(mb.heat_for("takedown", {"witnesses": 0}), 0)
        self.assertGreater(mb.heat_for("takedown", {"witnesses": 1}), 0)
        self.assertGreater(mb.heat_for("hack", {"traced": True}), mb.heat_for("hack"))
        self.assertEqual(mb.strike_multiplier(0), 1.0)
        self.assertEqual(mb.strike_multiplier(4), 2.0)
        self.assertEqual(mb.score_for("strike", {"combo": 2}), 60)
        self.assertEqual(mb.score_for("takedown", {"witnesses": 0}), 200)
        self.assertEqual(mb.focus_step(100, True, 2), 50)
        self.assertEqual(mb.focus_step(50, False, 2), 66)
        self.assertEqual(mb.structure_step(50, 5, 1), 50)
        self.assertEqual(mb.structure_step(50, 5, 4), 70)
        self.assertEqual(mb.structure_hit(50, 80), 0)
        self.assertEqual(mb.salvage_value(3, 4), mb.salvage_value(3, 4))
        self.assertEqual(mb.salvage_value(3, 4, {"3:4"}), 0)

    def test_cooldown_combo_and_resources(self):
        bar = mb.MobileBar()
        self.assertEqual(bar.perform("nope"), {"ok": False, "error": "unknown-action"})
        r1 = bar.perform("strike")
        self.assertTrue(r1["ok"])
        # combo increments before scoring: first strike scores at x1.25
        self.assertEqual(r1["points"], 50)
        self.assertEqual(bar.combo, 1)
        again = bar.perform("strike")
        self.assertEqual(again["error"], "cooldown")
        self.assertGreater(again["remaining"], 0)
        bar.tick(0.4)
        r2 = bar.perform("strike")
        self.assertEqual(r2["points"], 60)
        self.assertEqual(bar.combo, 2)
        self.assertLess(bar.structure, mb.STRUCTURE_MAX)
        # tick() clamps to 1s per step: chain expires after COMBO_WINDOW of sim time
        for _ in range(6):
            bar.tick(1)
        self.assertEqual(bar.combo, 0)
        self.assertEqual(bar.structure, mb.STRUCTURE_MAX)

    def test_focus_mode_and_recover(self):
        bar = mb.MobileBar()
        bar.perform("recover")          # full focus to start
        self.assertTrue(bar.perform("bulletTime")["bullet_time"])
        for _ in range(4):
            bar.tick(1)                # 25/s drain -> below the 20 entry cost
        self.assertLess(bar.focus, mb.FOCUS_START_COST)
        bar.perform("bulletTime")                 # toggle off (no cost to exit)
        bar.tick(1)                              # clear the 0.5s cooldown
        self.assertEqual(bar.perform("bulletTime")["error"], "focus-too-low")
        for _ in range(9):                  # clear recover's 8s cooldown
            bar.tick(1)
        out = bar.perform("recover")         # restore, then re-enter and drain properly
        self.assertTrue(out["ok"])
        self.assertEqual(bar.focus, mb.FOCUS_MAX)
        out = bar.perform("bulletTime")
        self.assertTrue(out["bullet_time"])
        bar.tick(1)
        self.assertEqual(bar.focus, mb.FOCUS_MAX - mb.FOCUS_DRAIN)
        bar.perform("bulletTime")           # exit, then check regen from full focus
        self.assertFalse(bar.bullet_time)
        bar.tick(1)
        self.assertEqual(bar.focus, mb.FOCUS_MAX - mb.FOCUS_DRAIN + mb.FOCUS_REGEN)
        for _ in range(10):
            bar.tick(1)
        out = bar.perform("recover")        # recover resets both meters and exits focus
        self.assertTrue(out["ok"])
        self.assertEqual(bar.focus, mb.FOCUS_MAX)
        self.assertEqual(bar.structure, mb.STRUCTURE_MAX)
        self.assertFalse(bar.bullet_time)
        self.assertEqual(bar.combo, 0)

    def test_injected_effects_and_failure_isolation(self):
        calls = []
        bar = mb.MobileBar(effects={
            "hack": lambda ctx: (calls.append("hack"), {"score": 90})[1],
            "takedown": lambda ctx: (_ for _ in ()).throw(RuntimeError("boom")),
        })
        out = bar.perform("hack")
        self.assertEqual(out["effect"], {"score": 90})
        self.assertEqual(calls, ["hack"])
        td = bar.perform("takedown", {"witnesses": 0})
        self.assertTrue(td["ok"])
        self.assertEqual(td["points"], 200)
        self.assertIn("error", td["effect"])
        self.assertEqual(bar.total_heat, mb.heat_for("hack"))  # no double counting

    def test_server_perform_wires_real_effects_and_sim_time(self):
        old = server._MOBILE_BAR
        server._MOBILE_BAR = None
        try:
            out = server.mobile_bar_perform({"action": "bankDrift", "dt": 0.2})
            self.assertTrue(out["ok"])
            self.assertIn("cursor", out["effect"])
            self.assertEqual(out["status"]["counts"]["bankDrift"], 1)
            self.assertGreaterEqual(server.mobile_bar().sim_now, 0.2)
        finally:
            server._MOBILE_BAR = old


if __name__ == "__main__":
    unittest.main()
