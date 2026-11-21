# TRAWMA (TRAUMA) — Gölge İşlem (Paper) & Makro Kapı Benchmark Raporu

- **Son Güncelleme (UTC):** `2026-11-14T19:36:17.193035+00:00`
- **Veri Kaynağı:** `C:\Users\piard\Desktop\TrawmaProject\artifacts\paper_positions.json`
- **Kaydedilen Makro Kapı (`macro_bias_gate.json`) Snapshot Sayısı:** `51`

## 1. Genel Performans ve 5'li Benchmark Özeti

| Kategori / Metrik | Değer | Açıklama |
| :--- | :---: | :--- |
| **Kapanan Gölge İşlem** | `58` | Tamamlanan sanal (paper) işlemler |
| **1. Başarılı Girişler (`successful_entries`)** | `24` | Pozitif R ile kapanan işlemler |
| **2. Hatalı Girişler (`false_entries`)** | `34` | SL / Time-Stop / negatif R ile kapanan işlemler + hata teşhisi |
| **3. Doğru Redler (`correct_rejections`)** | `181` | Makro kapı veya CVD filtresiyle elenen sinyaller |
| **4. Kaçan Fırsatlar (`missed_opportunities`)** | `0` | Güçlü Order-Flow sinyali olup makro veto yiyenler |
| **5. Açık Gölge İşlemler (`pending_Shadow`)** | `6` | Şu an açık takip edilen sanal işlemler |
| **Kazanma Oranı (Win Rate)** | `%41.4` | Pozitif kapanış oranı |
| **Toplam Brüt R** | `-2.75R` | Maliyet öncesi brüt R getirisi |
| **Toplam Ağır Maliyet (Komisyon+Slipaj)** | `-12.37R` | Gidiş-dönüş işlem maliyetleri |
| **Toplam Net R (Maliyet Sonrası)** | `-15.12R` | Kümülatif net R getirisi |
| **Toplam Net PnL ($)** | `$-755.84` | $10.000 bakiye (%0.5 risk = $50/R) bazında |

## 2. Kapanış Nedenleri (`exit_reason`) ve Red Dağılımı

| Kapanış / Red Nedeni | Tip | Adet |
| :--- | :---: | :---: |
| `SL` | Kapanış | `25` |
| `BE` | Kapanış | `13` |
| `TP2` | Kapanış | `10` |
| `TIME_STOP` | Kapanış | `10` |
| `MACRO_BLOCKED_NEUTRAL_RANGE` | Red / Veto | `161` |
| `MACRO_SIDE_MISMATCH` | Red / Veto | `20` |

## 3. Hatalı Girişler (`false_entries`) ve Geriye Dönük Hata Teşhisi

