"""Public hourly candles, no account or key needed. Only closed candles are returned."""
import csv
import json
import time
import urllib.request
from datetime import datetime, timezone
from engine import Bar

HOUR = 3600


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "paper-bot"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def binance(coin):
    d = _get(f"https://data-api.binance.vision/api/v3/klines?symbol={coin}USDT&interval=1h&limit=1000")
    return [Bar(int(r[0]) // 1000, *map(float, r[1:5])) for r in d]


def kraken(coin):
    pair = {"BTC": "XBT"}.get(coin, coin) + "USD"
    d = _get(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60")
    if d["error"]:
        raise RuntimeError(d["error"])
    rows = next(v for k, v in d["result"].items() if k != "last")
    return [Bar(int(r[0]), *map(float, r[1:5])) for r in rows]


def coinbase(coin):
    d = _get(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles?granularity=3600")
    return [Bar(int(t), float(o), float(h), float(l), float(c)) for t, l, h, o, c, _ in sorted(d)]


SOURCES = {"binance": binance, "kraken": kraken, "coinbase": coinbase}


def candles(coin, source=None):
    """Returns (source, closed bars). Pin the source so one account never mixes price feeds."""
    errors = []
    for name in [source] if source else SOURCES:
        try:
            now = time.time()
            bars = [b for b in SOURCES[name](coin) if b.ts + HOUR <= now]
            if bars:
                return name, bars
            errors.append(f"{name}: no candles")
        except Exception as e:
            errors.append(f"{name}: {e}")
    raise RuntimeError("; ".join(errors))


def load_csv(path):
    with open(path) as f:
        rows = list(csv.reader(f))[1:]
    return [Bar(int(datetime.fromisoformat(r[0]).replace(tzinfo=timezone.utc).timestamp()),
                *map(float, r[1:5])) for r in rows]
