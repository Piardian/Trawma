"""Reuse the supervisor in a separate namespace with H1 paths and runner."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pragma.mt5_sol_h1_trial import HOME


def main():
    source=(ROOT/"scripts/watch_mt5_demo_trial.py").read_text(encoding="utf-8")
    source=source.replace('from pragma.mt5_demo_trial import HOME,write_json','from pragma.mt5_sol_h1_trial import HOME\nfrom pragma.mt5_demo_trial import write_json')
    source=source.replace('scripts/run_mt5_demo_trial.py','scripts/run_sol_h1_demo_trial.py')
    namespace={"__name__":"_h1_supervisor","__file__":str(ROOT/"scripts/watch_mt5_demo_trial.py")}
    exec(compile(source,"h1_supervisor","exec"),namespace)
    namespace["main"]()


if __name__=="__main__":main()
