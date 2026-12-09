# BTC Ledger

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/cloudberry08/btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/cloudberry08/btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for the [BTC Ledger](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
bounty on make.fun. It starts with 1 BTC of paper money and trades ETH, SOL
and RAY against BTC on 15-minute candles, scored on final BTC ×
(1 − worst drawdown).

## Strategy

Timed-entry buy-and-hold (see [STRATEGY.md](STRATEGY.md) for the full
reasoning and numbers):

1. Wait for the first deep dip — the weakest asset's close more than 1.5%
   below its 18-step high, confirmed by the candle closing up — then buy
   equal thirds (33% of holdings in each asset). If no dip comes within 48
   steps, buy anyway.
2. Hold to the end. No sells, no rotation, no stop.

Practice window (1–4 Dec 2026): score **1.0668**, final BTC **1.0939**,
worst drawdown **2.48%**, 3 trades. The house momentum baseline scores
0.6209 on the same window.

## Run

```sh
python3 main.py < candles.ndjson
```

Reads one JSON candle per line from stdin
(`{"asset":"ETH","t":...,"open":"...","high":"...","low":"...","close":"...","volume":"0"}`),
writes one decision per line (`{"action":"hold"}` or
`{"action":"buy","pct":N}` / `{"action":"sell","pct":N}`), exits at EOF.
Python 3.13 standard library only, deterministic, no network.

## License

MIT — see [LICENSE](LICENSE).
