import json
import os
import random
import tempfile
import unittest
from unittest import mock
import bot
import brains
import engine
from engine import Bar, Engine, State


class Script:
    def __init__(self, *d): self.d = list(d)
    def decide(self, h, s): return self.d.pop(0) if self.d else None


def run(brain, bars, **kw):
    e = Engine(brain, **kw)
    for i, b in enumerate(bars):
        e.on_bar(b, bars[:i + 1])
    return e


def walk(n, seed=1, start=1):
    r, p, out = random.Random(seed), 100.0, []
    for i in range(n):
        o, p = p, p * (1 + r.gauss(0.0003, 0.01))
        out.append(Bar((start + i) * 3600, o, max(o, p) * 1.002, min(o, p) * 0.998, p))
    return out


BUY = {"action": "buy", "stop_distance": 10}
flat = lambda t: Bar(t, 100, 101, 99, 100)


class T(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(bot, "save_page")
        p.start()
        self.addCleanup(p.stop)

    def test_fills_next_open_and_1x_never_borrows(self):
        e = run(Script(BUY), [flat(1), Bar(2, 110, 111, 109, 110)], all_in=True)
        self.assertAlmostEqual(e.s.entry, 110 * (1 + engine.SLIPPAGE))
        self.assertGreaterEqual(e.s.cash, -1e-9)

    def test_risk_sizing_loses_about_two_percent(self):
        e = run(Script(BUY), [flat(1), flat(2), Bar(3, 100, 100, 80, 85)])
        self.assertEqual(e.s.trades[0]["reason"], "stop")
        self.assertAlmostEqual(e.s.trades[0]["pnl"], -1.0, delta=0.1)

    def test_gap_through_stop_fills_at_open(self):
        e = run(Script(BUY), [flat(1), flat(2), Bar(3, 70, 72, 69, 71)])
        self.assertAlmostEqual(e.s.trades[0]["exit"], 70 * (1 - engine.SLIPPAGE))

    def test_leverage_liquidates_and_bot_stays_dead(self):
        bars = [flat(1), flat(2), Bar(3, 100, 100, 85, 90), flat(4)]
        e = run(Script(BUY, None, BUY, BUY), bars, leverage=20, all_in=True)
        self.assertEqual(e.s.trades[0]["reason"], "liquidated")
        self.assertTrue(e.s.dead)
        self.assertGreaterEqual(e.s.cash, 0)
        self.assertEqual(e.s.last_ts, 3)

    def test_no_lookahead(self):
        bars = walk(900)
        full = run(brains.TrendBrain(), bars).s.trades
        cut = run(brains.TrendBrain(), bars[:600]).s.trades
        self.assertTrue(cut)
        self.assertEqual(full[:len(cut)], cut)

    def test_restart_matches_uninterrupted_and_no_past_credit(self):
        bars = walk(900)
        with tempfile.TemporaryDirectory() as d:
            files = lambda sub: lambda c: (os.path.join(d, sub + c), os.path.join(d, sub + c + "l"))
            def go(sub, cuts):
                with mock.patch.object(bot, "paths", files(sub)):
                    for n in cuts:
                        with mock.patch.object(bot, "candles", lambda c, s: ("x", bars[:n])):
                            r = bot.step("BTC", brains.TrendBrain())[1]
                            if n == 300: self.assertEqual((r.bars, r.trades), (0, []))
                return r.to_dict()
            a = go("a", [300, 900])
            self.assertEqual(a, go("b", [300, 301, 450, 451, 451, 777, 900]))
            self.assertTrue(a["trades"])

    def test_missing_candles_refused(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "s")
            with open(f, "w") as h:
                json.dump({"source": "x", "state": State(last_ts=5).to_dict()}, h)
            with mock.patch.object(bot, "paths", lambda c: (f, f + "l")), \
                 mock.patch.object(bot, "candles", lambda c, s: ("x", walk(300))):
                with self.assertRaises(RuntimeError):
                    bot.step("BTC", brains.TrendBrain())

    def test_grok_failure_or_nonsense_holds(self):
        with mock.patch.dict(os.environ, XAI_API_KEY="dummy", GROK_MODEL="m"):
            g = brains.GrokBrain()
        for reply in ({"side_effect": OSError()}, {"return_value": {"action": "YOLO"}}, {"return_value": {}}):
            with mock.patch.object(g, "ask", **reply):
                self.assertEqual(g.decide(walk(300), State())["action"], "hold")
        with mock.patch.object(g, "ask", return_value={"action": "buy", "leverage": 100}):
            self.assertNotIn("leverage", g.decide(walk(300), State()))


if __name__ == "__main__":
    unittest.main()
