"""Locked, deterministic historical validation. Research only: no broker API.

Commands: --prepare, --funding, --cell BTCUSDT_H1, --summarize.
Original reproduction and conservative execution are separate result files.
Already-viewed historical splits are never described as virgin OOS.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
import types
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd
from scipy import stats

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
OUT=ROOT/"reports/strict_multiyear_validation_20261023"
ASOF=pd.Timestamp("2026-10-23T11:30:00Z")
CELLS=[("BTCUSDT","H1"),("SOLUSDT","H1"),("DOGEUSDT","H1"),("XRPUSDT","H1"),("XRPUSDT","M15")]
SOURCES=["pragma/backtest_engine.py","pragma/orderflow_engine.py","scripts/strict_multiyear_validation.py"]


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value,indent=2,default=str),encoding="utf-8")
    temp.replace(path)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/"protocol.json").exists():
        check();print("Existing locked study retained.");return
    data={}
    for symbol,tf in CELLS+[("BTCUSDT","M15")]:
        source=ROOT/f"data_cache/binance_{symbol}_{tf}.csv"
        df=pd.read_csv(source,parse_dates=["time"])
        df.index=pd.DatetimeIndex(pd.to_datetime(df.pop("time"),utc=True)).astype("datetime64[ns, UTC]")
        step=pd.Timedelta(hours=1) if tf=="H1" else pd.Timedelta(minutes=15)
        df=df.sort_index().loc[lambda d:d.index+step<=ASOF].tail(60000 if tf=="H1" else 240000)
        if df.index.duplicated().any() or not df.index.to_series().diff().dropna().eq(step).all():raise RuntimeError("Input gaps/duplicates")
        if not np.allclose(df.volume_delta,2*df.buy_volume-df.volume):raise RuntimeError("Delta mismatch")
        target=OUT/f"data/{symbol}_{tf}.parquet";target.parent.mkdir(parents=True,exist_ok=True);df.to_parquet(target)
        data[f"{symbol}_{tf}"]=dict(rows=len(df),start=str(df.index[0]),end=str(df.index[-1]),source_sha256=sha(source),snapshot_sha256=sha(target))
    for source in SOURCES:
        target=OUT/"sources"/source;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,target)
    protocol=dict(asof_utc=str(ASOF),created_utc=str(pd.Timestamp.now(tz="UTC")),data=data,
        sources={s:sha(ROOT/s) for s in SOURCES},cells=CELLS,
        strategy="CVD momentum; original parameters and original 4bps risk/eligibility guard frozen; no parameter fitting or winner removal",
        folds=[dict(name="train_2019_2022",start="2019-01-01T00:00Z",end="2023-01-01T00:00Z"),
               dict(name="validation_2023",start="2023-01-01T00:00Z",end="2024-01-01T00:00Z"),
               dict(name="retrospective_test_2024_2026",start="2024-01-01T00:00Z",end=str(ASOF))],
        fold_policy="Only trades whose entry and entire exit bar lie inside a fold; crossing trades purged. Historical data already viewed: not virgin OOS. Causal warmup can use earlier past bars; no refit.",
        primary=dict(fee_bps_each=5,slippage_bps_each=2,funding="Historical signed rate and mark price; adverse funding-boundary/mark-candle uncertainty bound"),
        scenarios=[dict(name="fee4_slip0",fee=4,slip=0),dict(name="fee4_slip2",fee=4,slip=2),dict(name="primary_fee5_slip2",fee=5,slip=2),dict(name="stress_fee5_slip4",fee=5,slip=4)],
        execution="Compare original engine with corrected last-bar management, adverse stop gaps, and conservative TP1/BE collisions. Friction deducted per executed notional; not order-book replay.",
        decision="Historical candidate only if four-H1 full and retrospective-test primary net positive, test PF>=1.10, full/test 5-day-block CI mean lower>0, stress full/test positive and at least 2 of test years 2024/2025/2026 positive. Never certify real-money readiness from already-selected history alone.",
        bootstrap=dict(seed=20261023,repeats=10000,block_days=5))
    write(OUT/"protocol.json",protocol)
    print("Protocol and immutable input snapshots locked.",flush=True)


def check():
    p=json.loads((OUT/"protocol.json").read_text(encoding="utf-8"))
    for source,h in p["sources"].items():
        if sha(ROOT/source)!=h or sha(OUT/"sources"/source)!=h:raise RuntimeError("Locked source changed")
    return p


def load(symbol,tf):
    p=check();key=f"{symbol}_{tf}";path=OUT/f"data/{key}.parquet"
    if sha(path)!=p["data"][key]["snapshot_sha256"]:raise RuntimeError("Input snapshot changed")
    return pd.read_parquet(path)


def get(endpoint,**params):
    for attempt in range(3):
        try:
            with urlopen("https://fapi.binance.com"+endpoint+"?"+urlencode(params),timeout=25) as response:data=json.load(response)
            if not isinstance(data,list):raise RuntimeError(str(data))
            return data
        except Exception:
            if attempt==2:raise
            time.sleep(2*(attempt+1))


def funding_one(symbol):
    path=OUT/f"funding/{symbol}.json"
    if path.exists():print("Funding cache retained",symbol,flush=True);return
    bars=load(symbol,"H1");start=int(bars.index[0].timestamp()*1000);end=int(ASOF.timestamp()*1000)-1
    rows=[];cursor=start
    while cursor<=end:
        page=get("/fapi/v1/fundingRate",symbol=symbol,startTime=cursor,endTime=end,limit=1000)
        if not page:break
        rows.extend(page);new=int(page[-1]["fundingTime"])+1
        if new<=cursor:raise RuntimeError("Funding pagination stalled")
        cursor=new
        if len(page)<1000:break
        time.sleep(.2)
    if not rows:raise RuntimeError("Empty funding history")
    times=[int(r["fundingTime"]) for r in rows]
    if times!=sorted(set(times)):raise RuntimeError("Funding order/duplicates")
    # The default 8h cadence can change. Report gaps; never invent flat rates.
    gaps=[dict(start=times[i-1],end=times[i],hours=(times[i]-times[i-1])/3600000) for i in range(1,len(times)) if times[i]-times[i-1]>8*3600000+60000]
    missing=[r for r in rows if not r.get("markPrice") or float(r["markPrice"])<=0]
    mark={}
    if missing:
        cursor=int(pd.to_datetime(min(int(r["fundingTime"]) for r in missing),unit="ms",utc=True).floor("h").timestamp()*1000)
        mark_end=int(pd.to_datetime(max(int(r["fundingTime"]) for r in missing),unit="ms",utc=True).floor("h").timestamp()*1000)+3599999
        while cursor<=mark_end:
            page=get("/fapi/v1/markPriceKlines",symbol=symbol,interval="1h",startTime=cursor,endTime=mark_end,limit=1500)
            if not page:raise RuntimeError("Missing official historical mark candles")
            for r in page:mark[int(r[0])]=dict(open=float(r[1]),high=float(r[2]),low=float(r[3]),close=float(r[4]))
            new=int(page[-1][0])+3600000
            if new<=cursor:raise RuntimeError("Mark pagination stalled")
            cursor=new;time.sleep(.15)
    write(path,dict(symbol=symbol,records=rows,mark_candles=mark,large_gaps=gaps,missing_mark_records=len(missing),downloaded_utc=str(pd.Timestamp.now(tz="UTC"))))
    print("FUNDING",symbol,"records",len(rows),"mark-candle replacements",len(missing),"large gaps",len(gaps),flush=True)


def make_engine(corrected):
    source=(OUT/"sources/pragma/backtest_engine.py").read_text(encoding="utf-8")
    source=source.replace("    funding_events: int = 0","    audit_fee_r: float = 0.0\n    audit_funding_r: float = 0.0\n    audit_tp1_time: Any = None\n    funding_events: int = 0")
    if corrected:
        for old,new in [("for i in range(50,len(df)-1):","for i in range(50,len(df)):"),
             ("bar=df.iloc[i]; nextbar=df.iloc[i+1]; ts=df.index[i]","bar=df.iloc[i]; nextbar=df.iloc[min(i+1,len(df)-1)]; ts=df.index[i]"),
             ("        # Session and liquidity gates are evaluated before any new signal.","        if i+1 >= len(df): continue\n        # Session and liquidity gates are evaluated before any new signal."),
             ("exit_price=pos.stop","exit_price=min(pos.stop,float(bar.open)) if pos.side=='LONG' else max(pos.stop,float(bar.open))")]:
            if source.count(old)!=1:raise RuntimeError("Unexpected engine source")
            source=source.replace(old,new)
    old='                pos.qty_remaining=0.5; pos.tp1_taken=True; pos.stop=pos.entry; funnel["tp1"]+=1'
    new=old+'\n                pos.audit_tp1_time=ts'
    if corrected:
        new+='\n                if (lo <= pos.entry if pos.side == "LONG" else hi >= pos.entry):\n                    pos.realized_r -= fee*pos.entry/pos.risk\n                    pos.audit_fee_r += fee*pos.entry/pos.risk\n                    trades.append({"entry_time":str(df.index[pos.entry_index]),"exit_time":str(ts),"side":pos.side,"net_r":pos.realized_r,"exit_reason":"TP1_BE_COLLISION","tp1_taken":True,"divergence_type":pos.divergence})\n                    pos=None\n                    continue'
    if source.count(old)!=1:raise RuntimeError("Unexpected TP1 code")
    source=source.replace(old,new)
    lines=[]
    for line in source.splitlines():
        lines.append(line);indent=line[:len(line)-len(line.lstrip())]
        if "pos.realized_r +=" in line and " - fee" in line:lines.append(indent+"pos.audit_fee_r += fee"+line.split(" - fee",1)[1])
        if "pos.realized_r -= funding_rate" in line:lines.append(indent+"pos.audit_funding_r += "+line.split("pos.realized_r -= ",1)[1])
    source="\n".join(lines).replace('trades.append({"entry_time":','trades.append({"entry_price":pos.entry,"risk":pos.risk,"fee_r_4bps":pos.audit_fee_r,"synthetic_funding_r":pos.audit_funding_r,"tp1_time":str(pos.audit_tp1_time) if pos.audit_tp1_time is not None else None,"entry_time":')
    name="pragma._strict_engine_"+str(corrected)
    module=types.ModuleType(name);module.__package__="pragma";sys.modules[name]=module
    exec(compile(source,"strict_engine","exec"),module.__dict__)
    return module.simulate_walk_forward


def historical_funding(row,data):
    entry=pd.Timestamp(row["entry_time"]);exit_time=pd.Timestamp(row["exit_time"])
    step=pd.Timedelta(minutes=int(row.get("exit_resolution_minutes",60 if row["timeframe"]=="H1" else 15)))
    tp1=pd.Timestamp(row["tp1_time"]) if row.get("tp1_time") else None
    total=0.;adverse=0.;n=0;proxies=0
    if "_times" not in data:data["_times"]=np.array([int(e["fundingTime"]) for e in data["records"]],dtype=np.int64)
    lo=int(entry.timestamp()*1000);hi=int((exit_time+step).timestamp()*1000)
    begin=int(np.searchsorted(data["_times"],lo,side="left"));end=int(np.searchsorted(data["_times"],hi,side="left"))
    for event in data["records"][begin:end]:
        instant=pd.to_datetime(event["fundingTime"],unit="ms",utc=True)
        boundary=instant.floor("h") if row["timeframe"]=="H1" else instant.floor("15min")
        if not entry<=boundary<exit_time+step:continue
        # Missing-rate gaps overlapping a held interval remain an explicit error.
        for gap in data["large_gaps"]:
            lo=pd.to_datetime(gap["start"],unit="ms",utc=True)+pd.Timedelta(hours=8)
            hi=pd.to_datetime(gap["end"],unit="ms",utc=True)
            if max(entry,lo)<min(exit_time+step,hi):raise RuntimeError("Funding history gap overlaps a trade")
        rate=float(event["fundingRate"])*(1 if row["side"]=="LONG" else -1)
        qty=.5 if tp1 is not None and tp1<boundary else 1.
        price=event.get("markPrice")
        if price and float(price)>0:
            mark=low=high=float(price)
        else:
            candle=data["mark_candles"].get(str(int(instant.floor("h").timestamp()*1000)))
            if not candle:raise RuntimeError("Missing settlement mark and mark candle")
            mark=candle["open"];low=candle["low"];high=candle["high"];proxies+=1
        total+=rate*mark*qty/row["risk"]
        # At entry/exit/TP1 boundary intrabar order is unknown. Charge the
        # adverse plausible quantity; never turn uncertain credits into profit.
        uncertain=boundary in (entry,exit_time) or (tp1 is not None and tp1==boundary)
        if rate>=0:cost=rate*high*qty/row["risk"]
        else:
            adverse_qty=0. if boundary in (entry,exit_time) else .5 if uncertain and tp1 is not None else qty
            cost=rate*low*adverse_qty/row["risk"]
        adverse+=cost;n+=1
    return total,adverse,n,proxies


def enrich(df):
    result=df.copy()
    for symbol,idx in result.groupby("symbol").groups.items():
        data=json.loads((OUT/f"funding/{symbol}.json").read_text(encoding="utf-8"))
        for i in idx:
            costs=historical_funding(result.loc[i].to_dict(),data)
            for col,val in zip(["historical_funding_r","adverse_funding_r","funding_events","mark_proxy_events"],costs):result.loc[i,col]=val
    result["gross_r"]=result.net_r+result.fee_r_4bps+result.synthetic_funding_r
    for scenario in check()["scenarios"]:
        result[scenario["name"]]=result.gross_r-result.fee_r_4bps*(scenario["fee"]+scenario["slip"])/4-result.adverse_funding_r
    result["primary_mid_funding"]=result.gross_r-result.fee_r_4bps*7/4-result.historical_funding_r
    return result


def run_cell(cell):
    symbol,tf=cell.split("_");bars=load(symbol,tf)
    btc=load("BTCUSDT",tf) if symbol!="BTCUSDT" else None
    for corrected in [False,True]:
        label="corrected" if corrected else "original"
        path=OUT/f"runs/{cell}_{label}.csv"
        if path.exists():print("Retained",path.name,flush=True);continue
        print("RUN",cell,label,len(bars),flush=True)
        fn=make_engine(corrected)
        result=fn(bars,symbol=symbol,engine="cvd_momentum",strict_real_delta=True,fee_bps_per_side=4.,funding_rate=0.0001,btc_frame=btc)
        df=pd.DataFrame(result["trades"]);df["symbol"]=symbol;df["timeframe"]=tf
        path.parent.mkdir(parents=True,exist_ok=True);df.to_csv(path,index=False)
        write(path.with_suffix(".json"),{k:v for k,v in result.items() if k!="trades"})
        print("DONE",cell,label,"n",len(df),"old_model_net",float(df.net_r.sum()),flush=True)


def metrics(df,column):
    r=df[column].to_numpy(dtype=float);n=len(r)
    if not n:return dict(n=0,net_r=0,pf=None,mean=None)
    loss=-r[r<0].sum();eq=np.r_[0.,r.cumsum()]
    return dict(n=n,net_r=float(r.sum()),pf=float(r[r>0].sum()/loss) if loss>0 else None,mean=float(r.mean()),wins=int((r>0).sum()),
                closed_trade_dd=float((np.maximum.accumulate(eq)-eq).max()),p=float(stats.ttest_1samp(r,0).pvalue) if n>1 else None)


def bootstrap(df,column):
    if len(df)<2:return None
    idx=pd.date_range(df.entry_time.min().normalize(),df.exit_time.max().normalize(),freq="D")
    daily=df.groupby(df.entry_time.dt.normalize())[column].sum().reindex(idx,fill_value=0).to_numpy()
    rng=np.random.default_rng(20261023);means=[]
    for _ in range(10000):
        starts=rng.integers(0,len(daily),int(np.ceil(len(daily)/5)))
        ix=((starts[:,None]+np.arange(5))%len(daily)).ravel()[:len(daily)]
        means.append(daily[ix].sum()/len(df))
    return list(np.quantile(means,[.025,.975]))


def summarize(include_minute=False):
    protocol=check();summary=dict(protocol_sha256=sha(OUT/"protocol.json"),populations={},reproduction={})
    original_ledger=pd.read_csv(ROOT/"data_cache/trawma_multiyear_2020_2026_trades.csv")
    xrp_ledger=pd.read_csv(ROOT/"reports/multiyear_claim_audit_20261023/rerun_XRPUSDT_H1_trades.csv")
    original_ledger=pd.concat([original_ledger,xrp_ledger])
    keys=["symbol","timeframe","side","entry_time","exit_time"]
    choices=[("original",CELLS),("corrected",CELLS)]
    if include_minute:choices.append(("minute",[c for c in CELLS if c[1]=="H1"]))
    for label,cells in choices:
        parts=[]
        for symbol,tf in cells:
            df=pd.read_csv(OUT/f"runs/{symbol}_{tf}_{label}.csv",keep_default_na=False)
            if label=="original":
                expected=original_ledger[(original_ledger.symbol==symbol)&(original_ledger.timeframe==tf)]
                merged=df.merge(expected,on=keys,how="outer",suffixes=("_new","_old"),indicator=True)
                summary["reproduction"][f"{symbol}_{tf}"]=dict(matches=int((merged._merge=="both").sum()),new_only=int((merged._merge=="left_only").sum()),old_only=int((merged._merge=="right_only").sum()),max_net_difference=float((merged.net_r_new-merged.net_r_old).abs().max()))
            df=enrich(df)
            for c in ["entry_time","exit_time"]:df[c]=pd.to_datetime(df[c],utc=True)
            parts.append(df)
        all_rows=pd.concat(parts,ignore_index=True).sort_values("exit_time",kind="stable")
        all_rows.to_csv(OUT/f"{label}_all_enriched.csv",index=False)
        pops={"all_H1":all_rows[all_rows.timeframe=="H1"],"original_mixed":all_rows[~((all_rows.symbol=="XRPUSDT")&(all_rows.timeframe=="H1"))]}
        if label=="minute":pops.pop("original_mixed")
        for (s,tf),g in all_rows.groupby(["symbol","timeframe"]):pops[f"{s}_{tf}"]=g
        for name,pop in pops.items():
            detail=dict(n=len(pop),scenarios={},folds={},yearly={})
            for scenario in protocol["scenarios"]:
                col=scenario["name"];detail["scenarios"][col]=metrics(pop,col)
            detail["primary_block_ci95"]=bootstrap(pop,"primary_fee5_slip2")
            detail["legacy_model"]=metrics(pop,"net_r")
            detail["gross_r"]=float(pop.gross_r.sum());detail["historical_funding_r"]=float(pop.historical_funding_r.sum());detail["adverse_funding_r"]=float(pop.adverse_funding_r.sum())
            detail["mark_proxy_events"]=int(pop.mark_proxy_events.sum())
            for fold in protocol["folds"]:
                lo=pd.Timestamp(fold["start"]);hi=pd.Timestamp(fold["end"])
                step=pd.to_timedelta(pop.exit_resolution_minutes if "exit_resolution_minutes" in pop else pop.timeframe.map({"H1":60,"M15":15}),unit="min")
                subset=pop[(pop.entry_time>=lo)&(pop.exit_time+step<=hi)]
                f=dict(primary=metrics(subset,"primary_fee5_slip2"),stress=metrics(subset,"stress_fee5_slip4"),
                       purged_cross_boundary=int(((pop.entry_time>=lo)&(pop.entry_time<hi)&(pop.exit_time+step>hi)).sum()))
                if name in ("all_H1","SOLUSDT_H1","original_mixed"):f["primary_block_ci95"]=bootstrap(subset,"primary_fee5_slip2")
                detail["folds"][fold["name"]]=f
            for year,g in pop.groupby(pop.entry_time.dt.year):detail["yearly"][int(year)]=dict(primary=metrics(g,"primary_fee5_slip2"),stress=metrics(g,"stress_fee5_slip4"))
            summary["populations"][f"{label}:{name}"]=detail
    write(OUT/"summary.json",summary)
    print("Summary written.",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--prepare",action="store_true");parser.add_argument("--funding",action="store_true");parser.add_argument("--cell");parser.add_argument("--summarize",action="store_true");parser.add_argument("--summarize-minute",action="store_true")
    args=parser.parse_args()
    if args.prepare:prepare()
    elif args.funding:
        check()
        with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(funding_one,["BTCUSDT","SOLUSDT","DOGEUSDT","XRPUSDT"]))
    elif args.cell:run_cell(args.cell)
    elif args.summarize or args.summarize_minute:summarize(args.summarize_minute)
