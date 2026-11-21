from datetime import datetime, timezone
from types import SimpleNamespace as NS

import pytest

from pragma.mt5_demo_trial import DemoTrial,assert_demo,floor_step,OrderRejected


def config():
    return dict(login=123,server="test",risk_pct=.1,max_open_risk_pct=.4,
                broker_clock_offset_seconds=0,end_utc="2026-10-31T21:00:00+00:00")


class FakeMT5:
    TRADE_ACTION_DEAL=1
    ACCOUNT_TRADE_MODE_DEMO=0
    ACCOUNT_MARGIN_MODE_RETAIL_HEDGING=2
    ORDER_TYPE_BUY=0
    ORDER_TYPE_SELL=1
    TRADE_RETCODE_DONE=10009
    TRADE_RETCODE_DONE_PARTIAL=10010
    def __init__(self):
        self.acc=NS(login=123,server="test",trade_mode=0,trade_allowed=True,trade_expert=True,margin_mode=2)
        self.term=NS(connected=True,trade_allowed=True,tradeapi_disabled=False)
        self.sends=[]
        self.check_result=NS(retcode=0)
    def account_info(self): return self.acc
    def terminal_info(self): return self.term
    def order_check(self,r): return self.check_result
    def order_send(self,r):
        self.sends.append(r)
        return NS(retcode=10009,_asdict=lambda:dict(retcode=10009))
    def order_calc_profit(self,side,symbol,vol,entry,stop): return -(entry-stop)*vol


@pytest.mark.parametrize("field,value",[("trade_mode",2),("login",456),("server","different"),("margin_mode",0),("trade_allowed",False),("trade_expert",False)])
def test_account_guard_rejects_wrong_or_non_demo_account(field,value):
    mt5=FakeMT5();setattr(mt5.acc,field,value)
    with pytest.raises(PermissionError): assert_demo(mt5,config())
    assert mt5.sends==[]


def test_send_rechecks_demo_after_order_check(tmp_path):
    mt5=FakeMT5()
    def check(r):
        mt5.acc.trade_mode=2
        return NS(retcode=0)
    mt5.order_check=check
    trial=DemoTrial(mt5,config(),tmp_path)
    with pytest.raises(PermissionError):trial.send({"symbol":"XRPUSD"})
    assert mt5.sends==[]


def test_rejected_check_never_sends(tmp_path):
    mt5=FakeMT5();mt5.check_result=NS(retcode=10018)
    with pytest.raises(OrderRejected):DemoTrial(mt5,config(),tmp_path).send({})
    assert mt5.sends==[]


def test_lot_rounding_never_rounds_up_and_allows_exact_half_exit(tmp_path):
    trial=DemoTrial(FakeMT5(),config(),tmp_path)
    info=NS(volume_max=100.,volume_step=1.,volume_min=1.)
    volume,risk=trial.sizing("X", "LONG",100.,99.,info,9861.97)
    assert volume==8.
    assert risk<=9.86197
    assert volume/2==floor_step(volume/2,info.volume_step)
    with pytest.raises(RuntimeError,match="two minimum"):
        trial.sizing("X","LONG",100.,99.,info,500.)


def test_lot_size_obeys_broker_max(tmp_path):
    trial=DemoTrial(FakeMT5(),config(),tmp_path)
    volume,risk=trial.sizing("X","LONG",100.,99.,NS(volume_max=5.,volume_step=1.,volume_min=1.),100000.)
    assert volume==4.


def test_restart_recovers_partial_exit_without_repeating_it(tmp_path):
    trial=DemoTrial(FakeMT5(),config(),tmp_path)
    p=NS(identifier=77,ticket=88,magic=26102301,symbol="XRPUSD",volume=4.,price_open=100.,sl=99.,type=0)
    trial.state["positions"]["77"]=dict(initial_volume=8.,tp1_taken=False,be_pending=False,tp1=101.3,entry_utc=datetime.now(timezone.utc).isoformat(),max_hold_bars=20)
    trial.positions=lambda:[p]
    trial.tick=lambda s:(NS(volume_step=1.,volume_min=1.,trade_tick_size=.01),NS(bid=102.,ask=102.1))
    calls=[]
    trial.breakeven=lambda p:calls.append("BE")
    trial.close=lambda *a:calls.append("CLOSE")
    trial.manage()
    assert calls==["BE"]
    assert trial.state["positions"]["77"]["tp1_taken"]


def test_time_stop_uses_closed_bar_boundary(tmp_path):
    from pragma import mt5_demo_trial as mod
    trial=DemoTrial(FakeMT5(),config(),tmp_path)
    p=NS(identifier=77,ticket=88,magic=26102301,symbol="XRPUSD",volume=8.,price_open=100.,sl=99.,type=0)
    trial.state["positions"]["77"]=dict(initial_volume=8.,tp1_taken=False,be_pending=False,tp1=101.3,entry_utc="2026-10-23T08:00:02+00:00",max_hold_bars=20)
    trial.positions=lambda:[p]
    trial.tick=lambda s:(NS(volume_step=1.,volume_min=1.,trade_tick_size=.01),NS(bid=100.,ask=100.1))
    calls=[];trial.close=lambda p,v,r:calls.append(r)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(mod,"now",lambda:datetime(2026,10,23,13,0,tzinfo=timezone.utc))
        trial.manage();assert calls==[]
        patch.setattr(mod,"now",lambda:datetime(2026,10,23,13,15,tzinfo=timezone.utc))
        trial.manage();assert calls==["TIME_STOP"]


def test_uncertain_partial_exit_is_not_retried(tmp_path):
    trial=DemoTrial(FakeMT5(),config(),tmp_path)
    p=NS(identifier=77,ticket=88,magic=26102301,symbol="XRPUSD",volume=8.,price_open=100.,sl=99.,type=0)
    trial.state["positions"]["77"]=dict(initial_volume=8.,tp1_taken=False,be_pending=False,tp1=101.3,entry_utc=datetime.now(timezone.utc).isoformat(),max_hold_bars=20)
    trial.positions=lambda:[p]
    trial.tick=lambda s:(NS(volume_step=1.,volume_min=1.,trade_tick_size=.01),NS(bid=102.,ask=102.1))
    calls=[]
    def uncertain(*a):
        calls.append("SEND")
        raise RuntimeError("timeout")
    trial.close=uncertain
    trial.manage();trial.manage()
    assert calls==["SEND"]
    assert trial.state["positions"]["77"]["tp1_exit_intent"]
