# İleri dönem bias karşılaştırması

Başlangıç: `forward_start_utc.txt`.

Bu gölge süreç yalnızca kapanan Trawma bar olaylarını ve aynı anda okunabilen gate kayıtlarını arşivler. Emir göndermez, mevcut demo motorlarına müdahale etmez ve eksik Begonya/CLT bilgisini varsayılan yönle doldurmaz.

`forward_ledger.jsonl` içindeki her satırda Trawma kararı, Begonya gate gövdesi ve CLT kaydı ayrı alanlardadır. `UNAVAILABLE` sonucu ölçüm eksikliğidir; olumlu veya olumsuz sinyal olarak yorumlanmaz. İlk kurulumda geçmişe ait 326 olay tanı amacıyla görüldü ve ileri sonuç hesabından dışlandı.

Karşılaştırma sonuçları, anlamlı örneklem oluşunca aynı bar ve aynı maliyet protokolüyle hesaplanacaktır:

1. Trawma,
2. Trawma + Begonya,
3. Trawma + CLT,
4. Trawma + Begonya + CLT.

Şu an Begonya gate canlı olarak okunabiliyor; CLT için sembol ve `available_at` taşıyan nedensel kayıt bulunamadı. Bu nedenle süreç CLT durumunu `UNAVAILABLE` olarak yazmaktadır.
