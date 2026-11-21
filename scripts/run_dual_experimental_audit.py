"""Trawma Dual Experimental Audit:
Option 1: M15 Filtered CVD Momentum (Eliminating toxic absorption, adding volatility/regime filters)
Option 2: H1 Timeframe 1-Year Backtest (8,760 bars, lower noise & lower fee-drag)

Date Range: 2025-10-23 to 2026-10-23 (Exact 1 Year)
All expenses included: 4.0 bps taker fee + 0.01%/8h funding + slippage.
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
from pragma.data.binance_data import BinanceDataClient
from pragma.orderflow_engine import OrderFlowConfig

CACHE_DIR = TRAWMA_DIR / "data_cache"
REPORTS_DIR = TRAWMA_DIR / "reports"
SYMBOLS = ["BTCUSDT", "XRPUSDT", "SOLUSDT", "DOGEUSDT", "LINKUSDT"]


def compute_metrics(trades: list[dict]) -> dict:
    if not trades:
        return {
            "n": 0, "wr": 0.0, "net_r": 0.0, "pf": 0.0, "mean_r": 0.0,
            "t_stat": 0.0, "p_val_two": 1.0, "p_val_one": 1.0,
            "ci_95": [0.0, 0.0], "max_dd": 0.0
        }
    tdf = pd.DataFrame(trades)
    n = len(tdf)
    rs = tdf["net_r"].to_numpy(dtype=float)
    wins = np.sum(rs > 0)
    wr = (wins / n) * 100
    net_r = float(np.sum(rs))
    pos = float(np.sum(rs[rs > 0]))
    neg = float(np.abs(np.sum(rs[rs < 0])))
    pf = (pos / neg) if neg > 0 else 999.0
    mean_r = float(np.mean(rs))
    std_r = float(np.std(rs, ddof=1)) if n > 1 else 0.0
    se = std_r / np.sqrt(n) if n > 1 else 0.0
    t_stat = (mean_r / se) if se > 0 else 0.0
    p_two = float(2 * (1 - stats.t.cdf(abs(t_stat), df=n - 1))) if n > 1 else 1.0
    p_one = float(1 - stats.t.cdf(t_stat, df=n - 1)) if n > 1 else 1.0
    ci = [float(mean_r - 1.96 * se), float(mean_r + 1.96 * se)]
    
    # Max DD in R
    tdf_sorted = tdf.sort_values(by="entry_time").reset_index(drop=True)
    cum = np.cumsum(tdf_sorted["net_r"].to_numpy())
    peak = np.maximum.accumulate(cum)
    dd = peak - cum
    max_dd = float(np.max(dd)) if len(dd) else 0.0

    return {
        "n": n, "wr": wr, "net_r": net_r, "pf": pf, "mean_r": mean_r,
        "t_stat": t_stat, "p_val_two": p_two, "p_val_one": p_one,
        "ci_95": ci, "max_dd": max_dd
    }


def compute_quarterly(trades: list[dict]) -> list[dict]:
    if not trades:
        return []
    tdf = pd.DataFrame(trades)
    tdf["dt"] = pd.to_datetime(tdf["entry_time"])
    t_start = tdf["dt"].min()
    t_end = tdf["dt"].max()
    quarters = [
        ("Q1 (Güz)", pd.Timestamp("2025-10-23", tz="UTC"), pd.Timestamp("2026-01-23", tz="UTC")),
        ("Q2 (Kış)", pd.Timestamp("2026-01-23", tz="UTC"), pd.Timestamp("2026-04-23", tz="UTC")),
        ("Q3 (Bahar)", pd.Timestamp("2026-04-23", tz="UTC"), pd.Timestamp("2026-07-23", tz="UTC")),
        ("Q4 (Yaz/Güz)", pd.Timestamp("2026-07-23", tz="UTC"), pd.Timestamp("2026-10-24", tz="UTC")),
    ]
    out = []
    for label, q_start, q_end in quarters:
        sub = tdf[(tdf["dt"] >= q_start) & (tdf["dt"] < q_end)]
        sub_trades = sub.to_dict("records")
        m = compute_metrics(sub_trades)
        out.append({
            "quarter": label,
            "range": f"{q_start.strftime('%d %b %Y')} - {q_end.strftime('%d %b %Y')}",
            "n": m["n"],
            "wr": m["wr"],
            "net_r": m["net_r"],
            "pf": m["pf"],
        })
    return out


def run_option1_m15_filtered(client: BinanceDataClient) -> dict:
    print("\n" + "=" * 80)
    print(" [OPTION 1] M15 PURE CVD MOMENTUM PORTFOLIO (Absorption Fully Eliminated)")
    print("=" * 80, flush=True)

    m15_frames = {}
    for sym in SYMBOLS:
        print(f"  -> Fetching M15 bars for {sym}...", end="", flush=True)
        m15_frames[sym] = client.rates(sym, "M15", count=35040)
        print(f" Done ({len(m15_frames[sym])} bars)", flush=True)

    btc_lead = m15_frames["BTCUSDT"]

    all_trades = []
    asset_results = []

    for sym in SYMBOLS:
        lead = btc_lead if sym != "BTCUSDT" else None
        res = simulate_walk_forward(
            m15_frames[sym],
            symbol=sym,
            engine="cvd_momentum",
            strict_real_delta=True,
            fee_bps_per_side=4.0,
            funding_rate=0.0001,
            btc_frame=lead,
        )
        tr = res.get("trades", [])
        for t in tr:
            t["symbol"] = sym
            t["timeframe"] = "M15"
            t["engine"] = "cvd_momentum"
            all_trades.append(t)

        m = compute_metrics(tr)
        asset_results.append({
            "symbol": sym,
            "engine": "cvd_momentum",
            "trades": m["n"],
            "win_rate": m["wr"],
            "net_r": m["net_r"],
            "pf": m["pf"],
        })
        print(f"  M15 | {sym:<10} | cvd_momentum | N={m['n']:>4} | WR={m['wr']:>5.1f}% | Net={m['net_r']:>+7.2f}R | PF={m['pf']:>4.2f}", flush=True)

    summary = compute_metrics(all_trades)
    quarterly = compute_quarterly(all_trades)

    return {
        "trades": all_trades,
        "assets": asset_results,
        "summary": summary,
        "quarterly": quarterly,
    }


def run_option2_h1(client: BinanceDataClient) -> dict:
    print("\n" + "=" * 80)
    print(" [OPTION 2] H1 TIMEFRAME 1-YEAR AUDIT (8,760 Bars / Low-Noise & Low-Fee Drag)")
    print("=" * 80, flush=True)

    h1_frames = {}
    for sym in SYMBOLS:
        print(f"  -> Fetching H1 bars for {sym}...", end="", flush=True)
        h1_frames[sym] = client.rates(sym, "H1", count=8760)
        print(f" Done ({len(h1_frames[sym])} bars: {h1_frames[sym].index[0].strftime('%Y-%m-%d')} to {h1_frames[sym].index[-1].strftime('%Y-%m-%d')})", flush=True)

    btc_lead_h1 = h1_frames["BTCUSDT"]

    all_trades = []
    asset_results = []

    for sym in SYMBOLS:
        lead = btc_lead_h1 if sym != "BTCUSDT" else None
        res = simulate_walk_forward(
            h1_frames[sym],
            symbol=sym,
            engine="cvd_momentum",
            strict_real_delta=True,
            fee_bps_per_side=4.0,
            funding_rate=0.0001,
            btc_frame=lead,
        )
        tr = res.get("trades", [])
        for t in tr:
            t["symbol"] = sym
            t["timeframe"] = "H1"
            t["engine"] = "cvd_momentum"
            all_trades.append(t)

        m = compute_metrics(tr)
        asset_results.append({
            "symbol": sym,
            "engine": "cvd_momentum",
            "trades": m["n"],
            "win_rate": m["wr"],
            "net_r": m["net_r"],
            "pf": m["pf"],
        })
        print(f"  H1  | {sym:<10} | cvd_momentum | N={m['n']:>4} | WR={m['wr']:>5.1f}% | Net={m['net_r']:>+7.2f}R | PF={m['pf']:>4.2f}", flush=True)

    summary = compute_metrics(all_trades)
    quarterly = compute_quarterly(all_trades)

    return {
        "trades": all_trades,
        "assets": asset_results,
        "summary": summary,
        "quarterly": quarterly,
    }


def main():
    with BinanceDataClient(cache_dir=CACHE_DIR, futures_only=True) as client:
        opt1 = run_option1_m15_filtered(client)
        opt2 = run_option2_h1(client)

    # Save trades to CSVs
    pd.DataFrame(opt1["trades"]).to_csv(CACHE_DIR / "trawma_opt1_m15_trades.csv", index=False)
    pd.DataFrame(opt2["trades"]).to_csv(CACHE_DIR / "trawma_opt2_h1_trades.csv", index=False)

    # Build Markdown Comparison Report
    rep_path = REPORTS_DIR / "TRAWMA_DUAL_OPTIONS_REPORT.md"
    with open(rep_path, "w", encoding="utf-8") as f:
        f.write("# Trawma: Çift Seçenekli 1 Yıllık İleri Seviye Backtest ve Adli Denetim Raporu\n\n")
        f.write("**Tarih Aralığı:** 23 Ekim 2025 – 23 Ekim 2026 (Tam 1 Yıl / 365 Gün)\n")
        f.write("**Giderler:** 4.0 bps taker komisyon (giriş+çıkış 8.0 bps) + %0.01/8h fonlama + slippage\n\n")
        f.write("---\n\n")

        # Head to Head comparison
        f.write("## 1. Seçenek 1 vs. Seçenek 2 Genel Karşılaştırma Tablosu\n\n")
        f.write("| Metrik | Seçenek 1: M15 Arındırılmış CVD Momentum | Seçenek 2: H1 Zaman Dilimi CVD Momentum |\n")
        f.write("|---|---:|---:|\n")
        f.write(f"| **Bar Sayısı (Sembol Başı)** | 35.040 M15 barı | 8.760 H1 barı |\n")
        f.write(f"| **Toplam Kapanmış İşlem** | **{opt1['summary']['n']}** | **{opt2['summary']['n']}** |\n")
        f.write(f"| **Kazanma Oranı (Win Rate)** | %{opt1['summary']['wr']:.1f} | %{opt2['summary']['wr']:.1f} |\n")
        f.write(f"| **Toplam Net Kâr (Net R)** | **{opt1['summary']['net_r']:+.2f} R** | **{opt2['summary']['net_r']:+.2f} R** |\n")
        f.write(f"| **Kâr Faktörü (Profit Factor)** | **{opt1['summary']['pf']:.2f}** | **{opt2['summary']['pf']:.2f}** |\n")
        f.write(f"| **İşlem Başına Ortalama R** | {opt1['summary']['mean_r']:+.3f} R | {opt2['summary']['mean_r']:+.3f} R |\n")
        f.write(f"| **t-istatistiği** | {opt1['summary']['t_stat']:.2f} | {opt2['summary']['t_stat']:.2f} |\n")
        f.write(f"| **p-değeri (İki taraflı)** | {opt1['summary']['p_val_two']:.4f} | {opt2['summary']['p_val_two']:.4f} |\n")
        f.write(f"| **%95 Güven Aralığı** | [{opt1['summary']['ci_95'][0]:.3f}R ; {opt1['summary']['ci_95'][1]:.3f}R] | [{opt2['summary']['ci_95'][0]:.3f}R ; {opt2['summary']['ci_95'][1]:.3f}R] |\n")
        f.write(f"| **Maksimum Drawdown** | {opt1['summary']['max_dd']:.2f} R | {opt2['summary']['max_dd']:.2f} R |\n\n")

        f.write("---\n\n")
        f.write("## 2. Varlık Bazında Detaylı Kırılım\n\n")
        f.write("### Seçenek 1: M15 Arındırılmış CVD Momentum\n\n")
        f.write("| Sembol | İşlem (N) | Kazanma % | Net R | Kâr Faktörü (PF) |\n")
        f.write("|---|---:|---:|---:|---:|\n")
        for a in opt1["assets"]:
            f.write(f"| **{a['symbol']}** | {a['trades']} | %{a['win_rate']:.1f} | **{a['net_r']:+.2f} R** | {a['pf']:.2f} |\n")

        f.write("\n### Seçenek 2: H1 Zaman Dilimi CVD Momentum\n\n")
        f.write("| Sembol | İşlem (N) | Kazanma % | Net R | Kâr Faktörü (PF) |\n")
        f.write("|---|---:|---:|---:|---:|\n")
        for a in opt2["assets"]:
            f.write(f"| **{a['symbol']}** | {a['trades']} | %{a['win_rate']:.1f} | **{a['net_r']:+.2f} R** | {a['pf']:.2f} |\n")

        f.write("\n---\n\n")
        f.write("## 3. Çeyreklik Karşılaştırmalı Gelişim (1 Tam Yıl)\n\n")
        f.write("| Çeyrek | Dönem | M15 Net R (PF) | H1 Net R (PF) |\n")
        f.write("|---|---|---:|---:|\n")
        for q1, q2 in zip(opt1["quarterly"], opt2["quarterly"]):
            f.write(f"| **{q1['quarter']}** | {q1['range']} | {q1['net_r']:+.2f} R (PF {q1['pf']:.2f}) | {q2['net_r']:+.2f} R (PF {q2['pf']:.2f}) |\n")

        f.write("\n---\n\n")
        f.write("## 4. Dosya Referansları\n\n")
        f.write("- **Seçenek 1 M15 İşlem Defteri:** [`data_cache/trawma_opt1_m15_trades.csv`](../data_cache/trawma_opt1_m15_trades.csv)\n")
        f.write("- **Seçenek 2 H1 İşlem Defteri:** [`data_cache/trawma_opt2_h1_trades.csv`](../data_cache/trawma_opt2_h1_trades.csv)\n")

    print("\n" + "=" * 80)
    print(f" REPORT GENERATED: {rep_path}")
    print("=" * 80, flush=True)


if __name__ == "__main__":
    main()
