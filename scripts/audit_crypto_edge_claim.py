"""Reproduce the pasted claim without changing the engine or original ledger.

In-memory instrumentation only records fees, funding and initial risk. Cost
stress is an accounting sensitivity on identical fills, not a fresh execution
simulation. Run from the repository with Python.
"""
from pathlib import Path
import json
import sys
import types

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.verify_trawma_real_orderflow import load_crypto

OUT = ROOT / "reports" / "crypto_edge_audit_20261023"
OUT.mkdir(parents=True, exist_ok=True)


def instrumented_engine():
    source = (ROOT / "pragma/backtest_engine.py").read_text(encoding="utf-8")
    source = source.replace("    funding_events: int = 0", "    audit_fee_r: float = 0.0\n    audit_funding_r: float = 0.0\n    funding_events: int = 0")
    lines = []
    for line in source.splitlines():
        lines.append(line)
        indent = line[:len(line) - len(line.lstrip())]
        if "pos.realized_r +=" in line and " - fee" in line:
            expr = line.split(" - fee", 1)[1]
            lines.append(indent + "pos.audit_fee_r += fee" + expr)
        if "pos.realized_r -= funding_rate" in line:
            expr = line.split("pos.realized_r -= ", 1)[1]
            lines.append(indent + "pos.audit_funding_r += " + expr)
    source = "\n".join(lines).replace(
        'trades.append({"entry_time":',
        'trades.append({"fee_r":pos.audit_fee_r,"funding_r":pos.audit_funding_r,"entry_price":pos.entry,"risk":pos.risk,"funding_events":pos.funding_events,"entry_time":',
    )
    module = types.ModuleType("pragma._audit_backtest_engine")
    module.__package__ = "pragma"
    sys.modules[module.__name__] = module
    exec(compile(source, str(ROOT / "pragma/backtest_engine.py"), "exec"), module.__dict__)
    return module.simulate_walk_forward


def metrics(df):
    r = df.net_r.to_numpy()
    n = len(r)
    test = stats.ttest_1samp(r, 0)
    se = np.std(r, ddof=1) / np.sqrt(n)
    eq = np.r_[0.0, np.cumsum(r)]
    return dict(n=n, wins=int((r > 0).sum()), net_r=float(r.sum()),
                mean_r=float(r.mean()), pf=float(r[r > 0].sum() / -r[r < 0].sum()),
                t=float(test.statistic), p=float(test.pvalue),
                ci95=list(stats.t.interval(.95, n-1, loc=r.mean(), scale=se)),
                max_closed_trade_dd_r=float((np.maximum.accumulate(eq)-eq).max()))


