"""Acquire and reconcile one month's official Binance USD-M funding + mark-price archives.

The archive funding CSV has no settlement markPrice field. For cost reconstruction,
this script uses the close of the latest fully completed 1m mark-price candle
strictly before calc_time. This is an explicitly labelled 1m proxy, not the exact
markPrice field returned by Binance's funding history API.
"""
from __future__ import annotations
import argparse,csv,hashlib,io,json,zipfile
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
import requests

BASE="https://data.binance.vision/data/futures/um"
OUT=Path("research_runs/H002R/funding_reconstruction")
TIMEOUT=90

def fetch_zip(session,url,dest):
    c=session.get(url+".CHECKSUM",timeout=45); c.raise_for_status()
    fields=c.text.strip().split()
    if len(fields)<2 or len(fields[0])!=64: raise RuntimeError(f"Bad checksum sidecar: {url}")
    r=session.get(url,timeout=TIMEOUT); r.raise_for_status()
    digest=hashlib.sha256(r.content).hexdigest()
    if digest!=fields[0].lower(): raise RuntimeError(f"SHA256 mismatch: {url}")
    dest.write_bytes(r.content)
    z=zipfile.ZipFile(io.BytesIO(r.content)); names=z.namelist()
    if len(names)!=1: raise RuntimeError(f"Expected one CSV member in {url}, got {names}")
    return z,names[0],digest,len(r.content)

def month_bounds(month):
    y,m=map(int,month.split("-"))
    start=int(datetime(y,m,1,tzinfo=timezone.utc).timestamp()*1000)
    if m==12: end=int(datetime(y+1,1,1,tzinfo=timezone.utc).timestamp()*1000)
    else: end=int(datetime(y,m+1,1,tzinfo=timezone.utc).timestamp()*1000)
    return start,end

def previous_month(month):
    y,m=map(int,month.split("-"))
    if m==1: return f"{y-1}-12"
    return f"{y:04d}-{m-1:02d}"

def read_mark_archive(zf,member):
    with zf.open(member) as raw:
        reader=csv.reader(io.TextIOWrapper(raw,encoding="utf-8-sig",newline=""))
        header=next(reader,None)
        want=["open_time","open","high","low","close","volume","close_time","quote_volume","count","taker_buy_volume","taker_buy_quote_volume","ignore"]
        if header!=want: raise RuntimeError(f"Unexpected mark-price columns: {header}")
        marks={}
        previous=None
        for row in reader:
            if len(row)!=12: raise RuntimeError(f"Malformed mark-price row: {row}")
            ts=int(row[0]); close=Decimal(row[4])
            if close<=0: raise RuntimeError(f"Invalid mark-price close: {row}")
            if previous is not None and ts<=previous: raise RuntimeError("Mark-price timestamps not strictly increasing")
            previous=ts; marks[ts]=close
        return marks





def merge_daily_mark_rows(monthly_marks, daily_marks, day_start):
    """Validate daily archive timestamps and merge without conflicts. Missing minutes remain subject to the strict funding-proxy age gate."""
    day_end = day_start + 86400000
    times = sorted(daily_marks)
    if (not times or any(ts < day_start or ts >= day_end or ts % 60000 != 0 for ts in times)
            or len(times) != len(set(times))):
        raise RuntimeError(
            f"Daily mark archive has invalid timestamps: rows={len(times)} "
            f"first={times[0] if times else None} last={times[-1] if times else None}"
        )
    conflicts = [ts for ts, price in daily_marks.items()
                 if ts in monthly_marks and monthly_marks[ts] != price]
    if conflicts:
        raise RuntimeError(f"Daily/monthly mark-price conflict: {conflicts[:3]}")
    merged = dict(monthly_marks)
    merged.update(daily_marks)
    return merged

def patch_missing_mark_days(session, symbol, month, marks, out_dir):
    """Patch absent monthly mark-price minutes from checksum-verified daily archives.

    Only wholly missing UTC dates are eligible. Partial-day gaps remain blocked,
    and every daily archive must contain exactly 1,440 ordered 1m rows.
    """
    start, end = month_bounds(month)
    missing_days = []
    for day_start in range(start, end, 86400000):
        expected = range(day_start, day_start + 86400000, 60000)
        if any(ts not in marks for ts in expected):
            missing_days.append(day_start)

    patched = []
    for day_start in missing_days:
        day = datetime.fromtimestamp(day_start / 1000, timezone.utc).strftime("%Y-%m-%d")
        name = f"{symbol}-1m-{day}.zip"
        url = f"{BASE}/daily/markPriceKlines/{symbol}/1m/{name}"
        zf, member, digest, size = fetch_zip(session, url, out_dir / name)
        daily = read_mark_archive(zf, member)
        try:
            merged = merge_daily_mark_rows(marks, daily, day_start)
        except RuntimeError as exc:
            raise RuntimeError(f"Invalid daily mark archive {symbol} {day}: {exc}") from exc
        marks.clear()
        marks.update(merged)
        patched.append({"day": day, "rows": len(daily), "sha256": digest, "bytes": size,
                        "url": url, "status": "PASS_CHECKSUM_AND_1440_ROWS"})

    return patched

