"""python3 bot.py run | once | status | backtest FILE.csv      (paper money only)"""
import argparse
import json
import os
import time
from datetime import datetime, timezone
from brains import GrokBrain, TrendBrain, ema
from data import PERIOD, candles, load_csv
from engine import Engine, State

HERE = os.path.dirname(os.path.abspath(__file__))


def paths(coin):
    d = os.path.join(HERE, "state")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, coin + ".json"), os.path.join(d, coin + ".log.jsonl")


def load_json(path):
    with open(path) as f:
        return json.load(f)


def when(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def step(coin, brain):
    """Process every closed candle not seen yet, so a restart catches up exactly."""
    sfile, lfile = paths(coin)
    saved = load_json(sfile) if os.path.exists(sfile) else None
    source, bars = candles(coin, saved and saved["source"])
    if saved:
        state = State(**saved["state"])
        if state.last_ts < bars[0].ts:
            raise RuntimeError("offline too long: candles are missing, refusing to guess")
    else:
        # start from the latest closed candle: no trades are credited to the past
        state = State(last_ts=bars[-1].ts, last_price=bars[-1].close)
    eng = Engine(brain, state)
    for i, b in enumerate(bars):
        if b.ts > state.last_ts:
            eng.on_bar(b, bars[:i + 1])
    with open(lfile, "a") as f:
        for e in eng.events:
            f.write(json.dumps({"coin": coin, **e}) + "\n")
    with open(sfile + ".tmp", "w") as f:
        json.dump({"source": source, "state": state.to_dict()}, f, indent=1)
    os.replace(sfile + ".tmp", sfile)
    save_page(coin, state, bars)
    return source, state, eng.events


def save_page(coin, s, bars):
    """Refresh this coin in page/data.json, the data behind the web page."""
    os.makedirs(os.path.join(HERE, "page"), exist_ok=True)
    f = os.path.join(HERE, "page", "data.json")
    d = load_json(f) if os.path.exists(f) else {"coins": {}}
    closes = [b.close for b in bars[-200:]]
    d["updated"] = int(time.time())
    d.pop("stopped", None)  # set by hand when updates are paused
    d["coins"][coin] = {
        "equity": s.equity(), "start": s.start, "price": bars[-1].close, "closed_at": bars[-1].ts + PERIOD,
        "in_position": bool(s.qty), "entry": s.entry, "stop": s.stop, "dead": s.dead,
        "pending": s.pending["action"] if s.pending else None,
        "buy_above": max(b.high for b in bars[-20:]), "trend_up": ema(closes, 20) > ema(closes, 100),
        "closes": [[b.ts + PERIOD, b.close] for b in bars[-60:]], "trades": s.trades[-20:]}
    with open(f, "w") as h:
        json.dump(d, h)


def report(name, s):
    wins = sum(t["pnl"] > 0 for t in s.trades)
    hold = f"{s.start * s.last_price / s.first_price:.2f}" if s.first_price else "n/a"
    print(f"{name}: ${s.equity():.2f} (start ${s.start:.2f}, buy&hold ${hold}) | "
          f"trades {len(s.trades)}, wins {wins} | max drawdown {s.max_drawdown:.0%} | "
          f"{'DEAD' if s.dead else 'in position' if s.qty else 'in cash'} | last {when(s.last_ts)}", flush=True)


def backtest(bars, **kw):
    brain = TrendBrain()
    eng = Engine(brain, **kw)
    for i, b in enumerate(bars):
        eng.on_bar(b, bars[max(0, i + 1 - brain.warmup):i + 1])
    return eng.s


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cmd", choices=["run", "once", "status", "backtest"])
    p.add_argument("file", nargs="?")
    p.add_argument("--coins", default="BTC,ETH,SOL", help="each coin gets its own separate $50 paper account")
    p.add_argument("--brain", choices=["trend", "grok"], default="trend")
    a = p.parse_args()
    coins = a.coins.upper().split(",")
    if a.cmd == "backtest":
        if not a.file:
            p.error("backtest needs a CSV file")
        bars = load_csv(a.file)
        print(f"{len(bars)} bars, {when(bars[0].ts)} to {when(bars[-1].ts)}")
        report("careful 1x (2% risk)", backtest(bars))
        for lev in (1, 3, 5, 10, 20):
            report(f"all-in {lev}x", backtest(bars, leverage=lev, all_in=True))
        return
    if a.cmd == "status":
        for c in coins:
            f = paths(c)[0]
            if os.path.exists(f):
                report(c, State(**load_json(f)["state"]))
            else:
                print(f"{c}: not started")
        return
    brain = GrokBrain() if a.brain == "grok" else TrendBrain()
    while True:
        alive = failed = False
        for c in coins:
            try:
                source, s, events = step(c, brain)
                report(f"{c} [{source}]", s)
                for e in events:
                    print("   ", e, flush=True)
                alive |= not s.dead
            except Exception as e:
                failed = alive = True
                print(f"{c}: {e}", flush=True)
        if a.cmd == "once":
            raise SystemExit(1 if failed else 0)
        if not alive:
            return print("every account is dead")
        time.sleep(60 if failed else PERIOD - time.time() % PERIOD + 20)


if __name__ == "__main__":
    main()
