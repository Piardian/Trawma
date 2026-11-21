"""Run the original locked study from verified saved sources, not working files.

No strategy, protocol, dates or hash expectations are changed. Run in its own
process: frozen modules deliberately replace their working-copy imports.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "reports/frozen_crypto_holdout_20261023"


def load_snapshot(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_runner(study=STUDY):
    protocol = json.loads((study / "protocol.json").read_text(encoding="utf-8"))
    saved = study / "frozen_sources"
    for name, expected in protocol["source_sha256"].items():
        if hashlib.sha256((saved / name).read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"Frozen snapshot corrupted: {name}")
    sys.path.insert(0, str(ROOT))
    load_snapshot("pragma.orderflow_engine", saved / "pragma/orderflow_engine.py")
    load_snapshot("pragma.data.binance_data", saved / "pragma/data/binance_data.py")
    runner = load_snapshot("_snapshot_holdout_runner", saved / "scripts/run_frozen_crypto_holdout.py")
    runner.ROOT = saved
    runner.STUDY = study
    runner.freeze()  # Original hash validation now targets exactly what executes.
    return runner


if __name__ == "__main__":
    load_runner().main()
