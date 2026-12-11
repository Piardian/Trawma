# H-002R v2 — Reconstructed CVD × Value Area Experiment
## Frozen pre-registration v2.0
**Freeze date:** 2026-12-11 UTC  
**Status:** SPEC_FROZEN — data acquisition not yet executed  
**Parent:** H-002 (historical status remains BLOCKED_DATA_OR_SPEC)  
**Branch:** `research/h002-cvd-value-area-2024-2026`

H-002R is a new, explicitly reconstructed experiment. It is not represented as the recovered original H-002. No rule or threshold may be changed after inspecting outcome performance. Any change requires a new version and a new untouched holdout.

## 1. Question

Does a signed taker-flow impulse produce better forward, cost-adjusted outcomes when price closes outside the previous UTC session's trade-derived Value Area, compared with:
- the same CVD impulse without Value Area;
- the Value Area break without CVD;
- matched no-signal observations; and
- shuffled CVD controls?

This is a directional breakout-continuation test, not a test of every possible CVD/AMT interpretation.

## 2. Universe, data and clock

- Venue: Binance USD-M perpetual futures.
- Symbols: `XRPUSDT`, `DOGEUSDT`, `SOLUSDT`, `LINKUSDT`, `BNBUSDT`.
- Research window: 2024-01-01 00:00:00 UTC inclusive through 2026-12-01 00:00:00 UTC exclusive.
- Signal/outcome timeframe: M15, UTC-aligned bars.
- Flow/profile source: official USD-M `aggTrades` archives. These are exchange aggregate-trade records (same price/taker side compressed over short intervals), not raw individual fills.
- Outcome OHLC source: official USD-M M15 klines.
- Funding: official historical USD-M funding-rate records, timestamp-aligned. Missing funding periods must be flagged; never silently set missing funding to zero.
- No spot, MT5 tick-volume, BVC, or candle-range-uniform proxy may replace aggTrades.

AggTrade signed base quantity:
- `isBuyerMaker=false` => buyer aggressor => (+q).
- `isBuyerMaker=true` => seller aggressor => (-q).
M15 `bar_delta` is the sum of signed base quantity in the bar. M15 volume is the sum of base quantity. Reconcile both against official M15 klines' total base volume and taker-buy base volume.

## 3. Value Area definition (frozen)

- Profile session: UTC calendar day, 00:00 inclusive to next 00:00 exclusive.
- At the start of UTC day D, only the fully completed UTC day D-1 profile is available. Apply that fixed profile to every M15 decision during D. Never use the developing current-day profile.
- Price levels: use exact decimal trade prices observed in official USD-M aggTrades. No tick-size metadata, inferred tick grid, rounding, or price aggregation into uniform-width bins is permitted.
- Volume-at-price: sum aggTrade base quantity for each exact observed decimal price within the UTC session. Distinct exact price strings that represent the same Decimal numeric value must be normalized and combined.
- Ordered price ladder: sort all distinct observed prices numerically in ascending order. Each distinct observed price is one ladder level. The next adjacent level means the next observed price in this sorted list, even if the numeric gap between levels is wider than the smallest possible exchange tick.
- POC: observed price level with maximum quantity; exact ties resolve to the lower price.
- Value Area: 70% of session quantity, contiguous expansion by adjacent observed-price rank outward from POC. At each step add the adjacent side with greater quantity; exact ties add the lower-price side first. Stop when accumulated quantity is at least 70% of total. VAH/VAL are the upper/lower included observed prices.
- This is an exact-observed-price Value Area, not a conventional fixed-tick volume profile. Results must be labelled accordingly.
- If prior-day data are incomplete or fail integrity checks, no VA-dependent signal is eligible for that symbol/day.

## 4. CVD impulse and signal rules (frozen)

For each closed M15 bar t:
- `abs_delta_baseline_t` = arithmetic mean of `abs(bar_delta)` over the **20 immediately preceding completed M15 bars**, excluding t.
- A bullish CVD impulse exists when `bar_delta_t > 0` and `bar_delta_t >= 1.35 * abs_delta_baseline_t`.
- A bearish CVD impulse exists when `bar_delta_t < 0` and `abs(bar_delta_t) >= 1.35 * abs_delta_baseline_t`.
- Require all 20 baseline bars and valid aggTrade coverage. If baseline is zero, the signal is invalid (no divide-by-zero special case).
- Price location is the M15 close relative to the previous UTC session's VA:
  - above value: `close_t > prior_VAH`
  - below value: `close_t < prior_VAL`
  - inside/on boundary: neither.
- No extra trend, EMA, VWAP, session-hour, volatility, macro or BTC filter is permitted.

### Comparison arms

A. **CVD-only:** bullish/bearish impulse as defined above, irrespective of VA location.  
B. **VA-only:** close above prior VAH => LONG; close below prior VAL => SHORT; otherwise no signal.  
C. **Combined H-002R:** bullish impulse AND close above prior VAH => LONG; bearish impulse AND close below prior VAL => SHORT.  
D. **Shuffled CVD:** same as C, but replace the observed `bar_delta` series with a deterministic block-shuffled series for the control distribution. Use contiguous 7-calendar-day blocks, permute blocks only within the same symbol and chronological split, seed `20261211`, 1,000 permutations. Do not shuffle price, VA or outcome series.  
E. **No-signal matched baseline:** for each C event, sample non-C event timestamps from the same symbol and split, matching UTC weekday and 4-hour UTC time bucket; use all matches if fewer than 5, otherwise deterministic sample of 5 using seed `20261211`. This arm is descriptive and does not replace paired A/B comparisons.

## 5. Execution and risk model (frozen)

