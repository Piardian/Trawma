# H-002 — Specification Recovery Gate
## Status as of 2026-12-11: BLOCKED_DATA_OR_SPEC

The H-002 concept is confirmed in the prior research record: test whether order-flow imbalance/CVD has more persistent forward movement when price exits prior value, comparing Trawma CVD with Pragma AMT/Value Area. The pre-declared candidate universe is XRPUSDT, DOGEUSDT, SOLUSDT, LINKUSDT and BNBUSDT.

The prior H-002 review explicitly recorded:
- only Binance M15 aggregate taker-buy-derived bar delta/CVD was available at that time;
- Value Area was only available through an approximate uniform distribution of bar tick_volume across the candle range;
- eligible signals: 0;
- no controlled tests or performance metrics were run.

The prior record does **not** contain frozen values for:
- CVD impulse threshold/lookback and exact signal definition;
- Value Area session boundary, profile binning, value-area percentage, and whether the reference is prior-session or developing-session;
- exact definition of price "outside value" and any acceptance/hold condition;
- entry timing and fill convention;
- stop, target, partial exits, time stop and maximum holding period;
- commission, spread, slippage and funding treatment;
- chronological development/validation/holdout cut dates.

## Code audit

Trawma's current `pragma/orderflow_engine.py` includes a `cvd_momentum` trigger. It is a distinct EMA200/VWAP trend + EMA20/VWAP pullback + 1.35x rolling absolute-delta impulse + 1.25x volume + prior-bar breakout setup, with ATR-derived stop and 1.3R/2.5R targets and 20-bar time stop. It does **not** include a Value Area condition. Reusing it as H-002 would silently change the hypothesis.

Pragma's current AMT implementation is based on MT5 bar tick volume distributed over OHLC price ranges; it is not the required trade-derived volume-at-price profile. It cannot be relabelled as true traded volume-at-price.

## Decision

**Do not run an outcome backtest yet.** The new protocol's stop condition is met: the exact H-002 rule/exit/cost specification cannot be recovered from the prior record or current code audit. Selecting thresholds now would create a new, researcher-designed strategy, not a faithful test of the original H-002 hypothesis.

## Next admissible action

Create a separately versioned H-002R (reconstructed) specification with explicit, pre-registered choices for every missing item, then freeze it before downloading/replaying outcome data. Keep H-002 historical status as BLOCKED; do not overwrite it or describe H-002R as the original frozen experiment.

## Data source opportunity

Binance official USD-M Futures `aggTrades` archives are a plausible way to construct signed aggressor quantity and a trade-derived price/quantity profile. The records are aggregate trades (same price and taker side compressed within 100 ms), not raw individual fills. Before any full download, estimate archive sizes and validate one representative monthly archive for each symbol, then record coverage, checksums and kline reconciliation.

This report is a specification gate, not a test result. No data was downloaded and no backtest was run by this report.
