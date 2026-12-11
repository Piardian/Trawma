# H-002R Historical Tick-Size Source Audit
Date: 2026-12-11
Protocol window: 2024-01-01 00:00 UTC inclusive to 2026-12-01 00:00 UTC exclusive
Market: Binance USD-M perpetual futures

## Decision summary

This audit improves the historical evidence set but does not establish a complete, independently archived exchange-rule history for every symbol. It must not be represented as proof that Binance made no unindexed or undiscovered changes.

| Symbol | Current PRICE_FILTER observed locally | Historical schedule in collector | Decision |
|---|---:|---|---|
| DOGEUSDT | 0.000010 | 0.00001 throughout study window, anchored to 2021-05-07 USD-M notice | VERIFIED_FOR_WINDOW, subject to archive-search limitation |
| SOLUSDT | 0.0100 | 0.001 until 2024-10-14 06:30 UTC; 0.01 thereafter | VERIFIED_FOR_WINDOW; both transitions supported by official USD-M notices |
| BNBUSDT | 0.010 | 0.01 throughout study window, anchored to 2021-05-07 USD-M notice | VERIFIED_FOR_WINDOW, subject to archive-search limitation |
| XRPUSDT | 0.0001 | No complete historical USD-M schedule established | BLOCKED_HISTORICAL_COVERAGE_UNVERIFIED |
| LINKUSDT | 0.001 | No complete historical USD-M schedule established | BLOCKED_HISTORICAL_COVERAGE_UNVERIFIED |

## Primary official sources

- Binance USD-M Futures notice, 2021-05-07: DOGEUSDT changed from 0.000001 to 0.00001; BNBUSDT changed from 0.001 to 0.01; SOLUSDT changed from 0.0001 to 0.001. Effective 2021-05-11 03:30 UTC.
  https://www.binance.com/en/support/announcement/detail/790cd97ae5d54cd6897ad4fc81ab477b
- Binance USD-M Futures notice, 2022-11-09: SOLUSDT changed from 0.01 to 0.001 at 12:00 UTC.
  https://www.binance.com/en/support/announcement/detail/5c37be07498c48699f13faf6378b7250
- Binance USD-M Futures notice, 2024-10-14: SOLUSDT changed from 0.001 to 0.01 at 06:30 UTC.
  https://www.binance.com/en/support/announcement/detail/8bfe2e9b86734cd08f3cbcdb82b79f51
- Binance current USD-M Trading Parameters page currently lists XRPUSDT minimum price movement 0.0001 and LINKUSDT 0.001. This is a current snapshot only; it does not prove the historical schedule.
  https://www.binance.com/en/futures/trading-parameters

## Important exclusions

- The 2021 Binance spot tick-size notice is not used as evidence for USD-M Futures. Spot and futures filters are separate rule sets.
- Search absence is not proof that no announcement exists. DOGEUSDT and BNBUSDT are marked admissible because the official USD-M change notice provides their tick sizes and the local current exchangeInfo snapshot agrees, but this still carries an archive-discovery limitation.
- XRPUSDT and LINKUSDT remain blocked. Current trading parameters and spot notices are not enough to establish their historical USD-M tick sizes for the entire study window.

## Operational consequence

Do not launch the full five-symbol H-002R acquisition yet. The current acquisition script intentionally blocks symbols without VERIFIED_FOR_WINDOW coverage. XRPUSDT and LINKUSDT need a defensible historical USD-M schedule or must be removed from the frozen universe through a formally versioned protocol amendment. Do not silently substitute spot tick sizes, current tick sizes, or inferred price increments.

## Next evidence route

Investigate archived official USD-M exchange metadata / historical instrument specifications for XRPUSDT and LINKUSDT. If no authoritative historical source exists, record the limitation and decide whether to amend the experiment universe before downloading any market data. Any universe change requires a new protocol version and must be made before viewing strategy results.
