"""Frozen research only. No live settings, orders or parameter search."""
from pathlib import Path
import sys, json, hashlib, inspect
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import strict_multiyear_validation as strict
from pragma.orderflow_engine import calculate_orderflow_features, evaluate_cvd_momentum_trigger

OUT=ROOT/'reports/xrp_htf_timestop_20261024'
OUT.mkdir(exist_ok=True)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,x): (OUT/name).write_text(json.dumps(x,indent=2,default=str,allow_nan=False),encoding='utf-8')

def trend(bars):
    d=bars.resample('1D').agg({'open':'first','high':'max','low':'min','close':'last'})
    counts=bars.close.resample('1D').count()
    # UTC daily close becomes available at next midnight. Require 50 full days.
    d=d[counts.eq(24)]
    d['ema']=d.close.ewm(span=50,adjust=False,min_periods=50).mean()
    d.index=d.index+pd.Timedelta(days=1)
    aligned=d.reindex(bars.index+pd.Timedelta(hours=1),method='ffill')
    aligned.index=bars.index
    return aligned

def metrics(df,col='net_r'):
    df=df.sort_values('exit_time',kind='stable') if len(df) else df
    r=df[col].to_numpy(float); eq=np.r_[0.,r.cumsum()]; loss=-r[r<0].sum()
    return dict(n=len(r),net_r=float(r.sum()),mean_r=float(r.mean()) if len(r) else None,
      pf=float(r[r>0].sum()/loss) if loss else None,dd_r=float((np.maximum.accumulate(eq)-eq).max()))

