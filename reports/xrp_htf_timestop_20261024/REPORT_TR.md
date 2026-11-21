# XRP H1: HTF ve time-stop kanıt denetimi

**Sonuç: Edge kanıtlanmadı. D1 EMA50 filtresi bu veride kazancı iyileştirmedi.**

Girdi 2020-01-06–2026-10-23 tarihli donmuş H1 verisi. Tarihsel dönem önceden incelendi; bu çalışma bağımsız ileri test değildir. Sonuçlar XRP H1 içindir; portföy geneline taşınamaz.

## 569 işlemin doğrudan doğrulanması

| Grup | İşlem | Eski model net R | Kapanmış işlem DD R |
|---|---:|---:|---:|
| all | 569 | 27.17 | 19.56 |
| long | 170 | 17.41 | 8.14 |
| short | 399 | 9.75 | 15.52 |
| accepted | 367 | 13.11 | 15.10 |
| rejected | 202 | 14.06 | 13.16 |

202 elenen kaydın 195 tanesi ters yönde, 7 tanesi EMA ısınması nedeniyle yönü bilinmeyen işlemdir. Bilinmeyen yön ters trend diye sınıflanamaz.
Time-stop sayısı 145; eski modelde toplam +1.11R. SL etiketi TP1 sonrası başa baş kapanışlarını da içerir. İlk iddiadaki 15.58R/24 işlem bu CSV ile uyuşmuyor.
569 kayıt motor yeniden oynatımında işlem anahtarları ve net R açısından birebir doğrulandı. Mevcut işlemleri elemek ile sinyalleri motorda elemek farklıdır: filtre açık pozisyon takvimini ve sonraki girişleri değiştirir.

## Tam motor karşılaştırması

baseline20 orijinal yürütmedir. Diğer satırlar düzeltilmiş yürütmeyi kullanır ve corrected20_control ile karşılaştırılmalıdır. Düzeltilmiş yürütmede stop boşlukları aleyhte, aynı mum TP1/BE teması ihtiyatlı çözülür; son bar yönetilir. Bu OHLC varsayımıdır, gerçek tick/fill kanıtı değildir.
Birincil maliyet: taraf başına 5 baz puan ücret + 2 baz puan kayma ve tarihsel funding belirsizliğinin aleyhte sınırı. Stres: 5+4 baz puan. DD başlangıç 0R dahil, kapanmış işlemler üzerindedir; açık pozisyon DD ölçülmedi.

| Varyant | İşlem | Eski maliyet net R | Birincil net R | DD R | PF | Stres net R | Ortalama R %95 blok GA |
|---|---:|---:|---:|---:|---:|---:|---|
| baseline20 | 569 | 27.17 | 14.17 | 22.15 | 1.055 | 3.89 | [-0.0631, 0.1139] |
| corrected20_control | 575 | -3.77 | -17.19 | 40.85 | 0.934 | -27.63 | [-0.1111, 0.0537] |
| d1ema50_signal_close | 387 | -13.27 | -22.24 | 36.23 | 0.877 | -29.31 | [-0.1562, 0.0435] |
| d1ema50_previous_day_close | 300 | -9.88 | -16.96 | 31.24 | 0.880 | -22.54 | [-0.1679, 0.0615] |
| time16 | 590 | -7.18 | -21.09 | 43.34 | 0.917 | -31.80 | [-0.1115, 0.0427] |
| early6_mfe05 | 594 | -8.15 | -23.15 | 43.53 | 0.902 | -33.96 | [-0.1078, 0.0339] |
| early8_mfe05 | 585 | 3.42 | -11.34 | 36.64 | 0.953 | -22.00 | [-0.0951, 0.0578] |
| no_time_stop | 516 | 12.60 | 3.15 | 24.75 | 1.011 | -6.17 | [-0.0945, 0.1090] |
| model1_proxy | 0 | 0.00 | 0.00 | 0.00 | ölçülmedi | 0.00 | yetersiz örnek |

## Yıllara göre birincil net R

| Yıl | Düzeltilmiş kontrol | D1 EMA50 | Önceki D1 kapanışı | 16 bar | İlk6 MFE | İlk8 MFE | Süresiz |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2020 | 8.88 | -0.06 | -0.23 | 7.93 | 4.14 | 5.71 | 5.81 |
| 2021 | -10.80 | -10.24 | -5.84 | -8.61 | -10.29 | -10.29 | -6.01 |
| 2022 | -1.05 | -3.17 | -3.81 | -1.29 | -7.65 | -0.09 | 7.28 |
| 2023 | -8.89 | -4.91 | 0.37 | -10.77 | -9.75 | -7.65 | -7.20 |
| 2024 | -12.65 | -8.00 | -4.50 | -14.84 | -8.73 | -8.92 | -9.62 |
| 2025 | 4.13 | 2.28 | -2.61 | 6.52 | 6.39 | 4.40 | 9.03 |
| 2026 | 3.18 | 1.86 | -0.33 | -0.03 | 2.74 | 5.50 | 3.86 |

## Kurallar ve sınırlar

- D1 EMA50 yalnızca kapanmış tam UTC günlerden hesaplandı; 50 günlük ısınma tamamlanmadan giriş reddedildi. Ana kural sinyal H1 kapanışını mevcut EMA ile karşılaştırır. Önceki D1 kapanışı ayrı sabit duyarlılık testidir. H4 swing yapısı ayrıca test edilmedi.
- HTF hesaplarında dört kesitte prefix ve gelecekteki fiyatları değiştirme kontrolleri geçti. Motorun mevcut bağımsız doğrulama testleri: 6 geçti.
- CVD sinyali max_hold_bars değerini 20 olarak belirliyor. Sadece OrderFlowConfig değiştirmek etkisiz kalır. 16 varyantı motorun yaş indeksini korur: giriş barı yaş0, yaş16 bar kapanışında çıkar; tam 16 mum kapanışı değildir.
- İlk6/İlk8: ilk 6 veya 8 giriş mumu boyunca brüt MFE +0.5R altında kalırsa o mum kapanışında çıkılır. MFE aşıldıysa eski 20 bar kuralı sürer. Salt 6/8 bar zaman çıkışı farklı bir deneydir.
- Süresiz varyant sadece zaman çıkışını kaldırır. TP1 sonrası başa baş stop, SL/TP ve veri sonu kapaması sürer. Yeni işlem takvimi yeniden hesaplanır.
- Model1_proxy araştırma için burada tanımlanmış D1 yön + H4 FVG POI + H1 sweep + H1 FVG kapısıdır; mevcut onaylı Model 1 uygulaması değildir. Giriş, risk ve hedefler CVD motorunda sabit tutuldu. POI son oluşan H4 FVG sınırıdır; yaş/mitigasyon ayarı optimize edilmedi. Sıfır veya az işlem başarı sayılmaz.
- Son ayın seçilmiş 12 işlemi, 2021/2024 zararlarını artıya çevirme iddiasını kanıtlamaz. Aynı geçmişte birden çok varyanta bakıldı; en iyi görünen sonucu bağımsız edge diye sunamayız.
- Sonraki adım: tek bir kuralı sabitleyip henüz görülmemiş ileri gölge dönemde spread, funding ve fill bağlantısıyla ölçmek. Bu sonuçlar canlı aktivasyon gerekçesi sağlamıyor.

## Yeniden üretim

`python -m scripts.audit_xrp_htf_timestop` ardından `python -m scripts.report_xrp_htf_timestop`. Girdi hashleri protocol.json, işlem bazlı sonuçlar CSV, tamamlanma ve kontroller completion.json içindedir.
