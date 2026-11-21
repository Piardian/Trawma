"""SOL H1 demo-only runner; independent state, lock, PnL and Telegram queue."""
from pathlib import Path
import argparse
import json
import os
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pragma.mt5_sol_h1_trial import HOME,runtime,setup


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--watch",action="store_true");parser.add_argument("--report",action="store_true");parser.add_argument("--preflight",action="store_true")
    args=parser.parse_args()
    import MetaTrader5 as mt5
    original=json.loads((ROOT/"artifacts/mt5_demo_trial_20261023/config.json").read_text(encoding="utf-8"))
    if not mt5.initialize(path=original["terminal_executable"]):
        raise RuntimeError("MT5 connection failed")
    cfg=setup(mt5);mod=runtime();trial=mod.DemoTrial(mt5,cfg,HOME)
    if args.report or args.preflight:
        print(json.dumps(trial.report(),indent=2));mt5.shutdown();return
    import msvcrt
    lock=(HOME/"daemon.lock").open("a+b");lock.seek(0)
    if not lock.read(1):lock.write(b"0");lock.flush()
    lock.seek(0)
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:mt5.shutdown();return
    (HOME/"daemon.pid").write_text(str(os.getpid()),encoding="ascii")
    stop=threading.Event();worker=threading.Thread(target=trial.telegram.worker,args=(stop,),daemon=True);worker.start()
    trial.event("daemon_start",timeframe="H1",pid=os.getpid(),magic=26102311)
    trial.telegram.enqueue(f"h1_start:{os.getpid()}:{mod.now().isoformat()}","TRAWMA SOL H1 DEMO AYAKTA\nAyrı H1 momentum denemesi baslatildi.\nRisk: en cok %0,1; M15 ile ortak toplam stop-risk siniri %0,4.\nYeni kapanmis H1 sinyali beklenecek; eski sinyale emir acilmayacak.")
    try:
        while True:
            try:
                if not trial.cycle():break
            except PermissionError as exc:
                mod.write_json(HOME/"guard_stop.json",dict(error=str(exc),utc=mod.now().isoformat()))
                trial.event("ACCOUNT_GUARD_STOP",error=str(exc));break
            except Exception as exc:trial.event("cycle_error",error=str(exc))
            if not args.watch:break
            time.sleep(5)
    finally:stop.set();mt5.shutdown();lock.close()


if __name__=="__main__":main()
