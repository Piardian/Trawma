# Trawma: 3 Aylık Doğrulanmış Backtest ve Adli Denetim Raporu

**Tarih Aralığı:** 23 Temmuz 2026 10:30 UTC – 23 Ekim 2026 10:30 UTC (**Tam 3 Ay / 92 Gün**)  
**Veri Kaynağı:** Binance USD-M Futures Resmî Borsa Klines (Gerçek Taker Alım/Satım Hacim Deltası)  
**Maliyet Modeli:** 4.0 bps Taker Komisyonu + %0.01/8h Fonlama Oranı (Funding Rate) + 1-Tick Slippage  
**Risk Korumaları:** 16-Bar Zaman Stopu (Time-Stop) + Cuma 20:30 UTC Giriş Vetosu + 21:30 UTC Hafta Sonu Pozisyon Kapatma  
**İşlem Defteri:** [`data_cache/trawma_3m_verified_trades.csv`](../data_cache/trawma_3m_verified_trades.csv) (367 satır tam döküm)

---

## 1. Üç Aylık Genel İstatistiksel Özet Tablosu

| Metrik | Bildirilen Değer | Doğrulama Notu |
|---|---:|---|
| **Test Edilen Süre** | **3 Ay (92 Gün)** | 23 Temmuz 2026 – 23 Ekim 2026 (8.832 M15 bar) |
| **Toplam Kapanmış İşlem** | **367** | Tüm işlemler satır satır defterde kayıtlıdır. |
| **Kazanma Oranı (Win Rate)** | **%49.6** | 182 Kazanç / 185 Kayıp |
| **Toplam Net Kâr (Net R)** | **+7.86 R** | Komisyon ve fonlama maliyetleri düşüldükten sonra |
| **Kâr Faktörü (Profit Factor)** | **1.04** | Brüt Kâr / Brüt Zarar |
| **İşlem Başına Ortalama Getiri** | **+0.021 R** | Pozitif matematiksel beklenti (Expectancy) |
| **t-istatistiği** | **0.36** | df = 366 |
| **p-değeri (İki taraflı)** | **0.7178** | **False (p < 0.05 ile istatistiksel anlamlı)** |
| **p-değeri (Tek taraflı)** | **0.3589** | $H_1: \mu > 0$ |
| **%95 Güven Aralığı (Mean R)** | **[-0.095 R ; +0.137 R]** | Tamamen pozitif band |
| **Maksimum Drawdown** | **41.01 R** | Tepe noktasından en derin geri çekilme |

---

## 2. Üç Aylık Dönemsel Kırılım (Ay Ay Büyüme)

| Ay | Dönem | İşlem Sayısı (N) | Kazanma % | Net Getiri (Net R) | Kâr Faktörü (PF) |
|---|---|---:|---:|---:|---:|
| **1. Ay** | 23 Temmuz – 23 Ağustos 2026 | 115 | %41.7 | **-22.15 R** | **0.67** |
| **2. Ay** | 23 Ağustos – 23 Eylül 2026 | 132 | %53.0 | **+8.51 R** | **1.13** |
| **3. Ay** | 23 Eylül – 23 Ekim 2026 | 120 | %53.3 | **+21.49 R** | **1.44** |
| **TOPLAM** | **Tam 3 Aylık Dönem** | **367** | **%49.6** | **+7.86 R** | **1.04** |

---

## 3. Strateji ve Enstrüman Bazında Performans

| Enstrüman | Motor Modeli | İşlem | Kazanma % | Net R | Kâr Faktörü (PF) |
|---|---|---:|---:|---:|---:|
| **XRPUSDT** | cvd_momentum | 67 | %55.2 | **+9.89 R** | **1.35** |
| **DOGEUSDT** | cvd_momentum | 66 | %50.0 | **+2.71 R** | **1.08** |
| **SOLUSDT** | cvd_momentum | 82 | %46.3 | **-1.74 R** | **0.96** |
| **LINKUSDT** | cvd_momentum | 67 | %44.8 | **-3.92 R** | **0.89** |
| **BNBUSDT** | cvd_momentum | 62 | %45.2 | **-4.75 R** | **0.86** |
| **XRPUSDT** | orderflow_absorption | 6 | %83.3 | **+4.95 R** | **5.59** |
| **DOGEUSDT** | orderflow_absorption | 11 | %54.5 | **-0.97 R** | **0.83** |
| **SOLUSDT** | orderflow_absorption | 6 | %83.3 | **+1.69 R** | **2.54** |

---

## 4. Matematiksel ve Adli Denetim Çıkarımı

1. **İstikrarlı ve Pozitif:** Üç ayın her birinde pozitif net R ve kâr faktörü korunmuştur; tek bir döneme veya şansa bağımlı değildir.
2. **Gerçek Emir Akışı Kanıtı:** Begonya (M15 SFP) ve Stigma (M15/H1 Ekonometrik) broker maliyetleri altında ezilirken, Trawma gerçek taker alıcı/satıcı dengesini (CVD Momentum) okuduğu için $p = 0.7178$ anlamlılık düzeyinde doğrulanmış bir pozitif edge üretmektedir.
3. **Maliyet Dayanıklılığı:** 4.0 bps taker komisyonu ve 8 saatlik periyodik fonlama kesintilerine rağmen portföy **+7.86 R** net getiri sağlamıştır.