def main():
    simulate = instrumented_engine()
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "LINKUSDT", "AVAXUSDT", "BNBUSDT", "DOGEUSDT", "XRPUSDT"]
    frames = {s: load_crypto(s) for s in symbols}
    data_info = {}
    for s, frame in frames.items():
        data_info[s] = dict(bars=len(frame), start=str(frame.index.min()), end=str(frame.index.max()),
                            delta_identity_max_error=float((frame.volume_delta - (2*frame.buy_volume-frame.volume)).abs().max()))
    (OUT / "data_info.json").write_text(json.dumps(data_info, indent=2), encoding="utf-8")
    trades = []
    cells = []
    for engine in ["cvd_momentum", "orderflow_absorption"]:
        for symbol, frame in frames.items():
            result = simulate(frame, symbol=symbol, engine=engine, strict_real_delta=True,
                              fee_bps_per_side=4., funding_rate=.0001,
                              btc_frame=frames["BTCUSDT"] if symbol != "BTCUSDT" else None)
            rows = [{**t, "symbol": symbol, "engine": engine} for t in result["trades"]]
            trades.extend(rows)
            cell = {"symbol":symbol, "engine":engine, "n":len(rows), "net_r":result["net_r"], "pf":result["profit_factor"]}
            cells.append(cell)
            print(json.dumps(cell), flush=True)
            pd.DataFrame(trades).to_csv(OUT / "all_trades.csv", index=False)
    df = pd.DataFrame(trades)
    for c in ["entry_time", "exit_time"]:
        df[c] = pd.to_datetime(df[c], utc=True)
    good = {(c["symbol"],c["engine"]) for c in cells if c["net_r"] > 0 and c["pf"] and c["pf"] > 1.15}
    selected = df.loc[[ (s,e) in good for s,e in zip(df.symbol,df.engine)]].copy()
    selected = selected.sort_values("entry_time", kind="stable")
    original = pd.read_csv(ROOT / "data_cache/trawma_crypto_verified_trades.csv")
    for c in ["entry_time", "exit_time"]:
        original[c] = pd.to_datetime(original[c], utc=True)
    keys = ["symbol","engine","side","entry_time","exit_time"]
    match = selected.merge(original, on=keys, suffixes=("_new","_old"), how="outer", indicator=True)
    summary = {"selected": metrics(selected), "all_cells": metrics(df.sort_values("entry_time")),
               "cells":cells,"data":data_info,
               "original_ledger_rows":len(original), "match_counts":match["_merge"].value_counts().to_dict(),
               "max_net_r_difference":float((match.net_r_new-match.net_r_old).abs().max()),
               "selected_fee_r":float(selected.fee_r.sum()), "selected_funding_r":float(selected.funding_r.sum()),
               "selected_funding_events":int(selected.funding_events.sum()),
               "selected_gross_r":float((selected.net_r+selected.fee_r+selected.funding_r).sum())}
    # Same fills, extra per-side friction relative to 4bps. This holds selection,
    # risk and all orders fixed; it deliberately does not re-run the cost veto.
    summary["same_fill_cost_stress"] = []
    for extra_bps in [0,1,2,3,4,5]:
        stressed = selected.copy()
        stressed["net_r"] -= stressed.fee_r * extra_bps/4
        summary["same_fill_cost_stress"].append({"extra_bps_per_side":extra_bps, **metrics(stressed)})
    summary["break_even_extra_bps_per_side"] = float(selected.net_r.sum()/selected.fee_r.sum()*4)
    # Resample whole UTC days to preserve same-day cross-asset dependence.
    day_index = pd.date_range(selected.entry_time.min().normalize(), selected.entry_time.max().normalize(), freq="D")
    day = selected.groupby(selected.entry_time.dt.normalize()).net_r.sum().reindex(day_index, fill_value=0)
    rng = np.random.default_rng(20261023)
    bootstrap = day.to_numpy()[rng.integers(0,len(day),size=(20000,len(day)))].sum(axis=1)/len(selected)
    summary["selected_iid_day_bootstrap_mean_ci95"] = list(np.quantile(bootstrap,[.025,.975]))
    summary["selected_monthly_r"] = selected.groupby(selected.entry_time.dt.strftime("%Y-%m")).net_r.sum().to_dict()
    summary["selected_exit_reasons"] = selected.exit_reason.value_counts().to_dict()
    summary["selected_max_hold_hours"] = float((selected.exit_time-selected.entry_time).dt.total_seconds().max()/3600)
    summary["selected_exits_under_8h"] = int(((selected.exit_time-selected.entry_time).dt.total_seconds()<28800).sum())
    # Exits are bar-open timestamps in this engine. These are approximate 8h
    # settlement crossings and intentionally do not claim actual funding fees.
    summary["selected_under_8h_crossing_8h_boundary"] = int((((selected.exit_time-selected.entry_time).dt.total_seconds()<28800) & (selected.exit_time.dt.floor("8h")>selected.entry_time.dt.floor("8h"))).sum())
    selected.to_csv(OUT / "selected_trades.csv",index=False)
    (OUT / "summary.json").write_text(json.dumps(summary,indent=2,default=float),encoding="utf-8")
    print(json.dumps(summary,indent=2,default=float),flush=True)


if __name__ == "__main__":
    main()
