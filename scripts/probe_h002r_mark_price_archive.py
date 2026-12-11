"""Probe official Binance USD-M 1m mark-price kline archive for funding settlement marks."""
from __future__ import annotations
import argparse,csv,hashlib,io,json,zipfile
from pathlib import Path
import requests

BASE="https://data.binance.vision/data/futures/um/monthly/markPriceKlines"

def main():
 p=argparse.ArgumentParser(); p.add_argument("--symbol",default="SOLUSDT"); p.add_argument("--month",default="2026-11"); a=p.parse_args()
 name=f"{a.symbol}-1m-{a.month}.zip"; url=f"{BASE}/{a.symbol}/1m/{name}"
 s=requests.Session(); s.headers["User-Agent"]="H002R-Mark-Price-Probe/2.0"
 cr=s.get(url+".CHECKSUM",timeout=45)
 if cr.status_code!=200: raise RuntimeError(f"Checksum HTTP {cr.status_code}: {url}.CHECKSUM")
 fields=cr.text.strip().split()
 if len(fields)<2 or len(fields[0])!=64: raise RuntimeError(f"Malformed checksum: {cr.text[:200]}")
 zr=s.get(url,timeout=90)
 if zr.status_code!=200: raise RuntimeError(f"Archive HTTP {zr.status_code}: {url}")
 digest=hashlib.sha256(zr.content).hexdigest()
 if digest!=fields[0].lower(): raise RuntimeError("SHA256 mismatch")
 z=zipfile.ZipFile(io.BytesIO(zr.content)); names=z.namelist()
 if len(names)!=1: raise RuntimeError(f"Unexpected archive members: {names}")
 with z.open(names[0]) as raw:
  reader=csv.reader(io.TextIOWrapper(raw,encoding="utf-8-sig",newline=""))
  header=next(reader,None)
  if header != ["open_time","open","high","low","close","volume","close_time","quote_volume","count","taker_buy_volume","taker_buy_quote_volume","ignore"]:
   raise RuntimeError(f"Unexpected mark-price kline header: {header}")
  rows=[row for _,row in zip(range(3),reader)]
  if not rows or any(len(row)<12 or not row[0].isdigit() for row in rows):
   raise RuntimeError(f"Unexpected mark-price kline sample rows: {rows}")
 out={"probe":"H002R_V2_MARK_PRICE_ARCHIVE","symbol":a.symbol,"month":a.month,"url":url,"http_status":zr.status_code,"checksum_status":"PASS","sha256":digest,"bytes":len(zr.content),"csv_member":names[0],"header":header,"sample_rows":rows,"schema":"PASS","mark_price_mapping":"NOT_YET_FROZEN"}
 Path("mark_price_archive_probe_result.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
 print(json.dumps(out,indent=2))
if __name__=="__main__": main()
