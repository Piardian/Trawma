"""Run the isolated MT5 DEMO-only XRP/SOL trial; --preflight never sends orders."""
from pathlib import Path
import argparse
import json
import os
import sys
import time
import threading

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pragma.mt5_demo_trial import HOME,ROOT,DemoTrial,setup,now


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--preflight",action="store_true")
    parser.add_argument("--report",action="store_true")
    args=parser.parse_args()
    import MetaTrader5 as mt5
    existing=HOME/"config.json"
    pinned=json.loads(existing.read_text(encoding="utf-8")) if existing.exists() else {}
    init_kwargs={"path":pinned["terminal_executable"]} if pinned.get("terminal_executable") else {}
    if not mt5.initialize(**init_kwargs):
        raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
    config=setup(mt5)
    trial=DemoTrial(mt5,config)
    if args.preflight or args.report:
        print(json.dumps(trial.report(),indent=2))
        mt5.shutdown()
        return
    # Windows advisory byte-range lock is released by the OS on process death.
    import msvcrt
    lock=(HOME/"daemon.lock").open("a+b")
    lock.seek(0)
    if lock.read(1)==b"":
        lock.write(b"0");lock.flush()
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        print("A demo trial daemon is already running.")
        mt5.shutdown();return
    (HOME/"daemon.pid").write_text(str(os.getpid()),encoding="ascii")
    trial.event("daemon_start",pid=os.getpid(),login=config["login"],server=config["server"],end_utc=config["end_utc"])
    trial.telegram.enqueue(f"startup:{os.getpid()}:{now().isoformat()}","TRAWMA DEMO izleyicisi ayakta.\nXRPUSD / SOLUSD | M15 | Binance gercek delta sinyalleri.\nYalnizca brokerin dogruladigi gerceklesmis demo islemler bildirilecek.")
    stop=threading.Event()
    worker=threading.Thread(target=trial.telegram.worker,args=(stop,),daemon=True)
    worker.start()
    try:
        while True:
            try:
                if not trial.cycle():
                    trial.event("trial_finished");break
            except PermissionError as exc:
                trial.event("ACCOUNT_GUARD_STOP",error=str(exc))
                (HOME/"guard_stop.json").write_text(json.dumps(dict(utc=now().isoformat(),error=str(exc))),encoding="utf-8")
                trial.telegram.enqueue("account_guard:"+now().isoformat(),"TRAWMA DEMO DURDU: hesap/demo/emir yetki kontrolu basarisiz. Yeni emir gonderilmiyor. Kullanici kontrolu gerekli.")
                trial.telegram.flush_once()
                break
            except Exception as exc:
                trial.event("cycle_error",error=str(exc))
            if not args.watch:
                break
            time.sleep(5)
    finally:
        stop.set()
        mt5.shutdown()
        lock.close()


if __name__=="__main__":
    main()
