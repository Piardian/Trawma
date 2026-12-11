"""H-002R source availability/size probe. No strategy replay is performed.

Run from a clean Python environment:
    py -m pip install requests
    py scripts/probe_h002r_archives.py

The probe checks one daily aggTrades archive per symbol at three fixed dates
(2024-01-02, 2025-06-15, 2026-11-15), plus matching daily M15 kline archives.
It records HTTP status, Content-Length, checksum sidecar availability, and
sample ZIP headers. It does not download full history or place orders.
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import requests

BASE = "https://data.binance.vision"
SYMBOLS = ["XRPUSDT", "DOGEUSDT", "SOLUSDT", "LINKUSDT", "BNBUSDT"]
DATES = ["2024-01-02", "2025-06-15", "2026-11-15"]
OUT = Path("research_runs/H002R/source_probe")
TIMEOUT = 45


def head(session: requests.Session, url: str) -> dict:
    try:
        r = session.head(url, allow_redirects=True, timeout=TIMEOUT)
        return {
            "status": r.status_code,
            "content_length": int(r.headers["Content-Length"]) if r.headers.get("Content-Length", "").isdigit() else None,
            "last_modified": r.headers.get("Last-Modified"),
            "final_url": r.url,
        }
    except requests.RequestException as exc:
        return {"status": None, "error": repr(exc)}


def inspect_zip(session: requests.Session, url: str) -> dict:
    try:
        r = session.get(url, timeout=TIMEOUT, stream=True)
        result = {"status": r.status_code}
        if r.status_code != 200:
            r.close()
            return result
        # Read the complete sample archive only (daily sample, not full history).
        payload = r.content
        result.update({
            "downloaded_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        })
        with zipfile.ZipFile(BytesIO(payload)) as zf:
            names = zf.namelist()
            result["members"] = names
            if names:
                with zf.open(names[0]) as member:
                    first = member.readline().decode("utf-8-sig", errors="replace").strip()
                result["first_line"] = first
                result["has_header"] = bool(re.search(r"[A-Za-z_]", first))
        return result
    except Exception as exc:
        return {"status": None, "error": repr(exc)}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = "H002R-Research-Source-Probe/1.0"
    records = []
    for symbol in SYMBOLS:
        for day in DATES:
            year, month = day[:4], day[5:7]
            trade_name = f"{symbol}-aggTrades-{day}.zip"
            trade_path = f"/data/futures/um/daily/aggTrades/{symbol}/{trade_name}"
            kline_name = f"{symbol}-15m-{day}.zip"
            kline_path = f"/data/futures/um/daily/klines/{symbol}/15m/{kline_name}"
            for kind, path, filename in [
                ("aggTrades", trade_path, trade_name),
                ("klines_15m", kline_path, kline_name),
            ]:
                url = BASE + path
                checksum_url = url + ".CHECKSUM"
                item = {
                    "symbol": symbol,
                    "date": day,
                    "kind": kind,
                    "url": url,
                    "head": head(session, url),
                    "checksum_head": head(session, checksum_url),
                }
                if kind == "aggTrades" and item["head"].get("status") == 200:
                    item["sample_zip"] = inspect_zip(session, url)
                records.append(item)
                print(symbol, day, kind, item["head"].get("status"), item["head"].get("content_length"), flush=True)
    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "probe_only": True,
        "symbols": SYMBOLS,
        "dates": DATES,
        "records": records,
        "note": "Availability/size/schema probe only. No strategy outcomes computed.",
    }
    path = OUT / "archive_probe.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
