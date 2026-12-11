"""Acquire and reconcile one H-002R v2 symbol/year partition from Binance USD-M public data.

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

from scripts.acquire_h002r_funding_archive import fetch_zip, read_mark_archive, previous_month, previous_completed_mark_proxy, patch_missing_mark_days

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


def funding_for_year(session: requests.Session, symbol: str, year: int, out_path: Path):
    """Build annual funding inputs from official monthly archives.

    markPriceProxy is deliberately not named markPrice: it is the close of
    the previous completed 1m mark-price candle, not Binance's exact settlement
    markPrice field. Missing archive months or missing mappings block the partition.
    """
    start_dt = max(datetime(year, 1, 1, tzinfo=timezone.utc), datetime(2024, 1, 1, tzinfo=timezone.utc))
    end_dt = min(datetime(year + 1, 1, 1, tzinfo=timezone.utc), datetime(2026, 12, 1, tzinfo=timezone.utc))
    months=[]
    cursor=datetime(start_dt.year,start_dt.month,1,tzinfo=timezone.utc)
    while cursor<end_dt:
        months.append(cursor.strftime("%Y-%m"))
        if cursor.month==12: cursor=datetime(cursor.year+1,1,1,tzinfo=timezone.utc)
        else: cursor=datetime(cursor.year,cursor.month+1,1,tzinfo=timezone.utc)

    all_rows=[]
    archive_manifests=[]
    with tempfile.TemporaryDirectory(prefix="h002r_funding_") as td:
        tmp=Path(td)
        for month in months:
            fund_name=f"{symbol}-fundingRate-{month}.zip"
            mark_name=f"{symbol}-1m-{month}.zip"
            prior_month=previous_month(month)
            prior_mark_name=f"{symbol}-1m-{prior_month}.zip"
            f_url=f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{symbol}/{fund_name}"
            m_url=f"https://data.binance.vision/data/futures/um/monthly/markPriceKlines/{symbol}/1m/{mark_name}"
            p_url=f"https://data.binance.vision/data/futures/um/monthly/markPriceKlines/{symbol}/1m/{prior_mark_name}"
            fzip,fn,fd,fb=fetch_zip(session,f_url,tmp/fund_name)
            mzip,mn,md,mb=fetch_zip(session,m_url,tmp/mark_name)
            pzip,pn,pd,pb=fetch_zip(session,p_url,tmp/prior_mark_name)
            with fzip.open(fn) as raw:
                reader=csv.DictReader(io.TextIOWrapper(raw,encoding="utf-8-sig",newline=""))
                expected={"calc_time","funding_interval_hours","last_funding_rate"}
                if set(reader.fieldnames or [])!=expected:
                    raise RuntimeError(f"Unexpected funding columns {symbol} {month}: {reader.fieldnames}")
                month_rows=[]
                for row in reader:
                    ts=int(row["calc_time"])
                    interval=Decimal(row["funding_interval_hours"])
                    rate=Decimal(row["last_funding_rate"])
                    if interval<=0: raise RuntimeError(f"Invalid funding interval {symbol} {month}: {row}")
                    month_rows.append((ts,interval,rate))
            if not month_rows: raise RuntimeError(f"Empty funding archive {symbol} {month}")
            month_rows.sort()
            if len({x[0] for x in month_rows})!=len(month_rows):
                raise RuntimeError(f"Duplicate funding timestamps {symbol} {month}")
            marks=read_mark_archive(pzip,pn)
            current_marks=read_mark_archive(mzip,mn)
            if not current_marks:
                raise RuntimeError(f"Empty monthly mark-price archive {symbol} {month}")
            daily_patches=patch_missing_mark_days(session,symbol,month,current_marks,tmp)
            marks.update(current_marks)
            for ts,interval,rate in month_rows:
                candle,mark,age=previous_completed_mark_proxy(ts,marks)
                all_rows.append((ts,interval,rate,mark,candle,age,month))
            archive_manifests.append({
                "month":month,"funding_rows":len(month_rows),
                "funding_sha256":fd,"funding_bytes":fb,
                "mark_sha256":md,"mark_bytes":mb,
                "prior_mark_sha256":pd,"prior_mark_bytes":pb,
                "daily_mark_price_patches":daily_patches,
                "status":"PASS_WITH_APPROXIMATE_MARK_PRICE_PROXY"
            })

    all_rows.sort(key=lambda x:x[0])
    if len({x[0] for x in all_rows})!=len(all_rows):
        raise RuntimeError(f"Duplicate annual funding timestamps {symbol} {year}")
    for prev,cur in zip(all_rows,all_rows[1:]):
        expected_ms=int(prev[1]*Decimal(3600000))
        if abs((cur[0]-prev[0])-expected_ms)>120000:
            raise RuntimeError(f"Funding cadence gap/shift {symbol} {year}: {prev[0]} -> {cur[0]} expected={expected_ms}")

    with out_path.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f)
        w.writerow(["symbol","fundingTime","fundingRate","markPriceProxy","markPriceCandleOpenTime","proxyAgeMs","fundingIntervalHours","sourceMonth","markPriceMethod"])
        for ts,interval,rate,mark,candle,age,month in all_rows:
            w.writerow([symbol,ts,str(rate),str(mark),candle,age,str(interval),month,"previous_completed_1m_mark_close_proxy"])
    return len(all_rows), archive_manifests

