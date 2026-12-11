# H-002R Tick Metadata — Local Runbook

## Why this step exists

GitHub-hosted runners received HTTP 451 from Binance USD-M `/fapi/v1/exchangeInfo`.
The acquisition script must therefore not request exchange metadata from GitHub.
This collector is intended to run on the researcher's own machine and reads the
official endpoint directly. It records the response hash and current PRICE_FILTER
tick sizes, then adds only historical intervals backed by Binance notices.

## Run

From the Trawma repository root in PowerShell:

```powershell
py -m pip install requests
py scripts/collect_h002r_tick_metadata.py
```

Expected output:
- `research/H002R_TICK_SIZE_METADATA.json`
- current official tick-size snapshot for all five symbols
- historical admissibility status per symbol

Do not manually edit the generated JSON.

## Current historical evidence included

- DOGEUSDT: 0.00001 over the study window, based on Binance's 2021-05-07
  USD-M Futures tick-size notice (0.000001 -> 0.00001). No later DOGEUSDT
  USD-M change was found in the official notice search for this study window.
- SOLUSDT: 0.001 from 2024-01-01 until 2024-10-14 06:30 UTC, then 0.01.
  The 2024-10-14 notice explicitly records this change.
- XRPUSDT, LINKUSDT, BNBUSDT: current tick is captured from exchangeInfo, but
  historical coverage remains BLOCKED until a complete official interval
  schedule is verified. Current values must not be backfilled.

Official references:
- https://www.binance.com/en/support/announcement/detail/790cd97ae5d54cd6897ad4fc81ab477b
- https://www.binance.com/en/support/announcement/detail/5c37be07498c48699f13faf6378b7250
- https://www.binance.com/en/square/post/14268244100049

## Important session boundary

SOLUSDT's tick change occurred inside the UTC day 2024-10-14. Under frozen
H-002R v1, that day's daily profile is omitted and marked
`BLOCKED_INTRADAY_TICK_CHANGE`. Flow bars remain eligible. The prior-day
profile is therefore unavailable for 2024-10-15; downstream VA-dependent
signals must skip that date. No profile is fabricated.

## Next step

Review the printed statuses. Commit the generated JSON to the same research
branch only after confirming the current snapshot matches the documented
latest tick for DOGEUSDT and SOLUSDT. Do not start acquisition for blocked
symbols. The funding-rate collector still uses the USD-M funding API; GitHub
runners may also be blocked there, so the full acquisition workflow must not
be considered fixed by this metadata change alone.
