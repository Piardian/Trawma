"""Acquire and reconcile one H-002R symbol/year partition from Binance USD-M public data.

Example:
  python scripts/acquire_h002r_partition.py --symbol SOLUSDT --year 2024

Raw daily ZIPs are streamed to a temporary directory, checksum-verified, parsed,
then discarded. Outputs are derived M15 flow bars, daily trade-derived price
profiles, funding records, and a manifest. No strategy backtest is run.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import tempfile
import time
import zipfile
from collections import defaultdict
from datetime import date, timedelta, datetime, timezone
from decimal import Decimal
from pathlib import Path

import requests

BASE = "https://data.binance.vision"
API = "https://fapi.binance.com"  # funding history only; exchangeInfo is no longer called here
SYMBOLS = {"XRPUSDT", "DOGEUSDT", "SOLUSDT", "LINKUSDT", "BNBUSDT"}
START = date(2024, 1, 1)
END = date(2026, 12, 1)  # exclusive
INTERVAL_MS = 15 * 60 * 1000
TIMEOUT = 90
OUT = Path("research_runs/H002R/acquired")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_verified(session: requests.Session, url: str, dest: Path) -> dict:
    r = session.get(url + ".CHECKSUM", timeout=TIMEOUT)
    if r.status_code != 200:
        raise RuntimeError(f"Missing checksum {r.status_code}: {url}.CHECKSUM")
    line = r.text.strip().split()
    if len(line) < 2 or len(line[0]) != 64:
        raise RuntimeError(f"Malformed checksum sidecar: {url}.CHECKSUM")
    expected = line[0].lower()
    with session.get(url, timeout=TIMEOUT, stream=True) as response:
        if response.status_code != 200:
            raise RuntimeError(f"Archive HTTP {response.status_code}: {url}")
        with dest.open("wb") as f:
            for chunk in response.iter_content(1024 * 1024):
                if chunk:
                    f.write(chunk)
    actual = sha256_file(dest)
    if actual != expected:
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"SHA256 mismatch for {url}: expected={expected} actual={actual}")
    return {"url": url, "sha256": actual, "bytes": dest.stat().st_size}


def rows_from_zip(path: Path):
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        if len(names) != 1:
            raise RuntimeError(f"Expected one CSV member in {path.name}, got {names}")
        with zf.open(names[0]) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
            reader = csv.reader(text)
            first = next(reader, None)
            if first is None:
                return
            # Binance archive formats may be headered or headerless.
            if first and first[0].strip().lower() in {"agg_trade_id", "open_time"}:
                yield from reader
            else:
                yield first
                yield from reader


def to_bool(value: str) -> bool:
    v = value.strip().lower()
    if v in {"true", "1"}:
        return True
    if v in {"false", "0"}:
        return False
    raise ValueError(f"Invalid boolean: {value}")


def load_tick_metadata(path: Path) -> dict:
    if not path.exists():
        raise RuntimeError(
            f"Missing {path}. First run: py scripts/collect_h002r_tick_metadata.py"
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("protocol_id") != "H002R_RECONSTRUCTED_V1":
        raise RuntimeError("Tick metadata protocol_id mismatch")
    return data


def tick_for_day(metadata: dict, symbol: str, day: date) -> Decimal | None:
    entry = metadata.get("symbols", {}).get(symbol, {})
    if entry.get("status") != "VERIFIED_FOR_WINDOW":
        raise RuntimeError(
            f"Historical tick-size coverage blocked for {symbol}: {entry.get('status')}"
        )
    day_start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    day_end = day_start + timedelta(days=1)
    matches = []
    for interval in entry.get("intervals", []):
        start = datetime.fromisoformat(interval["start_utc"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(interval["end_utc"].replace("Z", "+00:00"))
        if start < day_end and end > day_start:
            matches.append((start, end, Decimal(interval["tick_size"])))
    if not matches:
        raise RuntimeError(f"No historical tick-size interval for {symbol} {day}")
    # A tick-size change inside a UTC profile session makes that day's profile
    # inadmissible under frozen v1. Keep flow/OHLC data, but omit that profile.
    if len(matches) != 1 or matches[0][0] > day_start or matches[0][1] < day_end:
        return None
    return matches[0][2]


def funding_for_year(session: requests.Session, symbol: str, year: int, out_path: Path):
    start_dt = max(datetime(year, 1, 1, tzinfo=timezone.utc), datetime(2024, 1, 1, tzinfo=timezone.utc))
    end_dt = min(datetime(year + 1, 1, 1, tzinfo=timezone.utc), datetime(2026, 12, 1, tzinfo=timezone.utc))
    start_ms = int(start_dt.timestamp() * 1000)
    end_ms = int(end_dt.timestamp() * 1000)
    rows, cursor = [], start_ms
    while cursor < end_ms:
        r = session.get(API + "/fapi/v1/fundingRate",
                        params={"symbol": symbol, "startTime": cursor, "endTime": end_ms - 1, "limit": 1000},
                        timeout=TIMEOUT)
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        rows.extend(batch)
        last = int(batch[-1]["fundingTime"])
        if last < cursor:
            raise RuntimeError("Funding pagination did not advance")
        cursor = last + 1
        if len(batch) < 1000:
            break
        time.sleep(0.15)
    rows = sorted({int(x["fundingTime"]): x for x in rows}.values(), key=lambda x: int(x["fundingTime"]))
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "fundingTime", "fundingRate", "markPrice"])
        for x in rows:
            w.writerow([symbol, x["fundingTime"], x["fundingRate"], x.get("markPrice", "")])
    return len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", required=True, choices=sorted(SYMBOLS))
    ap.add_argument("--year", required=True, type=int, choices=[2024, 2025, 2026])
    ap.add_argument("--tick-metadata", default="research/H002R_TICK_SIZE_METADATA.json")
    args = ap.parse_args()
    symbol, year = args.symbol, args.year
    first_day = max(START, date(year, 1, 1))
    last_day = min(END, date(year + 1, 1, 1))
    target = OUT / symbol / str(year)
    target.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = "H002R-Acquisition/1.0"
    tick_metadata = load_tick_metadata(Path(args.tick_metadata))
    manifest = {"symbol": symbol, "year": year, "tick_metadata_sha256": hashlib.sha256(Path(args.tick_metadata).read_bytes()).hexdigest(), "days": [], "profile_blocked_days": [], "status": "RUNNING"}

    m15_path = target / "m15_flow.csv.gz"
    profile_path = target / "daily_profile.csv.gz"
    with gzip.open(m15_path, "wt", newline="", encoding="utf-8") as m15f, gzip.open(profile_path, "wt", newline="", encoding="utf-8") as prof:
        mw, pw = csv.writer(m15f), csv.writer(prof)
        mw.writerow(["open_time", "volume", "taker_buy_volume", "bar_delta", "trade_count"])
        pw.writerow(["session_date", "price_bin", "price", "base_quantity"])
        with tempfile.TemporaryDirectory(prefix="h002r_") as td:
            tmp = Path(td)
            day = first_day
            while day < last_day:
                ds = day.isoformat()
                trade_name = f"{symbol}-aggTrades-{ds}.zip"
                kline_name = f"{symbol}-15m-{ds}.zip"
                trade_url = f"{BASE}/data/futures/um/daily/aggTrades/{symbol}/{trade_name}"
                kline_url = f"{BASE}/data/futures/um/daily/klines/{symbol}/15m/{kline_name}"
                trade_zip, kline_zip = tmp / trade_name, tmp / kline_name
                trade_meta = download_verified(session, trade_url, trade_zip)
                kline_meta = download_verified(session, kline_url, kline_zip)

                bars = defaultdict(lambda: [Decimal(0), Decimal(0), Decimal(0), 0])
                profile = defaultdict(Decimal)
                tick = tick_for_day(tick_metadata, symbol, day)
                profile_valid = tick is not None
                previous_id, previous_ts = None, None
                trade_rows = 0
                for row in rows_from_zip(trade_zip):
                    if len(row) < 7:
                        raise RuntimeError(f"Malformed aggTrade row {symbol} {ds}: {row}")
                    agg_id, price_s, qty_s, _, _, ts_s, maker_s = row[:7]
                    agg_id, ts = int(agg_id), int(ts_s)
                    price, qty = Decimal(price_s), Decimal(qty_s)
                    if price <= 0 or qty <= 0:
                        raise RuntimeError(f"Non-positive price/qty {symbol} {ds}")
                    if previous_id is not None and agg_id <= previous_id:
                        raise RuntimeError(f"Non-increasing aggTrade ID {symbol} {ds}")
                    if previous_ts is not None and ts < previous_ts:
                        raise RuntimeError(f"Non-monotonic aggTrade timestamp {symbol} {ds}")
                    previous_id, previous_ts = agg_id, ts
                    maker = to_bool(maker_s)
                    open_ms = (ts // INTERVAL_MS) * INTERVAL_MS
                    b = bars[open_ms]
                    b[0] += qty
                    if not maker:
                        b[1] += qty
                        b[2] += qty
                    else:
                        b[2] -= qty
                    b[3] += 1
                    if profile_valid:
                        bin_id = int((price / tick).to_integral_value())
                        profile[bin_id] += qty
                    trade_rows += 1

                # Kline CSV: open time is col 0, base volume col 5, taker-buy base volume col 9.
                kline_totals = defaultdict(lambda: [Decimal(0), Decimal(0)])
                kline_rows = 0
                for row in rows_from_zip(kline_zip):
                    if len(row) < 11:
                        raise RuntimeError(f"Malformed kline row {symbol} {ds}: {row}")
                    ot = int(row[0])
                    if not (ot < 10**14):
                        raise RuntimeError(f"Unexpected kline timestamp {ot}")
                    kline_totals[ot][0] += Decimal(row[5])
                    kline_totals[ot][1] += Decimal(row[9])
                    kline_rows += 1

                if not bars or not kline_totals:
                    raise RuntimeError(f"Empty daily data {symbol} {ds}")
                extra = sorted(set(bars) - set(kline_totals))[:3]
                if extra:
                    raise RuntimeError(f"aggTrades timestamps absent from official klines {symbol} {ds}; extra={extra}")
                max_rel = Decimal(0)
                for ot, (kv, kb) in kline_totals.items():
                    # Binance kline archives can include zero-trade intervals;
                    # those bars legitimately have no corresponding aggTrade row.
                    av, ab, delta, count = bars.get(ot, [Decimal(0), Decimal(0), Decimal(0), 0])
                    for label, actual, expected in [("volume", av, kv), ("taker_buy", ab, kb)]:
                        diff = abs(actual - expected)
                        rel = diff / max(abs(expected), Decimal("1e-30"))
                        max_rel = max(max_rel, rel)
                        if diff > max(Decimal("1e-8"), abs(expected) * Decimal("1e-8")):
                            raise RuntimeError(f"{label} reconciliation failed {symbol} {ds} {ot}: agg={actual} kline={expected} diff={diff}")
                    mw.writerow([ot, str(av), str(ab), str(delta), count])
                if profile_valid:
                    for bin_id, qty in sorted(profile.items()):
                        pw.writerow([ds, bin_id, str(Decimal(bin_id) * tick), str(qty)])
                else:
                    manifest["profile_blocked_days"].append(ds)

                manifest["days"].append({
                    "date": ds, "aggtrade_rows": trade_rows, "kline_rows": kline_rows,
                    "m15_bars": len(bars), "profile_bins": len(profile) if profile_valid else 0,
                    "profile_status": "PASS" if profile_valid else "BLOCKED_INTRADAY_TICK_CHANGE",
                    "tick_size": str(tick) if profile_valid else None,
                    "max_relative_reconciliation_error": str(max_rel),
                    "aggtrades": trade_meta, "klines": kline_meta, "status": "PASS"
                })
                trade_zip.unlink(missing_ok=True)
                kline_zip.unlink(missing_ok=True)
                print(f"{symbol} {ds}: PASS trades={trade_rows} m15={len(bars)} bins={len(profile)}", flush=True)
                day += timedelta(days=1)

    funding_count = funding_for_year(session, symbol, year, target / "funding.csv")
    manifest["funding_rows"] = funding_count
    manifest["status"] = "PASS_WITH_PROFILE_GAPS" if manifest["profile_blocked_days"] else "PASS"
    manifest["outputs"] = {
        "m15_flow": {"path": str(m15_path), "sha256": sha256_file(m15_path), "bytes": m15_path.stat().st_size},
        "daily_profile": {"path": str(profile_path), "sha256": sha256_file(profile_path), "bytes": profile_path.stat().st_size},
        "funding": {"path": str(target / "funding.csv"), "sha256": sha256_file(target / "funding.csv")}
    }
    manifest_path = target / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"PARTITION COMPLETE {symbol} {year}; funding_rows={funding_count}", flush=True)


if __name__ == "__main__":
    main()
