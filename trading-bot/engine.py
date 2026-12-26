"""Paper-trading engine. No code here can place a real order.

The same on_bar() runs in backtests and live paper trading:
  1. an order decided on the previous closed bar fills at this bar's open
  2. liquidation / stop-loss are checked against this bar's low
  3. the brain decides, seeing only bars up to and including this one
"""
from dataclasses import dataclass, field, asdict

FEE = 0.001          # 0.10% per side
SLIPPAGE = 0.0005    # 0.05% per side
MIN_ORDER = 5.0      # typical exchange minimum, USD
MAINTENANCE = 0.005  # equity / position value that triggers liquidation


@dataclass
class Bar:
    ts: int
    open: float
    high: float
    low: float
    close: float


@dataclass
class State:
    start: float = 50.0
    cash: float = 50.0
    qty: float = 0.0
    entry: float = 0.0
    entry_equity: float = 0.0
    stop: float = 0.0
    pending: dict = None
    last_ts: int = 0
    last_price: float = 0.0
    first_price: float = 0.0
    peak: float = 50.0
    max_drawdown: float = 0.0
    dead: bool = False
    bars: int = 0
    trades: list = field(default_factory=list)

    def equity(self, price=None):
        return self.cash + self.qty * (self.last_price if price is None else price)

    def to_dict(self):
        return asdict(self)


class Engine:
    def __init__(self, brain, state=None, risk=0.02, leverage=1.0, all_in=False):
        self.brain, self.s = brain, state or State()
        self.risk, self.leverage, self.all_in = risk, leverage, all_in
        self.events = []

    def _log(self, ts, kind, **kw):
        self.events.append({"ts": ts, "event": kind, **kw})

    def _buy(self, bar, stop_distance):
        s = self.s
        price = bar.open * (1 + SLIPPAGE)
        if s.qty or stop_distance <= 0 or stop_distance >= price:
            return
        eq = s.cash
        # keep room for the entry fee so 1x never borrows
        cap = eq * self.leverage / (1 + FEE * self.leverage)
        notional = cap if self.all_in else min(cap, eq * self.risk * price / stop_distance)
        if notional < MIN_ORDER:
            self._log(bar.ts, "skip", reason="below minimum order", notional=round(notional, 2))
            return
        s.entry_equity = eq
        s.qty, s.entry, s.stop = notional / price, price, price - stop_distance
        s.cash -= notional * (1 + FEE)
        self._log(bar.ts, "buy", price=price, notional=round(notional, 2), stop=s.stop)

    def _sell(self, bar, raw_price, reason):
        s = self.s
        price = raw_price * (1 - SLIPPAGE)
        s.cash = max(0.0, s.cash + s.qty * price * (1 - FEE))
        pnl = s.cash - s.entry_equity
        s.trades.append({"ts": bar.ts, "entry": s.entry, "exit": price, "pnl": pnl, "reason": reason})
        s.qty = s.entry = s.stop = 0.0
        self._log(bar.ts, "sell", price=price, pnl=round(pnl, 4), reason=reason)

    def on_bar(self, bar, history):
        s = self.s
        if s.dead or bar.ts <= s.last_ts:
            return
        s.first_price = s.first_price or bar.open
        order, s.pending = s.pending, None
        if order:
            if order["action"] == "buy":
                self._buy(bar, order["stop_distance"])
            elif order["action"] == "sell" and s.qty:
                self._sell(bar, bar.open, order.get("reason", "signal"))
        if s.qty:
            # price at which equity falls to the maintenance margin
            liq = -s.cash / (s.qty * (1 - MAINTENANCE)) if s.cash < 0 else 0.0
            level = max(s.stop, liq)
            if bar.low <= level:
                self._sell(bar, min(bar.open, level), "liquidated" if liq >= s.stop else "stop")
        s.last_ts, s.last_price, s.bars = bar.ts, bar.close, s.bars + 1
        eq = s.equity()
        s.peak = max(s.peak, eq)
        s.max_drawdown = max(s.max_drawdown, 1 - eq / s.peak)
        if not s.qty and s.cash < MIN_ORDER:
            s.dead = True
            self._log(bar.ts, "dead", equity=round(s.cash, 2))
            return
        d = self.brain.decide(history, s) or {}
        if s.qty and d.get("trail_stop"):
            s.stop = max(s.stop, min(d["trail_stop"], bar.close))
        if d.get("action") == "buy" and not s.qty or d.get("action") == "sell" and s.qty:
            s.pending = d
