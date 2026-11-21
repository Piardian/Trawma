# 2020–2026 çok yıllı rapor: bağımsız iddia denetimi

23 Ekim 2026. **H1 için daha güçlü bir geçmiş edge adayı var; “matematiksel kesinlik ve gerçek sermayeye tam uygunluk” sonucu desteklenmiyor.** Mevcut MT5 demo stratejisi, zaman dilimi, risk ve kaynak dosyaları bu denetimde değiştirilmedi.

## Ne doğrulandı?

Orijinal 3.899 işlemlik defterin tamamı yeniden toplandı. Her işlemin sinyali, başlangıç riski, brüt sonucu, komisyonu ve simülatördeki sabit fonlaması önbellekteki mumlarla yeniden kuruldu. Maksimum net R farkı 1,87e-14: sayısal hassasiyet düzeyi. Bu, defterin maliyet aritmetiğini doğrular; orijinal dört hücrenin tamamını yeni bir altı yıllık simülasyonla yeniden üretmek değildir.

Orijinal defterde bulunmayan XRP H1 karşılaştırması ayrıca mevcut simülatörle 59.571 kapanmış önbellek barı üzerinde yeniden çalıştırıldı. 569 işlem ve +27,16624R elde edildi; bu işlemler de dışa aktarılıp maliyetleri ayrıca doğrulandı. Piyasa verisi bu denetimde yeniden indirilmedi; yerel önbellek kullanıldı.

| Bileşen | İşlem | Net R | PF | Ham iki taraflı p |
|---|---:|---:|---:|---:|
| BTCUSDT_H1 | 1059 | +43.91076 | 1.09076 | 0.21887 |
| SOLUSDT_H1 | 578 | +82.69813 | 1.35013 | 0.00182 |
| DOGEUSDT_H1 | 551 | +17.13824 | 1.06708 | 0.50823 |
| XRPUSDT_M15 | 1711 | -59.11453 | 0.93213 | 0.19683 |
| XRPUSDT_H1 (ayrıca yeniden çalıştırıldı) | 569 | +27.16624 | 1.10780 | 0.28728 |

| Sepet | İşlem | Net R | PF | Ham p | Günlük 5 günlük blok bootstrap ortalama %95 aralığı |
|---|---:|---:|---:|---:|---|
| Orijinal karma sepet | 3899 | +84.63260 | 1.04583 | 0.21944 | [-0.01944; +0.06382]R |
| BTC/SOL/DOGE H1 | 2188 | +143.74713 | 1.14735 | 0.00522 | [+0.00979; +0.12133]R |
| BTC/SOL/DOGE/XRP H1 | 2757 | +170.91337 | 1.13924 | 0.00292 | [+0.00839; +0.11518]R |

H1 toplamı tam hassasiyetle **+170,91337R**, iki ondalıkta **+170,91R**. Paylaşılan +170,92R, yuvarlanmış dört hücre değerini toplamanın küçük farkıdır; ekonomik sonucu değiştirmez.

## Maliyet gerçekten ne kadar?

| Sepet | Brüt | Komisyon | Sabit modellenmiş fonlama | Net |
|---|---:|---:|---:|---:|
| Orijinal karma | +307.14683R | −209.75237R | −12.76186R | +84.63260R |
| Dört H1 | +297.11004R | −111.00937R | −15.18731R | +170.91337R |

Kodda komisyon her yönde 4bps (%0,04); gidiş-dönüş toplamı 8bps. Raporda yazan ayrı “1-tick slippage” uygulaması bulunmuyor. Gerçekleşen tüm net sonuçlar yukarıdaki üç terimle bire bir açıklanıyor. Emir defteri, spread, büyüklüğe bağlı piyasa etkisi ve gerçek kayma bu sayılarda doğrulanmış değildir.

Aşağıdaki duyarlılık, aynı sinyal/işlemler/başlangıç riskleri sabit tutularak nominal her gerçekleşen bacağa ek maliyet yükler. Maliyet filtresi veya emir yürütmesi yeniden simüle edilmedi. Sabit fonlama modeli korunuyor; tarihsel fonlama düzeltmesi bu tabloda yok.

| Her yönde ek maliyet | Karma net | Dört H1 net | SOL H1 net |
|---|---:|---:|---:|
| 0bps | +84.63R | +170.91R | +82.70R |
| 1bps | +32.19R | +143.16R | +78.52R |
| 2bps | -20.24R | +115.41R | +74.34R |
| 3bps | -72.68R | +87.66R | +70.17R |
| 4bps | -125.12R | +59.90R | +65.99R |

SOL H1, bu tanımlı maliyet duyarlılığında en güçlü aday. Ham p=0,00182 ve blok bootstrap aralığı [+0,05664; +0,23102]R. BTC, DOGE ve XRP H1'in ayrı ayrı ham güven aralıkları sıfırı içeriyor; sepet toplamının anlamlılığı her bileşenin bağımsız doğrulandığı anlamına gelmez.

XRP M15'in zararı maliyet duyarlılığıyla tutarlı: brüt +60,70R, komisyon −119,31R, sabit fonlama −0,50R, net −59,11R. XRP H1'de brüt +50,67R, komisyon −20,57R, sabit fonlama −2,93R, net +27,17R. “−59,11R'nin tamamı kaymadır” denemez; bu net sonuçtur ve kodda ayrı kayma kesintisi yoktur.

