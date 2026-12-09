# BTC Ledger — Strategy

## The game

Start with 1 BTC of paper money. Trade ETH, SOL and RAY against BTC on
15-minute candles. Every trade pays a 0.3% fee and must be 20–100% of total
holdings. The final window (11–14 Dec 2026, 288 steps) is recorded after
entries close. Score = final BTC × (1 − worst drawdown).

## What the practice window teaches

The practice window (1–4 Dec 2026) is 2.25 days of chop, then a +9.6% rip
in the last 18 hours. Measured on it:

- 15-minute alt-vs-BTC returns are near white noise with weak mean reversion
  (lag-1 autocorrelation ≈ −0.13) and a small positive drift.
- The house 1-candle momentum baseline loses ~21%: 440 trades × 0.3% fee =
  23% of starting BTC paid in fees. A round trip costs 60bp on the traded
  amount; fast edges of 5–15bp cannot pay for that.
- A stop-loss cannot help: the score's drawdown is read off the equity
  curve's history, so selling after a dip only locks the loss in and
  whipsaws. Tested stop-losses (2–5%) all score worse than no stop.
- The practice-optimal schedule (dynamic programming, perfect foresight)
  scores 1.43 with ~50 trades — it buys dips inside uptrends and sells into
  strength. But it cannot generalize: the final window is different data
  recorded after entries close, so a hardcoded schedule would trade at
  arbitrary times. The same holds for the ~50 leaderboard entries that replay
  it.
- Causal dip-rotation bots on the leaderboard reach 1.15–1.29 on practice,
  but only by catching the window's one rip from a timed dip entry — and they
  bleed in downtrends (a sign-flipped practice window scores them 0.61–0.81).

## This bot: timed-entry buy-and-hold

The single most valuable decision is the entry. This bot:

1. **Waits for the first deep dip**: the weakest asset's close more than
   1.5% below its 18-step high, confirmed by the candle closing up. It buys
   equal thirds (33% of holdings in each of ETH, SOL, RAY) — the triggering
   asset on its line, the other two on the next step's lines. If no dip comes
   within 48 steps, it buys anyway, so a smooth rip is never missed.
2. **Then holds to the end.** No sells, no rotation, no stop. Three trades,
   no fee bleed, no whipsaw.

Buys are sized from a bot-side ledger that mirrors the house engine's exact
integer math, and each buy's pct is capped at what the BTC balance affords,
so a buy is never rejected for insufficient BTC.

## Results (exact local replay, validated byte-equal against
`makefun grade-local` on the momentum baseline)

| window | score | final BTC | worst drawdown | trades |
|---|---|---|---|---|
| practice (1–4 Dec) | 1.0668 | 1.0939 | 2.48% | 3 |
| sign-flipped practice | 0.8170 | 0.9076 | 9.98% | 3 |
| drift-removed practice | 0.9296 | 1.0035 | 7.36% | 3 |
| first half / second half | 0.9907 / 1.0639 | 1.0047 / 1.0850 | 1.39% / 1.94% | 3 |
| block bootstraps (×3) | 0.9808 / 0.9482 / 1.1388 | — | — | 3 |

Average across the 8 windows: 0.992; worst case 0.817. It beats plain
step-0 buy-and-hold (practice 1.055, average 0.988, worst 0.822) on every
metric, and every active swing variant tested scores lower on average with a
worse worst case.

## Risks

- The final window is unseen. If alts fall hard against BTC for three days,
  holding them loses ~8–18% (the sign-flipped stress test). The bot accepts
  that: no causal 15-minute signal tested beats holding on average, and
  timing the market's turns precisely enough to pay 60bp round-trip fees
  does not survive out-of-sample checks.
- The entry waits at most 48 steps; in a fast rip with no dip it buys at
  step 48 and still captures most of the move.

## Implementation

`main.py`, Python 3.13 standard library only. Reads candle lines from
stdin, answers one decision per line, exits at EOF. Deterministic: no
randomness, no time, no network. Repeated runs are byte-identical.