def main():
    bars=strict.load('XRPUSDT','H1');btc=strict.load('BTCUSDT','H1')
    ledger=ROOT/'reports/multiyear_claim_audit_20261023/rerun_XRPUSDT_H1_trades.csv'
    old=pd.read_csv(ledger)
    for c in ['entry_time','exit_time']:old[c]=pd.to_datetime(old[c],utc=True)
    paths=[ledger,ROOT/'scripts/audit_xrp_htf_timestop.py',strict.OUT/'data/XRPUSDT_H1.parquet',strict.OUT/'data/BTCUSDT_H1.parquet',strict.OUT/'funding/XRPUSDT.json',strict.OUT/'sources/pragma/backtest_engine.py',ROOT/'pragma/orderflow_engine.py']
    hashes={str(p.relative_to(ROOT)):sha(p) for p in paths}
    variants=['baseline20','d1ema50_signal_close','d1ema50_previous_day_close','time16','early6_mfe05','early8_mfe05','no_time_stop','model1_proxy']
    save('protocol.json',dict(hashes=hashes,variants=variants,primary='d1ema50_signal_close',
      data_start=str(bars.index[0]),data_end=str(bars.index[-1]),
      rules='D1 EMA50: 50 completed full UTC days; signal H1 close versus latest available D1 EMA. Alternative previous D1 close fixed in advance. MFE: maximum high/low excursion of first 6/8 held bars below 0.5R -> exit that bar close; otherwise retain baseline20. time16 preserves original engine index convention (entry bar age0). No-time-stop retains TP1 breakeven and data-end liquidation.',
      model1_proxy='Exploratory new definition, not canonical Model1: D1 direction + most recent closed H4 three-candle FVG POI, signal H1 intersects POI, H1 sweeps prior20 high/low and closes back inside, directional H1 three-candle FVG in last3 completed bars. Keep CVD entry/risk/targets unchanged.',
      inference='All historical data already viewed. No virgin OOS. 5-day circular bootstrap seed20261023,10000 repeats. Closed-trade DD excludes unrealized losses. Primary fee5+slip2 bps per side plus historical adverse funding. OHLC execution is not broker verified. No best variant selection.'))
    d=trend(bars)
    sign=np.where(bars.close>d.ema,1,np.where(bars.close<d.ema,-1,0))
    prevsign=np.where(d.close>d.ema,1,np.where(d.close<d.ema,-1,0))
    # Future mutation and prefix checks for HTF availability, including midnight.
    for k in [1500,10000,30000,len(bars)-100]:
        p=trend(bars.iloc[:k]);pd.testing.assert_frame_equal(p,d.iloc[:k])
        altered=bars.copy();altered.loc[altered.index[k]:,['open','high','low','close']]*=7
        pd.testing.assert_frame_equal(trend(altered).iloc[:k],d.iloc[:k])
    oldidx=bars.index.get_indexer(old.entry_time-pd.Timedelta(hours=1));assert (oldidx>=0).all()
    old['htf_direction']=sign[oldidx];old['trend_allowed']=old.htf_direction.eq(old.side.map({'LONG':1,'SHORT':-1}))
    old.to_csv(OUT/'original569_classified.csv',index=False)
    fixed={name:metrics(g) for name,g in [('all',old),('long',old[old.side.eq('LONG')]),('short',old[old.side.eq('SHORT')]),('accepted',old[old.trend_allowed]),('rejected',old[~old.trend_allowed])]}
    fixed['exits']={name:metrics(g) for name,g in old.groupby('exit_reason')}
    save('original569_summary.json',fixed)
    h4=bars.resample('4h').agg({'high':'max','low':'min','close':'last'})
    full=bars.close.resample('4h').count().eq(4);h4=h4[full]
    h4['bull_lo']=h4.high.shift(2).where(h4.low>h4.high.shift(2));h4['bull_hi']=h4.low.where(h4.bull_lo.notna())
    h4['bear_lo']=h4.high.where(h4.high<h4.low.shift(2));h4['bear_hi']=h4.low.shift(2).where(h4.bear_lo.notna())
    h4=h4.ffill();h4.index+=pd.Timedelta(hours=4)
    a=h4.reindex(bars.index+pd.Timedelta(hours=1),method='ffill');a.index=bars.index
    sweep_l=(bars.low<bars.low.shift(1).rolling(20).min())&(bars.close>bars.low.shift(1).rolling(20).min())
    sweep_s=(bars.high>bars.high.shift(1).rolling(20).max())&(bars.close<bars.high.shift(1).rolling(20).max())
    fvg_l=(bars.low>bars.high.shift(2)).rolling(3).max().fillna(0).astype(bool)
    fvg_s=(bars.high<bars.low.shift(2)).rolling(3).max().fillna(0).astype(bool)
    model_l=(sign==1)&(bars.low<=a.bull_hi)&(bars.high>=a.bull_lo)&sweep_l&fvg_l
    model_s=(sign==-1)&(bars.low<=a.bear_hi)&(bars.high>=a.bear_lo)&sweep_s&fvg_s
    features=calculate_orderflow_features(bars,config=strict.OrderFlowConfig(strict_real_delta=True)) if hasattr(strict,'OrderFlowConfig') else None
    cache={}
    def cached_eval(prefix,**kw):
        key=prefix.index[-1]
        if key not in cache:cache[key]=evaluate_cvd_momentum_trigger(prefix,**kw)
        return cache[key]
    results={}
    for variant in variants:
        print('RUN',variant,flush=True)
        def gate(i,side):
            s=1 if side=='LONG' else -1
            if variant=='d1ema50_signal_close':return sign[i]==s
            if variant=='d1ema50_previous_day_close':return prevsign[i]==s
            if variant=='model1_proxy':return bool(model_l.iloc[i] if s==1 else model_s.iloc[i])
            return True
        def customize(source):
            anchor='        if side not in ("LONG","SHORT"): continue'
            assert source.count(anchor)==1
            source=source.replace(anchor,anchor+'\n        if not research_gate(i,side): continue')
            if variant in ['time16','no_time_stop']:
                source=source.replace('pos_max_hold = int(decision.metrics.get("max_hold_bars", 20))','pos_max_hold = '+('16' if variant=='time16' else '1000000000'))
            if variant.startswith('early'):
                n=6 if 'early6' in variant else 8
                source=source.replace('    funding_events: int = 0','    research_mfe: float = 0.0\n    funding_events: int = 0')
                anchor='            stop_hit=(lo<=pos.stop if pos.side=="LONG" else hi>=pos.stop)'
                source=source.replace(anchor,'            pos.research_mfe=max(pos.research_mfe, ((hi-pos.entry) if pos.side=="LONG" else (pos.entry-lo))/pos.risk)\n'+anchor)
                anchor='if not pos.tp1_taken and (i - pos.entry_index) >= pos.max_hold_bars:'
                assert source.count(anchor)==1
                source=source.replace(anchor,f'if not pos.tp1_taken and ((i-pos.entry_index >= {n-1} and pos.research_mfe < 0.5) or (i-pos.entry_index >= pos.max_hold_bars)):')
            return source
        scope=dict(strict.__dict__,customize=customize)
        src=inspect.getsource(strict.make_engine).replace('    name="pragma._strict_engine_"','    source=customize(source)\n    name="pragma._strict_engine_"')
        exec(src,scope);fn=scope['make_engine'](variant!='baseline20')
        fn.__globals__['research_gate']=gate
        fn.__globals__['evaluate_cvd_momentum_trigger']=cached_eval
        if features is not None:fn.__globals__['calculate_orderflow_features']=lambda *a,**k:features
        res=fn(bars,symbol='XRPUSDT',engine='cvd_momentum',strict_real_delta=True,fee_bps_per_side=4.,funding_rate=.0001,btc_frame=btc)
        df=pd.DataFrame(res['trades'])
        if df.empty:
            results[variant]={'legacy':dict(n=0,net_r=0,dd_r=0),'primary':dict(n=0,net_r=0,dd_r=0)};continue
        df['symbol']='XRPUSDT';df['timeframe']='H1'
        if variant=='baseline20':
            keys=['entry_time','exit_time','side','exit_reason']
            expected=old.copy()
            for c in ['entry_time','exit_time']:expected[c]=expected[c].astype(str)
            merged=df.merge(expected,on=keys,how='outer',suffixes=('_new','_old'),indicator=True)
            assert merged._merge.eq('both').all() and len(df)==569
            assert (merged.net_r_new-merged.net_r_old).abs().max()<1e-10
        df=strict.enrich(df)
        for c in ['entry_time','exit_time']:df[c]=pd.to_datetime(df[c],utc=True)
        df.to_csv(OUT/(variant+'.csv'),index=False)
        test=df[(df.entry_time>=pd.Timestamp('2024-01-01',tz='UTC'))&(df.exit_time+pd.Timedelta(hours=1)<=strict.ASOF)]
        results[variant]=dict(legacy=metrics(df),primary=metrics(df,'primary_fee5_slip2'),stress=metrics(df,'stress_fee5_slip4'),
          ci95=strict.bootstrap(df,'primary_fee5_slip2'),retrospective_2024_2026=metrics(test,'primary_fee5_slip2'),
          yearly={str(y):dict(legacy=metrics(g),primary=metrics(g,'primary_fee5_slip2')) for y,g in df.groupby(df.entry_time.dt.year)},
          sides={s:metrics(g,'primary_fee5_slip2') for s,g in df.groupby('side')},exits={s:metrics(g,'primary_fee5_slip2') for s,g in df.groupby('exit_reason')})
        save('summary_partial.json',results)
        print('DONE',variant,json.dumps(results[variant]['primary']),flush=True)
    assert all(sha(ROOT/p)==h for p,h in hashes.items())
    save('summary.json',results);save('completion.json',dict(complete=True,baseline569_parity=True,htf_prefix_future_mutation_passed=True,input_hashes_unchanged=True,outputs={p.name:sha(p) for p in OUT.glob('*.csv')}))

if __name__=='__main__':main()
