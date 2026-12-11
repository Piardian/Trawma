# H-002R v2 Implementation Status
Date: 2026-12-11
Branch: research/h002-cvd-value-area-2024-2026

## Decision
Proceed with all five symbols using an exact-observed-price Value Area. This is a new version and is not a silent modification of H-002R v1.

## Implemented
- Frozen protocol: research/H002R_RECONSTRUCTED_PROTOCOL_V2_2026-12-11.md
- Machine-readable config: research/H002R_CONFIG_V2.json
- Acquisition script now emits one profile row per numerically distinct observed Decimal price, sorted ascending, with contiguous price_level_index.
- Historical tick metadata is no longer a dependency for v2.
- Value Area utility: scripts/h002r_value_area.py
- Unit tests: tests/test_h002r_value_area.py
- CI workflow: .github/workflows/h002r-v2-tests.yml
- Funding API retrieval moved to the beginning of each partition, before daily aggTrade downloads. If the endpoint is blocked or returns zero records, the job stops before downloading large archives.

## Interpretation
V2's adjacent profile levels are adjacent ranks in the sorted list of prices actually observed in aggTrades. They are not necessarily adjacent exchange ticks in numeric price space. V2 therefore tests exact-observed-price Value Area, not a conventional fixed-tick volume profile. This limitation is explicit in the protocol.

## Not yet verified
- The new unit-test workflow has been authored, but its GitHub Actions execution result has not yet been observed.
- Funding endpoint accessibility from GitHub-hosted runners has not been proven. Earlier Binance API access from GitHub runners returned HTTP 451 on exchangeInfo. The new preflight is designed to fail before bulk trade downloads if funding access is similarly blocked.
- Funding-history completeness is not yet accepted. A nonzero response count is only a transport/data-presence check, not proof of complete historical coverage.
- No H-002R v2 market data has been acquired.
- No strategy backtest has been run.

## Next gate
1. Observe CI test result for exact-price Value Area logic.
2. Run one small, explicitly scoped funding-access preflight for a single symbol/year before enabling the 15-partition matrix. Do not start full acquisition until this succeeds.
3. Define and implement a funding completeness audit, including event timestamp coverage and any documented funding interval changes.
4. Only then acquire the complete 5-symbol x 3-year dataset.
