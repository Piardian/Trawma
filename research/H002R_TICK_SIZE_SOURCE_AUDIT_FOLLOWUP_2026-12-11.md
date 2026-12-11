# H-002R Tick-Size Audit — Follow-up Findings
Date: 2026-12-11

## New source finding: historical exchangeInfo snapshots are not in Binance Public Data

Binance's USD-M REST documentation describes GET /fapi/v1/exchangeInfo as current exchange trading rules and symbol information. It returns the current symbol filters, including PRICE_FILTER.tickSize; it is not a historical query.

The Binance Public Data repository discussion on historical exchangeInfo confirms that its public archive does not store historical exchangeInfo snapshots or symbol filter change logs. The archive covers trades/aggTrades, klines and other market datasets, but not historical PRICE_FILTER snapshots. This is a repository-maintainer/community response, not a formal Binance guarantee; it is consistent with the official API documentation.

Sources:
- Official USD-M API docs: https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Exchange-Information
- Binance Public Data issue discussion: https://github.com/binance/binance-public-data/issues/539

## XRPUSDT

- Binance's USDⓈ-M XRPUSDT perpetual contract was launched on 2020-01-06.
- The launch announcement does not state a tick size.
- Current Binance Trading Parameters list XRPUSDT tick size 0.0001, but this is a current snapshot and cannot establish the 2024-2026 historical interval.
- No official USD-M historical tick-size change notice for XRPUSDT was found in the searches performed for this audit.
- Decision remains BLOCKED_HISTORICAL_COVERAGE_UNVERIFIED.

Sources:
- https://www.binance.com/en/support/announcement/detail/360038497311
- https://www.binance.com/en/futures/trading-parameters

## LINKUSDT

- Current Binance Trading Parameters list LINKUSDT tick size 0.001, but this is a current snapshot only.
- No official USD-M historical tick-size change notice or complete historical USD-M specification schedule for LINKUSDT was established in this audit.
- Decision remains BLOCKED_HISTORICAL_COVERAGE_UNVERIFIED.

Source:
- https://www.binance.com/en/futures/trading-parameters

## Confirmed historical notice references

- DOGEUSDT USD-M: 2021-05-11 03:30 UTC, 0.000001 -> 0.00001.
- BNBUSDT USD-M: 2021-05-11 03:30 UTC, 0.001 -> 0.01.
  https://www.binance.com/en/support/announcement/detail/790cd97ae5d54cd6897ad4fc81ab477b
- SOLUSDT USD-M: 2022 notice established 0.001 before the 2024 change; 2024-10-14 06:30 UTC, 0.001 -> 0.01.
  https://www.binance.com/en/support/announcement/detail/8bfe2e9b86734cd08f3cbcdb82b79f51

## Research decision

There is no public official historical exchangeInfo snapshot archive to query for XRPUSDT or LINKUSDT. A present-day exchangeInfo response cannot be backdated. Observed aggTrade price granularity can be used as an empirical diagnostic, but it cannot prove the exchange's exact permitted tick size: a sample may not contain every valid price increment.

Therefore:
1. Keep XRPUSDT and LINKUSDT blocked under the frozen H-002R v1 protocol.
2. Do not silently infer their historical tick sizes from spot rules, current filters, price precision, or observed trades.
3. Before acquiring the full five-symbol dataset, choose one of two explicit routes:
   - Preserve the frozen protocol and amend the universe to the three admissible symbols (new protocol version required because the universe changes); or
   - Define a new version that builds profiles from exact observed aggTrade price levels rather than asserting an unverified historical tick grid. This changes the Value Area binning method and requires a frozen protocol amendment before results are viewed.

No market data acquisition or strategy backtest was run as part of this follow-up audit.
