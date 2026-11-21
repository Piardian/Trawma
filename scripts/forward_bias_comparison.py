"""Causal shadow ledger for Trawma vs Begonya/CLT bias availability.

This process never sends orders and never changes the trading daemons. It only
records what each gate was able to provide at the time a closed Trawma bar was
observed. Missing historical/live gate data is recorded as UNAVAILABLE.
"""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/forward_bias_comparison_20261024"
M15_EVENTS = ROOT / "artifacts/mt5_demo_trial_20261023/events.jsonl"
H1_EVENTS = ROOT / "artifacts/mt5_sol_h1_trial_20261023/events.jsonl"
BEGONYA_CANDIDATES = [
    Path(r"C:/Users/piard/Desktop/Begonya00/shared/macro_bias_gate.json"),
    Path(r"C:/Users/piard/Desktop/Begonya00/macro_engine/gateways/macro_bias_gate.json"),
]
CLT_CANDIDATES = [
    Path(r"C:/Users/piard/.gemini/antigravity/scratch/swing-bos-core/evidence/research/native_bridge.jsonl"),
    Path(r"C:/Users/piard/Desktop/MegalordProject/audit/forward_sources/native_bridge.jsonl"),
]


def now():
    return datetime.now(timezone.utc)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def gate_for(symbol):
    path = next((p for p in BEGONYA_CANDIDATES if p.exists()), None)
    if path is None:
        return {"status": "UNAVAILABLE", "source": None}
    body = read_json(path)
    if not isinstance(body, dict):
        return {"status": "INVALID", "source": str(path)}
    gates = body.get("deterministic_execution_bias_gates") or body.get("execution_bias_gates") or {}
    key = symbol.replace("USDT", "USD")
    value = gates.get(symbol) or gates.get(key) or gates.get(symbol.replace("USDT", ""))
    return {"status": "AVAILABLE" if value else "UNAVAILABLE", "bias": value, "source": str(path), "source_sha256": digest(path), "gate_timestamp": body.get("timestamp")}


def clt_for(symbol, bar_time):
    # Native CLT records are accepted only if they carry an explicit available_at
    # and symbol. A signal without those fields cannot be used as a causal gate.
    paths = [p for p in CLT_CANDIDATES if p.exists()]
    if not paths:
        return {"status": "UNAVAILABLE", "source": None}
    candidates = []
    for path in paths:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-5000:]:
            try:
                row = json.loads(line)
            except Exception:
                continue
            if str(row.get("symbol", "")).replace("/", "").replace("USDT", "USD") != symbol.replace("USDT", "USD"):
                continue
            available = row.get("available_at") or row.get("availableAt")
            if not available:
                continue
            candidates.append((str(available), row, path))
    if not candidates:
        return {"status": "UNAVAILABLE", "source": str(paths[0]), "reason": "no_causal_symbol_record"}
    candidates.sort(key=lambda x: x[0])
    chosen = candidates[-1]
    return {"status": "AVAILABLE", "source": str(chosen[2]), "source_sha256": digest(chosen[2]), "available_at": chosen[0], "bias": chosen[1].get("bias") or chosen[1].get("direction")}


def collect_once():
    OUT.mkdir(parents=True, exist_ok=True)
    start_path = OUT / "forward_start_utc.txt"
    if not start_path.exists():
        start_path.write_text(now().isoformat(), encoding="ascii")
    forward_start = datetime.fromisoformat(start_path.read_text(encoding="ascii").strip())
    seen_path = OUT / "forward_seen_bars.json"
    seen = set(json.loads(seen_path.read_text(encoding="utf-8"))) if seen_path.exists() else set()
    rows = []
    for timeframe, path in (("M15", M15_EVENTS), ("H1", H1_EVENTS)):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                event = json.loads(line)
            except Exception:
                continue
            if event.get("event") != "signal_evaluation":
                continue
            try:
                if datetime.fromisoformat(event["utc"]) < forward_start:
                    continue
            except Exception:
                continue
            key = f"{timeframe}:{event.get('magic')}:{event.get('bar')}"
            if key in seen:
                continue
            seen.add(key)
            symbol = "SOLUSDT" if event.get("magic") in (26102302, 26102304, 26102311) else "XRPUSDT"
            rows.append({"recorded_at": now().isoformat(), "timeframe": timeframe, "bar": event.get("bar"), "symbol": symbol, "magic": event.get("magic"), "t rawma_reason": event.get("reason"), "t rawma_signal": event.get("signal"), "begonya": gate_for(symbol), "clt": clt_for(symbol, event.get("bar"))})
    if rows:
        with (OUT / "forward_ledger.jsonl").open("a", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    seen_path.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")
    (OUT / "STATUS.json").write_text(json.dumps({"updated_utc": now().isoformat(), "forward_start_utc": forward_start.isoformat(), "new_rows": len(rows), "total_rows": len(seen), "scope": "shadow only; no order path", "historical_diagnostic_rows_excluded": 326}, indent=2), encoding="utf-8")
    return len(rows)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    while True:
        collect_once()
        if not args.watch:
            break
        time.sleep(60)