- Signal is known only after M15 bar t closes.
- Entry: next M15 bar open, with adverse slippage applied.
- Initial risk distance: (1.5 \times ATR_{14,t}), where ATR is simple rolling mean true range over the 14 completed bars ending at t. Stop is placed 1.5 ATR from actual entry price.
- Profit target: 2.0R from actual entry price.
- Time stop: close at the next available M15 open after 16 completed bars in position.
- One open position maximum per symbol per arm. Ignore new same-symbol signals while a position is open. No pyramiding or reversals while open.
- If stop and target are both touched in one OHLC bar, stop is assumed first. If price gaps through stop, fill at the worse opening price. If it gaps through target, fill at target (no favorable price improvement).
- If neither stop nor target is touched before time stop, exit at time-stop open.
- No partial exits, trailing stop, breakeven move, or discretionary intervention.
- R is measured against initial price risk before transaction costs.

### Costs

- Base fee: 4 bps per side, charged on actual entry and exit notional.
- Base adverse slippage: 2 bps per side, applied against the trade at entry and exit.
- Stress case: 4 bps adverse slippage per side; fee unchanged.
- Historical funding: apply actual funding payments/receipts for the position direction and notional at each funding timestamp while open. If funding history is incomplete, the affected symbol-period is not eligible for a fully net result.
- Report gross, fee-only, fee+slippage, and fee+slippage+funding separately.
- These are standardized research costs, not a claim about the user's personal fee tier or realized execution.

## 6. Chronological splits

- Development: 2024-01-01 through 2025-12-31 UTC.
- Validation: 2026-01-01 through 2026-06-30 UTC.
- Untouched holdout: 2026-07-01 through 2026-11-30 UTC.
- Warm-up bars and prior-session profile data may be loaded from before each split, but signals and trades are scored only inside that split. No open position may cross a split boundary; flatten at the final executable bar of the split.
- No threshold tuning or symbol selection. The same frozen rule is evaluated in all splits. Holdout results are opened only after data-quality and implementation gates pass and the full report is generated.

## 7. Integrity and admissibility gates

Before calculating any trade outcome:
1. Verify archive file presence, schema, checksums where published, and complete daily coverage.
2. Validate aggTrade IDs, ordering, timestamp monotonicity, positive price/quantity, decimal parsing and exact-price normalization. Do not apply historical tick-size validation; the v2 profile is explicitly defined on observed exact prices.
3. Reconcile M15 total quantity and taker-buy quantity from aggTrades against official M15 klines for every symbol/day. Document tolerances; any material mismatch blocks the affected period.
4. Validate daily exact-price profile inputs: each profile quantity must reconcile to the day's aggTrade base quantity; price levels must be strictly increasing and unique after Decimal normalization; level indices must be contiguous; daily Value Area must use only the prior completed UTC session; validate M15 alignment in UTC.
5. Validate funding coverage and mark prices; do not substitute a constant funding rate.
6. Run unit tests for signal causality, session boundary, VA expansion/tie rules, next-open entry, stop/target collision, gap fills, time stop, funding sign and split isolation.
7. Hash raw inputs, configs, source code and outputs. No live daemons, broker terminal or order endpoints are involved.

## 8. Statistics and decision rule

Report by symbol, arm and split:
- eligible bars, signal count, executed trades, skipped signals, exposure;
- expectancy in R/trade, PF, win rate, max drawdown, MAE/MFE, holding time;
- gross and each cost layer;
- monthly and weekday breakdown;
- paired difference in net expectancy of C versus A and C versus B;
- 95% block-bootstrap confidence intervals using 7-calendar-day clusters, 10,000 resamples, seed `20261211`;
- shuffled-control empirical tail probability;
- multiple-comparison correction across the five symbols and the two primary C-vs-A/C-vs-B comparisons (Holm).

A result is **CONFIRMED_EDGE** only if on untouched holdout:
1. pooled combined-arm net expectancy is positive after fee, slippage and funding;
2. the 95% block-bootstrap CI lower bound for pooled expectancy is above zero;
3. combined arm's paired incremental expectancy versus both A and B is positive after Holm correction;
4. no single symbol contributes more than 50% of pooled net R;
5. the edge is not solely attributable to one calendar month;
6. all data-integrity and execution gates pass.

Otherwise classify as `PROMISING_NOT_CONFIRMED`, `NO_EDGE`, or `BLOCKED_DATA_OR_SPEC` as appropriate. In-sample PF alone never qualifies.

## 9. No-change rule

All choices above are frozen before outcome analysis. V2 differs from V1 only in the profile price-ladder definition and the removal of historical tick-size admissibility. V1 files and outputs remain immutable. If a coding defect or data defect requires a change, document it, bump the protocol version, preserve prior outputs, and do not reuse the same holdout as untouched evidence after inspecting its performance.

**Current execution status:** This document freezes H-002R only. It does not claim that data has been downloaded or a backtest has run.


## 10. Version lineage and interpretation

- H-002R v1 remains frozen and unchanged. It used exchange tick-size bins and cannot admit XRPUSDT or LINKUSDT without verified historical USD-M tick schedules.
- H-002R v2 retains the five-symbol universe, date window, CVD impulse, signal arms, execution model, costs, splits and statistical decision rules. It changes only the profile price ladder to exact observed aggTrade prices and removes tick-size metadata as an input.
- V2 is a distinct operationalization. A positive result would support the exact-observed-price profile hypothesis as defined here; it would not retroactively validate V1 or establish that a conventional fixed-tick profile has the same performance.
- The v2 acquisition outputs use `price_level_index`, `price`, and `base_quantity`. Any downstream Value Area implementation must use the ordered price-level index, not arithmetic price-bin increments.
