"""Independent audit of multiyear ledger. Never edits live/demo settings.

Default: reconstruct each ledger trade's original gross, fees and synthetic
funding from cached bars. --xrp-h1 separately reruns the unexported comparison.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

import numpy as np
import pandas as pd
from scipy import stats

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pragma.orderflow_engine import calculate_orderflow_features,evaluate_cvd_momentum_trigger,OrderFlowConfig
from pragma.backtest_engine import simulate_walk_forward

OUT=ROOT/"reports/multiyear_claim_audit_20261023"
OUT.mkdir(parents=True,exist_ok=True)


def load(symbol,tf):
    df=pd.read_csv(ROOT/f"data_cache/binance_{symbol}_{tf}.csv",parse_dates=["time"])
    df.index=pd.DatetimeIndex(pd.to_datetime(df.pop("time"),utc=True)).astype("datetime64[ns, UTC]")
    return df.sort_index().tail(60000 if tf=="H1" else 240000)


def metrics(df):
    r=df.net_r.to_numpy()
    n=len(r);se=r.std(ddof=1)/np.sqrt(n)
    test=stats.ttest_1samp(r,0)
    eq=np.r_[0.,r.cumsum()]
    return dict(n=n,wins=int((r>0).sum()),net_r=float(r.sum()),mean_r=float(r.mean()),
                pf=float(r[r>0].sum()/-r[r<0].sum()),t=float(test.statistic),p=float(test.pvalue),
                ci95=list(stats.t.interval(.95,n-1,loc=r.mean(),scale=se)),
                closed_trade_dd=float((np.maximum.accumulate(eq)-eq).max()))


def day_ci(df,block=5,repeats=10000):
    idx=pd.date_range(df.entry_time.min().normalize(),df.entry_time.max().normalize(),freq="D")
    daily=df.groupby(df.entry_time.dt.normalize()).net_r.sum().reindex(idx,fill_value=0).to_numpy()
    rng=np.random.default_rng(20261023);means=[]
    for _ in range(repeats):
        starts=rng.integers(0,len(daily),int(np.ceil(len(daily)/block)))
        ix=((starts[:,None]+np.arange(block))%len(daily)).ravel()[:len(daily)]
        means.append(daily[ix].sum()/len(df))
    return list(np.quantile(means,[.025,.975]))


def reconstruct(ledger_path=None,output_prefix=""):
    ledger=ledger_path or ROOT/"data_cache/trawma_multiyear_2020_2026_trades.csv"
    df=pd.read_csv(ledger,parse_dates=["entry_time","exit_time"])
    rows=[]
    cfg=OrderFlowConfig(strict_real_delta=True)
    for (symbol,tf),group in df.groupby(["symbol","timeframe"]):
        bars=load(symbol,tf)
        features=calculate_orderflow_features(bars,config=cfg)
        errors=[]
        for _,t in group.iterrows():
            i=bars.index.get_loc(t.entry_time)
            prefix=features.iloc[max(0,i-101):i]
            decision=evaluate_cvd_momentum_trigger(prefix,config=cfg,strict_real_delta=True,fee_bps_per_side=4.)
            if decision.action!="EXECUTE" or decision.side!=t.side:
                raise RuntimeError(f"Ledger signal does not reconstruct: {symbol} {t.entry_time}")
            risk=float(decision.metrics["risk"])
            entry=float(bars.open.iloc[i]); sign=1 if t.side=="LONG" else -1
            tp1=entry+sign*1.3*risk
            if t.exit_reason=="TP2":
                gross=1.9
            elif t.exit_reason=="SL":
                gross=.65 if t.tp1_taken else -1.
            else:
                end_price=float(bars.loc[t.exit_time,"close"])
                gross=(.65+.5*sign*(end_price-entry)/risk) if t.tp1_taken else sign*(end_price-entry)/risk
            fee=.0004*(2*entry/risk+sign*gross)
            tp1_time=None
            if t.tp1_taken:
                held=bars.loc[t.entry_time:t.exit_time]
                hit=(held.high>=tp1) if sign==1 else (held.low<=tp1)
                if not hit.any():
                    raise RuntimeError("TP1 metadata inconsistent with bars")
                tp1_time=held.index[hit][0]
            funding=0.;event=t.entry_time+pd.Timedelta(hours=8)
            while event<=t.exit_time:
                if t.exit_reason=="END_OF_DATA" and event==t.exit_time:
                    break
                quantity=.5 if tp1_time is not None and tp1_time<event else 1.
                funding+=.0001*entry*quantity/risk
                event+=pd.Timedelta(hours=8)
            calculated=gross-fee-funding
            error=calculated-float(t.net_r)
            errors.append(abs(error))
            rows.append({**t.to_dict(),"entry_price":entry,"risk":risk,"gross_r":gross,"fee_r":fee,
                         "synthetic_funding_r":funding,"reconstructed_net_r":calculated,"reconstruction_error":error})
        print(symbol,tf,"trades",len(group),"max reconstruction error",max(errors),flush=True)
    enriched=pd.DataFrame(rows).sort_values("entry_time",kind="stable")
    if enriched.reconstruction_error.abs().max()>1e-7:
        raise RuntimeError("Cost reconstruction mismatch; do not publish stress as exact")
    summary=dict(ledger_sha256=hashlib.sha256(ledger.read_bytes()).hexdigest(),
                 source_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ["pragma/backtest_engine.py","pragma/orderflow_engine.py","scripts/run_multiyear_2020_2026_audit.py"]},
                 max_reconstruction_error=float(enriched.reconstruction_error.abs().max()),
                 populations={})
    populations={"original_mixed":enriched,"existing_H1_only":enriched[enriched.timeframe=="H1"]}
    for (symbol,tf),group in enriched.groupby(["symbol","timeframe"]):
        populations[f"{symbol}_{tf}"]=group
    for label,group in populations.items():
        details=metrics(group)
        details["gross_r"]=float(group.gross_r.sum())
        details["fee_r"]=float(group.fee_r.sum())
        details["synthetic_funding_r"]=float(group.synthetic_funding_r.sum())
        details["day_block5_ci95_mean"]=day_ci(group)
        details["stress_same_fills"]=[]
        for extra in [1,2,3,4]:
            stress=group.copy()
            stress["net_r"]-=stress.fee_r*extra/4
            details["stress_same_fills"].append(dict(extra_bps_per_side=extra,**metrics(stress)))
        details["break_even_extra_bps_per_side"]=float(group.net_r.sum()/group.fee_r.sum()*4)
        summary["populations"][label]=details
    summary["yearly"]=enriched.groupby(enriched.entry_time.dt.year).net_r.agg(["count","sum"]).to_dict("index")
    summary["H1_yearly"]=enriched[enriched.timeframe=="H1"].groupby(enriched[enriched.timeframe=="H1"].entry_time.dt.year).net_r.agg(["count","sum"]).to_dict("index")
    enriched.to_csv(OUT/(output_prefix+"reconstructed_original_trades.csv"),index=False)
    (OUT/(output_prefix+"ledger_audit.json")).write_text(json.dumps(summary,indent=2,default=float),encoding="utf-8")
    print(json.dumps(summary,indent=2,default=float),flush=True)


def xrp_h1():
    btc=load("BTCUSDT","H1");xrp=load("XRPUSDT","H1")
    print("Replaying missing XRP H1 comparison on cached bars",len(xrp),str(xrp.index[0]),str(xrp.index[-1]),flush=True)
    result=simulate_walk_forward(xrp,symbol="XRPUSDT",engine="cvd_momentum",strict_real_delta=True,
                                 fee_bps_per_side=4.,funding_rate=.0001,btc_frame=btc)
    df=pd.DataFrame(result["trades"])
    df["symbol"]="XRPUSDT";df["timeframe"]="H1"
    df.to_csv(OUT/"rerun_XRPUSDT_H1_trades.csv",index=False)
    for c in ["entry_time","exit_time"]:df[c]=pd.to_datetime(df[c],utc=True)
    summary=metrics(df)
    summary["day_block5_ci95_mean"]=day_ci(df)
    original=pd.read_csv(ROOT/"data_cache/trawma_multiyear_2020_2026_trades.csv",parse_dates=["entry_time","exit_time"])
    combined=pd.concat([original[original.timeframe=="H1"],df]).sort_values("entry_time")
    summary["all_four_H1"]=metrics(combined)
    summary["all_four_H1"]["day_block5_ci95_mean"]=day_ci(combined)
    (OUT/"xrp_h1_rerun.json").write_text(json.dumps(summary,indent=2,default=float),encoding="utf-8")
    print(json.dumps(summary,indent=2,default=float),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--xrp-h1",action="store_true");parser.add_argument("--xrp-costs",action="store_true")
    args=parser.parse_args()
    if args.xrp_costs:
        reconstruct(OUT/"rerun_XRPUSDT_H1_trades.csv",output_prefix="xrp_h1_")
    else:
        xrp_h1() if args.xrp_h1 else reconstruct()