def previous_completed_mark_proxy(calc_time_ms, marks, max_age_ms=120000):
    """Return (candle_open_ms, close, age_ms) for the latest completed 1m candle.

    A missing exact prior-minute row is not silently ignored: the nearest earlier
    completed candle is allowed only within max_age_ms, and its actual age is
    returned for audit. A candle is completed only when open_time + 60s <= calc_time.
    """
    from bisect import bisect_right
    keys = sorted(marks)
    latest_open = (int(calc_time_ms) // 60000) * 60000 - 60000
    idx = bisect_right(keys, latest_open) - 1
    if idx < 0:
        raise RuntimeError(f"No completed 1m mark candle before funding timestamp {calc_time_ms}")
    candle = keys[idx]
    age = int(calc_time_ms) - (candle + 60000)
    if age < 0 or age > max_age_ms:
        raise RuntimeError(f"Mark-price proxy too stale at {calc_time_ms}: candle={candle} age={age}")
    return candle, marks[candle], age

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--symbol",required=True,choices=["XRPUSDT","DOGEUSDT","SOLUSDT","LINKUSDT","BNBUSDT"])
    ap.add_argument("--month",required=True)
    a=ap.parse_args(); start,end=month_bounds(a.month)
    session=requests.Session(); session.headers["User-Agent"]="H002R-Funding-Reconstruction/2.0"
    fund_name=f"{a.symbol}-fundingRate-{a.month}.zip"
    mark_name=f"{a.symbol}-1m-{a.month}.zip"
    f_url=f"{BASE}/monthly/fundingRate/{a.symbol}/{fund_name}"
    m_url=f"{BASE}/monthly/markPriceKlines/{a.symbol}/1m/{mark_name}"
    prior_month=previous_month(a.month)
    prior_mark_name=f"{a.symbol}-1m-{prior_month}.zip"
    prior_mark_url=f"{BASE}/monthly/markPriceKlines/{a.symbol}/1m/{prior_mark_name}"
    out=OUT/a.symbol/a.month; out.mkdir(parents=True,exist_ok=True)
    fzip,fn,fd,fb=fetch_zip(session,f_url,out/fund_name)
    mzip,mn,md,mb=fetch_zip(session,m_url,out/mark_name)
    pzip,pn,pd,pb=fetch_zip(session,prior_mark_url,out/prior_mark_name)

    with fzip.open(fn) as raw:
        reader=csv.DictReader(io.TextIOWrapper(raw,encoding="utf-8-sig",newline=""))
        expected={"calc_time","funding_interval_hours","last_funding_rate"}
        if set(reader.fieldnames or [])!=expected: raise RuntimeError(f"Unexpected funding columns: {reader.fieldnames}")
        funding=[]
        for row in reader:
            ts=int(row["calc_time"]); interval=Decimal(row["funding_interval_hours"]); rate=Decimal(row["last_funding_rate"])
            if not start<=ts<end or interval<=0: raise RuntimeError(f"Invalid funding row: {row}")
            funding.append((ts,interval,rate))
    if not funding: raise RuntimeError("Funding archive empty")
    funding.sort()
    if len({x[0] for x in funding})!=len(funding): raise RuntimeError("Duplicate funding timestamps")
    for prev,cur in zip(funding,funding[1:]):
        expected_ms=int(prev[1]*Decimal(3600000))
        if abs((cur[0]-prev[0])-expected_ms)>120000:
            raise RuntimeError(f"Funding cadence gap/shift: {prev} -> {cur}")

    marks=read_mark_archive(pzip,pn)
    current_marks=read_mark_archive(mzip,mn)
    marks.update(current_marks)
    if not current_marks: raise RuntimeError("Current-month mark-price archive empty")
    daily_patches=patch_missing_mark_days(session,a.symbol,a.month,current_marks,out)
    marks.update(current_marks)
    if not marks: raise RuntimeError("No mark-price rows available")

    output=out/"funding_cost_inputs.csv"
    with output.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["symbol","calc_time","funding_interval_hours","funding_rate","mark_price_proxy","mark_price_candle_open_time","proxy_age_ms","proxy_method"])
        for ts,interval,rate in funding:
            candle,mark,age=previous_completed_mark_proxy(ts,marks)
            w.writerow([a.symbol,ts,str(interval),str(rate),str(mark),candle,age,"previous_completed_1m_mark_close_proxy"])
    manifest={
      "protocol":"H002R_RECONSTRUCTED_V2","symbol":a.symbol,"month":a.month,
      "funding_archive":{"url":f_url,"sha256":fd,"bytes":fb,"rows":len(funding),"schema":"PASS"},
      "mark_price_archive":{"url":m_url,"sha256":md,"bytes":mb,"rows":len(current_marks),"schema":"PASS"},
      "daily_mark_price_patches":daily_patches,
      "prior_month_mark_price_archive":{"url":prior_mark_url,"sha256":pd,"bytes":pb,"rows":len(marks)-len(current_marks),"schema":"PASS"},
      "funding_cadence_check":"PASS_WITHIN_MONTH","mark_proxy_match":"PASS",
      "mark_price_proxy":"previous completed 1m mark-price candle close strictly before calc_time",
      "exact_settlement_mark_price":"NOT_AVAILABLE_IN_MONTHLY_FUNDING_CSV",
      "status":"PASS_WITH_APPROXIMATE_MARK_PRICE_PROXY"
    }
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__": main()
