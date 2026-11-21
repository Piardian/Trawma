"""Binance-flow -> MT5 DEMO-only trial. No real-account execution path.

This is a separate broker experiment, not the frozen five-asset backtest.
Broker positions/deals are the source of truth; all sends recheck account mode.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_FLOOR
import hashlib
import json
import math
from pathlib import Path
import time
from urllib.request import urlopen

import numpy as np
import pandas as pd

from .data.binance_data import _parse_rows
from .demo_telegram import TelegramOutbox
from .symbol_entry_guard import account_entry_lock, assert_symbol_free
from .orderflow_engine import (OrderFlowConfig, calculate_orderflow_features,
    evaluate_cvd_momentum_trigger, evaluate_orderflow_trigger,
    detect_orderflow_pools, btc_cvd_regime_filter)

ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/"artifacts/mt5_demo_trial_20261023"
BAR_MINUTES=15
MAGICS={26102301:("XRPUSDT","XRPUSD","cvd_momentum"),
        26102302:("SOLUSDT","SOLUSD","cvd_momentum"),
        26102303:("XRPUSDT","XRPUSD","orderflow_absorption"),
        26102304:("SOLUSDT","SOLUSD","orderflow_absorption")}
RISK_MAGICS=set(MAGICS)|{26102311}


class OrderRejected(RuntimeError):
    """Confirmed rejection: no order needs uncertain-fill reconciliation."""


def now():
    return datetime.now(timezone.utc)


def write_json(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(value,indent=2,default=str),encoding="utf-8")
    tmp.replace(path)


def floor_step(value,step):
    return float((Decimal(str(value))/Decimal(str(step))).to_integral_value(rounding=ROUND_FLOOR)*Decimal(str(step)))


def assert_demo(mt5,config,allow_disabled=False):
    acc=mt5.account_info()
    terminal=mt5.terminal_info()
    if acc is None or terminal is None or not terminal.connected:
        raise RuntimeError("MT5 is disconnected")
    if acc.trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO:
        raise PermissionError("DEMO ONLY: account is not demo; no order permitted")
    if acc.login!=config["login"] or acc.server!=config["server"]:
        raise PermissionError("Pinned demo account identity changed")
    if acc.margin_mode!=mt5.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING:
        raise PermissionError("Trial requires hedging account for independent engine positions")
    if not allow_disabled and (not acc.trade_allowed or not acc.trade_expert or not terminal.trade_allowed or terminal.tradeapi_disabled):
        raise PermissionError("MT5 automated trading is disabled")
    return acc


def load_market():
    clock=pd.Timestamp.now(tz="UTC")
    def fetch(symbol):
        interval="1h" if BAR_MINUTES==60 else "15m"
        with urlopen(f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval={interval}&limit=1000",timeout=20) as response:
            payload=json.load(response)
        if not isinstance(payload,list):
            raise RuntimeError(f"Binance API error: {payload}")
        frame=_parse_rows(payload)
        frame=frame.loc[frame.index+pd.Timedelta(minutes=BAR_MINUTES)<=clock]
        if len(frame)<800 or not frame.index.to_series().diff().dropna().eq(pd.Timedelta(minutes=BAR_MINUTES)).all():
            raise RuntimeError(f"{symbol}: insufficient or gapped closed history")
        if clock-(frame.index[-1]+pd.Timedelta(minutes=BAR_MINUTES))>=pd.Timedelta(minutes=BAR_MINUTES):
            raise RuntimeError(f"{symbol}: stale signal bars")
        return symbol,frame
    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(fetch,list(dict.fromkeys(["BTCUSDT"]+[cell[0] for cell in MAGICS.values()]))))


def latest_signal(frame,btc,engine):
    cfg=OrderFlowConfig(strict_real_delta=True)
    ts=frame.index[-1]
    if btc.index[-1]!=ts:
        return None,"btc_time_mismatch"
    if not cfg.active_hours_utc[0]<=ts.hour<cfg.active_hours_utc[1]:
        return None,"inactive_hours"
    day=ts.normalize()
    daily=frame.volume.groupby(frame.index.normalize()).sum()
    history=daily.loc[daily.index<day].tail(5)
    if ts.weekday()>=5 or len(history)<5 or history.mean()<=0:
        return None,"low_volume_day"
    pace=float(frame.loc[frame.index.normalize()==day,"volume"].sum())
    if pace<.70*float(history.mean())*((ts-day).total_seconds()/86400):
        return None,"low_volume_pace"
    features=calculate_orderflow_features(frame,config=cfg)
    prefix=features.iloc[-101:]
    atr=float(features.atr_14.iloc[-1])
    ref=float(frame.close.iloc[-1])
    if not math.isfinite(atr) or atr<=0:
        return None,"invalid_atr"
    if engine=="cvd_momentum":
        decision=evaluate_cvd_momentum_trigger(prefix,config=cfg,strict_real_delta=True,fee_bps_per_side=4.)
        risk=float(decision.metrics.get("risk",atr*1.2))
        hold=int(decision.metrics.get("max_hold_bars",20))
        rr1=float(decision.metrics.get("rr_tp1",1.3)); rr2=float(decision.metrics.get("rr_tp2",2.5))
    elif engine=="orderflow_absorption":
        bar=frame.iloc[-1]
        touched=[p for p in detect_orderflow_pools(prefix,config=cfg) if float(bar.low)<=p.upper and float(bar.high)>=p.lower]
        pool=next((p for p in reversed(touched) if p.side in ("LONG","SHORT")),None)
        if pool is None:
            return None,"no_directional_pool"
        decision=evaluate_orderflow_trigger(prefix,pool.side,poi=pool,config=cfg,strict_real_delta=True)
        risk=max(atr,ref*.0004*2.5); hold=16; rr1=1.; rr2=2.
    else:
        raise ValueError("Unsupported trial engine")
    if decision.action!="EXECUTE":
        return None,decision.reason
    regime=str(btc_cvd_regime_filter(btc,config=cfg).iloc[-1])
    if regime!=("IMBALANCE_BULL" if decision.side=="LONG" else "IMBALANCE_BEAR"):
        return None,"btc_regime_veto"
    if 2*.0004*ref/risk>.25:
        return None,"original_cost_veto"
    return dict(side=decision.side,risk=risk,reference_price=ref,bar_time=str(ts),
                max_hold_bars=hold,rr_tp1=rr1,rr_tp2=rr2,regime=regime),"execute"


class DemoTrial:
    def __init__(self,mt5,config,home=HOME):
        self.mt5=mt5; self.config=config; self.home=Path(home)
        self.home.mkdir(parents=True,exist_ok=True)
        path=self.home/"state.json"
        self.state=json.loads(path.read_text(encoding="utf-8")) if path.exists() else dict(last_bar={},positions={},pending={})
        self.market=None
        self.last_fetch_bucket=None
        self.last_report=0.
        self.market_retry_at=0.
        self.telegram=TelegramOutbox(self.home)

    def save(self):
        write_json(self.home/"state.json",self.state)

    def event(self,kind,**fields):
        data=dict(utc=now().isoformat(),event=kind,**fields)
        with (self.home/"events.jsonl").open("a",encoding="utf-8") as f:
            f.write(json.dumps(data,default=str)+"\n")
        print(json.dumps(data,default=str),flush=True)

    def account(self,allow_disabled=False):
        return assert_demo(self.mt5,self.config,allow_disabled)

    def positions(self):
        positions=self.mt5.positions_get()
        if positions is None:
            raise RuntimeError(f"positions_get failed: {self.mt5.last_error()}")
        return [p for p in positions if p.magic in MAGICS]

    def shared_risk_positions(self):
        positions=self.mt5.positions_get()
        if positions is None:
            raise RuntimeError("Cannot read shared demo risk")
        return [p for p in positions if p.magic in RISK_MAGICS]

    def tick(self,symbol):
        info=self.mt5.symbol_info(symbol)
        tick=self.mt5.symbol_info_tick(symbol)
        if info is None or tick is None or tick.bid<=0 or tick.ask<tick.bid:
            raise RuntimeError(f"No valid broker quote for {symbol}")
        age=time.time()-(tick.time-self.config["broker_clock_offset_seconds"])
        if age>60 or age < -60:
            raise RuntimeError(f"Stale/unexpected broker tick clock: {symbol}, age={age:.1f}s")
        return info,tick

    def send(self,request):
        self.account()
        check=self.mt5.order_check(request)
        if check is None or check.retcode!=0:
            raise OrderRejected(f"order_check rejected: {check}")
        # The mode/identity check is adjacent to every actual send, including exits.
        self.account()
        if request.get("action")==self.mt5.TRADE_ACTION_DEAL and not request.get("position"):
            if not getattr(self,"_entry_lock_held",False):
                raise OrderRejected("Entry send requires the shared account lock")
            try:
                assert_symbol_free(self.mt5,self.config['login'],request['symbol'])
            except RuntimeError as exc:
                raise OrderRejected(str(exc)) from exc
        result=self.mt5.order_send(request)
        self.event("order_result",request=request,result=result._asdict() if result else None)
        if result is None or result.retcode not in (self.mt5.TRADE_RETCODE_DONE,self.mt5.TRADE_RETCODE_DONE_PARTIAL):
            if result is not None and result.retcode not in (10012,10031):
                raise OrderRejected(f"order_send rejected: {result}")
            raise RuntimeError(f"order_send not confirmed; reconcile before any entry retry: {result}")
        return result

    def fill_mode(self,info):
        # SYMBOL_FILLING_* is a bitmask; ORDER_FILLING_* is an enumeration.
        if info.filling_mode & 1:
            return self.mt5.ORDER_FILLING_FOK
        if info.filling_mode & 2:
            return self.mt5.ORDER_FILLING_IOC
        raise RuntimeError("No supported FOK/IOC fill mode")

    def sizing(self,symbol,side,entry,stop,info,equity):
        order_type=self.mt5.ORDER_TYPE_BUY if side=="LONG" else self.mt5.ORDER_TYPE_SELL
        probe=float(info.volume_max)
        pnl=self.mt5.order_calc_profit(order_type,symbol,probe,entry,stop)
        if pnl is None or pnl>=0:
            raise RuntimeError("Cannot calculate stop loss in account currency")
        per_lot=abs(pnl)/probe
        budget=equity*self.config["risk_pct"]/100
        volume=floor_step(min(info.volume_max,budget/per_lot),2*info.volume_step)
        # Both TP1 and remaining position must be tradable. Never round up risk.
        if volume<2*info.volume_min:
            raise RuntimeError("Risk budget cannot fund two minimum-volume exit legs")
        return volume,volume*per_lot

    def recover(self,positions):
        for p in positions:
            key=str(p.identifier)
            if key not in self.state["positions"]:
                pending=self.state["pending"].get(str(p.magic))
                if pending is None or p.symbol!=pending["symbol"]:
                    raise RuntimeError("Unknown trial position; refusing to invent lifecycle data")
                meta={**pending,"ticket":p.ticket,"position_id":p.identifier,
                      "entry_price":p.price_open,"initial_volume":p.volume,
                      "entry_utc":datetime.fromtimestamp(p.time-self.config["broker_clock_offset_seconds"],timezone.utc).isoformat()}
                sign=1 if p.type==self.mt5.ORDER_TYPE_BUY else -1
                meta["tp1"]=p.price_open+sign*meta["rr_tp1"]*meta["risk"]
                self.state["positions"][key]=meta
                self.state["pending"].pop(str(p.magic),None)
                self.save()
                self.event("position_reconciled",position=meta)

    def open(self,magic,signal):
        with account_entry_lock(self.config['login']):
            for directory in [ROOT/"artifacts/mt5_demo_trial_20261023",ROOT/"artifacts/mt5_sol_h1_trial_20261023"]:
                state_path=directory/"state.json"
                if state_path.exists() and json.loads(state_path.read_text(encoding="utf-8")).get("pending"):
                    raise RuntimeError("Unresolved entry in a demo experiment; shared entries paused")
            self._entry_lock_held=True
            try:
                return self._open_locked(magic,signal)
            finally:
                self._entry_lock_held=False

    def _open_locked(self,magic,signal):
        acc=self.account()
        _,symbol,engine=MAGICS[magic]
        if str(magic) in self.state["pending"]:
            raise RuntimeError("Unresolved prior entry; manual reconciliation required")
        current=self.shared_risk_positions()
        assert_symbol_free(self.mt5,self.config['login'],symbol)
        info,tick=self.tick(symbol)
        mid=(tick.ask+tick.bid)/2
        if abs(mid/signal["reference_price"]-1)>.03:
            raise RuntimeError("Binance/broker basis exceeds 3%; mapping rejected")
        risk=signal["risk"]*mid/signal["reference_price"]
        if (tick.ask-tick.bid)/risk>.25:
            raise RuntimeError("Broker spread consumes more than 25% of stop risk")
        sign=1 if signal["side"]=="LONG" else -1
        entry=float(tick.ask if sign==1 else tick.bid)
        sl=round(entry-sign*risk,info.digits)
        tp=round(entry+sign*signal["rr_tp2"]*risk,info.digits)
        risk=abs(entry-sl)
        minimum=info.trade_stops_level*info.point
        if (tick.bid-sl if sign==1 else sl-tick.ask)<minimum:
            raise RuntimeError("Broker minimum stop distance not met")
        volume,risk_money=self.sizing(symbol,signal["side"],entry,sl,info,acc.equity)
        outstanding=0.
        for p in current:
            if p.sl<=0:
                raise RuntimeError("Existing trial position missing broker stop")
            calc=self.mt5.order_calc_profit(p.type,p.symbol,p.volume,p.price_open,p.sl)
            if calc is None:
                raise RuntimeError("Cannot measure current open risk")
            outstanding+=max(0.,-calc)
        if outstanding+risk_money>acc.equity*self.config["max_open_risk_pct"]/100+1e-6:
            raise RuntimeError("Maximum aggregate open stop risk reached")
        meta=dict(symbol=symbol,source_symbol=MAGICS[magic][0],engine=engine,magic=magic,
                  signal=signal,risk=risk,risk_money=risk_money,rr_tp1=signal["rr_tp1"],
                  max_hold_bars=signal["max_hold_bars"],tp1_taken=False,be_pending=False,
                  intended_volume=volume,sl=sl,tp2=tp,created_utc=now().isoformat())
        request=dict(action=self.mt5.TRADE_ACTION_DEAL,symbol=symbol,volume=volume,
                     type=self.mt5.ORDER_TYPE_BUY if sign==1 else self.mt5.ORDER_TYPE_SELL,
                     price=entry,sl=sl,tp=tp,deviation=30,magic=magic,
                     comment=f"TWdemo_{magic}",type_time=self.mt5.ORDER_TIME_GTC,type_filling=self.fill_mode(info))
        self.state["pending"][str(magic)]=meta
        self.save()  # Write-ahead: a crash can never silently re-send an entry.
        try:
            self.send(request)
        except OrderRejected:
            self.state["pending"].pop(str(magic),None)
            self.save()
            raise
        except Exception:
            self.event("entry_unresolved",magic=magic)
            raise
        self.recover(self.positions())
        self.report()  # Notify from broker deals, never from an unfilled signal.

    def close(self,p,volume,reason):
        info,tick=self.tick(p.symbol)
        request=dict(action=self.mt5.TRADE_ACTION_DEAL,position=p.ticket,symbol=p.symbol,
                     volume=float(volume),type=self.mt5.ORDER_TYPE_SELL if p.type==self.mt5.ORDER_TYPE_BUY else self.mt5.ORDER_TYPE_BUY,
                     price=float(tick.bid if p.type==self.mt5.ORDER_TYPE_BUY else tick.ask),
                     deviation=30,magic=p.magic,comment=f"TW_{reason}",type_time=self.mt5.ORDER_TIME_GTC,type_filling=self.fill_mode(info))
        return self.send(request)

    def breakeven(self,p):
        info,_=self.tick(p.symbol)
        self.send(dict(action=self.mt5.TRADE_ACTION_SLTP,position=p.ticket,symbol=p.symbol,
                       sl=round(p.price_open,info.digits),tp=p.tp,magic=p.magic))

    def manage(self):
        positions=self.positions()
        self.recover(positions)
        ended=now()>=datetime.fromisoformat(self.config["end_utc"])
        for p in positions:
            meta=self.state["positions"][str(p.identifier)]
            try:
                info,tick=self.tick(p.symbol)
                if ended:
                    self.close(p,p.volume,"MONTH_END")
                    continue
                # A reduced volume after restart proves a partial fill happened;
                # don't close the remaining half a second time.
                if p.volume<meta["initial_volume"]-info.volume_step/2:
                    meta["tp1_taken"]=True
                    meta["tp1_exit_intent"]=False
                    meta["be_pending"]=abs(p.sl-p.price_open)>info.trade_tick_size/2
                elif meta.get("tp1_exit_intent"):
                    raise RuntimeError("Uncertain TP1 exit; reconcile broker volume before retrying")
                if meta.get("be_pending"):
                    self.breakeven(p); meta["be_pending"]=False; self.save()
                reached=tick.bid>=meta["tp1"] if p.type==self.mt5.ORDER_TYPE_BUY else tick.ask<=meta["tp1"]
                if reached and not meta["tp1_taken"]:
                    part=floor_step(meta["initial_volume"]*.5,info.volume_step)
                    if part<info.volume_min or p.volume-part<info.volume_min-1e-9:
                        raise RuntimeError("Partial exit volume is not tradable")
                    meta["tp1_exit_intent"]=True; self.save()
                    try:
                        result=self.close(p,part,"TP1")
                    except OrderRejected:
                        meta["tp1_exit_intent"]=False; self.save()
                        raise
                    if result.volume<=0:
                        raise RuntimeError("Partial exit returned zero executed volume")
                    meta["tp1_taken"]=True; meta["tp1_exit_intent"]=False; meta["be_pending"]=True; self.save()
                    self.breakeven(p); meta["be_pending"]=False; self.save()
                entry=datetime.fromisoformat(meta["entry_utc"])
                elapsed_bars=int((pd.Timestamp(now()).floor(f"{BAR_MINUTES}min")-pd.Timestamp(entry).floor(f"{BAR_MINUTES}min"))/pd.Timedelta(minutes=BAR_MINUTES))
                # Matches simulator: time stop only before TP1, bar closes after
                # max_hold_bars inclusive of the entry bar's opening timestamp.
                if not meta["tp1_taken"] and elapsed_bars>=meta["max_hold_bars"]+1:
                    self.close(p,p.volume,"TIME_STOP")
            except Exception as exc:
                self.event("management_error",ticket=p.ticket,error=str(exc))
        self.save()
        return ended and not self.positions()

    def report(self):
        acc=self.account(allow_disabled=True)
        start=datetime.fromisoformat(self.config["started_utc"])-timedelta(days=1)
        deals=self.mt5.history_deals_get(start,now()+timedelta(days=1))
        if deals is None:
            raise RuntimeError(f"history_deals_get failed: {self.mt5.last_error()}")
        ids={int(k) for k in self.state["positions"]}
        ids.update(d.position_id for d in deals if d.magic in MAGICS)
        own=[d for d in deals if d.position_id in ids and d.position_id!=0]
        positions=self.positions()
        raw=[d._asdict() for d in own]
        for d in raw:
            d["normalized_utc"]=datetime.fromtimestamp(d["time"]-self.config["broker_clock_offset_seconds"],timezone.utc).isoformat()
            if d["type"] not in (self.mt5.ORDER_TYPE_BUY,self.mt5.ORDER_TYPE_SELL):
                continue
            side="ALIS" if d["type"]==self.mt5.ORDER_TYPE_BUY else "SATIS"
            entry=d["entry"]==getattr(self.mt5,"DEAL_ENTRY_IN",0)
            label="ISLEM ACILDI" if entry else "ISLEM CIKISI / KISMI KAPANIS"
            meta=self.state["positions"].get(str(d["position_id"]),{})
            if entry:
                details=f"Stop: {meta.get('sl','broker kaydi')} | TP1: {meta.get('tp1','izleniyor')} | TP2: {meta.get('tp2','broker kaydi')}"
            else:
                realized=d["profit"]+d["commission"]+d["swap"]+d.get("fee",0.)
                details=f"Bu gerceklesen kaydin net sonucu: {realized:+.2f} {acc.currency} (komisyon/swap/fee dahil)"
            self.telegram.enqueue(f"deal:{acc.login}:{d['ticket']}",
                f"TRAWMA DEMO {BAR_MINUTES}m - {label}\n{d['symbol']} | {side} | {d['volume']} lot\n"
                f"Gerceklesen fiyat: {d['price']}\nMotor: {meta.get('engine',MAGICS.get(d['magic'],('','','broker'))[2])}\n"
                f"{details}\nPozisyon: {d['position_id']} | Deal: {d['ticket']}\nUTC: {d['normalized_utc']}\nHesap: DEMO")
        write_json(self.home/"broker_deals.json",raw)
        pd.DataFrame(raw).to_csv(self.home/"broker_deals.csv",index=False)
        net=sum(d.profit+d.commission+d.swap+getattr(d,"fee",0.) for d in own)
        floating=sum(p.profit+p.swap for p in positions)
        closed_ids=ids-{p.identifier for p in positions}
        per_position=[sum(d.profit+d.commission+d.swap+getattr(d,"fee",0.) for d in own if d.position_id==i) for i in closed_ids]
        end=datetime.fromisoformat(self.config["end_utc"])
        late=[d for d in raw if datetime.fromisoformat(d["normalized_utc"])>=end]
        net_at_end=sum(d["profit"]+d["commission"]+d["swap"]+d.get("fee",0.) for d in raw if datetime.fromisoformat(d["normalized_utc"])<end)
        summary=dict(updated_utc=now().isoformat(),login=acc.login,server=acc.server,verified_demo=True,currency=acc.currency,
                     started_utc=self.config["started_utc"],end_utc=self.config["end_utc"],initial_balance=self.config["initial_balance"],
                     current_account_balance=acc.balance,current_account_equity=acc.equity,
                     trial_realized_net=net,trial_open_profit_and_swap=floating,trial_mark_to_market_net=net+floating,
                     timeframe_minutes=BAR_MINUTES,
                     realized_net_before_month_end=net_at_end,
                     closed_positions=len(closed_ids),winning_closed_positions=sum(x>0 for x in per_position),
                     open_positions=len(positions),deal_count=len(own),deals_after_month_end=len(late),
                     pending_entries=list(self.state["pending"]),
                     telegram=self.telegram.stats(),
                     status="FINISHED" if now()>=end and not positions else "RUNNING",
                     scope="Only this experiment's magic numbers and broker position identifiers; other strategies excluded.")
        write_json(self.home/"performance.json",summary)
        write_json(self.home/"heartbeat.json",dict(utc=now().isoformat(),status=summary["status"],pid=__import__('os').getpid(),demo_verified=True))
        return summary

    def cycle(self):
        self.account()
        done=self.manage()  # Lifecycle continues even when Binance/network fails.
        if done:
            self.report(); return False
        if time.time()-self.last_report>=60:
            self.report(); self.last_report=time.time()
        bucket=int(time.time()//(BAR_MINUTES*60))
        if bucket!=self.last_fetch_bucket and time.time()>=self.market_retry_at and now()<datetime.fromisoformat(self.config["end_utc"]):
            try:
                market=load_market()
                latest=market["BTCUSDT"].index[-1]
                for magic,(symbol,_,engine) in MAGICS.items():
                    key=str(magic)
                    if key not in self.state["last_bar"]:
                        self.state["last_bar"][key]=str(latest)
                        self.save()
                        self.event("cell_armed_no_historical_entry",magic=magic,bar=str(latest))
                        continue
                    if str(latest)==self.state["last_bar"][key]:
                        continue
                    # Persist before evaluating or sending. Never replay a bar.
                    self.state["last_bar"][key]=str(latest); self.save()
                    if pd.Timestamp.now(tz="UTC")-(latest+pd.Timedelta(minutes=BAR_MINUTES))>pd.Timedelta(seconds=90):
                        self.event("signal_veto",magic=magic,reason="late_signal_no_backfill")
                        continue
                    if market[symbol].index[-1]!=latest:
                        self.event("signal_veto",magic=magic,reason="unaligned_symbol")
                        continue
                    signal,reason=latest_signal(market[symbol],market["BTCUSDT"],engine)
                    self.event("signal_evaluation",magic=magic,bar=str(latest),reason=reason,signal=signal)
                    if signal:
                        try:
                            self.open(magic,signal)
                        except Exception as exc:
                            self.event("entry_veto",magic=magic,error=str(exc))
                self.last_fetch_bucket=bucket
            except Exception as exc:
                self.market_retry_at=time.time()+20
                self.event("market_error",error=str(exc))
        return True


def setup(mt5):
    HOME.mkdir(parents=True,exist_ok=True)
    path=HOME/"config.json"
    if path.exists():
        config=json.loads(path.read_text(encoding="utf-8"))
        assert_demo(mt5,config)
        for name,expected in config["source_sha256"].items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
                raise RuntimeError("Demo trial source changed; do not silently change the experiment")
        return config
    a=mt5.account_info()
    if a is None or a.trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO:
        raise PermissionError("A verified demo account is required")
    offsets=[]
    for symbol in ["XRPUSD","SOLUSD"]:
        if not mt5.symbol_select(symbol,True):
            raise RuntimeError(f"Cannot select {symbol}")
        tick=mt5.symbol_info_tick(symbol)
        if tick is None:
            raise RuntimeError("No broker tick")
        offset=round((tick.time-time.time())/3600)*3600
        if abs(tick.time-time.time()-offset)>60:
            raise RuntimeError("Cannot establish broker clock offset")
        offsets.append(offset)
    if len(set(offsets))!=1:
        raise RuntimeError("Inconsistent broker clocks")
    config=dict(login=a.login,server=a.server,started_utc=now().isoformat(),
                end_utc="2026-10-31T21:00:00+00:00",initial_balance=a.balance,currency=a.currency,
                risk_pct=.1,max_open_risk_pct=.4,broker_clock_offset_seconds=offsets[0],
                cells={str(k):list(v) for k,v in MAGICS.items()},
                signal_source="Binance USD-M real taker M15; execution MT5 demo CFD",
                note="Separate XRP/SOL subset trial; not original five-asset portfolio.")
    assert_demo(mt5,config)
    config["source_sha256"]={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ["pragma/mt5_demo_trial.py","pragma/orderflow_engine.py","pragma/demo_telegram.py","scripts/run_mt5_demo_trial.py","scripts/watch_mt5_demo_trial.py"]}
    for name in config["source_sha256"]:
        target=HOME/"source_snapshot"/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    write_json(path,config)
    return config
