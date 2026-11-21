import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts import run_frozen_crypto_holdout as audit
from pragma.orderflow_engine import OrderFlowConfig, TriggerDecision


def sample():
    idx=pd.date_range("2026-10-20",periods=150,freq="15min",tz="UTC")
    return pd.DataFrame({"open":100.,"high":100.2,"low":99.8,"close":100.,"volume":100.,"volume_delta":10.},index=idx)


def engine_at(tmp_path,monkeypatch,start,signals):
    monkeypatch.setattr(audit,"STUDY",tmp_path)
    source=tmp_path/"frozen_sources/pragma/backtest_engine.py"
    source.parent.mkdir(parents=True)
    source.write_bytes((audit.ROOT/"pragma/backtest_engine.py").read_bytes())
    engine=audit.make_engine(start)
    def trigger(frame,**kwargs):
        if frame.index[-1] in signals:
            return TriggerDecision("EXECUTE",side="LONG",metrics={"risk":1.,"max_hold_bars":20,"rr_tp1":1.3,"rr_tp2":2.5})
        return TriggerDecision("NO_TRADE")
    engine.__globals__["evaluate_cvd_momentum_trigger"]=trigger
    return engine


def run(engine,frame):
    return engine(frame,symbol="BTCUSDT",engine="cvd_momentum",funding_rate=0.,
                  config=OrderFlowConfig(active_hours_utc=(0,24),filter_low_volume_days=False))


def test_funding_sign_partial_size_and_real_clock():
    t=dict(entry_time="2026-10-22T07:00Z",exit_time="2026-10-22T09:00Z",tp1_time="2026-10-22T07:30Z",side="LONG",risk=10.)
    f=[dict(fundingTime=int(pd.Timestamp("2026-10-22T08:00:00.001Z").timestamp()*1000),fundingRate="0.0001",markPrice="1000")]
    assert audit.funding_cost(t,f)==pytest.approx(.005)
    assert audit.funding_cost({**t,"side":"SHORT"},f)==pytest.approx(-.005)
    assert audit.funding_cost({**t,"exit_time":"2026-10-22T07:45Z"},f)==0
    assert audit.funding_cost({**t,"tp1_time":"2026-10-22T08:00Z"},f)==pytest.approx(.01)


def test_holdout_gating_excludes_warmup_positions(tmp_path,monkeypatch):
    frame=sample()
    engine=engine_at(tmp_path,monkeypatch,frame.index[80],{frame.index[59],frame.index[79]})
    trades=run(engine,frame)["trades"]
    assert len(trades)==1
    assert pd.Timestamp(trades[0]["entry_time"])==frame.index[80]


def test_last_bar_stop_is_not_mistaken_for_open_trade_and_gap_is_adverse(tmp_path,monkeypatch):
    frame=sample()
    frame.iloc[-1,frame.columns.get_loc("open")]=98.
    frame.iloc[-1,frame.columns.get_loc("low")]=97.9
    engine=engine_at(tmp_path,monkeypatch,frame.index[148],{frame.index[147]})
    trade=run(engine,frame)["trades"][0]
    assert trade["exit_reason"]=="SL"
    assert trade["net_r"]+trade["fee_r_4bps"]==pytest.approx(-2.)


def test_same_bar_tp1_breakeven_collision_is_conservative(tmp_path,monkeypatch):
    frame=sample()
    frame.iloc[80,frame.columns.get_loc("high")]=103.
    frame.iloc[80,frame.columns.get_loc("low")]=99.8
    engine=engine_at(tmp_path,monkeypatch,frame.index[80],{frame.index[79]})
    trade=run(engine,frame)["trades"][0]
    assert trade["exit_reason"]=="TP1_BE_COLLISION"
    assert trade["net_r"]+trade["fee_r_4bps"]==pytest.approx(.65)


def test_end_of_data_position_remains_distinguishable(tmp_path,monkeypatch):
    frame=sample()
    engine=engine_at(tmp_path,monkeypatch,frame.index[149],{frame.index[148]})
    trade=run(engine,frame)["trades"][0]
    assert trade["exit_reason"]=="END_OF_DATA"
    assert trade["net_r"]+trade["fee_r_4bps"]==pytest.approx(0.)


def test_no_early_pass_and_negative_90_day_cohort_fails():
    start=pd.Timestamp("2026-10-23T00:00Z")
    rule=dict(minimum_prospective_days=90,minimum_closed_trades=200,primary_pf_min=1.1,
              bootstrap_repeats=200,day_block_length=5,seed=20261023)
    rows=[dict(entry_time=str(start+pd.Timedelta(hours=i*5)),primary_net_r=-1.,stress_net_r=-1.) for i in range(200)]
    assert audit.prospective_decision(rows,start,start+pd.Timedelta(days=89),rule)["status"]=="INSUFFICIENT_SAMPLE"
    assert audit.prospective_decision(rows,start,start+pd.Timedelta(days=90),rule)["status"]=="NOT_CONFIRMED"


def test_freeze_refuses_changed_sources(tmp_path,monkeypatch):
    monkeypatch.setattr(audit,"STUDY",tmp_path/"study")
    monkeypatch.setattr(audit,"ROOT",tmp_path)
    monkeypatch.setattr(audit,"LOCKED",["source.py"])
    (tmp_path/"source.py").write_text("version=1")
    first=audit.freeze()
    assert audit.freeze()==first
    (tmp_path/"source.py").write_text("version=2")
    with pytest.raises(RuntimeError,match="Frozen sources changed"):
        audit.freeze()