| Tarih | Sembol (TF) | Yön | Çıkış Nedeni | Net R | Bar Sayısı | Makro Kapı | Hata Teşhisi |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `2026-10-20T15:00` | **BTCUSDT** (`M15`) | `SHORT` | `SL` | `-1.15R` | `1` | `NEUTRAL_RANGE` | IMMEDIATE_SL_SWEEP (Girişten sonra 1 bar içinde hızlı SL — absorption seviyesi kırıldı) |
| `2026-10-20T15:15` | **XAUUSD** (`M5`) | `LONG` | `SL` | `-1.80R` | `1` | `NEUTRAL_RANGE` | IMMEDIATE_SL_SWEEP (Girişten sonra 1 bar içinde hızlı SL — absorption seviyesi kırıldı) |
| `2026-10-20T15:20` | **XAUUSD** (`M5`) | `LONG` | `SL` | `-1.69R` | `1` | `NEUTRAL_RANGE` | IMMEDIATE_SL_SWEEP (Girişten sonra 1 bar içinde hızlı SL — absorption seviyesi kırıldı) |
| `2026-10-20T21:30` | **BTCUSDT** (`M15`) | `SHORT` | `SL` | `-1.49R` | `2` | `NEUTRAL_RANGE` | IMMEDIATE_SL_SWEEP (Girişten sonra 2 bar içinde hızlı SL — absorption seviyesi kırıldı) |
| `2026-10-21T09:30` | **BTCUSDT** (`M15`) | `SHORT` | `SL` | `-1.31R` | `13` | `NEUTRAL_RANGE` | FULL_SL_HIT (13 bar sonra TP1 görülmeden SL oldu) |
| `2026-10-28T09:00` | **BTCUSDT** (`H1`) | `LONG` | `SL` | `-1.10R` | `4` | `NEUTRAL_RANGE` | FULL_SL_HIT (4 bar sonra TP1 görülmeden SL oldu) |
| `2026-10-28T13:00` | **BTCUSDT** (`H1`) | `SHORT` | `SL` | `-1.10R` | `7` | `NEUTRAL_RANGE` | FULL_SL_HIT (7 bar sonra TP1 görülmeden SL oldu) |
| `2026-10-28T20:00` | **BTCUSDT** (`H1`) | `LONG` | `SL` | `-1.07R` | `6` | `NEUTRAL_RANGE` | FULL_SL_HIT (6 bar sonra TP1 görülmeden SL oldu) |
| `2026-10-28T20:00` | **SOLUSDT** (`H1`) | `LONG` | `SL` | `-1.05R` | `6` | `NEUTRAL_RANGE` | FULL_SL_HIT (6 bar sonra TP1 görülmeden SL oldu) |
| `2026-10-28T21:00` | **DOGEUSDT** (`H1`) | `LONG` | `SL` | `-1.04R` | `5` | `BTC_CVD_DYNAMIC` | FULL_SL_HIT (5 bar sonra TP1 görülmeden SL oldu) |
| `2026-10-29T15:00` | **BTCUSDT** (`H1`) | `LONG` | `SL` | `-1.06R` | `6` | `NEUTRAL_RANGE` | FULL_SL_HIT (6 bar sonra TP1 görülmeden SL oldu) |
| `2026-11-04T16:00` | **SOLUSDT** (`H1`) | `LONG` | `TIME_STOP` | `-0.10R` | `20` | `NEUTRAL_RANGE` | TIME_STOP_EXPIRED (20 bar boyunca TP1 alınamadı, momentum sönümlendi: -0.10R Net) |
| `2026-11-07T16:00` | **BTCUSDT** (`H1`) | `SHORT` | `TIME_STOP` | `-0.80R` | `20` | `NEUTRAL_RANGE` | TIME_STOP_EXPIRED (20 bar boyunca TP1 alınamadı, momentum sönümlendi: -0.80R Net) |
| `2026-11-08T22:00` | **BTCUSDT** (`H1`) | `SHORT` | `SL` | `-1.08R` | `2` | `NEUTRAL_RANGE` | IMMEDIATE_SL_SWEEP (Girişten sonra 2 bar içinde hızlı SL — absorption seviyesi kırıldı) |
| `2026-11-08T22:00` | **SOLUSDT** (`H1`) | `SHORT` | `SL` | `-1.04R` | `2` | `NEUTRAL_RANGE` | IMMEDIATE_SL_SWEEP (Girişten sonra 2 bar içinde hızlı SL — absorption seviyesi kırıldı) |
| `2026-11-08T22:00` | **DOGEUSDT** (`H1`) | `SHORT` | `SL` | `-1.04R` | `2` | `BTC_CVD_DYNAMIC` | IMMEDIATE_SL_SWEEP (Girişten sonra 2 bar içinde hızlı SL — absorption seviyesi kırıldı) |
| `2026-11-10T13:30` | **SP500** (`M15`) | `LONG` | `SL` | `-1.72R` | `8` | `BTC_CVD_DYNAMIC` | FULL_SL_HIT (8 bar sonra TP1 görülmeden SL oldu) |
| `2026-11-10T16:00` | **BTCUSDT** (`H1`) | `SHORT` | `TIME_STOP` | `-0.64R` | `20` | `NEUTRAL_RANGE` | TIME_STOP_EXPIRED (20 bar boyunca TP1 alınamadı, momentum sönümlendi: -0.64R Net) |
| `2026-11-10T16:00` | **SOLUSDT** (`H1`) | `SHORT` | `TIME_STOP` | `-0.70R` | `20` | `NEUTRAL_RANGE` | TIME_STOP_EXPIRED (20 bar boyunca TP1 alınamadı, momentum sönümlendi: -0.70R Net) |
| `2026-11-10T16:00` | **DOGEUSDT** (`H1`) | `SHORT` | `TIME_STOP` | `-0.40R` | `20` | `BTC_CVD_DYNAMIC` | TIME_STOP_EXPIRED (20 bar boyunca TP1 alınamadı, momentum sönümlendi: -0.40R Net) |
| `2026-11-10T16:00` | **XRPUSDT** (`H1`) | `SHORT` | `TIME_STOP` | `-0.53R` | `20` | `BTC_CVD_DYNAMIC` | TIME_STOP_EXPIRED (20 bar boyunca TP1 alınamadı, momentum sönümlendi: -0.53R Net) |
| `2026-11-10T16:00` | **ETHUSDT** (`H1`) | `SHORT` | `TIME_STOP` | `-0.62R` | `20` | `BTC_CVD_DYNAMIC` | TIME_STOP_EXPIRED (20 bar boyunca TP1 alınamadı, momentum sönümlendi: -0.62R Net) |
| `2026-11-10T16:00` | **LTCUSDT** (`H1`) | `SHORT` | `TIME_STOP` | `-0.72R` | `20` | `BTC_CVD_DYNAMIC` | TIME_STOP_EXPIRED (20 bar boyunca TP1 alınamadı, momentum sönümlendi: -0.72R Net) |
| `2026-11-10T16:00` | **GBPAUD** (`M15`) | `SHORT` | `SL` | `-1.76R` | `1` | `BTC_CVD_DYNAMIC` | IMMEDIATE_SL_SWEEP (Girişten sonra 1 bar içinde hızlı SL — absorption seviyesi kırıldı) |
| `2026-11-12T12:00` | **LTCUSDT** (`H1`) | `SHORT` | `SL` | `-1.04R` | `9` | `BTC_CVD_DYNAMIC` | FULL_SL_HIT (9 bar sonra TP1 görülmeden SL oldu) |

