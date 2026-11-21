"""Isolated H1 runtime using the same tested demo execution implementation.

Loads a separate module namespace, so changing H1 constants cannot mutate the
running M15 module. Source hashes pin both implementations to this trial.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/"artifacts/mt5_sol_h1_trial_20261023"
MAGIC=26102311


def runtime():
    name="pragma._sol_h1_demo_runtime"
    if name in sys.modules:
        return sys.modules[name]
    spec=importlib.util.spec_from_file_location(name,ROOT/"pragma/mt5_demo_trial.py")
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    module.HOME=HOME
    module.BAR_MINUTES=60
    module.MAGICS={MAGIC:("SOLUSDT","SOLUSD","cvd_momentum")}
    return module


def setup(mt5):
    mod=runtime()
    HOME.mkdir(parents=True,exist_ok=True)
    path=HOME/"config.json"
    if path.exists():
        config=json.loads(path.read_text(encoding="utf-8"))
        mod.assert_demo(mt5,config)
        for name,expected in config["source_sha256"].items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
                raise RuntimeError("H1 frozen sources changed")
        return config
    original=json.loads((ROOT/"artifacts/mt5_demo_trial_20261023/config.json").read_text(encoding="utf-8"))
    acc=mod.assert_demo(mt5,original)
    if not mt5.symbol_select("SOLUSD",True):
        raise RuntimeError("SOLUSD unavailable")
    config={k:original[k] for k in ["login","server","currency","broker_clock_offset_seconds","terminal_executable"]}
    config.update(started_utc=mod.now().isoformat(),end_utc="2026-10-31T21:00:00+00:00",
                  initial_balance=acc.balance,risk_pct=.1,max_open_risk_pct=.4,
                  cells={str(MAGIC):["SOLUSDT","SOLUSD","cvd_momentum"]},timeframe="H1",
                  max_hold_bars=20,rr_tp1=1.3,rr_tp2=2.5,
                  checkpoint="Month-end is an early observation, not proof of edge; no post-result retuning.",
                  note="Separate SOL H1 trial; shared 0.4% demo stop-risk cap with M15.",
                  signal_source="Binance USD-M SOL/BTC H1 real taker delta; MT5 SOLUSD demo execution")
    names=["pragma/mt5_demo_trial.py","pragma/mt5_sol_h1_trial.py","pragma/orderflow_engine.py","pragma/demo_telegram.py","scripts/run_sol_h1_demo_trial.py","scripts/watch_sol_h1_demo_trial.py","scripts/watch_mt5_demo_trial.py"]
    config["source_sha256"]={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in names}
    for name in names:
        target=HOME/"source_snapshot"/name
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
    mod.write_json(path,config)
    return config
