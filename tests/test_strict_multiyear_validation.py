import pandas as pd
import pytest

from scripts import strict_multiyear_validation as audit


def event(when,rate=".001",mark="100"):
    return dict(fundingTime=int(pd.Timestamp(when).timestamp()*1000),fundingRate=rate,markPrice=mark)


def trade(**values):
    return dict(entry_time="2021-01-01T07:00Z",exit_time="2021-01-01T09:00Z",timeframe="H1",tp1_time=None,side="LONG",risk=10.,**values)


def data(records,marks=None):
    return dict(records=records,mark_candles=marks or {},large_gaps=[])


def test_funding_uses_real_settlement_not_position_age():
    r=audit.historical_funding(trade(),data([event("2021-01-01T08:00:00.001Z")]))
    assert r[:2]==pytest.approx((.01,.01))
    assert r[2:]==(1,0)


def test_short_receives_positive_rate_and_partial_quantity():
    t=trade();t.update(side="SHORT",tp1_time="2021-01-01T07:00Z")
    r=audit.historical_funding(t,data([event("2021-01-01T08:00Z")]))
    assert r[:2]==pytest.approx((-.005,-.005))


def test_missing_mark_uses_official_candle_and_adverse_bound():
    e=event("2021-01-01T08:00Z",mark="")
    mark={str(e['fundingTime']):dict(open=100.,low=95.,high=105.,close=101.)}
    r=audit.historical_funding(trade(),data([e],mark))
    assert r[:2]==pytest.approx((.01,.0105))
    assert r[3]==1
    with pytest.raises(RuntimeError,match="Missing settlement"):
        audit.historical_funding(trade(),data([e]))


def test_uncertain_entry_boundary_never_invents_credit():
    t=trade();t['entry_time']="2021-01-01T08:00Z";t['side']="SHORT"
    base,adverse,_,_=audit.historical_funding(t,data([event("2021-01-01T08:00Z")]))
    assert base==pytest.approx(-.01)
    assert adverse==0


def test_missing_rate_gap_held_by_trade_fails():
    d=data([event("2021-01-01T08:00Z")]);d['large_gaps']=[dict(start=int(pd.Timestamp('2020-12-31T16:00Z').timestamp()*1000),end=int(pd.Timestamp('2021-01-01T08:00Z').timestamp()*1000))]
    with pytest.raises(RuntimeError,match="gap overlaps"):
        audit.historical_funding(trade(),d)


def test_conservative_collision_changes_fill_and_is_deterministic():
    from pragma.orderflow_engine import OrderFlowConfig,TriggerDecision
    frame=pd.DataFrame(dict(open=100.,high=100.2,low=99.8,close=100.,volume=100.,volume_delta=10.),index=pd.date_range('2021-01-01',periods=150,freq='h',tz='UTC'))
    frame.loc[frame.index[80],'high']=103.
    untouched=frame.copy(deep=True)
    def decision(prefix,**kwargs):
        if prefix.index[-1]==frame.index[79]:
            return TriggerDecision('EXECUTE',side='LONG',metrics=dict(risk=1.,max_hold_bars=20,rr_tp1=1.3,rr_tp2=2.5))
        return TriggerDecision('NO_TRADE')
    outputs=[]
    for corrected in [False,True,True]:
        engine=audit.make_engine(corrected)
        engine.__globals__['evaluate_cvd_momentum_trigger']=decision
        result=engine(frame,symbol='BTCUSDT',engine='cvd_momentum',funding_rate=0.,config=OrderFlowConfig(filter_low_volume_days=False,active_hours_utc=(0,24)))
        outputs.append(result['trades'])
    old=outputs[0][0];new=outputs[1][0]
    assert old['net_r']+old['fee_r_4bps']==pytest.approx(1.9)
    assert new['net_r']+new['fee_r_4bps']==pytest.approx(.65)
    assert new['exit_reason']=='TP1_BE_COLLISION'
    assert outputs[1]==outputs[2]
    pd.testing.assert_frame_equal(frame,untouched)
