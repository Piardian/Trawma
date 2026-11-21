# Dürüst ve deterministik doğrulama: çok yıllı Trawma iddiası

**Tarih: 23 Ekim 2026. Karar: model altında net tarihsel kâr var; dört varlıklı paketin gerçek sermayeye hazır olduğu iddiası doğrulanmadı.**

Bu çalışma araştırmadır; hesap emri göndermez ve mevcut demo ayarlarını değiştirmez. Demo sonuçları bu raporun tarihsel istatistiklerine katılmadı.

## 1. Eski sonuçlar doğru mu?

Orijinal motor, sabitlenmiş veri ve kaynaklarla beş hücrede baştan çalıştırıldı. **4.468 işlem giriş/çıkış/yön/net R bakımından bire bir eşleşti; maksimum net R farkı sıfır.** Bu toplam, orijinal karma sepetin 3.899 işlemi ile karşılaştırma XRP H1'in 569 işlemini içerir. XRP M15 ve H1 aynı sepete iki kez katılmadı.

| Orijinal hücre | İşlem | Eski motor net R |
|---|---:|---:|
| BTCUSDT_H1 | 1059 | +43.91076R |
| SOLUSDT_H1 | 578 | +82.69813R |
| DOGEUSDT_H1 | 551 | +17.13824R |
| XRPUSDT_M15 | 1711 | -59.11453R |
| XRPUSDT_H1 | 569 | +27.16624R |

Bu sayılar eski **4bps/her yön komisyon + sabit %0,01/8 saat pozisyon-yaşı fonlaması + sıfır ayrı kayma** modeliyle doğrudur. Dolayısıyla “bütün gerçek maliyetler dahil +170,92R kesin kanıtlandı” cümlesi doğru değildir. H1 sepetinin yuvarlanmamış eski toplamı +170,91337R, iki ondalıkla +170,91R'dir.

## 2. Yeni testte maliyet ve yürütme

- **Ana maliyet:** her gerçekleşen giriş/çıkış bacağında 5bps (%0,05) komisyon + 2bps (%0,02) kayma. **Stres:** 5bps komisyon + 4bps kayma. Sinyal, stop riski ve eski 4bps uygunluk filtresi aynı kalır; maliyet için strateji yeniden seçilmez.
- Kayma sabit nominal işlem maliyeti modelidir. Tarihsel emir defteri, gerçek hesap VIP komisyonu, hacme bağlı piyasa etkisi, gerçek spread ve tam tick dolumlarının ölçüldüğü iddia edilmez. Bu nedenle bunlar hesap para biriminde gerçekleşmiş net kâr değildir.
- **Gerçek tarihsel fonlama:** dört varlıkta 28.601 kayıt; gerçek ödeme anı, oran ve long/short yönü. Sabit faiz tüm yönlerden kesilmez. 15.541 kayıtta mark fiyatı boş olduğu için resmî mark fiyatı H1 mumları indirildi; fonlama maliyeti aralığında ödeyen için yüksek, alan için düşük fiyat kullanıldı. Giriş/çıkış/TP1 aynı ödeme sınırındaysa avantaj sağlayan belirsiz alacaklar yazılmadı. Bu bilinçli ihtiyat sınırı; eksik fiyat sessizce sıfır sayılmaz.
- **Yürütme:** stop açılış boşluğunda aşılmışsa daha olumsuz açılış fiyatı; son kapanmış barın işlenmesi; aynı mum TP1/başabaş/TP2 sırasının ele alınması.
- Saatlik mumlara yalnız kötümser sıra atamak aşırı sonuç farkı yarattı. Bu fark görüldükten sonra ayrı, kayıtlı M1 ek testi ilan edildi; tüm dört H1 varlığına aynı çözüm uygulandı. Strateji, maliyet, bölme ve kazanan varlık listesi değiştirilmedi.
- **220 belirsiz H1 mumunda 13.200 resmî M1 mum** indirildi; M1 toplam OHLC'sinin dondurulmuş H1 OHLC'siyle eşleşmesi kontrol edildi. M1 içinde hâlâ belirsiz 4 olay var: DOGE 2, XRP 2; stop-önce yaklaşımı kullanıldı. BTC/SOL'de bu kalan çakışma sayısı sıfır. M1 testi tick testi değildir.

