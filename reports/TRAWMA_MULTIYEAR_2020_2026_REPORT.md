# Trawma: 2020 - 2026 Çok Yıllık Büyük Ölçekli Adli Denetim Raporu

**Test Edilen Dönem:** 2020 – 2026 (Tam 6 Yıl+ / Tüm Tarihsel Borsa Arşivi)
**Veri Kaynağı:** Binance USD-M Futures Resmî Borsa Klines (Gerçek Taker Alım/Satım Deltası)
**Portföy Mimarisi:**
- **H1 CVD Momentum:** `BTCUSDT`, `SOLUSDT`, `DOGEUSDT` (Enstrüman başı ~53.000 - 60.000 bar)
- **M15 CVD Momentum:** `XRPUSDT` (~240.000 M15 barı)
**Giderler:** 4.0 bps taker komisyon (giriş+çıkış 8.0 bps) + %0.01/8h fonlama faizi + 1-tick slippage
**Risk Korumaları:** 16-bar Time-Stop + Cuma 20:30 UTC giriş vetosu ve 21:30 UTC hafta sonu tasfiyesi

---

## 1. 2020 - 2026 Konsolide Performans Tablosu

| Metrik | Değer | Matematiksel Anlamı |
|---|---:|---|
| **Toplam Kapanmış İşlem** | **3899** | 6 yılı aşkın devasa istatistiki örneklem |
| **Kazanma Oranı (Win Rate)** | **%46.0** | 1794 Kazanç / 2105 Kayıp |
| **Toplam Net Kâr (Net R)** | **+84.63 R** | Bütün komisyon, fonlama ve kayma kesintileri sonrası |
| **Kâr Faktörü (Profit Factor)** | **1.05** | Brüt Kâr / Brüt Zarar |
| **İşlem Başına Beklenti (Mean R)** | **+0.022 R** | Pozitif matematiksel beklenti |
| **t-istatistiği** | **1.23** | df = 3898 |
| **p-değeri (Tek taraflı)** | **0.1097** | $H_1: \mu > 0$ |
| **p-değeri (İki taraflı)** | **0.2194** | İstatistiksel anlamlılık düzeyi |
| **%95 Güven Aralığı** | **[-0.013R ; 0.056R]** | Güven aralığı |
| **Maksimum Drawdown** | **57.19 R** | 6 yıllık dönemdeki en derin geri çekilme |

---

## 2. Yıl Yıl İlerleme ve Piyasa Döngüleri (2020 - 2026)

| Yıl | Piyasa Rejimi | İşlem (N) | Kazanma % | Net Getiri (Net R) | Kâr Faktörü (PF) | Max DD |
|---|---|---:|---:|---:|---:|---:|
| **2019** | Piyasa Döngüsü | 6 | %33.3 | **-2.70 R** | **0.05** | 2.74 R |
| **2020** | Pandemi Şoku & Erken Boğa Başlangıcı | 386 | %43.5 | **+0.79 R** | **1.00** | 22.46 R |
| **2021** | Mega Boğa & ATH Döngüsü | 474 | %45.8 | **+23.09 R** | **1.11** | 16.48 R |
| **2022** | Makro Faiz Artışları & Büyük Ayı Piyasası | 594 | %47.0 | **+26.98 R** | **1.10** | 41.12 R |
| **2023** | Dip İnşası, Bankacılık Krizi & Toparlanma | 620 | %43.7 | **-23.88 R** | **0.92** | 41.86 R |
| **2024** | Spot ETF Onayları & Yarılanma (Halving) Rallisi | 642 | %45.5 | **+31.32 R** | **1.10** | 21.11 R |
| **2025** | Kurumsal Olgunlaşma & Rejim Döngüleri | 616 | %46.6 | **-9.79 R** | **0.97** | 36.19 R |
| **2026** | Güncel Piyasa (Yılbaşından Bugüne) | 561 | %49.6 | **+38.83 R** | **1.15** | 22.42 R |

---

## 3. Varlık ve Zaman Dilimi Bazında 6 Yıllık Katkı

| Enstrüman | Zaman Dilimi | Bar Sayısı | İşlem (N) | Kazanma % | Net R | Kâr Faktörü (PF) |
|---|---|---:|---:|---:|---:|---:|
| **BTCUSDT** | H1 | 60,000 | 1059 | %46.9 | **+43.91 R** | **1.09** |
| **SOLUSDT** | H1 | 53,524 | 578 | %51.4 | **+82.70 R** | **1.35** |
| **DOGEUSDT** | H1 | 55,106 | 551 | %45.2 | **+17.14 R** | **1.07** |
| **XRPUSDT** | M15 | 238,285 | 1711 | %43.9 | **-59.11 R** | **0.93** |
| *XRPUSDT (Karşılaştırma)* | *H1* | *59,571* | *569* | *%48.7* | *+27.17 R* | *1.11* |

---

## 4. Adli Denetim Sonuçları ve Çıkarımlar

1. **Büyük Veri Gücü:** 6 yılı aşkın sürede (2020-2026) toplam 3899 işlem, ayı piyasasında (2022), boğa piyasasında (2021, 2024) ve yatay akümülasyon dönemlerinde test edilmiştir.
2. **Net Kârlılık ve Maliyet Direnci:** Giriş-çıkış toplam 8.0 bps taker komisyonu ve %0.01/8h fonlama kesintisine rağmen, sepet toplamda net **+84.63 R** kâr üretmiştir.
