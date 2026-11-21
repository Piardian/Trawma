"""Predeclared common-window research; does not import a broker or send orders."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import sys
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'scripts'))
from run_snapshot_crypto_holdout import load_runner
from strict_multiyear_validation import historical_funding

OUT=ROOT/'reports/doge_link_bnb_research_20261023'
START=pd.Timestamp('2026-08-01T00:00:00Z')
WARMUP=START-pd.Timedelta(days=8)
END=pd.Timestamp('2026-10-23T08:45:00Z')
CELLS=[('DOGEUSDT','cvd_momentum'),('DOGEUSDT','orderflow_absorption'),
       ('LINKUSDT','cvd_momentum'),('BNBUSDT','cvd_momentum')]


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(exist_ok=True)
    protocol=dict(created_utc=datetime.now(timezone.utc).isoformat(),start=str(START),end_exclusive=str(END),warmup=str(WARMUP),
                  cells=CELLS,selection='All originally frozen DOGE/LINK/BNB cells, no retuning or dropping losses',
                  window_reason='Common cached data with eight warmup days; first full calendar month after availability',
                  primary='5bps fee + 2bps slippage each fill, actual adverse-bound funding',stress='5bps fee + 4bps slippage each fill',
                  execution='Locked causal M15 simulator, adverse gaps, SL-first and TP1/BE collisions; no M1 refinement',
                  population='Retrospective exploratory history, not unseen OOS; independent cells, not capital-constrained executable portfolio',
                  script_sha256=digest(Path(__file__)),source_cache_sha256={s:digest(ROOT/f'data_cache/binance_{s}_M15.csv') for s in ['BTCUSDT','DOGEUSDT','LINKUSDT','BNBUSDT']})
    path=OUT/'protocol.json'
    if path.exists():raise RuntimeError('Research already declared; preserve previous run')
    path.write_text(json.dumps(protocol,indent=2),encoding='utf-8')
    locked=load_runner()
    engine=locked.make_engine(START)
    frames={};spotchecks=[]
    for symbol in ['BTCUSDT','DOGEUSDT','LINKUSDT','BNBUSDT']:
        df=pd.read_csv(ROOT/f'data_cache/binance_{symbol}_M15.csv',parse_dates=['time'])
        df.index=pd.DatetimeIndex(pd.to_datetime(df.pop('time'),utc=True)).astype('datetime64[ns, UTC]')
        df=df.sort_index().loc[lambda x:(x.index>=WARMUP)&(x.index<END)]
        expected=pd.date_range(WARMUP,END-pd.Timedelta(minutes=15),freq='15min')
        if not df.index.equals(expected):raise RuntimeError(f'Incomplete/gapped common history: {symbol}')
        if not np.allclose(df.volume_delta,2*df.buy_volume-df.volume):raise RuntimeError('Bad taker delta')
        df.to_parquet(OUT/f'{symbol}_M15.parquet');frames[symbol]=df
        for ix in [0,len(df)//2,len(df)-1]:
            bar=df.iloc[ix];ts=df.index[ix]
            raw=locked.get_json('/fapi/v1/klines',symbol=symbol,interval='15m',startTime=int(ts.timestamp()*1000),limit=1)
            wanted=[float(bar[k]) for k in ['open','high','low','close','volume','buy_volume']]
            actual=[float(raw[0][i]) for i in [1,2,3,4,5,9]]
            if raw[0][0]!=int(ts.timestamp()*1000) or not np.allclose(wanted,actual,rtol=1e-10,atol=1e-10):raise RuntimeError(f'Official source mismatch {symbol} {ts}')
            spotchecks.append(dict(symbol=symbol,time=str(ts),raw=raw))
        print('Verified',symbol,len(df),flush=True)
    (OUT/'official_spotchecks.json').write_text(json.dumps(spotchecks),encoding='utf-8')
    funding={}
    for symbol in ['DOGEUSDT','LINKUSDT','BNBUSDT']:
        records=locked.get_json('/fapi/v1/fundingRate',symbol=symbol,startTime=int(START.timestamp()*1000),endTime=int(END.timestamp()*1000)-1,limit=1000)
        if not records or len(records)==1000:raise RuntimeError('Empty/truncated funding')
        times=[int(r['fundingTime']) for r in records]
        if times!=sorted(set(times)):raise RuntimeError('Funding duplicate/order')
        if times[0]-int(START.timestamp()*1000)>8*3600000 or int(END.timestamp()*1000)-times[-1]>8*3600000:raise RuntimeError('Funding boundary coverage')
        gaps=[dict(start=a,end=b) for a,b in zip(times,times[1:]) if b-a>8*3600000+60000]
        if gaps:raise RuntimeError(f'Funding gaps {symbol}')
        if any(not r.get('markPrice') or float(r['markPrice'])<=0 for r in records):raise RuntimeError('Missing funding mark; no zero-cost substitution')
        funding[symbol]=dict(records=records,large_gaps=[],mark_candles={})
        (OUT/f'{symbol}_funding.json').write_text(json.dumps(funding[symbol]),encoding='utf-8')
    rows=[];funnels={}
    for symbol,mode in CELLS:
        result=engine(frames[symbol],symbol=symbol,engine=mode,strict_real_delta=True,fee_bps_per_side=4.,funding_rate=0.,btc_frame=frames['BTCUSDT'])
        funnels[f'{symbol}:{mode}']=result['funnel_counts']
        for row in result['trades']:
            row.update(symbol=symbol,engine=mode,timeframe='M15')
            _,cost,n,_=historical_funding(row,funding[symbol])
            row['adverse_funding_r']=cost;row['funding_events']=n
            row['gross_r']=row['net_r']+row['fee_r_4bps']
            row['primary_net_r']=row['gross_r']-row['fee_r_4bps']*7/4-cost
            row['stress_net_r']=row['gross_r']-row['fee_r_4bps']*9/4-cost
            row['status']='OPEN_MARKED' if row['exit_reason']=='END_OF_DATA' else 'CLOSED'
            rows.append(row)
        print('Finished',symbol,mode,len(result['trades']),flush=True)
    pd.DataFrame(rows).to_csv(OUT/'trades.csv',index=False)
    summary=dict(protocol_sha256=digest(path),by_cell=[],funnels=funnels,decision='EXPLORATORY_ONLY_NO_DEPLOYMENT_APPROVAL')
    for symbol,mode in CELLS:
        subset=[r for r in rows if r['symbol']==symbol and r['engine']==mode]
        closed=[r for r in subset if r['status']=='CLOSED']
        monthly={m:locked.describe([r for r in closed if r['entry_time'][:7]==m],'primary_net_r') for m in ['2026-08','2026-09','2026-10']}
        summary['by_cell'].append(dict(symbol=symbol,engine=mode,closed_primary=locked.describe(closed,'primary_net_r'),closed_stress=locked.describe(closed,'stress_net_r'),open_marked=len(subset)-len(closed),by_entry_month=monthly))
    summary['output_sha256']={p.name:digest(p) for p in OUT.iterdir() if p.is_file() and p.name not in ['summary.json','REPORT.md']}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2,default=str),encoding='utf-8')
    print(json.dumps(summary['by_cell'],indent=2),flush=True)


if __name__=='__main__':main()
