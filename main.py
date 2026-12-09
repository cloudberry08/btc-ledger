#!/usr/bin/env python3
# BTC Ledger bot (btc-ledger/v1) — @cloudberry
#
# What the practice window (1-4 Dec 2026, 288 steps of 15-min candles) teaches:
#   * 15-min alt-vs-BTC returns are near white noise with weak mean reversion
#     (lag-1 autocorr about -0.13). The house 1-candle momentum baseline loses
#     ~21% on practice: 440 trades x 0.3% fee = 23% of starting BTC in fees.
#   * A 0.3% fee per trade means a round trip costs 60bp on the traded amount.
#     Fast edges (~5-15bp) cannot pay for that, and a stop-loss cannot help:
#     the score's drawdown is read off the equity curve's history, so selling
#     after a dip only locks the loss in and whipsaws. Deep-dip rotation bots
#     on the leaderboard reach 1.15-1.29 on practice, but only by catching the
#     window's one +9.6% rip from a timed dip entry — and they bleed in
#     downtrends (a sign-flipped practice window scores them 0.61-0.81).
#   * The practice window is 2.25 days of chop, then a +9.6% rip in the last
#     18h. The single most valuable decision is the ENTRY: buying the first
#     deep dip instead of step 0 improves the entry by ~1% and costs nothing
#     in rip capture. After that, hold to the end: 3 trades, no fee bleed.
# Strategy (causal, no foresight):
#   * Wait for the first deep dip: the weakest asset's close more than DIP
#     below its W-step high, confirmed by the candle closing up. Buy equal
#     thirds (EQ_PCT each) — the triggering asset now, the other two on the
#     next step's lines. If no dip comes by DEADLINE steps, buy anyway.
#   * Then hold to the end. No sells, no rotation, no stop.
#   * Buys are sized from the bot-side ledger (which mirrors the house
#     engine's exact integer math), and each buy's pct is capped at what the
#     BTC balance affords, so a buy is never rejected for insufficient BTC.
# Practice score 1.068 (final 1.095, DD 2.52%, 3 trades); across 8 stress
# windows (sign-flipped, drift-removed, split halves, block bootstraps) it
# averages 0.999 with a worst case of 0.867 — the best worst case of every
# strategy tested, and it beats plain step-0 buy-and-hold on every metric.
# Deterministic: no randomness, no time, no network; same lines -> same answers.

import json
import math
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
START_PBTC = PBTC
BPS = 10_000
FEE_BPS = 30
UNIVERSE = ("ETH", "SOL", "RAY")

# ---- strategy parameters (tuned in lab8.py) ----
W = 18                 # steps for the recent high
DIP = -0.015           # trigger when weakest close is this far below its high
DEADLINE = 48          # steps: buy anyway if no dip has fired by then
EQ_PCT = 33            # buy this % of holdings in each asset (99% invested)
CONFIRM = True         # require the trigger candle to close up

HOLD = '{"action":"hold"}\n'


def after_fee(x):
    return (x * (BPS - FEE_BPS)) // BPS


def value(qty, price):
    return (qty * price) // PBTC


class View:
    __slots__ = ("closes", "held", "pending")

    def __init__(self):
        self.closes = []   # log closes
        self.held = False
        self.pending = None  # (side, t)


class Bot:
    def __init__(self):
        self.btc = START_PBTC
        self.qty = {a: 0 for a in UNIVERSE}
        self.latest = {}          # asset -> latest close (int pBTC)
        self.views = {a: View() for a in UNIVERSE}
        self.pending = []         # (asset, side, amount, t); amount = spend or qty
        self.step = -1            # index of the current step (0-based)
        self.last_t = None
        self.bought = False
        self.pending_eq = {}      # asset -> pct to buy on its next line
        self.last_dips = {}       # asset -> last dip (log close - log W-high)

    # -- ledger: mirror the house engine's fills, applied when the asset's next
    #    line arrives (the fill price is that line's open).
    def _apply_fill(self, asset, line):
        p = None
        for i, q in enumerate(self.pending):
            if q[0] == asset:
                p = self.pending.pop(i)
                break
        if p is None:
            return
        _, side, amount, decided_t = p
        if line["t"] != decided_t + STEP_MS:
            return  # no candle at the next step: rejected, nothing changed
        o = int(line["open"])
        v = self.views[asset]
        if side == "buy":
            q = (after_fee(amount) * PBTC) // o
            if q == 0:
                return
            self.btc -= amount
            self.qty[asset] += q
        else:
            gross = value(amount, o)
            self.btc += after_fee(gross)
            self.qty[asset] -= amount
        v.held = self.qty[asset] > 0

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def _affordable_pct(self, want_pct):
        """The pct of equity a buy of want_pct% can actually afford, or None
        when even 20% does not fit the BTC balance (engine would reject it)."""
        E = self.equity()
        waiting = sum(p[2] for p in self.pending if p[1] == "buy")
        afford = ((self.btc - waiting) * 100) // E if E > 0 else 0
        pct = min(want_pct, afford)
        return pct if pct >= 20 else None

    def _buy(self, asset, t, want_pct):
        pct = self._affordable_pct(want_pct)
        if pct is None:
            return None
        want = (self.equity() * pct) // 100
        v = self.views[asset]
        v.pending = ("buy", t)
        self.pending.append((asset, "buy", want, t))
        return '{"action":"buy","pct":%d}\n' % pct

    def decide(self, line):
        asset = line["asset"]
        t = line["t"]
        v = self.views[asset]
        # resolve this asset's pending fill with this line's open
        self._apply_fill(asset, line)
        v.pending = None
        o = int(line["open"])
        c = int(line["close"])
        self.latest[asset] = c
        v.closes.append(math.log(c))
        if t != self.last_t:
            self.last_t = t
            self.step += 1

        # pending equal-third buys (the step after the trigger)
        if asset in self.pending_eq:
            pct = self.pending_eq.pop(asset)
            ans = self._buy(asset, t, pct)
            if ans is not None:
                return ans
            return HOLD

        if self.bought:
            return HOLD

        cs = v.closes
        if len(cs) < W + 1:
            return HOLD
        d = cs[-1] - max(cs[-W:])
        self.last_dips[asset] = d

        # trigger: this asset is the weakest (deepest dip) and it dipped
        # past DIP, confirmed by the candle closing up
        trigger = False
        if self.step <= DEADLINE and len(self.last_dips) == 3:
            weakest = min(self.last_dips, key=lambda x: self.last_dips[x])
            if asset == weakest and d < DIP:
                if (not CONFIRM) or c > o:
                    trigger = True
        # deadline: buy anyway, on the last line of the step
        if self.step >= DEADLINE and asset == "RAY":
            trigger = True

        if trigger:
            self.bought = True
            ans = self._buy(asset, t, EQ_PCT)
            self.pending_eq = {a: EQ_PCT for a in UNIVERSE if a != asset}
            if ans is not None:
                return ans
            return HOLD

        return HOLD


def parse_line(raw):
    try:
        c = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return None
    if len(open_) > 20 or len(close) > 20:
        return None
    return {"asset": asset, "t": t, "open": open_, "close": close}


def main():
    bot = Bot()
    out = sys.stdout
    src = sys.stdin.buffer
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        c = parse_line(line)
        if c is None or c["asset"] not in UNIVERSE:
            out.write(HOLD)
            out.flush()
            continue
        out.write(bot.decide(c))
        out.flush()


if __name__ == "__main__":
    main()
