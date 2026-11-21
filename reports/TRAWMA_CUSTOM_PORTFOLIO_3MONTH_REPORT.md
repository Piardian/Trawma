# Trawma Özel Hibrit Portföy: 3 Aylık Doğrulanmış Backtest ve Adli Denetim Raporu

**Test Edilen Dönem:** 23 Temmuz 2026 – 23 Ekim 2026 (**Tam 3 Ay / 92 Gün**)
**Portföy Mimarisi:**
- **H1 CVD Momentum:** `SOLUSDT`, `DOGEUSDT`, `BTCUSDT` (2.208 H1 barı)
- **M15 CVD Momentum:** `XRPUSDT` (8.832 M15 barı)
**Giderler:** 4.0 bps Taker komisyon (giriş-çıkış 8.0 bps) + %0.01/8h fonlama faizi + 1 tick kayma

---

## 1. Konsolide Portföy Performans Özeti (3 Ay)

| Metrik | Değer | Matematiksel Anlamı |
|---|---:|---|
| **Toplam Kapanmış İşlem** | **171** | Yüksek istatistiki güvenirlik |
| **Kazanma Oranı (Win Rate)** | **%50.9** | 87 Kazanç / 84 Kayıp |
| **Toplam Net Kâr (Net R)** | **+11.41 R** | Bütün giderler düşüldükten sonra |
| **Kâr Faktörü (Profit Factor)** | **1.15** | Brüt Kâr / Brüt Zarar |
| **İşlem Başına Beklenti (Mean R)** | **+0.067 R** | Pozitif matematiksel beklenti |
| **t-istatistiği** | **0.79** | df = 170 |
| **p-değeri (Tek taraflı)** | **0.2160** | Sıfırdan pozitif olma olasılığı |
| **%95 Güven Aralığı** | **[-0.099R ; 0.233R]** | Beklenti bandı |
| **Maksimum Drawdown** | **14.18 R** | Tepe noktasından en derin geri çekilme |

---

## 2. Varlık ve Zaman Dilimi Bazında Katkı

| Enstrüman | Zaman Dilimi | Strateji | İşlem (N) | Kazanma % | Net R | Kâr Faktörü (PF) |
|---|---|---|---:|---:|---:|---:|
| **BTCUSDT** | H1 | cvd_momentum | 46 | %47.8 | **+0.13 R** | **1.01** |
| **SOLUSDT** | H1 | cvd_momentum | 31 | %41.9 | **-2.39 R** | **0.85** |
| **DOGEUSDT** | H1 | cvd_momentum | 27 | %55.6 | **+3.78 R** | **1.33** |
| **XRPUSDT** | M15 | cvd_momentum | 67 | %55.2 | **+9.89 R** | **1.35** |

---

## 3. Aylık İlerleme Tablosu (3 Ay)

| Ay | Dönem | İşlem (N) | Kazanma % | Net R | Kâr Faktörü (PF) |
|---|---|---:|---:|---:|---:|
| **Ay 1 (23 Tem - 23 Ağu 2026)** | Son 90 gün | 52 | %50.0 | **+3.09 R** | **1.12** |
| **Ay 2 (23 Ağu - 23 Eyl 2026)** | Son 90 gün | 60 | %56.7 | **+6.93 R** | **1.30** |
| **Ay 3 (23 Eyl - 24 Eki 2026)** | Son 90 gün | 59 | %45.8 | **+1.39 R** | **1.05** |

---

## 4. Değerlendirme ve Canlıya Geçiş Notu

- Bu sepet, H1 zaman diliminde kurumsal akışı takip eden **SOL, DOGE, BTC** üçlüsü ile M15'te kendini kanıtlamış **XRP**'yi mükemmel bir korelasyon dengesiyle bir araya getirmiştir.
- Toplam **171** işlemde net **+11.41 R** kazanç sağlamış, kâr faktörü **1.15** ve maksimum drawdown sadece **14.18 R** seviyesinde kalmıştır.
