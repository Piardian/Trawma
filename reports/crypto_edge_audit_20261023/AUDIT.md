# Kripto edge iddiasının bağımsız yeniden hesaplaması

Tarih: 23 Ekim 2026. Yerel önbellek ve mevcut simülatör kullanıldı; piyasa verileri yeniden indirilmedi. Canlı işlem veya servis başlatılmadı.

Sonuç: Seçilmiş sepetin komisyon sonrası pozitif geçmiş getirisi yeniden üretildi. Gerçekçi bütün maliyetler sonrası kalıcı ve örneklem dışı edge kanıtlanmış değildir.

## Yeniden üretim

`python scripts/audit_crypto_edge_claim.py` sekiz sembolü iki motorla, orijinal betikteki aynı ayarlarla çalıştırır. Simülatör kaynak dosyası değiştirilmez; bellekte eklenen alanlar yalnızca komisyonu, fonlamayı ve başlangıç riskini kaydeder. Orijinal işlem defteri korunur.

268 işlemin sembol, motor, yön, giriş ve çıkış zamanları bire bir eşleşti; eşleşmeyen satır yok. Net R farkının maksimum mutlak değeri 2,22e-16 (kayan nokta hassasiyeti).

| Metrik | Yeniden hesaplanan |
|---|---:|
| Seçilmiş strateji | 8 |
| İşlem | 268 |
| Kazanan | 143 (%53,36) |
| Brüt toplam | +65,71235R |
| Komisyon | −23,90586R |
| Modellenmiş fonlama | −0,13597R |
| Net toplam | +41,67052R |
| İşlem başına ortalama | +0,15549R |
| PF | 1,34536 |
| Ham t / iki taraflı p | 2,16347 / 0,03139 |
| Giriş zamanına göre sıralanan kapanmış işlem eğrisi DD | 20,99151R |

R, her işlemin başlangıç stop riskine oranıdır. R toplamı hesap yüzdesi getirisi değildir. Buradaki DD, eşzamanlı açık pozisyonların fiyatlanmış portföy DD'si değildir.

## Seçim yanlılığı

Orijinal `scripts/verify_trawma_real_orderflow.py`, tüm test sonucunu gördükten sonra `net_r > 0` ve `pf > 1.15` sağlayan hücreleri seçiyor. Aynı veri üzerinde hesaplanan sepet p değeri bu seçim etkisini düzeltmiyor. Ayrı sembollerde aynı gün açılan işlemler de bağımsız gözlem kabul edilemez.

| Evren | İşlem | Net | PF |
|---|---:|---:|---:|
| Test edilen 16 hücrenin tamamı | 508 | −7,17559R | 0,97251 |
| Sonradan seçilmiş 8 hücre | 268 | +41,67052R | 1,34536 |
| Dışarıda bırakılan hücreler | 240 | −48,84611R | — |

Tüm evrenin eksi olması, önceden belirlenmiş bir alt kümenin ileride kârlı olamayacağını göstermez. Bu sonuç, test sonrasında yapılan seçimin yeni veri üzerinde doğrulanması gerektiğini gösterir.

Aynı UTC giriş günündeki işlemleri birlikte tutan, işlemsiz günleri de içeren günlük bootstrap: 69 gün, 20.000 tekrar, sabit rastgelelik tohumu 20261023. Ortalama R'nin %95 aralığı **[−0,10502R; +0,43256R]**. Bu yaklaşım günler arası bağımsızlık varsayar ve seçim yanlılığını düzeltmez; buna rağmen sıfır zaten aralık içindedir. Dolayısıyla ham p=0,03139 bir doğrulama belgesi değildir.

## Maliyet duyarlılığı

Orijinal komisyon her yönde 4bps (%0,04). Aşağıdaki ek maliyet komisyon, spread veya kayma yükü olarak düşünülebilir; aynı girişler, çıkışlar, pozisyonlar ve başlangıç riskleri sabit tutulur. Bu bir muhasebe duyarlılığıdır; farklı maliyetlerde emir yürütme veya sinyal filtresi yeniden simüle edilmemiştir. Kullanıcının gerçek hesap komisyonu doğrulanmamıştır.

