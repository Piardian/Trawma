"""Supplementary H1 execution replay: resolve ambiguous H1 bars using
official M1 bars; unresolved M1 collisions use stop-first. No strategy refit.
"""
from pathlib import Path
from dataclasses import dataclass
import argparse
import hashlib
import json
import sys
import types

import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import strict_multiyear_validation as audit

OUT=audit.OUT


@dataclass
class Exit:
    closed:bool
    time:object=None
    reason:str=""
    resolution:int=60


def needs_minutes(p,bar):
    stop=bar.low<=p.stop if p.side=="LONG" else bar.high>=p.stop
    tp1=bar.high>=p.tp1 if p.side=="LONG" else bar.low<=p.tp1
    tp2=bar.high>=p.tp2 if p.side=="LONG" else bar.low<=p.tp2
    be=bar.low<=p.entry if p.side=="LONG" else bar.high>=p.entry
    return bool((not p.tp1_taken and tp1 and (stop or be)) or (p.tp1_taken and stop and tp2))


def step(p,bar,ts,fee,resolution):
    stop=bar.low<=p.stop if p.side=="LONG" else bar.high>=p.stop
    sign=1 if p.side=="LONG" else -1
    if stop:
        price=min(p.stop,float(bar.open)) if sign==1 else max(p.stop,float(bar.open))
        charge=fee*(p.entry+price)*p.qty_remaining/p.risk
        p.realized_r+=p.qty_remaining*sign*(price-p.entry)/p.risk-charge
        p.audit_fee_r+=charge
        return Exit(True,ts,"SL",resolution)
    hit1=bar.high>=p.tp1 if sign==1 else bar.low<=p.tp1
    if hit1 and not p.tp1_taken:
        charge=fee*(p.entry+p.tp1)*.5/p.risk
        p.realized_r+=.5*sign*(p.tp1-p.entry)/p.risk-charge
        p.audit_fee_r+=charge;p.qty_remaining=.5;p.tp1_taken=True;p.stop=p.entry;p.audit_tp1_time=ts
        be=bar.low<=p.entry if sign==1 else bar.high>=p.entry
        if be:
            charge=fee*p.entry/p.risk
            p.realized_r-=charge;p.audit_fee_r+=charge
            return Exit(True,ts,"TP1_BE_COLLISION_M1" if resolution==1 else "TP1_BE_COLLISION",resolution)
    hit2=bar.high>=p.tp2 if sign==1 else bar.low<=p.tp2
    if p.tp1_taken and hit2:
        charge=fee*(p.entry+p.tp2)*p.qty_remaining/p.risk
        p.realized_r+=p.qty_remaining*sign*(p.tp2-p.entry)/p.risk-charge;p.audit_fee_r+=charge
        return Exit(True,ts,"TP2",resolution)
    return Exit(False)


class MinuteBars:
    def __init__(self,symbol):self.symbol=symbol;self.requests=0;self.cache_hits=0;self.ambiguous_hours=0
    def get(self,ts,bar):
        self.ambiguous_hours+=1
        path=OUT/f"minute_cache/{self.symbol}_{ts.strftime('%Y%m%dT%H%M')}.json"
        if path.exists():
            rows=json.loads(path.read_text(encoding="utf-8"));self.cache_hits+=1
        else:
            start=int(ts.timestamp()*1000)
            rows=audit.get("/fapi/v1/klines",symbol=self.symbol,interval="1m",startTime=start,endTime=start+3599999,limit=60)
            audit.write(path,rows);self.requests+=1
        from pragma.data.binance_data import _parse_rows
        df=_parse_rows(rows)
        expected=pd.date_range(ts,periods=60,freq="min")
        if not df.index.equals(expected):raise RuntimeError("Incomplete official M1 hour; do not invent path")
        import numpy as np
        actual=[df.open.iloc[0],df.high.max(),df.low.min(),df.close.iloc[-1]]
        if not np.allclose(actual,[bar.open,bar.high,bar.low,bar.close],rtol=1e-8,atol=1e-8):raise RuntimeError("M1 / H1 OHLC mismatch")
        return df
    def manage(self,p,bar,ts,fee):
        if needs_minutes(p,bar):
            minutes=self.get(ts,bar)
            for instant,minute in minutes.iterrows():
                result=step(p,minute,instant,fee,1)
                if result.closed:return result
            return Exit(False)
        return step(p,bar,ts,fee,60)


