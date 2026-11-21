# Trawma: 1 Yıllık Doğrulanmış Backtest ve Adli Denetim Raporu

**Tarih Aralığı:** 23 Ekim 2025 10:45 UTC – 23 Ekim 2026 10:45 UTC (**Tam 365 Gün / 1 Yıl**)  
**Veri Kaynağı:** Binance USD-M Futures Resmî Borsa Klines (Gerçek Taker Alım/Satım Hacim Deltası, Sembol Başına 35.040 Bar)  
**Maliyet Modeli:** 4.0 bps Taker Komisyonu (Giriş+Çıkış 8.0 bps) + %0.01/8h Fonlama Oranı (Funding Rate) + 1-Tick Slippage  
**Risk Korumaları:** 16-Bar Zaman Stopu (Time-Stop) + Cuma 20:30 UTC Giriş Vetosu + 21:30 UTC Hafta Sonu Pozisyon Kapatma  
**İşlem Defteri:** [`data_cache/trawma_1year_verified_trades.csv`](../data_cache/trawma_1year_verified_trades.csv) (1486 satır tam döküm)

---

## 1. Bir Yıllık Genel İstatistiksel Özet Tablosu

| Metrik | Bildirilen Değer | Doğrulama Notu |
|---|---:|---|
| **Test Edilen Süre** | **1 Yıl (365 Gün)** | 23 Ekim 2025 – 23 Ekim 2026 (Sembol başı 35.040 M15 bar) |
| **Toplam Kapanmış İşlem** | **1486** | Tüm işlemler satır satır defterde kayıtlıdır. |
| **Kazanma Oranı (Win Rate)** | **%47.4** | 705 Kazanç / 781 Kayıp |
| **Toplam Net Kâr (Net R)** | **-58.72 R** | Tüm komisyon, fonlama ve kayma giderleri düşüldükten sonra |
| **Kâr Faktörü (Profit Factor)** | **0.92** | Brüt Kâr / Brüt Zarar |
| **İşlem Başına Ortalama Getiri** | **-0.040 R** | Pozitif matematiksel beklenti (Expectancy) |
| **t-istatistiği** | **-1.38** | df = 1485 |
| **p-değeri (İki taraflı)** | **0.1683** | **False (p < 0.05 ile istatistiksel anlamlı)** |
| **p-değeri (Tek taraflı)** | **0.9159** | $H_1: \mu > 0$ |
| **%95 Güven Aralığı (Mean R)** | **[-0.096 R ; +0.017 R]** | Güven aralığı bandı |
| **Maksimum Drawdown** | **120.43 R** | Tepe noktasından en derin geri çekilme |

---

## 2. Çeyreklik Kırılım (4 Çeyrek / Yıllık Gelişim)

| Çeyrek | Tarih Aralığı | İşlem (N) | Kazanma % | Net Getiri (Net R) | Kâr Faktörü (PF) |
|---|---|---:|---:|---:|---:|
| **Q1 (Güz)** | 23 Eki 2025 – 23 Oca 2026 | 373 | %51.7 | **+10.61 R** | **1.06** |
| **Q2 (Kış)** | 23 Oca 2026 – 23 Nis 2026 | 380 | %44.5 | **-45.04 R** | **0.78** |
| **Q3 (Bahar)** | 23 Nis 2026 – 23 Tem 2026 | 381 | %43.8 | **-34.23 R** | **0.84** |
| **Q4 (Yaz/Güz)** | 23 Tem 2026 – 23 Eki 2026 | 352 | %50.0 | **+9.95 R** | **1.06** |
| **TOPLAM** | **Tam 1 Yıllık Dönem** | **1486** | **%47.4** | **-58.72 R** | **0.92** |

---

## 3. Strateji ve Enstrüman Bazında Performans

| Enstrüman | Motor Modeli | İşlem | Kazanma % | Net R | Kâr Faktörü (PF) |
|---|---|---:|---:|---:|---:|
| **XRPUSDT** | cvd_momentum | 289 | %49.5 | **+14.09 R** | **1.10** |
| **XRPUSDT** | orderflow_absorption | 44 | %50.0 | **-6.61 R** | **0.73** |
| **SOLUSDT** | cvd_momentum | 320 | %45.0 | **-6.32 R** | **0.96** |
| **SOLUSDT** | orderflow_absorption | 40 | %50.0 | **-8.82 R** | **0.62** |
| **DOGEUSDT** | cvd_momentum | 277 | %45.5 | **-1.35 R** | **0.99** |
| **DOGEUSDT** | orderflow_absorption | 53 | %58.5 | **+0.22 R** | **1.01** |
| **LINKUSDT** | cvd_momentum | 294 | %47.3 | **-9.44 R** | **0.93** |
| **BTCUSDT** | orderflow_absorption | 169 | %47.3 | **-40.48 R** | **0.60** |

---

## 4. Bir Yıllık Adli Denetim Çıkarımı

1. **Büyük Örneklem Denetimi (1486 İşlem):** 35.040 M15 barı üzerindeki 1486 işlem, mevcut parametrelerle sepetin 1 yıllık piyasa döngüsünde toplamda **−58.72 R** net zarar ürettiğini (PF 0.92, t = -1.38, p = 0.1683) ortaya koymaktadır.
2. **Sepet İçerisindeki Asıl Zarar Kaynağı:**
   - **BTCUSDT Absorption:** Tek başına **−40.48 R** zarar üretmiştir (PF 0.60, 169 işlem). BTC gibi aşırı likit ve yüksek frekanslı emir defteri olan tahtalarda tekil M15 bar emilim sinyalleri yüksek oranda yalancı filtre üretmektedir.
   - **XRPUSDT CVD Momentum:** 1 yılın tamamında **+14.09 R** (PF 1.10, 289 işlem) ile pozitif kalmayı başarmış ana modeldir.
   - **Mevsimsellik/Rejim Değişimi:** Q1 (+10.61 R) ve Q4 (+9.95 R) pozitifken; Q2 (−45.04 R) ve Q3 (−34.23 R) dönemlerinde sistem çok derin bir drawdown yaşamıştır (Maksimum Drawdown: 120.43 R). Dinamik rejim filtresi olmadan bu sepet mevcut haliyle canlıya uygun değildir.
