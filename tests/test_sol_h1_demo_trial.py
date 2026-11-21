from datetime import datetime,timezone
from types import SimpleNamespace as NS

import pytest

from pragma import mt5_demo_trial as original
from pragma.mt5_sol_h1_trial import runtime,MAGIC


def test_h1_namespace_does_not_mutate_m15_runtime():
    mod=runtime()
    assert mod.BAR_MINUTES==60
    assert original.BAR_MINUTES==15
    assert set(mod.MAGICS)=={MAGIC}
    assert MAGIC not in original.MAGICS
    assert mod.HOME!=original.HOME
    assert mod.DemoTrial is not original.DemoTrial


def test_h1_time_stop_is_21_hours_not_21_quarters(tmp_path,monkeypatch):
    mod=runtime()
    mt5=NS(ORDER_TYPE_BUY=0)
    cfg=dict(end_utc="2026-10-31T21:00:00+00:00")
    trial=mod.DemoTrial(mt5,cfg,tmp_path)
    p=NS(identifier=11,ticket=22,magic=MAGIC,symbol="SOLUSD",volume=8.,price_open=100.,sl=99.,type=0)
    trial.state["positions"]["11"]=dict(initial_volume=8.,tp1_taken=False,be_pending=False,tp1=101.3,entry_utc="2026-10-23T08:00:02+00:00",max_hold_bars=20)
    trial.positions=lambda:[p]
    trial.tick=lambda s:(NS(volume_step=1.,volume_min=1.,trade_tick_size=.01),NS(bid=100.,ask=100.1))
    calls=[];trial.close=lambda p,v,r:calls.append(r)
    monkeypatch.setattr(mod,"now",lambda:datetime(2026,10,23,14,0,tzinfo=timezone.utc))
    trial.manage();assert calls==[]
    monkeypatch.setattr(mod,"now",lambda:datetime(2026,10,24,4,59,tzinfo=timezone.utc))
    trial.manage();assert calls==[]
    monkeypatch.setattr(mod,"now",lambda:datetime(2026,10,24,5,0,tzinfo=timezone.utc))
    trial.manage();assert calls==["TIME_STOP"]


def test_report_positions_are_separate_but_risk_is_shared(tmp_path):
    mod=runtime()
    positions=[NS(magic=26102301),NS(magic=MAGIC),NS(magic=999)]
    fake=NS(positions_get=lambda:positions)
    h1=mod.DemoTrial(fake,{},tmp_path/"h1")
    m15=original.DemoTrial(fake,{},tmp_path/"m15")
    assert [p.magic for p in h1.positions()]==[MAGIC]
    assert [p.magic for p in m15.positions()]==[26102301]
    assert [p.magic for p in h1.shared_risk_positions()]==[26102301,MAGIC]
    assert [p.magic for p in m15.shared_risk_positions()]==[26102301,MAGIC]


def test_existing_m15_risk_blocks_h1_entry_without_sending(tmp_path):
    mod=runtime()
    p=NS(magic=26102301,sl=99.,type=0,symbol="XRPUSD",volume=38.,price_open=100.)
    fake=NS(ORDER_TYPE_BUY=0,ORDER_TYPE_SELL=1,order_calc_profit=lambda typ,s,v,e,sl:-abs(e-sl)*v,positions_get=lambda:[p])
    cfg=dict(login=123,risk_pct=.1,max_open_risk_pct=.4)
    fake.orders_get=lambda:[]
    trial=mod.DemoTrial(fake,cfg,tmp_path)
    trial.account=lambda:NS(equity=10000.)
    trial.tick=lambda s:(NS(digits=2,trade_stops_level=5,point=.01,volume_min=1.,volume_step=1.,volume_max=300.),NS(bid=100.,ask=100.02))
    sent=[];trial.send=lambda req:sent.append(req)
    signal=dict(reference_price=100.,risk=1.,side="LONG",rr_tp2=2.5)
    with pytest.raises(RuntimeError,match="aggregate open stop risk"):
        trial._open_locked(MAGIC,signal)
    assert sent==[]
