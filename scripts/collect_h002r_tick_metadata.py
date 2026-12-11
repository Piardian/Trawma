"""Build a provenance-backed H-002R tick-size metadata file.

Run from the repository root on a network that can access Binance USD-M:
    py -m pip install requests
    py scripts/collect_h002r_tick_metadata.py

The script reads official /fapi/v1/exchangeInfo for a current snapshot and
combines it only with explicitly documented historical changes below.
Symbols without a defensible full-window schedule remain BLOCKED.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import requests

SYMBOLS = ("XRPUSDT", "DOGEUSDT", "SOLUSDT", "LINKUSDT", "BNBUSDT")
API_URL = "https://fapi.binance.com/fapi/v1/exchangeInfo"
OUT = Path("research/H002R_TICK_SIZE_METADATA.json")

# Official Binance USD-M Futures notices. Effective timestamps are UTC.
# Search absence is not proof that no unindexed notice exists; statuses below
# are admissibility decisions, not claims about the completeness of Binance's archive.
DOCUMENTED = {
    "DOGEUSDT": {
        "status": "VERIFIED_FOR_WINDOW",
        "intervals": [
            {"start_utc": "2024-01-01T00:00:00Z", "end_utc": "2026-12-01T00:00:00Z",
             "tick_size": "0.00001",
             "evidence": "https://www.binance.com/en/support/announcement/detail/790cd97ae5d54cd6897ad4fc81ab477b",
             "note": "2021-05-07 USD-M Futures notice: 0.000001 -> 0.00001. No later DOGEUSDT USD-M change was found in the official notice searches performed for this audit; this is not proof that no unindexed notice exists."}
        ]
    },
    "SOLUSDT": {
        "status": "VERIFIED_FOR_WINDOW",
        "intervals": [
            {"start_utc": "2024-01-01T00:00:00Z", "end_utc": "2024-10-14T06:30:00Z",
             "tick_size": "0.001",
             "evidence": "https://www.binance.com/en/support/announcement/detail/5c37be07498c48699f13faf6378b7250",
             "note": "2022-11-09 USD-M Futures notice: 0.01 -> 0.001; applies at study-window start."},
            {"start_utc": "2024-10-14T06:30:00Z", "end_utc": "2026-12-01T00:00:00Z",
             "tick_size": "0.01",
             "evidence": "https://www.binance.com/en/support/announcement/detail/8bfe2e9b86734cd08f3cbcdb82b79f51",
             "note": "2024-10-14 06:30 UTC USD-M Futures notice: 0.001 -> 0.01."}
        ]
    },
    "BNBUSDT": {
        "status": "VERIFIED_FOR_WINDOW",
        "intervals": [
            {"start_utc": "2024-01-01T00:00:00Z", "end_utc": "2026-12-01T00:00:00Z",
             "tick_size": "0.01",
             "evidence": "https://www.binance.com/en/support/announcement/detail/790cd97ae5d54cd6897ad4fc81ab477b",
             "note": "2021-05-07 USD-M Futures notice: 0.001 -> 0.01. No later BNBUSDT USD-M change was found in the official notice searches performed for this audit; this is not proof that no unindexed notice exists."}
        ]
    }
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    response = requests.get(API_URL, timeout=45, headers={"User-Agent": "H002R-metadata/1.0"})
    response.raise_for_status()
    raw = response.content
    payload = response.json()
    by_symbol = {x["symbol"]: x for x in payload.get("symbols", [])}
    missing = sorted(set(SYMBOLS) - set(by_symbol))
    if missing:
        raise RuntimeError(f"Symbols missing from official exchangeInfo: {missing}")

    current = {}
    for symbol in SYMBOLS:
        item = by_symbol[symbol]
        price_filter = next((f for f in item.get("filters", []) if f.get("filterType") == "PRICE_FILTER"), None)
        if not price_filter or not price_filter.get("tickSize"):
            raise RuntimeError(f"Official PRICE_FILTER/tickSize missing for {symbol}")
        tick = Decimal(price_filter["tickSize"])
        if tick <= 0:
            raise RuntimeError(f"Invalid tick size for {symbol}: {tick}")
        current[symbol] = {
            "tick_size": str(tick),
            "status": item.get("status"),
            "contractType": item.get("contractType"),
            "quoteAsset": item.get("quoteAsset"),
        }

    symbols = {}
    for symbol in SYMBOLS:
        if symbol in DOCUMENTED:
            symbols[symbol] = DOCUMENTED[symbol]
            last_tick = Decimal(DOCUMENTED[symbol]["intervals"][-1]["tick_size"])
            observed_tick = Decimal(current[symbol]["tick_size"])
            if last_tick != observed_tick:
                symbols[symbol]["status"] = "BLOCKED_CURRENT_SNAPSHOT_MISMATCH"
                symbols[symbol]["mismatch"] = {
                    "documented_latest": str(last_tick),
                    "official_current_snapshot": str(observed_tick)
                }
        else:
            symbols[symbol] = {
                "status": "BLOCKED_HISTORICAL_COVERAGE_UNVERIFIED",
                "intervals": [],
                "note": "Current tick size was fetched, but a complete official historical interval schedule was not established for the full H-002R window. Do not infer backward from current exchangeInfo or spot-market notices."
            }

    result = {
        "schema_version": 1,
        "protocol_id": "H002R_RECONSTRUCTED_V1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": API_URL,
        "source_response_sha256": sha256_bytes(raw),
        "study_window": {
            "start_utc_inclusive": "2024-01-01T00:00:00Z",
            "end_utc_exclusive": "2026-12-01T00:00:00Z"
        },
        "current_exchange_info_snapshot": current,
        "symbols": symbols,
        "policy": "Only VERIFIED_FOR_WINDOW symbols with a single interval covering the requested UTC date may be acquired. Never substitute current tick size for historical values."
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")
    print("Current official tick sizes:")
    for symbol in SYMBOLS:
        print(f"  {symbol}: {current[symbol]['tick_size']}")
    print("Historical admissibility:")
    for symbol in SYMBOLS:
        print(f"  {symbol}: {symbols[symbol]['status']}")
    print("This file is metadata only; no market data was downloaded.")


if __name__ == "__main__":
    main()