## 4. Başarılı Girişler (`successful_entries` — Son 25 İşlem)

| Tarih | Sembol (TF) | Yön | Çıkış Nedeni | Net R | TP1 Alındı mı? | Bar Sayısı | Makro Kapı |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `2026-10-19T09:35` | **XAUUSD** (`M5`) | `LONG` | `TP2` | `+0.81R` | `EVET` | `5` | `NEUTRAL_RANGE` |
| `2026-10-19T14:15` | **BTCUSDT** (`M15`) | `SHORT` | `BE` | `+0.23R` | `EVET` | `3` | `NEUTRAL_RANGE` |
| `2026-10-20T15:55` | **XAUUSD** (`M5`) | `LONG` | `TP2` | `+1.05R` | `EVET` | `11` | `NEUTRAL_RANGE` |
| `2026-10-21T13:30` | **BTCUSDT** (`M15`) | `SHORT` | `BE` | `+0.15R` | `EVET` | `2` | `NEUTRAL_RANGE` |
| `2026-10-29T19:00` | **XRPUSDT** (`H1`) | `SHORT` | `TP2` | `+1.86R` | `EVET` | `6` | `BTC_CVD_DYNAMIC` |
| `2026-10-29T21:00` | **BTCUSDT** (`H1`) | `SHORT` | `BE` | `+0.60R` | `EVET` | `79` | `NEUTRAL_RANGE` |
| `2026-10-29T21:00` | **SOLUSDT** (`H1`) | `SHORT` | `BE` | `+0.62R` | `EVET` | `7` | `NEUTRAL_RANGE` |
| `2026-10-29T21:00` | **DOGEUSDT** (`H1`) | `SHORT` | `BE` | `+0.62R` | `EVET` | `7` | `BTC_CVD_DYNAMIC` |
| `2026-11-02T16:00` | **BTCUSDT** (`H1`) | `SHORT` | `BE` | `+0.57R` | `EVET` | `21` | `NEUTRAL_RANGE` |
| `2026-11-04T15:00` | **BTCUSDT** (`H1`) | `LONG` | `BE` | `+0.60R` | `EVET` | `24` | `NEUTRAL_RANGE` |
| `2026-11-04T15:00` | **DOGEUSDT** (`H1`) | `LONG` | `TIME_STOP` | `+0.08R` | `HAYIR` | `20` | `BTC_CVD_DYNAMIC` |
| `2026-11-04T15:00` | **XRPUSDT** (`H1`) | `LONG` | `TIME_STOP` | `+0.03R` | `HAYIR` | `20` | `BTC_CVD_DYNAMIC` |
| `2026-11-05T15:00` | **SOLUSDT** (`H1`) | `SHORT` | `TP2` | `+1.87R` | `EVET` | `79` | `NEUTRAL_RANGE` |
| `2026-11-05T15:00` | **DOGEUSDT** (`H1`) | `SHORT` | `TP2` | `+1.86R` | `EVET` | `9` | `BTC_CVD_DYNAMIC` |
| `2026-11-05T18:00` | **XRPUSDT** (`H1`) | `SHORT` | `TP2` | `+1.87R` | `EVET` | `34` | `BTC_CVD_DYNAMIC` |
| `2026-11-06T14:00` | **BTCUSDT** (`H1`) | `SHORT` | `BE` | `+0.57R` | `EVET` | `3` | `NEUTRAL_RANGE` |
| `2026-11-07T21:00` | **DOGEUSDT** (`H1`) | `SHORT` | `BE` | `+0.56R` | `EVET` | `16` | `BTC_CVD_DYNAMIC` |
| `2026-11-08T22:00` | **XRPUSDT** (`H1`) | `SHORT` | `BE` | `+0.61R` | `EVET` | `15` | `BTC_CVD_DYNAMIC` |
| `2026-11-10T11:00` | **SOLUSDT** (`H1`) | `SHORT` | `BE` | `+0.60R` | `EVET` | `4` | `NEUTRAL_RANGE` |
| `2026-11-12T12:00` | **BTCUSDT** (`H1`) | `SHORT` | `TP2` | `+1.83R` | `EVET` | `13` | `SHORT_ONLY` |
| `2026-11-12T12:00` | **SOLUSDT** (`H1`) | `SHORT` | `TP2` | `+1.86R` | `EVET` | `16` | `NEUTRAL_RANGE` |
| `2026-11-12T12:00` | **DOGEUSDT** (`H1`) | `SHORT` | `BE` | `+0.61R` | `EVET` | `10` | `BTC_CVD_DYNAMIC` |
| `2026-11-12T12:00` | **ETHUSDT** (`H1`) | `SHORT` | `TP2` | `+1.85R` | `EVET` | `16` | `BTC_CVD_DYNAMIC` |
| `2026-11-13T16:00` | **SOLUSDT** (`H1`) | `SHORT` | `TP2` | `+1.88R` | `EVET` | `24` | `NEUTRAL_RANGE` |

