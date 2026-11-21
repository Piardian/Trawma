"""CLI Reporter for Trauma (TrawmaProject) Retrospective Benchmark & Macro Gate Records."""
from __future__ import annotations

from typing import Any

from pragma.benchmark_recorder import BenchmarkRecorder, PROJECT_ROOT


def generate_markdown_report(payload: dict[str, Any], macro_history_count: int) -> str:
    summary = payload.get("summary", {})
    cats = payload.get("categories", {})
    succ = cats.get("successful_entries", [])
    false_e = cats.get("false_entries", [])
    pending = cats.get("pending_Shadow", [])
    missed = cats.get("missed_opportunities", [])
    exit_breakdown = summary.get("exit_reasons_breakdown", {})
    rej_breakdown = summary.get("rejection_reasons_breakdown", {})

    lines = [
        "# TRAWMA (TRAUMA) — Gölge İşlem (Paper) & Makro Kapı Benchmark Raporu",
        "",
        f"- **Son Güncelleme (UTC):** `{payload.get('updated_at')}`",
        f"- **Veri Kaynağı:** `{payload.get('paper_path')}`",
        f"- **Kaydedilen Makro Kapı (`macro_bias_gate.json`) Snapshot Sayısı:** `{macro_history_count}`",
        "",
        "## 1. Genel Performans ve 5'li Benchmark Özeti",
        "",
        "| Kategori / Metrik | Değer | Açıklama |",
        "| :--- | :---: | :--- |",
        f"| **Kapanan Gölge İşlem** | `{summary.get('total_closed_trades', 0)}` | Tamamlanan sanal (paper) işlemler |",
        f"| **1. Başarılı Girişler (`successful_entries`)** | `{summary.get('successful_entries_count', 0)}` | Pozitif R ile kapanan işlemler |",
        f"| **2. Hatalı Girişler (`false_entries`)** | `{summary.get('false_entries_count', 0)}` | SL / Time-Stop / negatif R ile kapanan işlemler + hata teşhisi |",
        f"| **3. Doğru Redler (`correct_rejections`)** | `{summary.get('correct_rejections_count', 0)}` | Makro kapı veya CVD filtresiyle elenen sinyaller |",
        f"| **4. Kaçan Fırsatlar (`missed_opportunities`)** | `{summary.get('missed_opportunities_count', 0)}` | Güçlü Order-Flow sinyali olup makro veto yiyenler |",
        f"| **5. Açık Gölge İşlemler (`pending_Shadow`)** | `{summary.get('pending_shadow_count', 0)}` | Şu an açık takip edilen sanal işlemler |",
        f"| **Kazanma Oranı (Win Rate)** | `%{summary.get('win_rate_pct', 0.0):.1f}` | Pozitif kapanış oranı |",
        f"| **Toplam Brüt R** | `{summary.get('gross_r', summary.get('net_r', 0.0)):+.2f}R` | Maliyet öncesi brüt R getirisi |",
        f"| **Toplam Ağır Maliyet (Komisyon+Slipaj)** | `-{summary.get('cost_r', 0.0):.2f}R` | Gidiş-dönüş işlem maliyetleri |",
        f"| **Toplam Net R (Maliyet Sonrası)** | `{summary.get('net_r', 0.0):+.2f}R` | Kümülatif net R getirisi |",
        f"| **Toplam Net PnL ($)** | `${summary.get('net_pnl_usd', summary.get('net_r', 0.0) * 50.0):+.2f}` | $10.000 bakiye (%0.5 risk = $50/R) bazında |",
        "",
        "## 2. Kapanış Nedenleri (`exit_reason`) ve Red Dağılımı",
        "",
        "| Kapanış / Red Nedeni | Tip | Adet |",
        "| :--- | :---: | :---: |",
    ]
    for reason, cnt in sorted(exit_breakdown.items(), key=lambda x: -x[1]):
        lines.append(f"| `{reason}` | Kapanış | `{cnt}` |")
    for reason, cnt in sorted(rej_breakdown.items(), key=lambda x: -x[1]):
        lines.append(f"| `{reason}` | Red / Veto | `{cnt}` |")

    lines.extend([
        "",
        "## 3. Hatalı Girişler (`false_entries`) ve Geriye Dönük Hata Teşhisi",
        "",
        "| Tarih | Sembol (TF) | Yön | Çıkış Nedeni | Net R | Bar Sayısı | Makro Kapı | Hata Teşhisi |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ])
    if false_e:
        for item in false_e[-25:]:
            m_ctx = item.get("macro_context", {})
            diag = "; ".join(item.get("error_diagnosis", []))
            lines.append(
                f"| `{str(item.get('entry_time'))[:16]}` | **{item.get('symbol')}** (`{item.get('timeframe')}`) "
                f"| `{item.get('side')}` | `{item.get('exit_reason')}` | `{item.get('net_r', item.get('realized_r', 0.0)):+.2f}R` "
                f"| `{item.get('bars_held')}` | `{m_ctx.get('gate_direction')}` | {diag} |"
            )
    else:
        lines.append("| - | - | - | - | - | - | - | Hatalı giriş kaydı bulunmuyor |")

    lines.extend([
        "",
        "## 4. Başarılı Girişler (`successful_entries` — Son 25 İşlem)",
        "",
        "| Tarih | Sembol (TF) | Yön | Çıkış Nedeni | Net R | TP1 Alındı mı? | Bar Sayısı | Makro Kapı |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    if succ:
        for item in succ[-25:]:
            m_ctx = item.get("macro_context", {})
            lines.append(
                f"| `{str(item.get('entry_time'))[:16]}` | **{item.get('symbol')}** (`{item.get('timeframe')}`) "
                f"| `{item.get('side')}` | `{item.get('exit_reason')}` | `{item.get('net_r', item.get('realized_r', 0.0)):+.2f}R` "
                f"| `{'EVET' if item.get('tp1_taken') else 'HAYIR'}` | `{item.get('bars_held')}` "
                f"| `{m_ctx.get('gate_direction')}` |"
            )
    else:
        lines.append("| - | - | - | - | - | - | - | - |")

    if pending:
        lines.extend([
            "",
            "## 5. Açık Gölge İşlemler (`pending_Shadow`)",
            "",
            "| Sembol (TF) | Yön | Giriş Zamanı | Giriş Fiyatı | SL | TP1 / TP2 | Bar Sayısı |",
            "| :---: | :---: | :--- | :---: | :---: | :---: | :---: |",
        ])
        for p in pending:
            lines.append(
                f"| **{p.get('symbol')}** (`{p.get('timeframe')}`) | `{p.get('side')}` "
                f"| `{str(p.get('entry_time'))[:16]}` | `{p.get('entry_price')}` | `{p.get('stop_loss')}` "
                f"| `{p.get('tp1')} / {p.get('tp2')}` | `{p.get('bars_held')}` |"
            )

    if missed:
        lines.extend([
            "",
            "## 6. Makro Veto Nedeniyle Kaçan Fırsatlar (`missed_opportunities`)",
            "",
            "| Bar Zamanı | Sembol (TF) | Tetik Yönü | Veto Nedeni | Z-Score | Makro Kapı |",
            "| :--- | :---: | :---: | :--- | :---: | :---: |",
        ])
        for m in missed[-20:]:
            lines.append(
                f"| `{str(m.get('bar_time'))[:16]}` | **{m.get('symbol')}** (`{m.get('timeframe')}`) "
                f"| `{m.get('trigger_side')}` | `{m.get('reason')}` | `{m.get('z_score')}` | `{m.get('macro_gate')}` |"
            )

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    recorder = BenchmarkRecorder()
    payload = recorder.sync()
    macro_hist_count = 0
    if recorder.macro_history_path.exists():
        macro_hist_count = sum(1 for ln in recorder.macro_history_path.read_text(encoding="utf-8").splitlines() if ln.strip())
    report_md = generate_markdown_report(payload, macro_hist_count)
    report_path = PROJECT_ROOT / "TRAWMA_BENCHMARK_RAPOR.md"
    report_path.write_text(report_md, encoding="utf-8")
    print(f"[TRAWMA BENCHMARK] Synced -> {recorder.benchmark_records_path}")
    print(f"[TRAWMA BENCHMARK] Macro  -> {recorder.macro_records_path} (snapshots={macro_hist_count})")
    print(f"[TRAWMA BENCHMARK] Report -> {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
