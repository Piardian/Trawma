# H-002R v2 Funding Reconstruction Status — 2026-12-11

## Current result

- Official monthly USD-M fundingRate archives were downloaded and checksum-verified for all five symbols at three sampled months (2024-01, 2025-06, 2026-11): 15/15 successful.
- Official monthly USD-M 1m markPriceKlines archives were downloaded and checksum-verified for the same 15 symbol/month combinations: 15/15 successful.
- Exact-observed-price Value Area unit tests passed in GitHub Actions.
- One-month reconstruction smoke test passed for SOLUSDT / 2024-01:
  - 93 funding records parsed.
  - 44,640 current-month mark-price rows parsed.
  - 44,640 prior-month mark-price rows parsed for first-event alignment.
  - Funding interval cadence passed within the month.
  - All 93 funding events mapped to the previous completed 1m mark-price candle close.
  - Output status: PASS_WITH_APPROXIMATE_MARK_PRICE_PROXY.

## Important limitation

Binance's official fundingRate REST response documents markPrice as the mark price associated with a particular funding fee charge. The monthly fundingRate archive schema contains only calc_time, funding_interval_hours, and last_funding_rate.

Therefore, the archive reconstruction uses the close of the latest fully completed 1m mark-price candle strictly before calc_time. This is a transparent one-minute proxy, not the exact settlement mark price. It must remain labelled as an approximation in all outputs and cannot be silently upgraded to exact.

## Not yet done

- No full 2024–2026 funding/mark-price reconstruction across all five symbols.
- No full aggTrades/kline acquisition.
- No H-002R strategy backtest.
- No positive edge conclusion.

## Gate before bulk acquisition

1. Independently validate the one-minute mark-price proxy against a small accessible sample from Binance's funding history response where markPrice is returned. If access remains blocked, retain proxy classification and report sensitivity limits.
2. Add tests for funding interval changes, month-boundary continuity, duplicate/missing events, and exact time mapping.
3. Integrate archive-derived funding inputs into the partition acquisition contract and make the downstream funding-cost consumer explicitly read the proxy column.
4. Only then run all symbol/year partitions.

## Reproducibility

Branch: research/h002-cvd-value-area-2024-2026

Smoke test run: https://github.com/Piardian/Trawma/actions/runs/48858125553
Archive coverage probe: https://github.com/Piardian/Trawma/actions/runs/48857566822
Value Area unit tests: https://github.com/Piardian/Trawma/actions/runs/48856707154
