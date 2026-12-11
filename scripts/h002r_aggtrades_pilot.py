"""One-symbol/one-month H-002R v2 aggTrades + M15 reconciliation pilot.

This is acquisition/integrity work only; it does not generate signals or run a backtest.
Example: python scripts/h002r_aggtrades_pilot.py --symbol SOLUSDT --month 2024-01
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import tempfile
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import requests

from h002r_value_area import build_value_area

BASE = "https://data.binance.vision/data/futures/um"
OUT = Path("research_runs/H002R/aggtrades_pilot")
DAY_MS = 86_400_000
BAR_MS = 900_000
TIMEOUT = 120


def utc_day_ms(day: str) -> int:
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def download_verified(session: requests.Session, url: str, path: Path) -> dict:
    check = session.get(url + ".CHECKSUM", timeout=45)
    check.raise_for_status()
    fields = check.text.strip().split()
    if len(fields) < 2 or len(fields[0]) != 64:
        raise RuntimeError(f"Malformed checksum sidecar: {url}.CHECKSUM")
    expected = fields[0].lower()
    digest = hashlib.sha256()
    with session.get(url, timeout=TIMEOUT, stream=True) as response:
        response.raise_for_status()
        with path.open("wb") as out:
            for chunk in response.iter_content(1024 * 1024):
                if chunk:
                    digest.update(chunk)
                    out.write(chunk)
    actual = digest.hexdigest()
    if actual != expected:
        path.unlink(missing_ok=True)
        raise RuntimeError(f"SHA256 mismatch {url}: expected={expected}, actual={actual}")
    return {"url": url, "sha256": actual, "bytes": path.stat().st_size}


def csv_rows_from_zip(path: Path):
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        if len(names) != 1:
            raise RuntimeError(f"{path.name}: expected one CSV member, got {names}")
        with zf.open(names[0]) as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
            first = next(reader, None)
            if first is None:
                return
            if first[0].strip().lower() in {"agg_trade_id", "open_time"}:
                yield from reader
            else:
                yield first
                yield from reader


def load_klines(session, symbol: str, month: str, tmp: Path):
    # January monthly archive plus the immediately preceding UTC day for warm-up.
    monthly_name = f"{symbol}-15m-{month}.zip"
    monthly_url = f"{BASE}/monthly/klines/{symbol}/15m/{monthly_name}"
    monthly_path = tmp / monthly_name
    monthly_meta = download_verified(session, monthly_url, monthly_path)
    rows = {}
    for row in csv_rows_from_zip(monthly_path):
        if len(row) < 12:
            raise RuntimeError(f"Malformed kline row: {row}")
        ts = int(row[0])
        if ts % BAR_MS:
            raise RuntimeError(f"Unaligned kline open time: {ts}")
        if ts in rows:
            raise RuntimeError(f"Duplicate kline timestamp: {ts}")
        rows[ts] = {
            "open": Decimal(row[1]), "high": Decimal(row[2]),
            "low": Decimal(row[3]), "close": Decimal(row[4]),
            "volume": Decimal(row[5]), "close_time": int(row[6]),
            "taker_buy_base": Decimal(row[9]),
        }
    prior_day = month + "-01"
    prior_ms = utc_day_ms(prior_day) - DAY_MS
    prior_date = datetime.fromtimestamp(prior_ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    daily_name = f"{symbol}-15m-{prior_date}.zip"
    daily_url = f"{BASE}/daily/klines/{symbol}/15m/{daily_name}"
    daily_path = tmp / daily_name
    daily_meta = download_verified(session, daily_url, daily_path)
    for row in csv_rows_from_zip(daily_path):
        if len(row) < 12:
            raise RuntimeError(f"Malformed warm-up kline row: {row}")
        ts = int(row[0])
        if ts % BAR_MS or ts in rows:
            raise RuntimeError(f"Duplicate/unaligned warm-up kline timestamp: {ts}")
        rows[ts] = {
            "open": Decimal(row[1]), "high": Decimal(row[2]),
            "low": Decimal(row[3]), "close": Decimal(row[4]),
            "volume": Decimal(row[5]), "close_time": int(row[6]),
            "taker_buy_base": Decimal(row[9]),
        }
    ordered = sorted(rows)
    if not ordered:
        raise RuntimeError("No official M15 klines acquired")
    for a, b in zip(ordered, ordered[1:]):
        if b - a != BAR_MS:
            raise RuntimeError(f"M15 kline gap: {a} -> {b}")
    return rows, [monthly_meta, daily_meta]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", required=True, choices=["XRPUSDT", "DOGEUSDT", "SOLUSDT", "LINKUSDT", "BNBUSDT"])
    ap.add_argument("--month", required=True, choices=["2024-01"])
    args = ap.parse_args()
    year, month_num = map(int, args.month.split("-"))
    month_start = utc_day_ms(args.month + "-01")
    next_month = utc_day_ms("2024-02-01")
    prior_day_start = month_start - DAY_MS
    day_starts = list(range(prior_day_start, next_month, DAY_MS))
    session = requests.Session()
    session.headers["User-Agent"] = "H002R-v2-aggTrades-pilot/1.0"

    with tempfile.TemporaryDirectory(prefix="h002r_aggtrades_") as td:
        tmp = Path(td)
        klines, kline_archives = load_klines(session, args.symbol, args.month, tmp)
        flow = defaultdict(lambda: {"volume": Decimal(0), "taker_buy": Decimal(0), "delta": Decimal(0), "count": 0})
        profiles = defaultdict(lambda: defaultdict(Decimal))
        trade_archives = []
        previous_id = None
        previous_ts = None
        total_trades = 0

        for day_start in day_starts:
            day = datetime.fromtimestamp(day_start / 1000, timezone.utc).strftime("%Y-%m-%d")
            name = f"{args.symbol}-aggTrades-{day}.zip"
            url = f"{BASE}/daily/aggTrades/{args.symbol}/{name}"
            path = tmp / name
            meta = download_verified(session, url, path)
            day_count = 0
            for row in csv_rows_from_zip(path):
                if len(row) != 7:
                    raise RuntimeError(f"Unexpected aggTrades schema {name}: {row}")
                trade_id = int(row[0])
                price = Decimal(row[1])
                qty = Decimal(row[2])
                ts = int(row[5])
                maker = row[6].strip().lower()
                if price <= 0 or qty <= 0 or maker not in {"true", "false"}:
                    raise RuntimeError(f"Invalid aggTrade row: {row}")
                if not day_start <= ts < day_start + DAY_MS:
                    raise RuntimeError(f"Trade timestamp outside archive day: {row}")
                if previous_id is not None and trade_id <= previous_id:
                    raise RuntimeError(f"aggTrade ID not strictly increasing: {previous_id} -> {trade_id}")
                if previous_ts is not None and ts < previous_ts:
                    raise RuntimeError(f"aggTrade timestamp regressed: {previous_ts} -> {ts}")
                previous_id, previous_ts = trade_id, ts
                bar_ts = (ts // BAR_MS) * BAR_MS
                is_buyer_maker = maker == "true"
                signed = -qty if is_buyer_maker else qty
                flow[bar_ts]["volume"] += qty
                flow[bar_ts]["taker_buy"] += Decimal(0) if is_buyer_maker else qty
                flow[bar_ts]["delta"] += signed
                flow[bar_ts]["count"] += 1
                profiles[day_start][price] += qty
                day_count += 1
                total_trades += 1
            if day_count == 0:
                raise RuntimeError(f"Empty aggTrades archive: {day}")
            trade_archives.append({**meta, "day": day, "rows": day_count})

        # Reconcile every M15 bar covered by the acquired trade window.
        tolerance_abs = Decimal("0.00000001")
        tolerance_rel = Decimal("0.00000001")
        reconciled = 0
        mismatches = []
        for ts, k in sorted(klines.items()):
            if ts < prior_day_start or ts >= next_month:
                continue
            f = flow.get(ts, {"volume": Decimal(0), "taker_buy": Decimal(0), "delta": Decimal(0), "count": 0})
            for field, actual in (("base_volume", f["volume"]), ("taker_buy_base", f["taker_buy"])):
                expected = k["volume"] if field == "base_volume" else k["taker_buy_base"]
                diff = abs(actual - expected)
                tol = max(tolerance_abs, abs(expected) * tolerance_rel)
                if diff > tol:
                    mismatches.append({"open_time": ts, "field": field, "aggTrades": str(actual),
                                       "official_kline": str(expected), "abs_diff": str(diff), "tolerance": str(tol)})
            reconciled += 1
        if mismatches:
            # Diagnostic only: determine whether discrepancies are isolated to
            # bar boundaries or persist after aggregating adjacent M15 bars.
            diagnostics = []
            bad_ts = sorted({int(x["open_time"]) for x in mismatches})
            for ts in bad_ts[:20]:
                detail = {"open_time": ts, "bars": []}
                for bts in (ts - BAR_MS, ts, ts + BAR_MS):
                    kk = klines.get(bts)
                    ff = flow.get(bts, {"volume": Decimal(0), "taker_buy": Decimal(0), "delta": Decimal(0), "count": 0})
                    if kk:
                        detail["bars"].append({
                            "open_time": bts,
                            "kline_volume": str(kk["volume"]),
                            "agg_volume": str(ff["volume"]),
                            "kline_taker_buy": str(kk["taker_buy_base"]),
                            "agg_taker_buy": str(ff["taker_buy"]),
                            "trade_count": ff["count"],
                        })
                # Pair/hour sums help distinguish boundary allocation from missing data.
                pair = [ts, ts + BAR_MS]
                detail["pair_sum"] = {
                    "kline_volume": str(sum((klines[x]["volume"] for x in pair if x in klines), Decimal(0))),
                    "agg_volume": str(sum((flow.get(x, {}).get("volume", Decimal(0)) for x in pair), Decimal(0))),
                }
                diagnostics.append(detail)
            raise RuntimeError("M15 aggTrades/kline reconciliation failed; boundary diagnostics=" +
                               json.dumps(diagnostics) + "; mismatches=" + json.dumps(mismatches[:30]))

        # Exact-observed-price daily profiles; the 2023-12-31 profile warms up Jan 1.
        profile_rows = []
        profile_by_day = {}
        for day_start in sorted(profiles):
            day = datetime.fromtimestamp(day_start / 1000, timezone.utc).strftime("%Y-%m-%d")
            entries = [(p, q) for p, q in sorted(profiles[day_start].items())]
            va = build_value_area([(str(p), str(q)) for p, q in entries], "0.70")
            profile_by_day[day_start] = va
            for idx, (price, qty) in enumerate(entries):
                profile_rows.append([day, idx, str(price), str(qty)])
        profile_path = OUT / args.symbol / args.month / "daily_price_profiles.csv"
        bar_path = OUT / args.symbol / args.month / "m15_flow_bars.csv"
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        with profile_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["utc_day", "price_level_index", "price", "base_quantity"])
            w.writerows(profile_rows)

        with bar_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["open_time", "open", "high", "low", "close", "kline_base_volume",
                        "aggtrade_base_volume", "kline_taker_buy_base", "aggtrade_taker_buy_base",
                        "bar_delta", "aggtrade_count", "prior_day_poc", "prior_day_val", "prior_day_vah"])
            for ts, k in sorted(klines.items()):
                if ts < month_start or ts >= next_month:
                    continue
                prior = profile_by_day.get((ts // DAY_MS) * DAY_MS - DAY_MS)
                w.writerow([ts, str(k["open"]), str(k["high"]), str(k["low"]), str(k["close"]),
                            str(k["volume"]), str(flow[ts]["volume"]), str(k["taker_buy_base"]),
                            str(flow[ts]["taker_buy"]), str(flow[ts]["delta"]), flow[ts]["count"],
                            str(prior["poc"]) if prior else "",
                            str(prior["val"]) if prior else "",
                            str(prior["vah"]) if prior else ""])

        manifest = {
            "protocol": "H002R_RECONSTRUCTED_V2",
            "pilot": True, "symbol": args.symbol, "month": args.month,
            "warmup_profile_day": "2023-12-31",
            "aggTrades_archive_count": len(trade_archives),
            "aggTrades_rows": total_trades,
            "aggTrades_archives": trade_archives,
            "kline_archives": kline_archives,
            "m15_bars_reconciled": reconciled,
            "m15_reconciliation": "PASS",
            "reconciliation_tolerance": "max(1e-8 base units, 1e-8 * official kline quantity)",
            "profile_method": "exact_observed_decimal_prices; 70pct contiguous expansion",
            "profile_days": len(profile_by_day),
            "profile_rows": len(profile_rows),
            "m15_output_rows": sum(1 for ts in klines if month_start <= ts < next_month),
            "total_aggtrade_base_quantity": str(sum((v["volume"] for v in flow.values()), Decimal(0))),
            "total_aggtrade_taker_buy_base_quantity": str(sum((v["taker_buy"] for v in flow.values()), Decimal(0))),
            "status": "PASS_AGGTRADES_M15_AND_DAILY_PROFILE_PILOT",
        }
        manifest_path = profile_path.parent / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
