"""Probe official Binance Vision monthly USD-M fundingRate archive.

Downloads one symbol/month only, verifies its official checksum, and inspects
CSV schema/coverage. It does not fetch trades or klines.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, zipfile
from pathlib import Path
import requests

BASE = "https://data.binance.vision/data/futures/um/monthly/fundingRate"

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--symbol",default="SOLUSDT")
    p.add_argument("--month",default="2026-11")
    a=p.parse_args()
    name=f"{a.symbol}-fundingRate-{a.month}.zip"
    url=f"{BASE}/{a.symbol}/{name}"
    s=requests.Session(); s.headers["User-Agent"]="H002R-Funding-Archive-Probe/2.0"
    cr=s.get(url+".CHECKSUM",timeout=45)
    if cr.status_code != 200:
        raise RuntimeError(f"Checksum sidecar HTTP {cr.status_code}: {url}.CHECKSUM")
    fields=cr.text.strip().split()
    if len(fields)<2 or len(fields[0])!=64:
        raise RuntimeError(f"Invalid checksum sidecar: {cr.text[:300]!r}")
    expected=fields[0].lower()
    zr=s.get(url,timeout=90)
    if zr.status_code != 200:
        raise RuntimeError(f"Funding archive HTTP {zr.status_code}: {url}")
    actual=hashlib.sha256(zr.content).hexdigest()
    if actual != expected:
        raise RuntimeError(f"SHA256 mismatch expected={expected} actual={actual}")
    zf=zipfile.ZipFile(io.BytesIO(zr.content))
    names=zf.namelist()
    if len(names)!=1:
        raise RuntimeError(f"Expected one CSV member, got {names}")
    with zf.open(names[0]) as raw:
        reader=csv.reader(io.TextIOWrapper(raw,encoding="utf-8-sig",newline=""))
        first=next(reader,None)
        if not first: raise RuntimeError("Empty funding CSV")
        header=first
        if header[0].strip().lower() not in {"calc_time","fundingtime","funding_time"}:
            sample=[first]
            sample.extend([row for _,row in zip(range(2),reader)])
            raise RuntimeError(f"Unrecognized CSV header/format: {sample}")
        rows=[]
        for row in reader:
            if len(row)<3: raise RuntimeError(f"Malformed funding row: {row}")
            rows.append(row)
    if not rows: raise RuntimeError("Archive has no funding rows")
    out={
      "probe":"H002R_V2_OFFICIAL_FUNDING_ARCHIVE",
      "symbol":a.symbol,"month":a.month,"url":url,
      "http_status":zr.status_code,"checksum_status":"PASS",
      "archive_sha256":actual,"archive_bytes":len(zr.content),
      "csv_member":names[0],"columns":header,"row_count":len(rows),
      "first_row":rows[0],"last_row":rows[-1],
      "archive_transport_schema":"PASS",
      "historical_completeness":"MONTH_FILE_ONLY_NOT_FULL_WINDOW"
    }
    Path("funding_archive_probe_result.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
    print(json.dumps(out,indent=2))

if __name__=="__main__": main()
