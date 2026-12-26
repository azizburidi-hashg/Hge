"""Decision makers. A brain only proposes; engine.py sizes orders and enforces stops."""
import json
import os
import urllib.request


def ema(xs, n):
    k, e = 2 / (n + 1), xs[0]
    for x in xs[1:]:
        e += k * (x - e)
    return e


def atr(bars, n=14):
    b = bars[-(n + 1):]
    tr = [max(c.high, p.close) - min(c.low, p.close) for p, c in zip(b, b[1:])]
    return sum(tr) / len(tr)


class TrendBrain:
    """Buy a breakout in an uptrend; leave on a trailing stop or trend break."""
    warmup = 200

    def __init__(self, breakout=20, stop_atr=3.0):
        self.breakout, self.stop_atr = breakout, stop_atr

    def decide(self, bars, state):
        if len(bars) < self.warmup:
            return None
        bars = bars[-self.warmup:]
        closes = [b.close for b in bars]
        slow, a, c = ema(closes, 100), atr(bars), closes[-1]
        if state.qty:
            if c < slow:
                return {"action": "sell", "reason": "trend broke"}
            return {"action": "hold", "trail_stop": c - self.stop_atr * a}
        if ema(closes, 20) > slow and c > max(b.high for b in bars[-self.breakout - 1:-1]):
            return {"action": "buy", "stop_distance": self.stop_atr * a}
        return None


class GrokBrain:
    """The video's idea: an LLM decides. Needs XAI_API_KEY and GROK_MODEL (paid API)."""
    warmup = 200

    def __init__(self):
        self.key, self.model = os.environ["XAI_API_KEY"], os.environ["GROK_MODEL"]
        self.url = os.environ.get("XAI_URL", "https://api.x.ai/v1/chat/completions")

    def ask(self, prompt):
        body = {"model": self.model, "messages": [
            {"role": "system", "content":
             "You run a $50 paper trading account. If it cannot place a $5 order it shuts down for good. "
             "Survival comes first: doing nothing is a valid decision. Reply with JSON only: "
             '{"action":"buy"|"sell"|"hold","reason":"..."}'},
            {"role": "user", "content": prompt}]}
        req = urllib.request.Request(self.url, json.dumps(body).encode(), {
            "Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            text = json.load(r)["choices"][0]["message"]["content"]
        return json.loads(text[text.index("{"):text.rindex("}") + 1])

    def decide(self, bars, state):
        if len(bars) < self.warmup:
            return None
        a, c = atr(bars), bars[-1].close
        hold = {"action": "hold", "trail_stop": c - 3 * a}
        prompt = json.dumps({
            "equity": round(state.equity(), 2), "in_position": bool(state.qty), "entry": state.entry,
            "stop": state.stop, "ema20": ema([b.close for b in bars[-200:]], 20),
            "ema100": ema([b.close for b in bars[-200:]], 100), "atr": a,
            "last_48_closes": [b.close for b in bars[-48:]]})
        try:
            d = self.ask(prompt)
            action, reason = d.get("action"), str(d.get("reason", ""))[:200]
        except Exception as e:  # no answer: open nothing, the stop still protects the position
            print("brain error, holding:", type(e).__name__, flush=True)
            return hold
        if action == "buy" and not state.qty:
            return {"action": "buy", "stop_distance": 3 * a, "reason": reason}
        if action == "sell" and state.qty:
            return {"action": "sell", "reason": reason}
        return hold
