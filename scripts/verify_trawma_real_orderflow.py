"""Trawma Real Order Flow Universe Test (Binance Futures Real Taker Delta).

Tests all crypto assets with genuine taker volume delta:
- LINKUSDT, SOLUSDT, BTCUSDT, ETHUSDT, AVAXUSDT, BNBUSDT, DOGEUSDT, XRPUSDT
- Modes: cvd_momentum, orderflow_absorption
- Strict Real Delta = True
- Fee = 4.0 bps taker, funding rate = 0.01% / 8h
- 16-bar Time-Stop, Friday Weekend Gap Close
"""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

TRAWMA_DIR = Path(r"C:\Users\piard\Desktop\TrawmaProject")
sys.path.insert(0, str(TRAWMA_DIR))

from pragma.backtest_engine import simulate_walk_forward
from pragma.data.binance_data import filter_closed_bars
from run_trawma_matrix import aggregate_m1

CACHE_DIR = TRAWMA_DIR / "data_cache"


def load_crypto(symbol: str, minutes: int = 15, count: int = 100000) -> pd.DataFrame:
    path = CACHE_DIR / f"binance_{symbol}_M1.csv"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path, parse_dates=["time"])
    df["time"] = pd.to_datetime(df["time"], utc=True)
    df = df.set_index("time").sort_index()
    df = df[~df.index.duplicated(keep="last")]
    df = filter_closed_bars(df, "M1")
    if len(df) > count:
        df = df.tail(count).copy()
    m_agg = aggregate_m1(df, minutes)
    return m_agg


def main():
    print("=" * 80)
    print("   TRAWMA REAL ORDER FLOW UNIVERSE (BINANCE FUTURES)")
    print("   Evaluating Genuine Taker Delta on 100k M1 (M15)")
    print("   Friction: 4.0 bps taker fee + Funding Rate (0.01%/8h)")
    print("=" * 80)

    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "LINKUSDT", "AVAXUSDT", "BNBUSDT", "DOGEUSDT", "XRPUSDT"]
    frames = {}
    
    print("\n[1] Loading Binance Futures M1 Data...")
    for s in symbols:
        df = load_crypto(s, minutes=15, count=100000)
        if not df.empty:
            frames[s] = df
            print(f"  -> {s:<10}: {len(df)} M15 bars ({df.index[0].strftime('%Y-%m-%d')} to {df.index[-1].strftime('%Y-%m-%d')})")
        else:
            print(f"  -> {s:<10}: Not available in cache")

    btc_frame = frames.get("BTCUSDT")

    engines = ["cvd_momentum", "orderflow_absorption"]
    results = []
    all_trades = []

    print("\n[2] Simulating Real Order Flow Engines...")
    for eng in engines:
        for s, df in frames.items():
            btc_lead = btc_frame if s != "BTCUSDT" else None
            res = simulate_walk_forward(
                df,
                symbol=s,
                engine=eng,
                strict_real_delta=True,
                fee_bps_per_side=4.0,
                funding_rate=0.0001,
                btc_frame=btc_lead,
                macro_bias=None,
            )
            trades = res.get("trades", [])
            n_tr = len(trades)
            if n_tr == 0:
                continue

            for t in trades:
                t["symbol"] = s
                t["engine"] = eng
                all_trades.append(t)

            net_r = sum(t["net_r"] for t in trades)
            wins = sum(1 for t in trades if t["net_r"] > 0)
            wr = (wins / n_tr) * 100
            pos = sum(t["net_r"] for t in trades if t["net_r"] > 0)
            neg = abs(sum(t["net_r"] for t in trades if t["net_r"] < 0))
            pf = (pos / neg) if neg > 0 else 999.0

            results.append({
                "symbol": s,
                "engine": eng,
                "trades": n_tr,
                "win_rate": wr,
                "net_r": net_r,
                "pf": pf,
            })
            print(f"  {s:<10} | {eng:<22} | N={n_tr:>3} | WR={wr:>5.1f}% | Net={net_r:>+6.2f}R | PF={pf:>4.2f}")

    # Summary table
    rdf = pd.DataFrame(results)
    rdf = rdf.sort_values(by="net_r", ascending=False)
    
    print("\n" + "=" * 80)
    print("RANKED TRAWMA REAL DELTA ENGINES")
    print("=" * 80)
    print(rdf.to_string(index=False))

    # Whitelist portfolio (Only positive engines)
    positive_results = [r for r in results if r["net_r"] > 0 and r["pf"] > 1.15]
    print("\n" + "=" * 80)
    print("QUALIFIED POSITIVE EDGE BASKET (PF > 1.15, Net R > 0)")
    print("=" * 80)
    pos_trades = [t for t in all_trades if any(p["symbol"] == t["symbol"] and p["engine"] == t["engine"] for p in positive_results)]
    
    if pos_trades:
        pdf = pd.DataFrame(pos_trades)
        pdf["entry_time"] = pd.to_datetime(pdf["entry_time"])
        pdf = pdf.sort_values(by="entry_time").reset_index(drop=True)
        
        n_p = len(pdf)
        net_p = pdf["net_r"].sum()
        wins_p = sum(1 for r in pdf["net_r"] if r > 0)
        wr_p = (wins_p / n_p) * 100
        pos_sum = sum(r for r in pdf["net_r"] if r > 0)
        neg_sum = abs(sum(r for r in pdf["net_r"] if r < 0))
        pf_p = pos_sum / neg_sum if neg_sum > 0 else 999.0
        
        mean_p = pdf["net_r"].mean()
        se_p = pdf["net_r"].std() / np.sqrt(n_p)
        t_p = mean_p / se_p if se_p > 0 else 0.0
        p_p = 2 * (1 - stats.t.cdf(abs(t_p), df=n_p - 1))
        
        eq_p = pdf["net_r"].cumsum()
        max_dd_p = (eq_p.cummax() - eq_p).max()
        
        print(f"Qualified Strategies: {len(positive_results)}")
        for p in positive_results:
            print(f"  * {p['symbol']} ({p['engine']}): {p['trades']} trades, Net R: {p['net_r']:+.2f}R, PF: {p['pf']:.2f}")
        print("-" * 50)
        print(f"Portfolio Total Trades : {n_p}")
        print(f"Win Rate               : {wr_p:.1f}%")
        print(f"Total Net R            : {net_p:+.2f} R")
        print(f"Profit Factor          : {pf_p:.2f}")
        print(f"Expectancy (Mean R)    : {mean_p:+.3f} R")
        print(f"t-statistic            : {t_p:.2f} (p = {p_p:.4f})")
        print(f"Max Drawdown           : {max_dd_p:.2f} R")

        # Save verified CSV ledger
        ledger_path = CACHE_DIR / "trawma_crypto_verified_trades.csv"
        cols = [c for c in ["symbol", "engine", "side", "entry_time", "exit_time", "net_r", "exit_reason", "tp1_taken", "divergence_type"] if c in pdf.columns]
        pdf[cols].to_csv(ledger_path, index=False)
        print(f"\n[Trade Ledger Exported] -> {ledger_path}")

if __name__ == "__main__":
    main()