| Her yönde toplam sürtünme | Ek maliyet/her yön | Net | PF | Ham p |
|---|---:|---:|---:|---:|
| 4bps | 0bps | +41,67R | 1,345 | 0,0314 |
| 5bps | 1bps | +35,69R | 1,289 | 0,0650 |
| 6bps | 2bps | +29,72R | 1,235 | 0,1241 |
| 7bps | 3bps | +23,74R | 1,184 | 0,2190 |
| 8bps | 4bps | +17,76R | 1,135 | 0,3576 |
| 9bps | 5bps | +11,79R | 1,087 | 0,5416 |

Aynı işlemler varsayımında başabaş ek maliyet her yönde yaklaşık 6,97bps; başlangıç 4bps ile toplam yaklaşık 10,97bps/her yön. Gerçek fonlama hatasının etkisi bu eşikte düzeltilmiş değildir. Kârın pozitif kalması ile istatistiksel kanıt farklıdır: yalnızca +1bps/her yön eklendiğinde ham p bile 0,05'i geçiyor.

## Yürütme ve veri konusunda sınırlar

- `pragma/backtest_engine.py` giriş ve çıkış komisyonunu kesiyor. Ayrı bir spread, emir defteri veya kayma modeli yok; giriş sonraki barın açılışında, stop ve hedefler tam seviyelerinde gerçekleşiyor. Bu nedenle önceki metindeki “kayma dahil tam gerçek maliyet” ifadesi desteklenmiyor.
- Fonlama, gerçek tarihsel oran ve ödeme saatleriyle hesaplanmıyor. Pozisyon yaşı her 8 saati doldurduğunda sabit 0,0001 kesiliyor; long/short ödeme yönü dikkate alınmıyor. Seçilmiş sepetin toplam fonlama kesintisi yalnızca 0,13597R. 8 saatten kısa 251 işlemin 57'si kayıtlı zamanlara göre bir 8 saatlik UTC ödeme sınırını geçiyor; bunlar fonlamanın neden pozisyon yaşına bağlanamayacağını gösterir. Çıkış zamanı bar başlangıcı olarak tutulduğundan bu sayı yaklaşık bir taramadır, gerçek borç hesabı değildir.
- Binance fonlaması, kontratın ödeme anında açık pozisyon taşımasına ve oran/yöne bağlıdır; varsayılan saatler 00:00, 08:00, 16:00 UTC olmakla birlikte kontrat aralığı değişebilir. [Binance fonlama açıklaması](https://www.binance.com/en-NZ/support/faq/detail/360033525031). Long/short ödeme yönü ve komisyonun hesap koşullarına bağlı olması: [Binance işlem maliyetleri](https://www.binance.com/en-PH/support/faq/detail/98488a516eb84e3eb34605683dffd554).
- Momentum motoru 20 bar zaman stopu atıyor; genel varsayılan 16. Ayrıca zaman stopu yalnızca TP1 alınmamışsa uygulanıyor. En uzun seçilmiş işlem 34 saat. Bütün pozisyonlar için “16 bar ile sınırlı” iddiası doğru değil.
- Kayıtlarda `volume_delta = buy_volume - sell_volume = 2*buy_volume - volume` tutarlı. Bu, verinin iç tutarlılığını doğrular; borsadan kaynak doğrulaması için bağımsız indirme yapılmadı. Taker alım/satım hacmi katılımcının kurumsal kimliğini göstermez ve M1 mumlar milisaniyelik emir akışı sunmaz.
- MT5'te gerçek hacim eksikliği ile farklı kripto piyasalarındaki kâr/zarar farkı tek başına nedensellik kanıtı değildir. Delta katkısını ayırmak için aynı piyasa, dönem ve stratejide kontrollü karşılaştırma gerekir.

## Karar

Maliyet sonrası edge adayı var. “Kesin doğrulanmış edge” ifadesi mevcut kanıtı aşıyor. Bu sekiz hücrenin kuralları ve seçimi sabitlenerek, seçimde kullanılmamış sonraki bir dönemde, gerçek komisyon ve tarihsel fonlamayla, açıkça modellenmiş kaymayla değerlendirilmesi gerekir. Mevcut veriyi yeniden bölmek, daha önce tüm sonuçlar görülmüş olduğu için bağımsız yeni veri üretmez.

Dosyalar: `summary.json`, `all_trades.csv` (508 işlem), `selected_trades.csv` (268 işlem), `data_info.json`. Sayılar yerel önbelleğin bu çalıştırmasına aittir.
