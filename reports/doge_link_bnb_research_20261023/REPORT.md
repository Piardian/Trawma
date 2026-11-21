# DOGE / LINK / BNB common-window research

M15, 2026-08-01 00:00 UTC to 2026-10-23 08:45 UTC (exclusive). Eight days of warmup. These dates use the common available cache window; this is a retrospective exploratory test, not unseen OOS. All originally declared cells for these symbols were retained.

Each of four symbols including the BTC filter has 8,771 contiguous bars, with real taker-buy volume/delta. Twelve first/middle/last OHLCV and taker-volume checks matched the official Binance API. Actual settlement rates and marks were fetched; missing marks, gaps or API errors fail rather than become zero costs.

Primary costs: 5bps commission plus 2bps slippage per filled leg. Stress: 5+4bps. Conservative M15 execution resolves stop/target collisions against the strategy and adverse opening gaps; no minute replay was performed. These are modelled R results, not broker cash earnings.

| Symbol | Engine | Closed | Primary net R | PF | Stress net R |
|---|---|---:|---:|---:|---:|
| DOGEUSDT | cvd_momentum | 67 | -10.1793 | 0.734 | -13.1964 |
| DOGEUSDT | orderflow_absorption | 11 | -5.2692 | 0.188 | -6.1292 |
| LINKUSDT | cvd_momentum | 63 | -8.8808 | 0.737 | -11.1165 |
| BNBUSDT | cvd_momentum | 54 | -6.7008 | 0.776 | -10.3846 |

All four cells are negative under both cost scenarios. This window does not support deploying these cells. It does not prove no strategy can work on these assets. No retuning or dropping losing cells was done. Independent cell results are not an executable combined portfolio under the new account single-position-per-symbol rule.

DOGE H1 has a separate prior multi-year study: primary +5.38R but stress -3.36R, PF about 1.021; it did not establish a robust edge. Do not mix that H1 result with these M15 cells.

The frozen five-asset prospective M15 study continues separately with all original DOGE/LINK/BNB cells. Its current sample is insufficient. These three symbols are absent from the present MT5 broker catalogue; no orders were enabled for them.

Evidence: protocol.json, summary.json, trades.csv, symbol snapshots, official_spotchecks.json, actual funding JSON files.