"""H-002R source availability and integrity probe; no strategy replay.

Run from the Trawma repository root:
    py -m pip install requests
    py scripts/probe_h002r_archives.py

Checks official Binance USD-M daily aggTrades and M15 kline archive URLs,
fetches checksum sidecars, verifies sampled aggTrades ZIP SHA-256, and inspects
CSV headers. It is a small source probe, not a full historical download.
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
# Includes a reported 2026-10-28 archive gap as an explicit sentinel.
DATES = ["2024-01-02", "2025-06-15", "2026-10-28", "2026-11-15"]
OUT = Path("research_runs/H002R/source_probe")
TIMEOUT = 60
CHUNK_SIZE = 1024 * 1024


def get_bytes(session: requests.Session, url: str) -> dict:
    try:
        with session.get(url, timeout=TIMEOUT, stream=True) as response:
            result = {"status": response.status_code, "final_url": response.url}
            if response.status_code != 200:
                return result
            chunks = []
            size = 0
            digest = hashlib.sha256()
            for chunk in response.iter_content(CHUNK_SIZE):
                if chunk:
                    chunks.append(chunk)
                    size += len(chunk)
                    digest.update(chunk)
            result.update({
                "downloaded_bytes": size,
                "sha256": digest.hexdigest(),
                "_payload": b"".join(chunks),
            })
            return result
    except requests.RequestException as exc:
        return {"status": None, "error": repr(exc)}


def checksum_sidecar(session: requests.Session, url: str) -> dict:
    result = get_bytes(session, url)
    payload = result.pop("_payload", b"")
    if result.get("status") == 200:
        text = payload.decode("utf-8", errors="replace").strip()
        result["content"] = text
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+(.+)", text)
        result["parsed_sha256"] = match.group(1).lower() if match else None
        result["parsed_filename"] = match.group(2).strip() if match else None
        result["format_valid"] = match is not None
    return result


def inspect_archive(session: requests.Session, url: str, checksum: dict) -> dict:
    result = get_bytes(session, url)
    payload = result.pop("_payload", b"")
    if result.get("status") != 200:
        return result
    actual = result["sha256"]
    expected = checksum.get("parsed_sha256")
    result["checksum_match"] = (actual == expected) if expected else None
    try:
        with zipfile.ZipFile(BytesIO(payload)) as zf:
            names = zf.namelist()
            result["members"] = names
            result["member_count"] = len(names)
            if len(names) == 1:
                with zf.open(names[0]) as member:
                    first = member.readline().decode("utf-8-sig", errors="replace").strip()
                result["first_line"] = first
                result["has_header"] = bool(re.search(r"[A-Za-z_]", first))
                result["header_columns"] = [x.strip() for x in first.split(",")]
            else:
                result["schema_error"] = "Expected exactly one ZIP member"
    except (zipfile.BadZipFile, OSError) as exc:
        result["zip_error"] = repr(exc)
    return result


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = "H002R-Research-Source-Probe/1.1"
    records = []
    for symbol in SYMBOLS:
        for day in DATES:
            trade_name = f"{symbol}-aggTrades-{day}.zip"
            kline_name = f"{symbol}-15m-{day}.zip"
            specs = [
                ("aggTrades", f"{BASE}/data/futures/um/daily/aggTrades/{symbol}/{trade_name}", trade_name, True),
                ("klines_15m", f"{BASE}/data/futures/um/daily/klines/{symbol}/15m/{kline_name}", kline_name, False),
            ]
            for kind, url, filename, download_sample in specs:
                checksum = checksum_sidecar(session, url + ".CHECKSUM")
                item = {
                    "symbol": symbol,
                    "date": day,
                    "kind": kind,
                    "url": url,
                    "checksum": {k: v for k, v in checksum.items() if k != "_payload"},
                }
                if download_sample and checksum.get("status") == 200:
                    item["archive"] = inspect_archive(session, url, checksum)
                else:
                    # GET a small range is not reliable on all CDN edges; record URL
                    # reachability with a streamed GET only for checksum and no archive.
                    item["archive"] = {"status": "not_downloaded"}
                records.append(item)
                print(symbol, day, kind,
                      "checksum", checksum.get("status"),
                      "zip", item["archive"].get("status"),
                      "sha_ok", item["archive"].get("checksum_match"), flush=True)

    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "probe_only": True,
        "probe_version": "1.1",
        "symbols": SYMBOLS,
        "dates": DATES,
        "records": records,
        "note": "Sampled archive availability/schema/checksum probe only; no full data acquisition or strategy outcomes.",
    }
    path = OUT / "archive_probe.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
