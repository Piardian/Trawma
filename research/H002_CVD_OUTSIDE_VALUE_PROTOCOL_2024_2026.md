# H-002 — CVD Impulse Outside Value Area
## Frozen research protocol — 2024-01-01 through 2026-11-30

**Status:** Protocol committed; data acquisition and replay have not yet run.
**Branch:** `research/h002-cvd-value-area-2024-2026`
**Repositories/components:** Trawma order-flow engine + Pragma AMT/Value Area logic.
**Universe:** XRPUSDT, DOGEUSDT, SOLUSDT, LINKUSDT, BNBUSDT — Binance USD-M perpetual futures.
**Decision timeframe:** M15. All signals must use closed bars and information available at the decision timestamp.

## 1. Hypothesis

H-002 tests whether a CVD impulse has incremental predictive value **conditional on price being outside the contemporaneous Value Area**, beyond (a) CVD-only and (b) Value-Area/AMT-only controls.

The hypothesis is not that CVD and Value Area correlate. It is that the combined, pre-specified condition improves forward, cost-adjusted outcomes over each component alone.

## 2. Data source and semantics

Use Binance's official public USD-M Futures archive:
- Market: `um`
- Dataset: `aggTrades`
- Dates: 2024-01-01 inclusive to 2026-12-01 exclusive (through 2026-11-30 UTC).
- Symbols: the five instruments above.
- Official archive index: https://data.binance.vision/
- Downloader reference: https://github.com/binance/binance-public-data/tree/master/python

Each aggregate-trade record contains aggregate trade ID, price, quantity, first/last trade IDs, timestamp and `isBuyerMaker`. Binance aggregates same-price, same-taking-side trades within 100 ms. This is executed market-trade data with aggregation; it is not a raw individual-fill tape and must be labelled accordingly.

Signed aggressor quantity:
- `isBuyerMaker = false`: buyer was taker; signed quantity is positive.
- `isBuyerMaker = true`: seller was taker; signed quantity is negative.
- CVD is the chronological cumulative sum of signed quantity, with session reset defined and frozen before replay.

Build the Value Area profile from actual aggTrade price and quantity observations, not OHLC tick-volume proxies. Freeze binning, session boundaries, value-area fraction and POC tie-breaking before looking at outcomes. Pragma's existing 70% value-area and 100-bin OHLC/tick-volume implementation is **not** an admissible substitute for the trade-derived profile in this experiment.

Klines may be used for OHLC-based outcome replay, but must be timestamp-aligned to the same exchange and instrument. Preserve raw archive files, checksums, source URLs, download timestamps, schema and per-symbol coverage. Missing months or delisted/unavailable periods must be reported; never silently interpolate or substitute spot data.

## 3. Data integrity gates

Before any strategy replay:
1. Verify archive checksums where published.
2. Validate monotonic timestamps, unique aggregate IDs, numeric positive prices/quantities, and plausible symbol tick/quantity precision.
3. Reconcile trade-derived bar volume and signed delta against Binance USD-M Futures M15 klines: total quantity and taker-buy quantity should reconcile within documented rounding/aggregation tolerances.
4. Report per-symbol coverage, missing days/months, duplicate IDs, malformed rows and timestamp gaps.
5. Confirm UTC handling and exact M15 bar-close convention.
6. Confirm no partial/current bar enters a signal.
7. Fail closed for any symbol-period that cannot pass the checks.

## 4. Frozen comparison arms

Run the same chronological samples, outcome definitions, costs and eligible timestamps for all arms:

A. **CVD-only:** pre-existing/frozen CVD impulse rule, without Value Area condition.
B. **AMT-only:** pre-existing/frozen Value Area outside/acceptance rule, without CVD impulse.
C. **Combined H-002:** the exact pre-existing CVD impulse rule, gated by price being outside the trade-derived Value Area.
D. **Shuffled control:** preserve the marginal CVD distribution but break its chronological alignment using a pre-declared block-shuffle procedure; apply the same combined rule.
E. **No-signal/base-rate control:** matched eligible timestamps without the CVD condition.

Do not invent or optimize thresholds after viewing results. Import the frozen H-002 rule/configuration from the research backlog and existing project config. If its exact CVD impulse threshold, Value Area session definition, entry, stop, target, holding period or costs cannot be recovered, stop before outcome testing and produce a missing-specification report for explicit freeze. No parameter sweep or best-symbol promotion is allowed in this run.

## 5. Execution and costs

- Signals use only closed M15 bars and trade observations timestamped no later than the decision.
- Enter no earlier than the next executable bar/open after signal confirmation.
- Use identical entry/exit logic across A–E wherever the arm permits a signal.
- Apply two-sided fees and adverse slippage; record the source and assumptions for every cost field.
- Include funding only where historical funding observations are available and correctly aligned; otherwise mark it unavailable and do not claim fully net futures PnL.
- Resolve OHLC stop/target ambiguity conservatively (stop first); adverse gaps fill at the worse opening price.
- No look-ahead from a completed future session profile into an earlier decision.

## 6. Evaluation

Report by symbol and pooled, without selecting winners:
- candidate and executed trade counts, exposure and coverage;
- gross and cost-adjusted expectancy (R/trade), PF, win rate and drawdown;
- MAE/MFE and holding time;
- weekly/monthly breakdown and regime breakdown if regime labels were pre-defined;
- paired incremental performance of C versus A and C versus B;
- block-bootstrap confidence intervals with calendar-week clustering;
- shuffled-control distribution and empirical tail probability;
- multiple-testing disclosure across five symbols and all reported comparisons.

A positive result requires cost-adjusted out-of-sample expectancy above zero with uncertainty bounds supporting it, incremental improvement over both single-component controls, stability across time and symbols, and no data/implementation leakage. A positive in-sample PF alone is not evidence of an edge.

## 7. Chronological validation

Use a chronological development/validation/untouched holdout split. Freeze all rules using development data, use validation only for pre-declared implementation checks, and open the final holdout once. The exact cut dates must be written to the run manifest before any outcome metrics are calculated. Do not shuffle observations across the chronological split.

## 8. Required deliverables

- immutable raw-data manifest and checksums;
- per-symbol data-quality report;
- trade-derived M15 bars, CVD and session Value Area dataset;
- frozen protocol/config/code hashes;
- A–E arm results and paired comparison report;
- bootstrap/control report;
- final decision: `CONFIRMED_EDGE`, `PROMISING_NOT_CONFIRMED`, `NO_EDGE`, or `BLOCKED_DATA_OR_SPEC`.

## 9. Stop conditions

Stop and classify `BLOCKED_DATA_OR_SPEC` if any of the following holds:
- official archive coverage is missing or cannot be validated;
- trade/klines reconciliation fails materially;
- original H-002 signal/exit/cost rules cannot be recovered and frozen;
- Value Area construction cannot be made causal at every decision;
- point-in-time chronology or execution assumptions cannot be established.

**Important:** This commit creates the pre-registration document only. It does not download data, execute backtests, modify live daemons, place orders, or claim a result.