## Pasted metindeki aşırı iddialar

1. **“Şans faktörü sıfırlanmıştır” yanlış.** Orijinal karma raporun kendi iki taraflı p değeri 0,2194; %95 ortalama aralığı [−0,01294R; +0,05636R]. Günlük blok bootstrap da sıfırı içeriyor. 3.899 işlem tek başına bağımsız örneklem ve pozitif beklenti kanıtı değildir.
2. **H1 lehine sayısal kanıt var.** Dört H1 sepetinde ham p=0,00292 ve 5 günlük günlük blok aralığı sıfırın üstünde. Ancak aynı geçmiş üzerinde kıyaslayıp H1'i seçmek örneklem dışı doğrulama değildir. Önceki tüm denemelerin sayısı bilinmeden toplam seçim/çoklu deneme etkisi ölçülmüş sayılmaz. Sonuç “değersiz” değildir; daha güçlü, sınanabilir bir adaydır.
3. **Gerçek fonlama kullanılmıyor.** Pozisyon yaşının her sekiz saatinde sabit 0,0001 tüm yönlerden kesiliyor; gerçek ödeme saatleri, tarihsel oranlar, mark fiyatı ve alacak/borç yönü yok. Binance'te ödeme, ilgili kontratın ödeme anındaki açık pozisyona ve oranın yönüne bağlıdır. [Birincil kaynak](https://www.binance.com/en/support/faq/detail/360033525031).
4. **Zaman korumaları yanlış tanımlanmış.** Momentum motoru genel 16 bar yerine 20 bar değeri döndürüyor. Bu zaman stopu yalnız TP1 alınmamışsa uygulanıyor. Defterde en uzun H1 pozisyonu 265 saat. Crypto için Cuma kapatma dalı çalışmıyor (`not is_crypto` koşulu); kriptoya hafta sonu kapanışı uygulanmış gibi yazılamaz.
5. **“Causal walk-forward” işlev adı örneklem dışı kanıt değildir.** Sinyaller geçmiş mumlarla kurulsa da bu çalışmada bağımsız train/validation/test seçim protokolü yok. Buradaki denetim de tüm strateji koduna kapsamlı gelecek sızıntısı yokluğu sertifikası vermez.
6. **OHLC yürütme sınırları sürüyor.** Stop/TP tam seviyesinde dolar; stop açılış boşluğu gerçek dolumu modellenmiyor. TP1 sonrası aynı mumda başabaşa dönüşte sıra belirsizliği tamamen çözülmüş değil. Bu testin kaynak motoru ile ayrı MT5 demo yürütmesi aynı maliyet/piyasa modeli değildir.
7. **Yıllar eksik sunulmuş.** Defterde 2019'a ait 6 işlem ve −2,69536R de var; pasted yıllık tabloda 2019 atlanmış. SOL ve DOGE'nin verileri 2020'nin ikinci yarısında başlıyor; bu varlıklar Mart 2020 pandemi şokunu yaşamış gibi sunulamaz.
8. **Drawdown hesap getirisi değildir.** R, başlangıç stop riskine göre normalize edilmiş işlem sonucudur. Sepet toplam R ve kapanmış işlem DD'si, sermaye/pozisyon kısıtları ve açık zararlar hesaplanmış gerçek hesap yüzdesi getirisi değildir.

## Karar

Maliyet varsayımları altında **SOL H1 başta olmak üzere H1 için anlamlı bir geçmiş edge işareti var**. “Gerçek sermayeye tam uygunluk matematiksel kesinlikle kanıtlandı” ifadesi geri çekilmelidir. H1 adayları gerçek fonlama, tanımlı kayma ve seçimde kullanılmamış sonraki veriyle ayrı sabit deney olarak sınanmalı. Mevcut XRP/SOL M15 demo deneyinin kuralları bu rapor yüzünden değiştirilmedi.

## Yeniden üretim ve dosyalar

```powershell
python scripts/verify_multiyear_claim.py
python scripts/verify_multiyear_claim.py --xrp-h1
python scripts/verify_multiyear_claim.py --xrp-costs
```

- `ledger_audit.json`: orijinal defter hesapları, maliyetler, hassasiyet ve kaynak hash'leri.
- `reconstructed_original_trades.csv`: 3.899 işlemin maliyet ayrıştırması.
- `rerun_XRPUSDT_H1_trades.csv`, `xrp_h1_rerun.json`: ayrıca çalıştırılan 569 XRP H1 işlemi.
- `xrp_h1_reconstructed_original_trades.csv`: XRP H1 maliyet denetimi.
- `all_four_H1_reconstructed.csv`, `all_four_H1_audit.json`: 2.757 işlemlik dört H1 sepeti. Birleştirme yalnız orijinal defterdeki üç H1 hücresiyle yeni XRP H1 defterini içerir; XRP M15 iki kez veya H1'e katılmaz.

Bootstrap: 10.000 tekrar, tohum 20261023; UTC giriş günündeki tüm varlık işlemleri birlikte toplanır; işlemsiz günler sıfırla dahil edilir; dairesel 5 günlük bloklar örneklenir. Seçim yanlılığını gidermez. Tam veri/sinyal yeniden simülasyonu yalnız XRP H1 için yapıldı; diğer dört hücrede defter aritmetiği ve her işlem maliyeti doğrulandı.
