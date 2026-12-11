"""Small-window transport and schema probe for Binance USD-M funding history.

This probe deliberately downloads only a few days for one symbol. It does not
claim full-period funding completeness and does not acquire aggTrades/klines.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import requests

API = "https://fapi.binance.com/fapi/v1/fundingRate"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", default="SOLUSDT")
    parser.add_argument("--start", default="2026-11-01T00:00:00Z")
    parser.add_argument("--end", default="2026-11-04T00:00:00Z")
    args = parser.parse_args()

    start = datetime.fromisoformat(args.start.replace("Z", "+00:00"))
    end = datetime.fromisoformat(args.end.replace("Z", "+00:00"))
    if start.tzinfo is None or end.tzinfo is None or start >= end:
        raise ValueError("Invalid UTC time range")
    start_ms = int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)

    response = requests.get(
        API,
        params={"symbol": args.symbol, "startTime": start_ms, "endTime": end_ms - 1, "limit": 1000},
        timeout=45,
        headers={"User-Agent": "H002R-Funding-Probe/2.0"},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        raise RuntimeError(f"Unexpected response type: {type(payload).__name__}")

    rows = []
    for item in payload:
        ts = int(item["fundingTime"])
        rate = Decimal(item["fundingRate"])
        mark = Decimal(item["markPrice"])
        if not rate.is_finite() or not mark.is_finite() or mark <= 0:
            raise RuntimeError(f"Invalid funding record: {item}")
        if not (start_ms <= ts < end_ms):
            raise RuntimeError(f"Out-of-range funding timestamp: {ts}")
        rows.append({"fundingTime": ts, "fundingRate": str(rate), "markPrice": str(mark)})

    timestamps = [x["fundingTime"] for x in rows]
    if timestamps != sorted(set(timestamps)):
        raise RuntimeError("Funding timestamps are not unique and strictly increasing")
    if not rows:
        raise RuntimeError("No funding records returned in probe window")

    out = {
        "probe": "H002R_V2_FUNDING_TRANSPORT_SCHEMA",
        "symbol": args.symbol,
        "start_utc": args.start,
        "end_utc_exclusive": args.end,
        "http_status": response.status_code,
        "record_count": len(rows),
        "first_funding_utc": datetime.fromtimestamp(rows[0]["fundingTime"] / 1000, timezone.utc).isoformat(),
        "last_funding_utc": datetime.fromtimestamp(rows[-1]["fundingTime"] / 1000, timezone.utc).isoformat(),
        "transport_and_schema": "PASS",
        "historical_completeness": "NOT_TESTED",
        "records": rows,
    }
    path = Path("funding_probe_result.json")
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "records"}, indent=2))


if __name__ == "__main__":
    main()
