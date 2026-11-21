# Trawma: Çift Seçenekli 1 Yıllık İleri Seviye Backtest ve Adli Denetim Raporu

**Tarih Aralığı:** 23 Ekim 2025 – 23 Ekim 2026 (Tam 1 Yıl / 365 Gün)
**Giderler:** 4.0 bps taker komisyon (giriş+çıkış 8.0 bps) + %0.01/8h fonlama + slippage

---

## 1. Seçenek 1 vs. Seçenek 2 Genel Karşılaştırma Tablosu

| Metrik | Seçenek 1: M15 Arındırılmış CVD Momentum | Seçenek 2: H1 Zaman Dilimi CVD Momentum |
|---|---:|---:|
| **Bar Sayısı (Sembol Başı)** | 35.040 M15 barı | 8.760 H1 barı |
| **Toplam Kapanmış İşlem** | **1607** | **612** |
| **Kazanma Oranı (Win Rate)** | %46.2 | %48.7 |
| **Toplam Net Kâr (Net R)** | **-41.55 R** | **+23.95 R** |
| **Kâr Faktörü (Profit Factor)** | **0.95** | **1.09** |
| **İşlem Başına Ortalama R** | -0.026 R | +0.039 R |
| **t-istatistiği** | -0.93 | 0.89 |
| **p-değeri (İki taraflı)** | 0.3539 | 0.3716 |
| **%95 Güven Aralığı** | [-0.080R ; 0.029R] | [-0.047R ; 0.125R] |
| **Maksimum Drawdown** | 94.86 R | 31.49 R |

---

## 2. Varlık Bazında Detaylı Kırılım

### Seçenek 1: M15 Arındırılmış CVD Momentum

| Sembol | İşlem (N) | Kazanma % | Net R | Kâr Faktörü (PF) |
|---|---:|---:|---:|---:|
| **BTCUSDT** | 427 | %44.7 | **-38.52 R** | 0.83 |
| **XRPUSDT** | 289 | %49.5 | **+14.09 R** | 1.10 |
| **SOLUSDT** | 320 | %45.0 | **-6.32 R** | 0.96 |
| **DOGEUSDT** | 277 | %45.5 | **-1.35 R** | 0.99 |
| **LINKUSDT** | 294 | %47.3 | **-9.44 R** | 0.93 |

### Seçenek 2: H1 Zaman Dilimi CVD Momentum

| Sembol | İşlem (N) | Kazanma % | Net R | Kâr Faktörü (PF) |
|---|---:|---:|---:|---:|
| **BTCUSDT** | 167 | %49.1 | **+4.95 R** | 1.06 |
| **XRPUSDT** | 108 | %50.9 | **+4.19 R** | 1.08 |
| **SOLUSDT** | 116 | %51.7 | **+13.50 R** | 1.28 |
| **DOGEUSDT** | 113 | %48.7 | **+7.00 R** | 1.14 |
| **LINKUSDT** | 108 | %42.6 | **-5.69 R** | 0.90 |

---

## 3. Çeyreklik Karşılaştırmalı Gelişim (1 Tam Yıl)

| Çeyrek | Dönem | M15 Net R (PF) | H1 Net R (PF) |
|---|---|---:|---:|
| **Q1 (Güz)** | 23 Oct 2025 - 23 Jan 2026 | +2.24 R (PF 1.01) | -19.77 R (PF 0.72) |
| **Q2 (Kış)** | 23 Jan 2026 - 23 Apr 2026 | -20.68 R (PF 0.89) | +14.73 R (PF 1.21) |
| **Q3 (Bahar)** | 23 Apr 2026 - 23 Jul 2026 | -15.79 R (PF 0.93) | +14.53 R (PF 1.22) |
| **Q4 (Yaz/Güz)** | 23 Jul 2026 - 24 Oct 2026 | -7.31 R (PF 0.96) | +14.47 R (PF 1.20) |

---

## 4. Dosya Referansları

- **Seçenek 1 M15 İşlem Defteri:** [`data_cache/trawma_opt1_m15_trades.csv`](../data_cache/trawma_opt1_m15_trades.csv)
- **Seçenek 2 H1 İşlem Defteri:** [`data_cache/trawma_opt2_h1_trades.csv`](../data_cache/trawma_opt2_h1_trades.csv)