## 5. Açık Gölge İşlemler (`pending_Shadow`)

| Sembol (TF) | Yön | Giriş Zamanı | Giriş Fiyatı | SL | TP1 / TP2 | Bar Sayısı |
| :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| **XRPUSDT** (`H1`) | `SHORT` | `2026-11-13T16:00` | `1.0202` | `1.0202` | `0.9791794285714285 / 0.9413142857142855` | `27` |
| **BTCUSDT** (`H1`) | `SHORT` | `2026-11-14T15:00` | `65889.7` | `67175.80428571429` | `64217.76442857143 / 62674.43928571429` | `4` |
| **DOGEUSDT** (`H1`) | `SHORT` | `2026-11-14T15:00` | `0.06129` | `0.06310185714285714` | `0.058934585714285705 / 0.056760357142857126` | `4` |
| **ETHUSDT** (`H1`) | `SHORT` | `2026-11-14T15:00` | `1853.03` | `1901.3734285714286` | `1790.1835428571428 / 1732.1714285714286` | `4` |
| **LTCUSDT** (`H1`) | `SHORT` | `2026-11-14T15:00` | `46.48` | `47.853428571428566` | `44.69454285714286 / 43.046428571428564` | `4` |
| **SOLUSDT** (`H1`) | `SHORT` | `2026-11-14T17:00` | `72.37` | `74.50085714285714` | `69.59988571428572 / 67.04285714285714` | `2` |