Birincil fonlama kaynağı: [Binance ödeme mekanizması](https://www.binance.com/en/support/faq/detail/360033525031); [USD-M piyasa verisi API'si](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data).

## 3. Maliyet sonrası sonuçlar

| Sepet / varlık | İşlem | Ana net | Ana PF | Stres net | Ana ortalama R %95 blok güven aralığı |
|---|---:|---:|---:|---:|---|
| Dört H1 | 2757 | +101.57R | 1.080 | +46.07R | [-0.0164; +0.0916] |
| SOL H1 | 578 | +73.54R | 1.306 | +65.19R | [+0.0413; +0.2176] |
| BTC H1 | 1059 | +9.72R | 1.019 | -18.40R | [-0.0552; +0.0745] |
| DOGE H1 | 551 | +5.38R | 1.021 | -3.36R | [-0.0814; +0.0997] |
| XRP H1 | 569 | +12.93R | 1.050 | +2.64R | [-0.0651; +0.1122] |

Orijinal karma sepet, yürütme aynı kalsa bile yeni ana maliyet/fonlamayla **−62,88R** oluyor. H1 ile M15'in bir araya getirildiği eski +84,63R'ye dayanarak yayına geçilmemeli.

Yalnız kötümser H1 sırası kullanılan alternatif sınırda dört H1 ana neti **−56,71R**. M1 kontrolüyle **+101,57R** elde ediliyor. Bu farkın negatif sınırdan ibaret olduğu gizlenmedi; daha yüksek çözünürlüklü sonuç esas alındı. Bu aynı zamanda yürütme sırasının neden canlı dolumlarla doğrulanması gerektiğini gösterir.

## 4. Splitler

Önceden kaydedilen takvim bölmeleri: 2019–2022 eğitim, 2023 doğrulama, 2024–23 Ekim 2026 son test. Hiçbir parametre bu bölmelerde yeniden fit edilmedi. Bir önceki dönemin geçmiş verisi yalnız nedensel gösterge ısınması için kullanılabilir. Sınırı aşan açık işlemler ilgili splitten çıkarıldı; dört H1'de yalnız bir böyle işlem var.

**Bu geçmiş sonuçlar daha önce görüldüğü için son bölüm temiz, hiç görülmemiş OOS değildir.** Geriye dönük sabit bölme sağlamlık kontrolüdür. Tarihi yeniden bölmek önceki seçim bilgisini silmez; raporda bu gizlenmedi.

| Bölüm | Dört H1 işlem | Dört H1 ana net / PF | SOL H1 işlem | SOL H1 ana net / PF |
|---|---:|---|---:|---|
| 2019–2022 eğitim | 983 | +86.81R / 1.202 | 175 | +31.07R / 1.440 |
| 2023 doğrulama | 453 | -27.30R / 0.876 | 108 | +12.76R / 1.294 |
| 2024–2026 son test | 1320 | +41.43R / 1.068 | 295 | +29.71R / 1.235 |

Dört H1 son test ortalama aralığı **[-0.04882; +0.11320]R**; SOL H1 son test aralığı **[-0.02182; +0.22702]R**. İkisi de sıfırı içeriyor. SOL H1'in tam geçmiş aralığı pozitif; son testte olumlu nokta tahminine rağmen belirsizlik sürüyor.

## 5. Önceden yazılan karar eşiği

Bu eşikler sonuçlardan önce protocol.json'a yazıldı. M1 yürütme ek testi ayrı tarih/snapshot ile sonradan kaydedildi. Eşikler M1 lehine gevşetilmedi.

| Kontrol | Sonuç |
|---|---|
| Tam geçmiş ana net > 0 | Geçti |
| Son test ana net > 0 | Geçti |
| Son test PF ≥ 1,10 | Geçmedi |
| Tam geçmiş blok aralığı alt sınırı > 0 | Geçmedi |
| Son test blok aralığı alt sınırı > 0 | Geçmedi |
| Stres tam geçmiş ve son test net > 0 | Geçti |
| 2024/2025/2026 içinde en az iki pozitif yıl | Geçti |

**Paket geçmedi.** Bu, stratejinin gelecekte kesin kaybedeceği anlamına gelmez; gerçek sermayeye uygunluk iddiasının bu kanıtla kurulamadığı anlamına gelir. SOL H1 tüm geçmişte maliyete dayanıklı, pozitif ve istatistiksel olarak daha güçlü adaydır; son test güven aralığı yine sıfırı kapsar. Seçimden bağımsız yeni gözlem ve hedef brokerda ölçülmüş dolum/maliyet doğrulaması gerekir.

## 6. Pragmatik sonuç

1. “Eski rakamlar uydurma mı?” — Hayır: eski motor altında tamamı bire bir tekrar üretildi.
2. “Gerçekçi maliyet modeli sonrası net kazanç kalıyor mu?” — H1'de evet: tanımlı ana model +101,57R; SOL H1 +73,54R. Bütün piyasa büyüklükleri, spreadler ve hesap komisyonları için garanti değil.
3. “Dört varlıklı sistem gerçek paraya hazır mı?” — Bugünkü denetimde kanıtlanmadı; önceden tanımlanan geçiş eşiğini geçmedi. Bu test gerçek para hesabına bağlantı veya emir yetkisi üretmez.
4. “Ne yapmaya değer?” — Özellikle SOL H1'in ayrı, kuralları sabit demo/forward gözlemini sürdürmek. Diğer varlıkları yalnız toplam eski R yüksek diye otomatik etkinleştirmek desteklenmiyor. Yeni gerçek para geçişi yapılmadı; mevcut demo koşulları bu denetimde değiştirilmedi.

Binance USD-M vadeli geçmişi MT5 CFD geçmişi değildir. MT5 spread, swap, işlem saati, sembol karşılığı ve gerçek dolumları ayrı deneydir. R toplamı gerçek hesap yüzdesi getirisi değildir; açık pozisyon mark-to-market drawdownı ve sermaye/marjin/portföy kısıtları bu kapalı-işlem R tablosundan çıkarılamaz.

## 7. Determinizm ve kanıt dosyaları

- Girdi Parquet kopyaları, kaynak kopyaları ve SHA-256'ları donduruldu. Veri 23 Ekim 2026 11:30 UTC'de kesildi; daha sonraki veri testte yok.
- Altı veri setinde ilk/orta/son barlardan 18 resmî API OHLCV+taker-volume kontrolü eşleşti. Bu örnek kontrol, bütün geçmişin bağımsız yeniden indirildiği anlamına gelmez.
- Funding ve M1 ham yanıt hash'leri, ortam sürümleri ve sabit 20261023 bootstrap tohumu kaydedildi.
- UTC günü içindeki varlıklar birlikte tutulup dairesel 5 günlük bloklarla 10.000 tekrar kullanıldı. Blok bootstrap seçim yanlılığını düzeltmez.
- Gerçek ödeme zamanı/yönü, kısmi miktar, boş mark fiyatı ve ihtiyat sınırı, eksik fonlama, deterministik H1 çakışma, M1 sıra çözümü ve stop boşluğu için testler geçti. Aynı sentetik çakışma iki kez aynı sonucu verdi; girdi mutasyonu kontrol edildi. Maliyet kolonlarının gross − fee − funding kimlikleri ayrıca doğrulandı.
- Tam eski tekrar üretim 4.468/4.468 eşleşti; yeni/fazla/eksik işlem sıfır. Yeni M1/saatlik yürütme defterleri ayrı tutuldu.
- İki teknik kaynak güncellemesi geçmiş protokol kopyalarıyla saklandı: fonlama araması için indeksleme ve M1 çıkış çözünürlüğü alanı. Bunlar strateji, maliyet ve split eşiklerini değiştirmedi. M1 yürütme çözümü ayrı addendum ile ilan edildi; bu ek kontrolü bağımsız OOS olarak sunmuyoruz.

Başlıca dosyalar: `protocol.json`, `minute_replay_addendum.json`, `decision.json`, `summary.json`, `original_all_enriched.csv`, `corrected_all_enriched.csv`, `minute_all_enriched.csv`, `funding_manifest.json`, `minute_data_manifest.json`, `remaining_intraminute_uncertainty.json`, `environment.json`. Her işlemde giriş/çıkış, risk, komisyon, fonlama ve senaryo sonuçları var.

Tekrar çalıştırma, mevcut dondurulmuş protokol ve cache üzerinde:

```powershell
python scripts/strict_multiyear_validation.py --prepare
python scripts/strict_multiyear_validation.py --funding
python scripts/strict_multiyear_validation.py --cell BTCUSDT_H1
python scripts/strict_multiyear_validation.py --cell SOLUSDT_H1
python scripts/strict_multiyear_validation.py --cell DOGEUSDT_H1
python scripts/strict_multiyear_validation.py --cell XRPUSDT_H1
python scripts/strict_multiyear_validation.py --cell XRPUSDT_M15
python scripts/minute_replay_validation.py --symbol BTCUSDT
python scripts/minute_replay_validation.py --symbol SOLUSDT
python scripts/minute_replay_validation.py --symbol DOGEUSDT
python scripts/minute_replay_validation.py --symbol XRPUSDT
python scripts/strict_multiyear_validation.py --summarize-minute
python scripts/report_strict_validation.py
```

Var olan simülasyon defterleri tekrar yazılmaz. Baştan yeniden simülasyon için mevcut çalışmayı silmek yerine ayrı, sürümlü bir çalışma klasörü kullanılmalıdır.
