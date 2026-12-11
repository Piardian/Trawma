"""One-day USD-M raw trades vs aggTrades vs official M15 kline diagnostic."""
from __future__ import annotations
import argparse, csv, hashlib, io, json, tempfile, zipfile
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import requests

BASE="https://data.binance.vision/data/futures/um"
BAR=900_000

def verify_get(s, url, path):
    c=s.get(url+".CHECKSUM",timeout=45); c.raise_for_status()
    expected=c.text.split()[0].lower()
    h=hashlib.sha256()
    with s.get(url,stream=True,timeout=180) as r:
        r.raise_for_status()
        with path.open("wb") as f:
            for chunk in r.iter_content(1024*1024):
                if chunk: h.update(chunk); f.write(chunk)
    actual=h.hexdigest()
    if actual!=expected: raise RuntimeError(f"SHA256 mismatch {url}")
    return {"url":url,"sha256":actual,"bytes":path.stat().st_size}

def rows(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=1: raise RuntimeError(f"unexpected zip members: {names}")
        with z.open(names[0]) as raw:
            rd=csv.reader(io.TextIOWrapper(raw,encoding="utf-8-sig",newline=""))
            first=next(rd,None)
            if first is None: return
            if first[0].strip().lower() in {"agg_trade_id","trade_id","open_time","id"}: yield from rd
            else: yield first; yield from rd

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--symbol",default="SOLUSDT")
    p.add_argument("--day",default="2024-01-01")
    a=p.parse_args()
    start=int(datetime.strptime(a.day,"%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()*1000)
    end=start+86_400_000
    s=requests.Session(); s.headers["User-Agent"]="H002R-raw-trades-diagnostic/1.0"
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        urls={
          "agg":f"{BASE}/daily/aggTrades/{a.symbol}/{a.symbol}-aggTrades-{a.day}.zip",
          "trades":f"{BASE}/daily/trades/{a.symbol}/{a.symbol}-trades-{a.day}.zip",
          "klines":f"{BASE}/daily/klines/{a.symbol}/15m/{a.symbol}-15m-{a.day}.zip",
        }
        sums={}; meta={}
        for key,url in urls.items():
            f=d/f"{key}.zip"; meta[key]=verify_get(s,url,f); sums[key]=f
        agg=defaultdict(lambda:[Decimal(0),Decimal(0),0])
        raw=defaultdict(lambda:[Decimal(0),Decimal(0),0])
        for r in rows(sums["agg"]):
            if len(r)!=7: raise RuntimeError(f"agg schema {len(r)} {r[:8]}")
            ts=int(r[5]); q=Decimal(r[2]); maker=r[6].lower()=="true"
            b=ts//BAR*BAR; agg[b][0]+=q; agg[b][1]+=Decimal(0) if maker else q; agg[b][2]+=1
        raw_total=0
        for r in rows(sums["trades"]):
            if len(r)!=6: raise RuntimeError(f"trade schema {len(r)} {r[:8]}")
            ts=int(r[4]); q=Decimal(r[2]); maker=r[5].lower()=="true"
            if not start<=ts<end: raise RuntimeError(f"raw trade outside day: {r}")
            b=ts//BAR*BAR; raw[b][0]+=q; raw[b][1]+=Decimal(0) if maker else q; raw[b][2]+=1; raw_total+=1
        kl={}
        for r in rows(sums["klines"]):
            if len(r)<12: raise RuntimeError(f"kline schema: {r}")
            ts=int(r[0]); kl[ts]=(Decimal(r[5]),Decimal(r[9]))
        report=[]
        for ts,(v,tb) in sorted(kl.items()):
            av,at,_=agg.get(ts,(Decimal(0),Decimal(0),0))
            rv,rt,_=raw.get(ts,(Decimal(0),Decimal(0),0))
            if (av!=v or at!=tb or rv!=v or rt!=tb):
                report.append({"open_time":ts,"kline_volume":str(v),"agg_volume":str(av),
                  "raw_volume":str(rv),"kline_taker_buy":str(tb),"agg_taker_buy":str(at),
                  "raw_taker_buy":str(rt),"agg_rows":agg.get(ts,[0,0,0])[2],
                  "raw_rows":raw.get(ts,[0,0,0])[2]})
        out={
          "symbol":a.symbol,"day":a.day,"archive_meta":meta,
          "aggtrade_rows":sum(x[2] for x in agg.values()),"raw_trade_rows":raw_total,
          "kline_bars":len(kl),
          "agg_total_qty":str(sum((x[0] for x in agg.values()),Decimal(0))),
          "raw_total_qty":str(sum((x[0] for x in raw.values()),Decimal(0))),
          "kline_total_qty":str(sum((x[0] for x in kl.values()),Decimal(0))),
          "agg_total_taker_buy":str(sum((x[1] for x in agg.values()),Decimal(0))),
          "raw_total_taker_buy":str(sum((x[1] for x in raw.values()),Decimal(0))),
          "kline_total_taker_buy":str(sum((x[1] for x in kl.values()),Decimal(0))),
          "mismatch_bar_count":len(report),"mismatch_examples":report[:30],
          "interpretation":"RAW_TRADES_MATCH" if not any(x["raw_volume"]!=x["kline_volume"] or x["raw_taker_buy"]!=x["kline_taker_buy"] for x in report) else "RAW_TRADES_ALSO_DIFFER",
        }
        print(json.dumps(out,indent=2))
if __name__=="__main__": main()
