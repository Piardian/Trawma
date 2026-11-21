"""Frozen fresh-data evaluation. Public market data only; never places orders.

Run again later to extend the same locked study. The original sources are
hash-locked; changing them requires a separate study rather than reselection.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timezone
import argparse
import hashlib
import json
from pathlib import Path
import sys
import types
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pragma.data.binance_data import _parse_rows
from pragma.orderflow_engine import OrderFlowConfig

STUDY = ROOT / "reports" / "frozen_crypto_holdout_20261023"
START = pd.Timestamp("2026-10-22T12:30:00Z")
CELLS = [(s, "cvd_momentum") for s in ["XRPUSDT", "DOGEUSDT", "SOLUSDT", "LINKUSDT", "BNBUSDT"]] + [(s, "orderflow_absorption") for s in ["XRPUSDT", "DOGEUSDT", "SOLUSDT"]]
LOCKED = ["pragma/backtest_engine.py", "pragma/orderflow_engine.py", "pragma/data/binance_data.py", "scripts/run_frozen_crypto_holdout.py"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze():
    STUDY.mkdir(parents=True, exist_ok=True)
    path = STUDY / "protocol.json"
    hashes = {name:digest(ROOT/name) for name in LOCKED}
    if path.exists():
        protocol = json.loads(path.read_text(encoding="utf-8"))
        if hashes != protocol["source_sha256"]:
            raise RuntimeError("Frozen sources changed; restore them or create a separate study.")
        return protocol
    now = pd.Timestamp.now(tz="UTC")
    protocol = dict(
        frozen_at_utc=str(now), fresh_holdout_start_utc=str(START),
        prospective_start_utc=str(now.ceil("15min")),
        cells=CELLS, timeframe="15m", warmup_days=8,
        config=asdict(OrderFlowConfig(strict_real_delta=True)),
        source_sha256=hashes,
        primary_cost=dict(fee_bps_per_side=5, slippage_bps_per_side=2),
        stress_cost=dict(fee_bps_per_side=5, slippage_bps_per_side=4),
        funding="Actual historical Binance settlement timestamp, signed rate and mark price. Quantity at settlement-bar start; no tick-level ordering claim.",
        execution="Next-bar open; stop first on collision; adverse stop gaps; conservative same-bar TP1/BE collision; final open trades censored. Slippage is a fixed per-fill notional charge.",
        primary_population="Only entries at or after prospective_start_utc. Earlier fresh holdout is a diagnostic, not part of the prospective pass decision.",
        decision_rule=dict(minimum_prospective_days=90, minimum_closed_trades=200,
                           primary_pf_min=1.10, primary_mean_day_block_bootstrap_ci95_lower_gt=0,
                           stress_net_r_gt=0, bootstrap_repeats=20000, day_block_length=5, seed=20261023),
        restrictions="No dropping losing cells, retuning, or early pass based on intermediate p-values. Equal initial R per independent cell; not an executable capital-constrained portfolio.",
    )
    with path.open("x", encoding="utf-8") as stream:
        json.dump(protocol, stream, indent=2)
    for name in LOCKED:
        target = STUDY / "frozen_sources" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    return json.loads(path.read_text(encoding="utf-8"))


def get_json(endpoint, **params):
    url = "https://fapi.binance.com" + endpoint + "?" + urlencode(params)
    with urlopen(url, timeout=25) as response:
        payload = json.load(response)
    if isinstance(payload, dict) and "code" in payload:
        raise RuntimeError(str(payload))
    return payload


def fetch_symbol(symbol, end, folder):
    warmup = START.normalize() - pd.Timedelta(days=8)
    cursor = int(warmup.timestamp()*1000)
    end_ms = int(end.timestamp()*1000)-1
    rows = []
    while cursor <= end_ms:
        page = get_json("/fapi/v1/klines", symbol=symbol, interval="15m", startTime=cursor, endTime=end_ms, limit=1500)
        if not page:
            break
        if page[-1][0] < cursor:
            raise RuntimeError("Non-advancing klines pagination")
        rows.extend(page)
        cursor = int(page[-1][0])+900000
    frame = _parse_rows(rows)
    frame = frame.loc[frame.index+pd.Timedelta(minutes=15) <= end]
    expected = pd.date_range(warmup, end-pd.Timedelta(minutes=15), freq="15min")
    if not frame.index.equals(expected):
        raise RuntimeError(f"{symbol}: missing/misaligned bars; refusing to silently bridge gaps")
    if not np.allclose(frame.volume_delta, 2*frame.buy_volume-frame.volume):
        raise RuntimeError(f"{symbol}: inconsistent delta")
    (folder/f"{symbol}_klines_raw.json").write_text(json.dumps(rows),encoding="utf-8")
    funding = []
    cursor = int(START.timestamp()*1000)
    while cursor <= end_ms:
        page = get_json("/fapi/v1/fundingRate", symbol=symbol, startTime=cursor, endTime=end_ms, limit=1000)
        if not page:
            break
        funding.extend(page)
        cursor = int(page[-1]["fundingTime"])+1
        if len(page)<1000:
            break
    # Successful empty responses mean no reported settlement in the interval;
    # HTTP/API errors raise and never silently become zero funding.
    (folder/f"{symbol}_funding_raw.json").write_text(json.dumps(funding),encoding="utf-8")
    print(f"Fetched {symbol}: {len(frame)} closed M15 bars; {len(funding)} settlements",flush=True)
    return symbol, frame, funding


def make_engine(start=START):
    source = (STUDY/"frozen_sources/pragma/backtest_engine.py").read_text(encoding="utf-8")
    def change(old,new):
        nonlocal source
        if source.count(old) != 1:
            raise RuntimeError(f"Unexpected frozen engine structure: {old[:70]}")
        source = source.replace(old,new)
    change("    funding_events: int = 0", "    audit_fee_r: float = 0.0\n    audit_tp1_time: Any = None\n    funding_events: int = 0")
    change("for i in range(50,len(df)-1):", "for i in range(50,len(df)):")
    change("bar=df.iloc[i]; nextbar=df.iloc[i+1]; ts=df.index[i]", "bar=df.iloc[i]; nextbar=df.iloc[min(i+1,len(df)-1)]; ts=df.index[i]")
    change("        # Session and liquidity gates are evaluated before any new signal.",
           "        if i+1 >= len(df) or df.index[i+1] < AUDIT_START:\n            continue\n        # Session and liquidity gates are evaluated before any new signal.")
    change("exit_price=pos.stop", "exit_price=min(pos.stop,float(bar.open)) if pos.side=='LONG' else max(pos.stop,float(bar.open))")
    old = "                pos.qty_remaining=0.5; pos.tp1_taken=True; pos.stop=pos.entry; funnel[\"tp1\"]+=1"
    new = old + '\n                pos.audit_tp1_time=ts\n                if (lo <= pos.entry if pos.side == "LONG" else hi >= pos.entry):\n                    pos.realized_r -= fee*pos.entry/pos.risk\n                    pos.audit_fee_r += fee*pos.entry/pos.risk\n                    trades.append({"entry_time":str(df.index[pos.entry_index]),"exit_time":str(ts),"side":pos.side,"net_r":pos.realized_r,"exit_reason":"TP1_BE_COLLISION","tp1_taken":True,"divergence_type":pos.divergence})\n                    pos=None\n                    continue'
    change(old,new)
    lines = []
    for line in source.splitlines():
        lines.append(line)
        if "pos.realized_r +=" in line and " - fee" in line:
            indent = line[:len(line)-len(line.lstrip())]
            lines.append(indent+"pos.audit_fee_r += fee"+line.split(" - fee",1)[1])
    source = "\n".join(lines).replace('trades.append({"entry_time":',
        'trades.append({"fee_r_4bps":pos.audit_fee_r,"entry_price":pos.entry,"risk":pos.risk,"tp1_time":str(pos.audit_tp1_time) if pos.audit_tp1_time is not None else None,"entry_time":')
    module = types.ModuleType("pragma._frozen_holdout_engine")
    module.__package__ = "pragma"
    module.AUDIT_START = pd.Timestamp(start)
    sys.modules[module.__name__] = module
    exec(compile(source,"frozen_holdout_engine","exec"),module.__dict__)
    return module.simulate_walk_forward


def funding_cost(trade, funding):
    entry = pd.Timestamp(trade["entry_time"])
    exit_end = pd.Timestamp(trade["exit_time"])+pd.Timedelta(minutes=15)
    tp1 = pd.Timestamp(trade["tp1_time"]) if trade.get("tp1_time") else None
    cost = 0.0
    for event in funding:
        ts = pd.to_datetime(event["fundingTime"],unit="ms",utc=True)
        boundary = ts.floor("15min")
        if entry <= boundary < exit_end:
            qty = .5 if tp1 is not None and tp1 < boundary else 1.
            sign = 1. if trade["side"] == "LONG" else -1.
            mark = float(event["markPrice"])
            if mark <= 0:
                raise RuntimeError("Missing funding mark price")
            cost += sign*float(event["fundingRate"])*mark*qty/float(trade["risk"])
    return cost


def describe(rows, column):
    if not rows:
        return dict(n=0,net_r=0.,mean_r=None,pf=None,wins=0)
    r = np.array([x[column] for x in rows])
    loss = -r[r<0].sum()
    return dict(n=len(r),net_r=float(r.sum()),mean_r=float(r.mean()),
                pf=float(r[r>0].sum()/loss) if loss>0 else None,wins=int((r>0).sum()))


def prospective_decision(rows, start, end, rule):
    days = float((end-start)/pd.Timedelta(days=1))
    primary = describe(rows,"primary_net_r")
    stress = describe(rows,"stress_net_r")
    if days < rule["minimum_prospective_days"] or len(rows)<rule["minimum_closed_trades"]:
        return dict(status="INSUFFICIENT_SAMPLE",elapsed_days=max(0,days),closed_trades=len(rows),ci95=None)
    frame = pd.DataFrame(rows)
    index = pd.date_range(start.normalize(),end.normalize(),freq="D")
    daily = frame.groupby(pd.to_datetime(frame.entry_time,utc=True).dt.normalize()).primary_net_r.sum().reindex(index,fill_value=0).to_numpy()
    rng = np.random.default_rng(rule["seed"])
    block=rule["day_block_length"]
    means=[]
    for _ in range(rule["bootstrap_repeats"]):
        starts=rng.integers(0,len(daily),size=int(np.ceil(len(daily)/block)))
        ix=((starts[:,None]+np.arange(block))%len(daily)).ravel()[:len(daily)]
        means.append(float(daily[ix].sum()/len(rows)))
    ci=list(np.quantile(means,[.025,.975]))
    passed=ci[0]>0 and primary["pf"] is not None and primary["pf"]>=rule["primary_pf_min"] and stress["net_r"]>0
    return dict(status="PASS" if passed else "NOT_CONFIRMED",elapsed_days=days,closed_trades=len(rows),ci95=ci)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze-only",action="store_true")
    args=parser.parse_args()
    protocol=freeze()
    if args.freeze_only:
        print(json.dumps(protocol,indent=2))
        return
    now=pd.Timestamp.now(tz="UTC")
    server=pd.to_datetime(get_json("/fapi/v1/time")["serverTime"],unit="ms",utc=True)
    end=min(now,server).floor("15min")
    if end<=START:
        raise RuntimeError("No completed fresh holdout bars yet")
    folder=STUDY/"runs"/now.strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)
    symbols=["BTCUSDT","XRPUSDT","DOGEUSDT","SOLUSDT","LINKUSDT","BNBUSDT"]
    # Independent public downloads only; all mutations remain in this run folder.
    with ThreadPoolExecutor(max_workers=3) as pool:
        fetched=list(pool.map(lambda s:fetch_symbol(s,end,folder),symbols))
    frames={s:f for s,f,_ in fetched}
    funding={s:v for s,_,v in fetched}
    engine=make_engine()
    rows=[]
    for symbol,mode in CELLS:
        result=engine(frames[symbol],symbol=symbol,engine=mode,strict_real_delta=True,
                      fee_bps_per_side=4.,funding_rate=0.,btc_frame=frames["BTCUSDT"])
        for trade in result["trades"]:
            row={**trade,"symbol":symbol,"engine":mode}
            row["historical_funding_r"]=funding_cost(row,funding[symbol])
            row["gross_r"]=row["net_r"]+row["fee_r_4bps"]
            row["baseline_net_r"]=row["gross_r"]-row["fee_r_4bps"]-row["historical_funding_r"]
            row["primary_net_r"]=row["gross_r"]-row["fee_r_4bps"]*7/4-row["historical_funding_r"]
            row["stress_net_r"]=row["gross_r"]-row["fee_r_4bps"]*9/4-row["historical_funding_r"]
            row["status"]="OPEN_MARKED_TO_MARKET" if row["exit_reason"]=="END_OF_DATA" else "CLOSED"
            rows.append(row)
        print(f"{symbol} {mode}: {len(result['trades'])} positions",flush=True)
    closed=[r for r in rows if r["status"]=="CLOSED"]
    prospective_start=pd.Timestamp(protocol["prospective_start_utc"])
    # Fixed 90-day prospective entry cohort. Reruns after the horizon may finish
    # existing trades, but never add later entries to the primary population.
    horizon=prospective_start+pd.Timedelta(days=protocol["decision_rule"]["minimum_prospective_days"])
    prospective=[r for r in closed if prospective_start<=pd.Timestamp(r["entry_time"])<horizon]
    prospective_open=[r for r in rows if r["status"]!="CLOSED" and prospective_start<=pd.Timestamp(r["entry_time"])<horizon]
    decision=prospective_decision(prospective,prospective_start,min(end,horizon),protocol["decision_rule"])
    if prospective_open and decision["status"]!="INSUFFICIENT_SAMPLE":
        decision["status"]="PENDING_OPEN_POSITIONS"
    summary=dict(frozen_at_utc=protocol["frozen_at_utc"],holdout_start_utc=str(START),end_exclusive_utc=str(end),
                 elapsed_holdout_hours=float((end-START)/pd.Timedelta(hours=1)),
                 prospective_start_utc=str(prospective_start),decision=decision,
                 closed_baseline=describe(closed,"baseline_net_r"),closed_primary=describe(closed,"primary_net_r"),
                 closed_stress=describe(closed,"stress_net_r"),open_positions=len(rows)-len(closed),
                 all_positions_primary_with_liquidation_mark=describe(rows,"primary_net_r"),
                 prospective_closed_primary=describe(prospective,"primary_net_r"),
                 by_cell=[dict(symbol=s,engine=e,**describe([r for r in closed if r["symbol"]==s and r["engine"]==e],"primary_net_r")) for s,e in CELLS],
                 protocol_sha256=digest(STUDY/"protocol.json"),
                 raw_sha256={p.name:digest(p) for p in folder.glob("*_raw.json")})
    pd.DataFrame(rows).to_csv(folder/"trades.csv",index=False)
    (folder/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    (STUDY/"LATEST_RUN.txt").write_text(str(folder),encoding="utf-8")
    print(json.dumps(summary,indent=2),flush=True)


if __name__=="__main__":
    main()
