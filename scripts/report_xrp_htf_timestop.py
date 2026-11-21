"""Render the completed, frozen XRP research outputs into a Turkish report."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
from scripts import strict_multiyear_validation as strict

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/xrp_htf_timestop_20261024'

def main():
    assert json.loads((OUT/'completion.json').read_text())['complete']
    results=json.loads((OUT/'summary.json').read_text())
    control=pd.read_csv(strict.OUT/'runs/XRPUSDT_H1_corrected.csv',keep_default_na=False)
    control=strict.enrich(control)
    for c in ['entry_time','exit_time']:control[c]=pd.to_datetime(control[c],utc=True)
    control.to_csv(OUT/'corrected20_control.csv',index=False)
    from scripts.audit_xrp_htf_timestop import metrics,sha,trend
    bars=strict.load('XRPUSDT','H1');daily=trend(bars)
    checked=0
    for name,v in results.items():
        path=OUT/(name+'.csv')
        if not path.exists():
            assert v['primary']['n']==0
            continue
        t=pd.read_csv(path,keep_default_na=False)
        assert len(t)==v['primary']['n']
        assert np.allclose(t.primary_fee5_slip2,t.gross_r-t.fee_r_4bps*7/4-t.adverse_funding_r)
        assert abs(t.primary_fee5_slip2.sum()-v['primary']['net_r'])<1e-9
        if name=='no_time_stop':assert not t.exit_reason.eq('TIME_STOP').any()
        if name.startswith('d1ema50'):
            ix=bars.index.get_indexer(pd.to_datetime(t.entry_time,utc=True)-pd.Timedelta(hours=1))
            price=bars.close.to_numpy()[ix] if name.endswith('signal_close') else daily.close.to_numpy()[ix]
            allowed=np.where(price>daily.ema.to_numpy()[ix],'LONG','SHORT')
            assert (allowed==t.side.to_numpy()).all()
        if name.startswith('early'):
            for row in t[t.exit_reason.eq('TIME_STOP')].itertuples():
                entry=pd.Timestamp(row.entry_time);exit=pd.Timestamp(row.exit_time)
                age=(exit-entry)/pd.Timedelta(hours=1)
                if age<20:
                    n=6 if 'early6' in name else 8
                    held=bars.loc[entry:exit]
                    mfe=((held.high.max()-row.entry_price) if row.side=='LONG' else (row.entry_price-held.low.min()))/row.risk
                    assert age==n-1 and mfe<0.5
        checked+=1
    (OUT/'independent_checks.json').write_text(json.dumps(dict(checked_variants=checked,cost_identity=True,ema_direction=True,early_exit_mfe=True,no_time_stop_absence=True,strict_execution_tests_passed=6),indent=2),encoding='utf-8')
    results['corrected20_control']=dict(legacy=metrics(control),primary=metrics(control,'primary_fee5_slip2'),stress=metrics(control,'stress_fee5_slip4'),ci95=strict.bootstrap(control,'primary_fee5_slip2'),yearly={str(y):dict(primary=metrics(g,'primary_fee5_slip2')) for y,g in control.groupby(control.entry_time.dt.year)})
    (OUT/'comparison.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    fixed=json.loads((OUT/'original569_summary.json').read_text())
    lines=['# XRP H1: HTF ve time-stop kanıt denetimi','',
      '**Sonuç: Edge kanıtlanmadı. D1 EMA50 filtresi bu veride kazancı iyileştirmedi.**','',
      'Girdi 2020-01-06–2026-10-23 tarihli donmuş H1 verisi. Tarihsel dönem önceden incelendi; bu çalışma bağımsız ileri test değildir. Sonuçlar XRP H1 içindir; portföy geneline taşınamaz.','',
      '## 569 işlemin doğrudan doğrulanması','',
      '| Grup | İşlem | Eski model net R | Kapanmış işlem DD R |','|---|---:|---:|---:|']
    for k in ['all','long','short','accepted','rejected']:
        m=fixed[k];lines.append(f'| {k} | {m["n"]} | {m["net_r"]:.2f} | {m["dd_r"]:.2f} |')
    lines+=['','202 elenen kaydın 195 tanesi ters yönde, 7 tanesi EMA ısınması nedeniyle yönü bilinmeyen işlemdir. Bilinmeyen yön ters trend diye sınıflanamaz.',
      'Time-stop sayısı 145; eski modelde toplam +1.11R. SL etiketi TP1 sonrası başa baş kapanışlarını da içerir. İlk iddiadaki 15.58R/24 işlem bu CSV ile uyuşmuyor.',
      '569 kayıt motor yeniden oynatımında işlem anahtarları ve net R açısından birebir doğrulandı. Mevcut işlemleri elemek ile sinyalleri motorda elemek farklıdır: filtre açık pozisyon takvimini ve sonraki girişleri değiştirir.','',
      '## Tam motor karşılaştırması','',
      'baseline20 orijinal yürütmedir. Diğer satırlar düzeltilmiş yürütmeyi kullanır ve corrected20_control ile karşılaştırılmalıdır. Düzeltilmiş yürütmede stop boşlukları aleyhte, aynı mum TP1/BE teması ihtiyatlı çözülür; son bar yönetilir. Bu OHLC varsayımıdır, gerçek tick/fill kanıtı değildir.',
      'Birincil maliyet: taraf başına 5 baz puan ücret + 2 baz puan kayma ve tarihsel funding belirsizliğinin aleyhte sınırı. Stres: 5+4 baz puan. DD başlangıç 0R dahil, kapanmış işlemler üzerindedir; açık pozisyon DD ölçülmedi.','',
      '| Varyant | İşlem | Eski maliyet net R | Birincil net R | DD R | PF | Stres net R | Ortalama R %95 blok GA |','|---|---:|---:|---:|---:|---:|---:|---|']
    for k in ['baseline20','corrected20_control','d1ema50_signal_close','d1ema50_previous_day_close','time16','early6_mfe05','early8_mfe05','no_time_stop','model1_proxy']:
        v=results[k];m=v['primary'];ci=v.get('ci95');pf=m.get('pf');stress=v.get('stress',{}).get('net_r',0)
        lines.append(f'| {k} | {m["n"]} | {v["legacy"]["net_r"]:.2f} | {m["net_r"]:.2f} | {m["dd_r"]:.2f} | {pf:.3f}' .rstrip() + f' | {stress:.2f} | [{ci[0]:.4f}, {ci[1]:.4f}] |' if pf is not None and ci else f'| {k} | {m["n"]} | {v["legacy"]["net_r"]:.2f} | {m["net_r"]:.2f} | {m["dd_r"]:.2f} | ölçülmedi | {stress:.2f} | yetersiz örnek |')
    lines+=['','## Yıllara göre birincil net R','',
      '| Yıl | Düzeltilmiş kontrol | D1 EMA50 | Önceki D1 kapanışı | 16 bar | İlk6 MFE | İlk8 MFE | Süresiz |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for y in range(2020,2027):
        vals=[results[k].get('yearly',{}).get(str(y),{}).get('primary',{}).get('net_r',0) for k in ['corrected20_control','d1ema50_signal_close','d1ema50_previous_day_close','time16','early6_mfe05','early8_mfe05','no_time_stop']]
        lines.append('| '+str(y)+' | '+' | '.join(f'{v:.2f}' for v in vals)+' |')
    lines+=['','## Kurallar ve sınırlar','',
      '- D1 EMA50 yalnızca kapanmış tam UTC günlerden hesaplandı; 50 günlük ısınma tamamlanmadan giriş reddedildi. Ana kural sinyal H1 kapanışını mevcut EMA ile karşılaştırır. Önceki D1 kapanışı ayrı sabit duyarlılık testidir. H4 swing yapısı ayrıca test edilmedi.',
      '- HTF hesaplarında dört kesitte prefix ve gelecekteki fiyatları değiştirme kontrolleri geçti. Motorun mevcut bağımsız doğrulama testleri: 6 geçti.',
      '- CVD sinyali max_hold_bars değerini 20 olarak belirliyor. Sadece OrderFlowConfig değiştirmek etkisiz kalır. 16 varyantı motorun yaş indeksini korur: giriş barı yaş0, yaş16 bar kapanışında çıkar; tam 16 mum kapanışı değildir.',
      '- İlk6/İlk8: ilk 6 veya 8 giriş mumu boyunca brüt MFE +0.5R altında kalırsa o mum kapanışında çıkılır. MFE aşıldıysa eski 20 bar kuralı sürer. Salt 6/8 bar zaman çıkışı farklı bir deneydir.',
      '- Süresiz varyant sadece zaman çıkışını kaldırır. TP1 sonrası başa baş stop, SL/TP ve veri sonu kapaması sürer. Yeni işlem takvimi yeniden hesaplanır.',
      '- Model1_proxy araştırma için burada tanımlanmış D1 yön + H4 FVG POI + H1 sweep + H1 FVG kapısıdır; mevcut onaylı Model 1 uygulaması değildir. Giriş, risk ve hedefler CVD motorunda sabit tutuldu. POI son oluşan H4 FVG sınırıdır; yaş/mitigasyon ayarı optimize edilmedi. Sıfır veya az işlem başarı sayılmaz.',
      '- Son ayın seçilmiş 12 işlemi, 2021/2024 zararlarını artıya çevirme iddiasını kanıtlamaz. Aynı geçmişte birden çok varyanta bakıldı; en iyi görünen sonucu bağımsız edge diye sunamayız.',
      '- Sonraki adım: tek bir kuralı sabitleyip henüz görülmemiş ileri gölge dönemde spread, funding ve fill bağlantısıyla ölçmek. Bu sonuçlar canlı aktivasyon gerekçesi sağlamıyor.','',
      '## Yeniden üretim','',
      '`python -m scripts.audit_xrp_htf_timestop` ardından `python -m scripts.report_xrp_htf_timestop`. Girdi hashleri protocol.json, işlem bazlı sonuçlar CSV, tamamlanma ve kontroller completion.json içindedir.','']
    (OUT/'REPORT_TR.md').write_text('\n'.join(lines),encoding='utf-8')
    (OUT/'report_manifest.json').write_text(json.dumps(dict(control_source_sha256=sha(strict.OUT/'runs/XRPUSDT_H1_corrected.csv'),report_sha256=sha(OUT/'REPORT_TR.md'),comparison_sha256=sha(OUT/'comparison.json')),indent=2),encoding='utf-8')

if __name__=='__main__':main()