def engine_for(symbol):
    source=(OUT/"sources/pragma/backtest_engine.py").read_text(encoding="utf-8")
    source=source.replace("    funding_events: int = 0","    audit_fee_r: float = 0.0\n    audit_tp1_time: Any = None\n    funding_events: int = 0")
    source=source.replace("for i in range(50,len(df)-1):","for i in range(50,len(df)):")
    source=source.replace("bar=df.iloc[i]; nextbar=df.iloc[i+1]; ts=df.index[i]","bar=df.iloc[i]; nextbar=df.iloc[min(i+1,len(df)-1)]; ts=df.index[i]")
    begin=source.index("        # Existing position management first;")
    end=source.index("        # Session and liquidity gates are evaluated before any new signal.",begin)
    management='''        if pos is not None:
            result=MINUTES.manage(pos,bar,ts,fee)
            if result.closed:
                trades.append({"entry_time":str(df.index[pos.entry_index]),"exit_time":str(result.time),"side":pos.side,"net_r":pos.realized_r,"exit_reason":result.reason,"tp1_taken":pos.tp1_taken,"divergence_type":pos.divergence,"entry_price":pos.entry,"risk":pos.risk,"fee_r_4bps":pos.audit_fee_r,"synthetic_funding_r":0.,"tp1_time":str(pos.audit_tp1_time) if pos.audit_tp1_time is not None else None,"exit_resolution_minutes":result.resolution})
                pos=None
                continue
            if not pos.tp1_taken and i-pos.entry_index>=pos.max_hold_bars:
                price=float(bar.close)
                charge=fee*(pos.entry+price)/pos.risk
                gross=(price-pos.entry)/pos.risk*(1 if pos.side=='LONG' else -1)
                pos.realized_r+=gross-charge;pos.audit_fee_r+=charge
                trades.append({"entry_time":str(df.index[pos.entry_index]),"exit_time":str(ts),"side":pos.side,"net_r":pos.realized_r,"exit_reason":"TIME_STOP","tp1_taken":False,"divergence_type":pos.divergence,"entry_price":pos.entry,"risk":pos.risk,"fee_r_4bps":pos.audit_fee_r,"synthetic_funding_r":0.,"tp1_time":None,"exit_resolution_minutes":60})
                pos=None
                continue
            continue
        if i+1>=len(df):continue
'''
    source=source[:begin]+management+source[end:]
    # End-of-data liquidation is marked separately; it is not a natural exit.
    source=source.replace('trades.append({"entry_time":str(df.index[pos.entry_index]),"exit_time":str(ts),"side":pos.side,"net_r":pos.realized_r,"exit_reason":"END_OF_DATA",',
        'pos.audit_fee_r += fee*(pos.entry+exit_price)*pos.qty_remaining/pos.risk\n        trades.append({"entry_price":pos.entry,"risk":pos.risk,"fee_r_4bps":pos.audit_fee_r,"synthetic_funding_r":0.,"tp1_time":str(pos.audit_tp1_time) if pos.audit_tp1_time is not None else None,"exit_resolution_minutes":60,"entry_time":str(df.index[pos.entry_index]),"exit_time":str(ts),"side":pos.side,"net_r":pos.realized_r,"exit_reason":"END_OF_DATA",')
    name="pragma._minute_strict_engine";m=types.ModuleType(name);m.__package__="pragma";sys.modules[name]=m
    m.MINUTES=MinuteBars(symbol)
    exec(compile(source,"minute_strict_engine","exec"),m.__dict__)
    return m


def prepare():
    audit.check()
    path=OUT/"minute_replay_addendum.json"
    if path.exists():return
    audit.write(path,dict(created_utc=str(pd.Timestamp.now(tz="UTC")),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope="All four H1 assets, unchanged signals/parameters/costs/splits. Supplementary M1 replay after seeing conservative BTC/SOL intermediate results; not new OOS.",
        policy="Use official M1 only when H1 stop/TP ordering is ambiguous; residual same-M1 collisions are stop-first. No winner removal or tuning.",
        remaining_uncertainty="M1 is not tick data. Report residual same-minute collisions and realistic funding timing bounds."))
    target=OUT/"sources/scripts/minute_replay_validation.py";target.write_bytes(Path(__file__).read_bytes())


def run(symbol):
    prepare();a=json.loads((OUT/"minute_replay_addendum.json").read_text(encoding="utf-8"))
    if a["source_sha256"]!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest():raise RuntimeError("M1 addendum source changed")
    path=OUT/f"runs/{symbol}_H1_minute.csv"
    if path.exists():print("Retained",path.name);return
    bars=audit.load(symbol,"H1");btc=audit.load("BTCUSDT","H1") if symbol!="BTCUSDT" else None
    print("M1 RUN",symbol,flush=True)
    module=engine_for(symbol)
    result=module.simulate_walk_forward(bars,symbol=symbol,engine="cvd_momentum",strict_real_delta=True,fee_bps_per_side=4.,funding_rate=0.,btc_frame=btc)
    df=pd.DataFrame(result["trades"]);df["symbol"]=symbol;df["timeframe"]="H1"
    df.to_csv(path,index=False)
    audit.write(path.with_suffix(".json"),dict(trades=len(df),nominal_fee4_net=float(df.net_r.sum()),ambiguous_hours=module.MINUTES.ambiguous_hours,requests=module.MINUTES.requests,cache_hits=module.MINUTES.cache_hits,residual_same_minute_collisions=int((df.exit_reason=="TP1_BE_COLLISION_M1").sum())))
    print("M1 DONE",symbol,len(df),float(df.net_r.sum()),"ambiguous hours",module.MINUTES.ambiguous_hours,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--prepare",action="store_true");p.add_argument("--symbol")
    args=p.parse_args()
    prepare() if args.prepare else run(args.symbol)
