"""Freeze and audit inputs for the 2024-2026 four-way bias replay."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/bias_replay_2024_2026'
BEGONYA=Path(r'C:/Users/piard/Desktop/Begonya00')
MEGALORD=Path(r'C:/Users/piard/Desktop/MegalordProject')

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def dates(path):
    vals=[]
    for line in path.read_text(encoding='utf-8',errors='ignore').splitlines():
        try:
            row=json.loads(line)
        except Exception: continue
        for key in ('available_at','timestamp','time','datetime','entryTime','entry_time'):
            if row.get(key): vals.append(str(row[key])); break
        sig=row.get('signal') if isinstance(row,dict) else None
        if isinstance(sig,dict):
            for key in ('available_at','timestamp','datetime','entryTime','entry_time'):
                if sig.get(key): vals.append(str(sig[key])); break
    return (min(vals),max(vals),len(vals)) if vals else None

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    candidates=[]
    for root in (BEGONYA,MEGALORD):
        for p in root.rglob('*.jsonl'):
            if '.pytest' in str(p) or 'node_modules' in str(p): continue
            d=dates(p)
            if d: candidates.append({'path':str(p),'sha256':digest(p),'first':d[0],'last':d[1],'records_with_time':d[2]})
    protocol={'created_utc':datetime.now(timezone.utc).isoformat(),'period_start':'2024-01-01T00:00:00Z','period_end':'2026-10-23T23:59:59Z','four_ways':['Trawma','Trawma+Begonya','Trawma+CLT','Trawma+Begonya+CLT'],'price_source':'Existing locked Binance/MT5 snapshots; no price substitution','macro_rule':'Only information available by each bar timestamp may be used; no current gate backfill','clt_rule':'Only CLT records with symbol and available_at <= bar timestamp may be used','cost_rule':'Use the frozen Trawma primary and stress cost scenarios','sources':candidates}
    (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2,ensure_ascii=False),encoding='utf-8')
    beg=[x for x in candidates if 'Begonya00' in x['path'] and ('macro' in x['path'].lower() or 'gate' in x['path'].lower())]
    clt=[x for x in candidates if 'MegalordProject' in x['path'] and ('clt' in x['path'].lower() or 'checklist' in x['path'].lower() or 'native_bridge' in x['path'].lower())]
    report=['# 2024-2026 dört yönlü bias replay girdi denetimi','',f"Oluşturma: {protocol['created_utc']}",'','Bu dosya sonuç raporu değildir; çalıştırılabilir ve nedensel girdilerin kapsam denetimidir.','',f'- Begonya zaman damgalı aday JSONL: {len(beg)}',f'- CLT zaman damgalı aday JSONL: {len(clt)}','']
    if not beg: report.append('Begonya: 2024-2026 kapsamlı tarihsel gate arşivi bulunamadı.')
    else: report.append('Begonya adayları bulundu; sembol kapsamı ve kullanılabilirlik zamanı ayrıca doğrulanmalı.')
    if not clt: report.append('CLT: 2024-2026 kapsamlı, symbol + available_at içeren nedensel bias arşivi bulunamadı.')
    else: report.append('CLT adayları bulundu; bunların Trawma sembol/bar zamanlarıyla nedensel eşleşmesi ayrıca doğrulanmalı.')
    report += ['','Karar: Eksik bias girdisi sıfır veya nötr kabul edilerek sonuç üretilmeyecek. Girdi sözleşmesi tamamlanmadan dört performans sonucu hesaplanmayacak.','', 'Sonraki adım: tarihsel Begonya gate arşivini ve CLT available_at kayıtlarını oluşturmak; ardından aynı Trawma trade ledger üzerinde dört kolu çalıştırmak.']
    (OUT/'INPUT_AUDIT.md').write_text('\n'.join(report),encoding='utf-8')
    print(json.dumps({'begonya_candidates':len(beg),'clt_candidates':len(clt),'out':str(OUT)},ensure_ascii=False))
if __name__=='__main__': main()
