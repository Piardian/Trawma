# Sabit sepet: yeni veri kontrolü

23 Ekim 2026. Saatler Türkiye saati (UTC+3).

**İlk sonuç: edge teyit edilmedi; örneklem karar vermek için yetersiz.**

Önceki testte kullanılan tüm varlıkların en geç veri bitişi esas alındı. Bağımsız yeni dönem **22.10.2026 15:30 – 23.10.2026 11:30** (bitiş hariç), toplam **20 saat**. Binance USD-M Futures resmi API'sinden altı sembolde 898'er kapanmış M15 mum ve sembol başına üç tarihsel fonlama kaydı alındı. Önceki sekiz strateji aynen seçili tutuldu. Başka strateji denenmedi, kaybeden hücre çıkarılmadı.

## Sonuç

| Senaryo | Her yönde komisyon | Her yönde kayma | Net | PF |
|---|---:|---:|---:|---:|
| Karşılaştırma | 4bps | 0bps | +0.22360R | 1.199 |
| Ana | 5bps | 2bps | -0.03595R | 0.970 |
| Stres | 5bps | 4bps | -0.20898R | 0.836 |

4 kapanmış işlem: 3 kazanan, 1 kaybeden. Açık pozisyon yok. Fonlama bu üç senaryoda da gerçek tarihsel oran, yön ve mark fiyatıyla hesaplandı. Kazanan işlem sayısının yüksek olması toplam net kârı garanti etmiyor.

| Strateji | İşlem | Ana net |
|---|---:|---:|
| XRPUSDT / cvd_momentum | 2 | -0.70287R |
| DOGEUSDT / cvd_momentum | 1 | +0.13642R |
| SOLUSDT / cvd_momentum | 0 | +0.00000R |
| LINKUSDT / cvd_momentum | 1 | +0.53051R |
| BNBUSDT / cvd_momentum | 0 | +0.00000R |
| XRPUSDT / orderflow_absorption | 0 | +0.00000R |
| DOGEUSDT / orderflow_absorption | 0 | +0.00000R |
| SOLUSDT / orderflow_absorption | 0 | +0.00000R |

Bu dört işlemden güvenilir başarı/başarısızlık kararı veya anlamlılık iddiası çıkarılmadı. Bu yeni veri kontrolü, protokolün kaydedilmesinden önceki saatleri içerdiği için ayrı bir başlangıç kontrolüdür. Asıl ileri dönem kararına yalnızca **23.10.2026 11:45** sonrasındaki girişler dahil edilir.

## Önceden sabitlenen karar

Kod ve ayarlar SHA-256 ile kaydedildi; çalıştırıcı kaynak değişirse testi sürdürmeyi reddeder. Protokol: [protocol.json](protocol.json).

- Sabit sepet: XRP, DOGE, SOL, LINK, BNB momentum; XRP, DOGE, SOL absorption.
- İleri dönem giriş aralığı: **23.10.2026 11:45 – 21.01.2027 11:45** (90 gün, bitiş hariç).
- Karar için en az 200 kapanmış işlem. 90 gün sonunda sayı yetmezse sonuç yetersiz örneklem olarak kalır; geçer sonucu üretmek için dönem veya sepet değiştirilmez.
- Ana senaryoda PF en az 1,10 ve ortalama R için günlük 5 günlük blok bootstrap %95 alt sınırı sıfırın üstünde olmalı. Stres senaryosunda toplam net R pozitif olmalı.
- Hedef dönemin açık işlemleri varsa karar bekletilir. Ara sonuçlara bakarak erken başarı ilan edilmez.
- Hücreler eşit başlangıç R'si ile toplanır. Bu, sermaye, kaldıraç ve eşzamanlı pozisyon sınırları uygulanmış bir portföy hesabı değildir.

## Yürütme ve model sınırları

Strateji sinyalleri, filtreler ve başlangıç risk formülü korunmuştur. Sinyal/stop mesafesi için eski 4bps maliyet filtresi sabittir; ana ve stres maliyetleri gerçekleşen nominal işlemlere ayrıca uygulanır. Kullanıcının gerçek hesap komisyonu bilinmediği için 5bps bir test varsayımıdır.

Eski yürütmedeki üç hata bu testin ayrı bellek kopyasında düzeltilmiştir: son kapanmış mumdaki stop/TP kontrol edilir; stop açılış boşluğunda aşıldığında daha olumsuz açılış fiyatı uygulanır; aynı mumda TP1 ve başabaş stop çakışmasında muhafazakâr başabaş çıkışı uygulanır. Bu nedenle bu yeni testin yürütmesi önceki +41,67R raporunun bire bir kopyası değildir. Örneklem sonunda açık kalan işlemler kapanmış işlem performansına katılmaz.

Kayma, her gerçekleşen giriş/çıkışın nominal değerine sabit maliyet ekleyen bir modeldir; gerçek emir defteri dolumu, emir boyutu etkisi veya ölçülmüş spread değildir. Fonlama, gerçek takvimden alınır; mum içindeki TP1/çıkış sırası bilinmediğinden ödeme mumunun başlangıcındaki pozisyon miktarı varsayılır. Saniyelik ödeme hassasiyeti iddia edilmez.

M15 mumlar doğrudan resmi API'den alındı; delta M1 toplamına eşdeğer borsa taker hacminden hesaplandı. Sekiz günlük önceki veri yalnızca gösterge ısınması ve geçmiş hacim filtreleri içindir. Veri aralığında eksik veya hizasız mum varsa test hata verir. Fonlama indirme hataları sessizce sıfıra çevrilmez.

## Doğrulama ve tekrar çalıştırma

7 yeni anlamlı kontrol ve 5 mevcut simülatör testi geçti (12/12). Kontroller: ödeme zamanı/yönü, TP1 sonrası miktar, eski dönemde işlem açmama, son mum/gap stop, TP1/BE çakışması, açık işlem ayrımı, erken başarı yasağı, kaynak kilidi. Ek olarak dört işlem, tüm veri hash'leri, kaynak kopyaları ve toplam maliyet hesapları doğrulandı.

İlk pytest denemesinde projenin ortak `.pytest_temp` klasörüne erişim engellendi. Benzersiz geçici klasörle testler başarıyla tamamlandı.

Proje klasöründe:

```powershell
python scripts/run_frozen_crypto_holdout.py
```

Bu komut yeni kapanmış verileri alıp aynı sabit çalışmayı yeniden değerlendirir. Her çalıştırma ayrı ham veri ve işlem defteri kaydeder. Sürekli çalışan servis veya zamanlanmış izleme bu çalıştırmada kurulmadı.

Son çalışma: `20261023T084252003380Z`. [Özet JSON](runs/20261023T084252003380Z/summary.json), [işlem defteri](runs/20261023T084252003380Z/trades.csv).

Fonlama ve mum API'si için birincil kaynak: [Binance USD-M market data dokümantasyonu](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data). [Fonlama ödeme mekanizması](https://www.binance.com/en/support/faq/detail/360033525031).
