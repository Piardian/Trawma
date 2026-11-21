"""Retrospective Benchmark & Macro Gate Recorder for Trauma (TrawmaProject).

Provides Begonya/CLT-compatible retrospective recording of:
1. Macro Gate History (`benchmark/macro_gate_history.jsonl`) — full archival of
   every Begonya `macro_bias_gate.json` change (`primary_regime`, `execution_bias_gates`,
   `gate_conviction_multipliers`, `deterministic_gate_reasons`, sha256 fingerprint).
2. Rejected & Macro-Vetoed Signals (`benchmark/rejected_signals.jsonl`) — deduplicated
   log of setups blocked by Macro Gate (`MACRO_BLOCKED`, `MACRO_SIDE_MISMATCH`) or
   Order-Flow/CVD filters (`BTC_CVD_NEUTRAL`, `TRIGGER_HOLD`).
3. 5-Category Benchmark Records (`benchmark/benchmark_records.json`):
   - `successful_entries`: Closed paper trades with realized_r > 0
   - `false_entries`: Closed paper trades with realized_r <= 0 + root-cause diagnosis
   - `correct_rejections`: Vetoed/rejected setups where filter prevented entry
   - `missed_opportunities`: Setups where Order-Flow trigger fired (`LONG`/`SHORT`)
     with high conviction (`|z_score| >= 2.0`), but Macro Gate blocked execution
   - `pending_Shadow`: Currently open paper positions (`status == 'OPEN'`)
4. Macro Attribution (`benchmark/macro_records.json`).
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BENCHMARK_DIR = PROJECT_ROOT / "benchmark"
DEFAULT_PAPER_PATH = PROJECT_ROOT / "artifacts" / "paper_positions.json"

MACRO_GATE_CANDIDATE_PATHS = (
    Path(r"C:\Users\piard\.gemini\antigravity\scratch\Begonya\shared\macro_bias_gate.json"),
    Path(r"C:\Users\piard\Desktop\Begonya00\shared\macro_bias_gate.json"),
    Path(r"C:\Users\piard\Desktop\Begonya00\macro_engine\gateways\macro_bias_gate.json"),
    PROJECT_ROOT / "artifacts" / "macro_bias_gate.json",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ts(value: Any) -> float | None:
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        if val is None or val == "":
            return default
        return float(val)
    except Exception:
        return default


class BenchmarkRecorder:
    """Archives Begonya macro_bias_gate.json changes and syncs Trauma paper positions & vetoes."""

    def __init__(
        self,
        benchmark_dir: Path | str | None = None,
        paper_path: Path | str | None = None,
        macro_gate_path: Path | str | None = None,
    ) -> None:
        self.benchmark_dir = Path(benchmark_dir) if benchmark_dir else DEFAULT_BENCHMARK_DIR
        self.benchmark_dir.mkdir(parents=True, exist_ok=True)
        self.paper_path = Path(paper_path) if paper_path else DEFAULT_PAPER_PATH
        self.macro_gate_path = Path(macro_gate_path) if macro_gate_path else self._discover_macro_gate()

        self.macro_history_path = self.benchmark_dir / "macro_gate_history.jsonl"
        self.rejected_path = self.benchmark_dir / "rejected_signals.jsonl"
        self.benchmark_records_path = self.benchmark_dir / "benchmark_records.json"
        self.macro_records_path = self.benchmark_dir / "macro_records.json"

        self._last_macro_sha256: str | None = self._load_last_macro_sha256()
        self._seen_rejection_keys: set[str] = self._load_seen_rejection_keys()

    @staticmethod
    def _discover_macro_gate() -> Path:
        env_override = os.environ.get("BEGONYA_MACRO_GATE_PATH")
        if env_override and Path(env_override).exists():
            return Path(env_override)
        existing = [p for p in MACRO_GATE_CANDIDATE_PATHS if p.exists() and p.is_file()]
        if existing:
            return max(existing, key=lambda p: p.stat().st_mtime)
        return MACRO_GATE_CANDIDATE_PATHS[0]

    def _load_last_macro_sha256(self) -> str | None:
        if not self.macro_history_path.exists():
            return None
        try:
            lines = [ln.strip() for ln in self.macro_history_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if not lines:
                return None
            return json.loads(lines[-1]).get("sha256")
        except Exception:
            return None

    def _load_seen_rejection_keys(self) -> set[str]:
        keys: set[str] = set()
        if not self.rejected_path.exists():
            return keys
        try:
            for ln in self.rejected_path.read_text(encoding="utf-8").splitlines():
                if not ln.strip():
                    continue
                rec = json.loads(ln)
                k = rec.get("dedup_key")
                if k:
                    keys.add(str(k))
        except Exception:
            pass
        return keys

    def snapshot_macro_gate(self) -> dict[str, Any] | None:
        """Check Begonya macro_bias_gate.json and append to macro_gate_history.jsonl if changed."""
        path = self.macro_gate_path if self.macro_gate_path.exists() else self._discover_macro_gate()
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(payload, dict):
            return None

        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if digest != self._last_macro_sha256:
            entry = {
                "recorded_at": _now_iso(),
                "source_path": str(path),
                "sha256": digest,
                "generated_at": payload.get("timestamp") or payload.get("generated_at"),
                "primary_regime": payload.get("primary_regime", "UNKNOWN"),
                "volatility_risk_score": payload.get("volatility_risk_score"),
                "capital_preservation_mode": payload.get("capital_preservation_mode", False),
                "execution_bias_gates": payload.get("execution_bias_gates", {}),
                "gate_conviction_multipliers": payload.get("gate_conviction_multipliers", {}),
                "payload": payload,
            }
            with self.macro_history_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self._last_macro_sha256 = digest
        return payload

    def record_rejection(
        self,
        symbol: str,
        timeframe: str,
        bar_time: Any,
        reason: str,
        trigger_side: str | None = None,
        macro_gate: str | None = None,
        allowed_side: str | None = None,
        z_score: float | None = None,
        absorption_score: float | None = None,
        close_price: float | None = None,
    ) -> bool:
        """Record a rejected or macro-vetoed bar evaluation (deduplicated per symbol+tf+bar_time+reason)."""
        dedup_key = f"{symbol.upper()}:{timeframe.upper()}:{str(bar_time).strip()}:{reason}"
        if dedup_key in self._seen_rejection_keys:
            return False
        self._seen_rejection_keys.add(dedup_key)
        record = {
            "recorded_at": _now_iso(),
            "dedup_key": dedup_key,
            "symbol": symbol.upper(),
            "timeframe": timeframe.upper(),
            "bar_time": str(bar_time),
            "reason": reason,
            "trigger_side": trigger_side,
            "macro_gate": macro_gate,
            "allowed_side": allowed_side,
            "z_score": round(float(z_score), 4) if z_score is not None else None,
            "absorption_score": round(float(absorption_score), 4) if absorption_score is not None else None,
            "close_price": float(close_price) if close_price is not None else None,
        }
        try:
            with self.rejected_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            return True
        except Exception:
            return False

    def _load_macro_timeline(self) -> list[tuple[float, dict[str, Any]]]:
        timeline: list[tuple[float, dict[str, Any]]] = []
        if self.macro_history_path.exists():
            try:
                for line in self.macro_history_path.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    payload = item.get("payload") or {}
                    ts = _parse_ts(item.get("generated_at")) or _parse_ts(item.get("recorded_at")) or 0.0
                    timeline.append((ts, payload))
            except Exception:
                pass
        timeline.sort(key=lambda x: x[0])
        return timeline

    @staticmethod
    def _resolve_macro_for_event(
        symbol: str,
        side: str,
        event_time: Any,
        timeline: list[tuple[float, dict[str, Any]]],
        fallback_payload: dict[str, Any] | None,
    ) -> dict[str, Any]:
        payload = fallback_payload or {}
        ev_ts = _parse_ts(event_time)
        if timeline and ev_ts is not None:
            chosen = timeline[0][1]
            for ts, snap in timeline:
                if ts <= ev_ts:
                    chosen = snap
                else:
                    break
            payload = chosen
        elif timeline:
            payload = timeline[-1][1]

        sym_upper = str(symbol or "").upper()
        alias_key = "BTC" if sym_upper.startswith("BTC") else ("SOL" if sym_upper.startswith("SOL") else sym_upper)
        exec_gates = payload.get("execution_bias_gates") or payload.get("deterministic_execution_bias_gates") or {}
        conv_mults = payload.get("gate_conviction_multipliers") or {}
        gate_reasons = payload.get("deterministic_gate_reasons") or {}

        gate_dir = str(exec_gates.get(sym_upper) or exec_gates.get(alias_key) or "BTC_CVD_DYNAMIC").upper()
        gate_conf = conv_mults.get(sym_upper) or conv_mults.get(alias_key)
        gate_reason = gate_reasons.get(sym_upper) or gate_reasons.get(alias_key)

        side_upper = str(side or "").upper()
        if gate_dir == "LONG_ONLY" and side_upper == "LONG":
            alignment = "ALIGNED"
        elif gate_dir == "SHORT_ONLY" and side_upper == "SHORT":
            alignment = "ALIGNED"
        elif gate_dir == "BTC_CVD_DYNAMIC":
            alignment = "BTC_CVD_MACRO_PROXY"
        elif gate_dir in ("NEUTRAL_RANGE", "EVENT_FREEZE", "SYSTEMIC_STRESS"):
            alignment = f"MACRO_GATE_{gate_dir}"
        else:
            alignment = "UNALIGNED_AT_SNAPSHOT"

        return {
            "primary_regime": payload.get("primary_regime", "UNKNOWN"),
            "volatility_risk_score": payload.get("volatility_risk_score"),
            "capital_preservation_mode": payload.get("capital_preservation_mode", False),
            "snapshot_timestamp": payload.get("timestamp") or payload.get("generated_at"),
            "gate_direction": gate_dir,
            "gate_conviction": gate_conf,
            "gate_reason": gate_reason,
            "gate_alignment": alignment,
        }

    @staticmethod
    def _diagnose_false_entry(pos: dict[str, Any], macro_ctx: dict[str, Any]) -> list[str]:
        reasons: list[str] = []
        exit_reason = str(pos.get("exit_reason", "")).upper()
        bars_held = int(_safe_float(pos.get("bars_held"), 0))
        tp1_taken = bool(pos.get("tp1_taken", False))
        net_r = _safe_float(pos.get("net_r"), _safe_float(pos.get("realized_r"), 0.0))

        if exit_reason == "TIME_STOP":
            reasons.append(f"TIME_STOP_EXPIRED ({bars_held} bar boyunca TP1 alınamadı, momentum sönümlendi: {net_r:+.2f}R Net)")
        elif exit_reason == "WEEKEND_CLOSE":
            reasons.append(f"WEEKEND_RISK_CLOSE (Cuma 21:30 UTC hafta sonu koruması ile kapandı: {net_r:+.2f}R Net)")
        elif exit_reason == "SL" and not tp1_taken:
            if bars_held <= 2:
                reasons.append(f"IMMEDIATE_SL_SWEEP (Girişten sonra {bars_held} bar içinde hızlı SL — absorption seviyesi kırıldı)")
            else:
                reasons.append(f"FULL_SL_HIT ({bars_held} bar sonra TP1 görülmeden SL oldu)")
        if macro_ctx.get("volatility_risk_score") and _safe_float(macro_ctx.get("volatility_risk_score")) >= 0.70:
            reasons.append(f"HIGH_MACRO_VOLATILITY (Volatilite risk skoru yüksek: {macro_ctx.get('volatility_risk_score')})")
        if not reasons:
            reasons.append(f"NON_POSITIVE_CLOSE (exit={exit_reason}, bars={bars_held}, Net R={net_r:+.2f}R)")
        return reasons

    def sync(self) -> dict[str, Any]:
        """Synchronize Trauma paper_positions.json, rejected_signals.jsonl, and macro history."""
        latest_macro = self.snapshot_macro_gate()
        timeline = self._load_macro_timeline()

        positions: list[dict[str, Any]] = []
        if self.paper_path.exists():
            try:
                positions = json.loads(self.paper_path.read_text(encoding="utf-8"))
            except Exception:
                positions = []

        rejected_rows: list[dict[str, Any]] = []
        if self.rejected_path.exists():
            try:
                for ln in self.rejected_path.read_text(encoding="utf-8").splitlines():
                    if ln.strip():
                        rejected_rows.append(json.loads(ln))
            except Exception:
                pass

        successful_entries: list[dict[str, Any]] = []
        false_entries: list[dict[str, Any]] = []
        pending_shadow: list[dict[str, Any]] = []
        correct_rejections: list[dict[str, Any]] = []
        missed_opportunities: list[dict[str, Any]] = []

        trades_with_macro: list[dict[str, Any]] = []
        rejections_with_macro: list[dict[str, Any]] = []

        for pos in positions:
            sym = str(pos.get("symbol", "")).upper()
            side = str(pos.get("side", "")).upper()
            entry_time = pos.get("entry_time") or pos.get("signal_bar_time")
            status = str(pos.get("status", "OPEN")).upper()
            gross_r = _safe_float(pos.get("gross_r"), _safe_float(pos.get("realized_r"), 0.0))
            cost_r = _safe_float(pos.get("cost_r"), 0.0)
            net_r_item = _safe_float(pos.get("net_r"), gross_r - cost_r)
            net_pnl_usd = _safe_float(pos.get("net_pnl_usd"), net_r_item * 50.0)
            realized_r = _safe_float(pos.get("realized_r"), gross_r)
            macro_ctx = self._resolve_macro_for_event(sym, side, entry_time, timeline, latest_macro)

            item = {
                "id": pos.get("id"),
                "symbol": sym,
                "timeframe": pos.get("timeframe", "M15"),
                "side": side,
                "status": status,
                "entry_time": entry_time,
                "exit_time": pos.get("exit_time"),
                "entry_price": _safe_float(pos.get("entry_price")),
                "stop_loss": _safe_float(pos.get("stop_loss")),
                "initial_stop": _safe_float(pos.get("initial_stop", pos.get("stop_loss"))),
                "tp1": _safe_float(pos.get("tp1")),
                "tp2": _safe_float(pos.get("tp2")),
                "tp1_taken": bool(pos.get("tp1_taken", False)),
                "bars_held": int(_safe_float(pos.get("bars_held"), 0)),
                "exit_price": _safe_float(pos.get("exit_price")) if pos.get("exit_price") is not None else None,
                "exit_reason": pos.get("exit_reason"),
                "gross_r": round(gross_r, 4),
                "cost_r": round(cost_r, 4),
                "net_r": round(net_r_item, 4),
                "net_pnl_usd": round(net_pnl_usd, 2),
                "realized_r": round(realized_r, 4),
                "macro_context": macro_ctx,
            }

            if status == "OPEN":
                pending_shadow.append(item)
            else:
                if net_r_item > 0:
                    item["classification"] = "SUCCESSFUL_ENTRY"
                    successful_entries.append(item)
                else:
                    item["classification"] = "FALSE_ENTRY"
                    item["error_diagnosis"] = self._diagnose_false_entry(item, macro_ctx)
                    false_entries.append(item)
                trades_with_macro.append(item)

        for r in rejected_rows[-1000:]:
            sym = str(r.get("symbol", "")).upper()
            trig_side = str(r.get("trigger_side") or "").upper()
            bar_time = r.get("bar_time")
            reason = str(r.get("reason", "")).upper()
            z_sc = _safe_float(r.get("z_score"), 0.0)
            macro_ctx = self._resolve_macro_for_event(sym, trig_side, bar_time, timeline, latest_macro)
            rec = {
                **r,
                "macro_context": macro_ctx,
            }
            if trig_side in ("LONG", "SHORT") and abs(z_sc) >= 2.0 and "MACRO" in reason:
                rec["classification"] = "POTENTIAL_MISSED_OPPORTUNITY"
                missed_opportunities.append(rec)
            else:
                rec["classification"] = "CORRECT_REJECTION"
                correct_rejections.append(rec)
            rejections_with_macro.append(rec)

        total_closed = len(successful_entries) + len(false_entries)
        gross_r_total = round(sum(t["gross_r"] for t in trades_with_macro), 4)
        cost_r_total = round(sum(t["cost_r"] for t in trades_with_macro), 4)
        net_r = round(sum(t["net_r"] for t in trades_with_macro), 4)
        net_pnl_usd_total = round(sum(t["net_pnl_usd"] for t in trades_with_macro), 2)
        win_rate = round((len(successful_entries) / total_closed * 100.0), 2) if total_closed > 0 else 0.0

        exit_reasons_breakdown: dict[str, int] = {}
        for t in trades_with_macro:
            er = str(t.get("exit_reason") or "UNKNOWN")
            exit_reasons_breakdown[er] = exit_reasons_breakdown.get(er, 0) + 1

        rejection_reasons_breakdown: dict[str, int] = {}
        for r in rejected_rows:
            rsn = str(r.get("reason") or "UNKNOWN")
            rejection_reasons_breakdown[rsn] = rejection_reasons_breakdown.get(rsn, 0) + 1

        benchmark_payload = {
            "project": "TRAWMA",
            "updated_at": _now_iso(),
            "paper_path": str(self.paper_path),
            "summary": {
                "total_closed_trades": total_closed,
                "successful_entries_count": len(successful_entries),
                "false_entries_count": len(false_entries),
                "pending_shadow_count": len(pending_shadow),
                "total_rejected_signals": len(rejected_rows),
                "correct_rejections_count": len(correct_rejections),
                "missed_opportunities_count": len(missed_opportunities),
                "win_rate_pct": win_rate,
                "gross_r": gross_r_total,
                "cost_r": cost_r_total,
                "net_r": net_r,
                "net_pnl_usd": net_pnl_usd_total,
                "exit_reasons_breakdown": exit_reasons_breakdown,
                "rejection_reasons_breakdown": rejection_reasons_breakdown,
            },
            "categories": {
                "successful_entries": successful_entries,
                "false_entries": false_entries,
                "correct_rejections": correct_rejections[-250:],
                "missed_opportunities": missed_opportunities[-250:],
                "pending_Shadow": pending_shadow,
            },
        }

        macro_payload = {
            "project": "TRAWMA",
            "updated_at": _now_iso(),
            "macro_gate_source": str(self.macro_gate_path),
            "macro_history_snapshots_count": len(timeline),
            "latest_macro_snapshot": {
                "timestamp": (latest_macro or {}).get("timestamp") or (latest_macro or {}).get("generated_at"),
                "primary_regime": (latest_macro or {}).get("primary_regime", "UNKNOWN"),
                "volatility_risk_score": (latest_macro or {}).get("volatility_risk_score"),
                "capital_preservation_mode": (latest_macro or {}).get("capital_preservation_mode", False),
                "execution_bias_gates": (latest_macro or {}).get("execution_bias_gates", {}),
                "gate_conviction_multipliers": (latest_macro or {}).get("gate_conviction_multipliers", {}),
            },
            "trades_with_macro": trades_with_macro,
            "rejections_with_macro_sample": rejections_with_macro[-200:],
        }

        self.benchmark_records_path.write_text(
            json.dumps(benchmark_payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        self.macro_records_path.write_text(
            json.dumps(macro_payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return benchmark_payload
