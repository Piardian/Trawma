"""Per-user hidden supervisor. Starts MT5 via the pinned demo runner and
restarts only this trial after crashes. Windows logon is required for MT5 GUI.
"""
from pathlib import Path
from datetime import datetime,timezone
import json
import os
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pragma.mt5_demo_trial import HOME,write_json


def main():
    import msvcrt
    HOME.mkdir(parents=True,exist_ok=True)
    lock=(HOME/"watchdog.lock").open("a+b")
    lock.seek(0)
    if not lock.read(1):
        lock.write(b"0");lock.flush()
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        return
    (HOME/"watchdog.pid").write_text(str(os.getpid()),encoding="ascii")
    python=str(Path(sys.executable).with_name("python.exe"))
    while True:
        if (HOME/"guard_stop.json").exists():
            write_json(HOME/"watchdog_heartbeat.json",dict(utc=datetime.now(timezone.utc).isoformat(),pid=os.getpid(),status="BLOCKED_ACCOUNT_GUARD"))
            return
        perf=HOME/"performance.json"
        if perf.exists() and json.loads(perf.read_text(encoding="utf-8")).get("status")=="FINISHED":
            return
        with (HOME/"daemon.stdout.log").open("a",encoding="utf-8") as out,(HOME/"daemon.stderr.log").open("a",encoding="utf-8") as err:
            child=subprocess.Popen([python,"-u",str(ROOT/"scripts/run_mt5_demo_trial.py"),"--watch"],cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
            while child.poll() is None:
                write_json(HOME/"watchdog_heartbeat.json",dict(utc=datetime.now(timezone.utc).isoformat(),pid=os.getpid(),child_pid=child.pid,status="SUPERVISING"))
                time.sleep(5)
        write_json(HOME/"watchdog_heartbeat.json",dict(utc=datetime.now(timezone.utc).isoformat(),pid=os.getpid(),child_pid=child.pid,status="RESTART_WAIT",exit_code=child.returncode))
        time.sleep(20)


if __name__=="__main__":
    main()
