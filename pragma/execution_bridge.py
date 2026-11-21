"""Execution Bridge for Trawma live/paper trading and order management.

Supports three execution modes:
- notify_only: Dispatch alerts to Telegram & Console without opening orders.
- paper: Live tracking of virtual positions in artifacts/paper_positions.json,
  managing 50% partial TP1, Breakeven SL modification, TP2, 16-bar Time-Stop,
  and Friday Weekend Close with Telegram notifications.
- mt5_live: Safety-gated real execution via MT5 terminal with automatic lot sizing
  based on risk percentage (default 0.5%), partial closes, and magic number 202604.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import json
import math
import os
import pandas as pd
from pathlib import Path
from typing import Any, Mapping

from .execution_notifier import ExecutionNotifier, OrderFlowSignal, send_telegram_alert


TRAWMA_MAGIC_NUMBER = 202604
DEFAULT_PAPER_PATH = Path("artifacts/paper_positions.json")


def calculate_mt5_lot_size(
    balance: float,
    entry_price: float,
    stop_loss: float,
    symbol_info: Any,
    risk_pct: float = 1.0,
) -> float:
    """Calculate exact MT5 lot size based on account balance and risk percentage."""
    if balance <= 0:
        raise ValueError("balance must be positive")
    if risk_pct <= 0 or risk_pct > 10.0:
        raise ValueError("risk_pct must be between 0.01% and 10.0%")

    risk_amount = balance * (risk_pct / 100.0)
    stop_distance = abs(entry_price - stop_loss)
    if stop_distance <= 0:
        raise ValueError("stop distance must be greater than zero")

    # In MT5, trade_tick_value is profit for 1 lot when price moves by trade_tick_size
    tick_size = float(getattr(symbol_info, "trade_tick_size", 0.0) or getattr(symbol_info, "point", 0.00001))
    tick_value = float(getattr(symbol_info, "trade_tick_value", 0.0) or 1.0)
    vol_min = float(getattr(symbol_info, "volume_min", 0.01) or 0.01)
    vol_step = float(getattr(symbol_info, "volume_step", 0.01) or 0.01)
    vol_max = float(getattr(symbol_info, "volume_max", 100.0) or 100.0)

    loss_per_lot = (stop_distance / max(1e-9, tick_size)) * tick_value
    if loss_per_lot <= 0:
        return vol_min

    raw_lot = risk_amount / loss_per_lot

    # Round to volume_step
    steps = round(raw_lot / vol_step)
    calculated_lot = round(steps * vol_step, 4)
    return min(vol_max, max(vol_min, calculated_lot))


def _to_utc_timestamp(value: Any) -> pd.Timestamp:
    """Parse any timestamp-like value into a timezone-aware UTC Timestamp."""
    ts = pd.Timestamp(value)
    if ts.tzinfo is None:
        return ts.tz_localize("UTC")
    return ts.tz_convert("UTC")


class PaperOrderTracker:
    """Tracks simulated live positions and manages TP1 partials, breakeven, and time-stop."""

    def __init__(
        self,
        storage_path: Path | str = DEFAULT_PAPER_PATH,
        notifier: ExecutionNotifier | None = None,
        fee_bps_per_side: float = 4.0,
        risk_usd_per_r: float = 100.0,
    ):
        self.path = Path(storage_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.notifier = notifier
        self.fee_bps_per_side = float(fee_bps_per_side)
        self.risk_usd_per_r = float(risk_usd_per_r)
        self._positions: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                return []
        return []

    def _save(self) -> None:
        self.path.write_text(json.dumps(self._positions, indent=2, default=str) + "\n", encoding="utf-8")

    @property
    def positions(self) -> list[dict[str, Any]]:
        return self._positions

    @property
    def open_positions(self) -> list[dict[str, Any]]:
        return [p for p in self._positions if p.get("status") == "OPEN"]

    def has_open_position(self, symbol: str) -> bool:
        """Return True if an OPEN simulated position already exists for this symbol."""
        sym_upper = str(symbol or "").upper()
        return any(str(p.get("symbol", "")).upper() == sym_upper and p.get("status") == "OPEN" for p in self._positions)

    def open_position(self, signal: OrderFlowSignal, lot: float = 1.0) -> dict[str, Any]:
        bar_time = _to_utc_timestamp(signal.bar_time)
        minutes = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60}[signal.timeframe.upper()]
        engine_name = str(getattr(signal, "engine", "TRAWMA_ORDERFLOW"))
        max_hold_bars = 20 if "CVD_MOMENTUM" in engine_name.upper() else 16
        pos = {
            "id": f"paper_{len(self._positions)+1}_{int(datetime.now(timezone.utc).timestamp())}",
            "symbol": signal.symbol,
            "timeframe": signal.timeframe,
            "side": signal.side,
            "strategy_mode": engine_name,
            "entry_price": signal.entry_price,
            "stop_loss": signal.stop_loss,
            "initial_stop": signal.stop_loss,
            "tp1": signal.tp1,
            "tp2": signal.tp2,
            "risk": signal.risk,
            "max_hold_bars": max_hold_bars,
            "lot_size": lot,
            "qty_remaining": 1.0,
            "tp1_taken": False,
            "tp2_taken": False,
            "trailing_stop_active": False,
            "highest_seen": signal.entry_price if signal.side == "LONG" else signal.entry_price,
            "lowest_seen": signal.entry_price if signal.side == "SHORT" else signal.entry_price,
            "entry_time": (bar_time + pd.Timedelta(minutes=minutes)).isoformat(),
            "signal_bar_time": str(signal.bar_time),
            "entry_time_basis": "closed_signal_available_at_next_open",
            "last_bar_time": None,
            "bars_held": 0,
            "status": "OPEN",
            "exit_time": None,
            "exit_price": None,
            "exit_reason": None,
            "gross_r": 0.0,
            "cost_r": 0.0,
            "net_r": 0.0,
            "net_pnl_usd": 0.0,
            "realized_r": 0.0,
        }
        self._positions.append(pos)
        self._save()
        return pos

    def _evaluate_bar_for_position(
        self,
        pos: dict[str, Any],
        lo: float,
        hi: float,
        close: float,
        bar_ts: pd.Timestamp,
        fee_bps_per_side: float,
        risk_usd_per_r: float,
    ) -> bool:
        """Advance a single open position by one closed bar. Returns True if state changed."""
        if pos.get("entry_time"):
            entry_t = _to_utc_timestamp(pos["entry_time"])
            if bar_ts < entry_t:
                return False
        if pos.get("last_bar_time"):
            last_t = _to_utc_timestamp(pos["last_bar_time"])
            if bar_ts <= last_t:
                return False

        pos["last_bar_time"] = bar_ts.isoformat()
        pos["bars_held"] = int(pos.get("bars_held", 0)) + 1

        side = pos["side"]
        entry = float(pos["entry_price"])
        risk = max(1e-12, float(pos["risk"]))
        fee = max(0.0, float(fee_bps_per_side)) / 10000.0
        max_hold = int(
            pos.get(
                "max_hold_bars",
                20 if "CVD_MOMENTUM" in str(pos.get("strategy_mode", "")).upper() else 16,
            )
        )

        # 1. Friday weekend close (21:30 UTC) for non-crypto
        is_crypto = str(pos["symbol"]).upper().endswith("USDT")
        if not is_crypto and bar_ts.weekday() == 4:
            if bar_ts.hour > 21 or (bar_ts.hour == 21 and bar_ts.minute >= 30):
                self._close_position(pos, close, "WEEKEND_CLOSE", bar_ts, fee=fee, risk_usd_per_r=risk_usd_per_r)
                return True

        # 2. Stop Loss Hit (conservative priority over TP on same bar)
        stop_loss = float(pos["stop_loss"])
        stop_hit = (lo <= stop_loss) if side == "LONG" else (hi >= stop_loss)
        if stop_hit:
            reason = "TRAILING_STOP" if pos.get("tp2_taken") else ("BE" if pos.get("tp1_taken") else "SL")
            self._close_position(pos, stop_loss, reason, bar_ts, fee=fee, risk_usd_per_r=risk_usd_per_r)
            return True

        # 3. TP1 Hit (50% partial take profit + move SL to breakeven; never jump to TP2 on the same bar)
        tp1 = float(pos["tp1"])
        tp1_hit = (hi >= tp1) if side == "LONG" else (lo <= tp1)
        if not pos.get("tp1_taken") and tp1_hit:
            g1 = ((tp1 - entry) if side == "LONG" else (entry - tp1)) / risk
            gross_chunk = 0.5 * g1
            cost_chunk = fee * (entry + tp1) * 0.5 / risk
            pos["gross_r"] = round(float(pos.get("gross_r", pos.get("realized_r", 0.0))) + gross_chunk, 4)
            pos["cost_r"] = round(float(pos.get("cost_r", 0.0)) + cost_chunk, 4)
            pos["realized_r"] = pos["gross_r"]
            pos["net_r"] = round(pos["gross_r"] - pos["cost_r"], 4)
            pos["net_pnl_usd"] = round(pos["net_r"] * risk_usd_per_r, 2)
            pos["qty_remaining"] = 0.5
            pos["tp1_taken"] = True
            pos["stop_loss"] = entry
            pos["highest_seen"] = max(float(pos.get("highest_seen", hi)), hi)
            pos["lowest_seen"] = min(float(pos.get("lowest_seen", lo)), lo)
            if self.notifier:
                scoreboard = self.format_scoreboard_html()
                net_chunk = gross_chunk - cost_chunk
                msg = (
                    f"🎯 <b>[PAPER TP1 ALINDI & BREAKEVEN]</b>\n\n"
                    f"<b>Sembol:</b> <code>{pos['symbol']}</code> ({pos.get('timeframe', 'M5')}) | <b>Yön:</b> {side}\n"
                    f"<b>Kâr Alınan:</b> %50 (+{gross_chunk:.2f}R Brüt / +{net_chunk:.2f}R Net)\n"
                    f"<b>Yeni SL:</b> <code>{pos['stop_loss']:.5f}</code> (Breakeven)\n"
                    f"<b>Sonraki Hedef:</b> TP2 (%25 Likidite Havuzu) + Kalan %25 Trailing Runner\n\n"
                    f"{scoreboard}"
                )
                send_telegram_alert(msg, self.notifier.bot_token, self.notifier.chat_id)
            return True

        # 4. TP2 Hit (%25 partial take profit at liquidity pool + activate Trailing Stop for remaining %25)
        tp2 = float(pos["tp2"])
        tp2_hit = (hi >= tp2) if side == "LONG" else (lo <= tp2)
        if pos.get("tp1_taken") and not pos.get("tp2_taken") and tp2_hit:
            g2 = ((tp2 - entry) if side == "LONG" else (entry - tp2)) / risk
            gross_chunk = 0.25 * g2
            cost_chunk = fee * (entry + tp2) * 0.25 / risk
            pos["gross_r"] = round(float(pos.get("gross_r", pos.get("realized_r", 0.0))) + gross_chunk, 4)
            pos["cost_r"] = round(float(pos.get("cost_r", 0.0)) + cost_chunk, 4)
            pos["realized_r"] = pos["gross_r"]
            pos["net_r"] = round(pos["gross_r"] - pos["cost_r"], 4)
            pos["net_pnl_usd"] = round(pos["net_r"] * risk_usd_per_r, 2)
            pos["qty_remaining"] = 0.25
            pos["tp2_taken"] = True
            pos["trailing_stop_active"] = True

            # Trailing stop base: trail at 1.0x ATR behind the peak
            if side == "LONG":
                pos["highest_seen"] = max(float(pos.get("highest_seen", hi)), hi, tp2)
                trail_stop = pos["highest_seen"] - 1.0 * risk
                pos["stop_loss"] = max(entry, trail_stop)
            else:
                pos["lowest_seen"] = min(float(pos.get("lowest_seen", lo)), lo, tp2)
                trail_stop = pos["lowest_seen"] + 1.0 * risk
                pos["stop_loss"] = min(entry, trail_stop)

            if self.notifier:
                scoreboard = self.format_scoreboard_html()
                net_chunk = gross_chunk - cost_chunk
                msg = (
                    f"🎯 <b>[PAPER TP2 ALINDI & TRAILING RUNNER AKTIF]</b>\n\n"
                    f"<b>Sembol:</b> <code>{pos['symbol']}</code> ({pos.get('timeframe', 'M5')}) | <b>Yön:</b> {side}\n"
                    f"<b>Kâr Alınan:</b> %25 Likidite Havuzunda (+{gross_chunk:.2f}R Brüt / +{net_chunk:.2f}R Net)\n"
                    f"<b>Kalan Pozisyon:</b> %25 Trailing Stop Runner\n"
                    f"<b>İz Süren Stop (SL):</b> <code>{pos['stop_loss']:.5f}</code>\n\n"
                    f"{scoreboard}"
                )
                send_telegram_alert(msg, self.notifier.bot_token, self.notifier.chat_id)
            return True

        # 4b. Update Trailing Stop for the remaining %25 runner
        if pos.get("tp2_taken") and pos.get("trailing_stop_active"):
            if side == "LONG":
                if hi > float(pos.get("highest_seen", entry)):
                    pos["highest_seen"] = hi
                    candidate_trail = hi - 1.0 * risk
                    if candidate_trail > float(pos["stop_loss"]):
                        pos["stop_loss"] = candidate_trail
            else:
                if lo < float(pos.get("lowest_seen", entry)):
                    pos["lowest_seen"] = lo
                    candidate_trail = lo + 1.0 * risk
                    if candidate_trail < float(pos["stop_loss"]):
                        pos["stop_loss"] = candidate_trail

        # 5. Time-Stop Hit (max_hold_bars without TP1)
        if not pos.get("tp1_taken") and pos["bars_held"] >= max_hold:
            self._close_position(pos, close, "TIME_STOP", bar_ts, fee=fee, risk_usd_per_r=risk_usd_per_r)
            return True

        return True

    def update(
        self,
        current_bar: Mapping[str, Any],
        current_time: datetime | pd.Timestamp,
        fee_bps_per_side: float | None = None,
        risk_usd_per_r: float | None = None,
    ) -> list[dict[str, Any]]:
        """Evaluate open positions against the latest closed bar."""
        updates: list[dict[str, Any]] = []
        lo = float(current_bar["low"])
        hi = float(current_bar["high"])
        close = float(current_bar["close"])
        bar_ts = _to_utc_timestamp(current_time)
        fee_bps = self.fee_bps_per_side if fee_bps_per_side is None else float(fee_bps_per_side)
        usd_per_r = self.risk_usd_per_r if risk_usd_per_r is None else float(risk_usd_per_r)
        dirty = False

        for pos in self.open_positions:
            target_sym = current_bar.get("symbol", pos["symbol"])
            if str(pos["symbol"]).upper() != str(target_sym).upper():
                continue

            prev_tp1 = bool(pos.get("tp1_taken"))
            prev_status = pos.get("status")
            changed = self._evaluate_bar_for_position(pos, lo, hi, close, bar_ts, fee_bps, usd_per_r)
            if changed:
                dirty = True
                if pos.get("status") != prev_status or bool(pos.get("tp1_taken")) != prev_tp1:
                    updates.append(pos)

        if dirty:
            self._save()
        return updates

    def update_from_bars(
        self,
        symbol: str,
        bars: pd.DataFrame,
        fee_bps_per_side: float | None = None,
        risk_usd_per_r: float | None = None,
    ) -> list[dict[str, Any]]:
        """Causally evaluate every closed bar not yet seen for OPEN positions on `symbol`."""
        sym_upper = str(symbol or "").upper()
        sym_open = [p for p in self.open_positions if str(p.get("symbol", "")).upper() == sym_upper]
        if not sym_open or bars.empty:
            return []

        df = bars.copy()
        if not isinstance(df.index, pd.DatetimeIndex):
            if "time" in df.columns:
                df.index = pd.to_datetime(df["time"], utc=True)
            else:
                raise ValueError("bars must have a DatetimeIndex or a time column")
        else:
            df.index = df.index.tz_localize("UTC") if df.index.tz is None else df.index.tz_convert("UTC")
        df = df.sort_index()

        earliest_needed = min(_to_utc_timestamp(p.get("last_bar_time") or p["entry_time"]) for p in sym_open if p.get("entry_time") or p.get("last_bar_time"))
        eligible = df.loc[df.index >= earliest_needed] if earliest_needed is not None else df
        if eligible.empty:
            return []

        fee_bps = self.fee_bps_per_side if fee_bps_per_side is None else float(fee_bps_per_side)
        usd_per_r = self.risk_usd_per_r if risk_usd_per_r is None else float(risk_usd_per_r)
        all_events: list[dict[str, Any]] = []
        dirty = False

        for ts, row in eligible.iterrows():
            lo, hi, close = float(row["low"]), float(row["high"]), float(row["close"])
            bar_ts = _to_utc_timestamp(ts)
            for pos in list(sym_open):
                if pos.get("status") != "OPEN":
                    continue
                prev_tp1 = bool(pos.get("tp1_taken"))
                prev_status = pos.get("status")
                changed = self._evaluate_bar_for_position(pos, lo, hi, close, bar_ts, fee_bps, usd_per_r)
                if changed:
                    dirty = True
                    if pos.get("status") != prev_status or bool(pos.get("tp1_taken")) != prev_tp1:
                        all_events.append(pos)

        if dirty:
            self._save()
        return all_events

    @staticmethod
    def _aggregate_stats(positions: list[dict[str, Any]], risk_usd_per_r: float) -> dict[str, Any]:
        total_closed = len(positions)
        gross_r = sum(float(p.get("gross_r", p.get("realized_r", 0.0))) for p in positions)
        cost_r = sum(float(p.get("cost_r", 0.0)) for p in positions)
        net_r = sum(float(p.get("net_r", float(p.get("gross_r", p.get("realized_r", 0.0))) - float(p.get("cost_r", 0.0)))) for p in positions)
        net_pnl_usd = sum(float(p.get("net_pnl_usd", float(p.get("net_r", float(p.get("gross_r", p.get("realized_r", 0.0))) - float(p.get("cost_r", 0.0)))) * risk_usd_per_r)) for p in positions)

        tp_count = sum(1 for p in positions if p.get("exit_reason") in ("TP2", "TP1", "TRAILING_STOP"))
        be_count = sum(1 for p in positions if p.get("exit_reason") == "BE" or (p.get("tp1_taken") and not p.get("tp2_taken") and p.get("exit_reason") == "SL"))
        sl_count = sum(1 for p in positions if p.get("exit_reason") == "SL" and not p.get("tp1_taken"))
        time_stop_count = sum(1 for p in positions if p.get("exit_reason") == "TIME_STOP")
        weekend_count = sum(1 for p in positions if p.get("exit_reason") == "WEEKEND_CLOSE")

        win_trades = sum(
            1 for p in positions
            if float(p.get("net_r", float(p.get("gross_r", p.get("realized_r", 0.0))) - float(p.get("cost_r", 0.0)))) > 0.0
        )
        win_rate = (win_trades / total_closed * 100.0) if total_closed > 0 else 0.0

        return {
            "total_closed": total_closed,
            "gross_r": round(gross_r, 4),
            "cost_r": round(cost_r, 4),
            "net_r": round(net_r, 4),
            "net_pnl_usd": round(net_pnl_usd, 2),
            "tp_count": tp_count,
            "be_count": be_count,
            "sl_count": sl_count,
            "time_stop_count": time_stop_count,
            "weekend_count": weekend_count,
            "win_trades": win_trades,
            "win_rate": win_rate,
        }

    def get_monthly_stats(self, target_month: str | None = None) -> dict[str, Any]:
        """Calculate monthly and all-time performance statistics from paper positions."""
        if target_month is None:
            target_month = datetime.now(timezone.utc).strftime("%Y-%m")

        all_closed = [p for p in self._positions if p.get("status") == "CLOSED"]
        closed = [
            p for p in all_closed
            if (
                str(p.get("exit_time", "")).startswith(target_month)
                or (not p.get("exit_time") and str(p.get("entry_time", "")).startswith(target_month))
            )
        ]

        monthly = self._aggregate_stats(closed, self.risk_usd_per_r)
        all_time = self._aggregate_stats(all_closed, self.risk_usd_per_r)

        return {
            "month": target_month,
            **monthly,
            "all_time_closed": all_time["total_closed"],
            "all_time_gross_r": all_time["gross_r"],
            "all_time_cost_r": all_time["cost_r"],
            "all_time_net_r": all_time["net_r"],
            "all_time_net_pnl_usd": all_time["net_pnl_usd"],
            "open_count": len(self.open_positions),
        }

    def format_scoreboard_html(self, target_month: str | None = None) -> str:
        """Format monthly and all-time performance scoreboard for Telegram and reports."""
        stats = self.get_monthly_stats(target_month)
        net_sign = "+" if stats["net_r"] >= 0 else ""
        gross_sign = "+" if stats["gross_r"] >= 0 else ""
        usd_sign = "+" if stats["net_pnl_usd"] >= 0 else "-"
        all_sign = "+" if stats["all_time_net_r"] >= 0 else ""
        all_usd_sign = "+" if stats["all_time_net_pnl_usd"] >= 0 else "-"
        return (
            f"📊 <b>[AYLIK PERFORMANS SAYACI — {stats['month']}]</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"💰 <b>Aylık Net R   :</b> <b>{net_sign}{stats['net_r']:.2f}R</b> ({usd_sign}${abs(stats['net_pnl_usd']):.2f})\n"
            f"📏 <b>Brüt / Maliyet:</b> {gross_sign}{stats['gross_r']:.2f}R / -{stats['cost_r']:.2f}R\n"
            f"🏦 <b>Genel Toplam  :</b> <b>{all_sign}{stats['all_time_net_r']:.2f}R</b> ({all_usd_sign}${abs(stats['all_time_net_pnl_usd']):.2f}) [{stats['all_time_closed']} işlem]\n"
            f"📈 <b>Kazanma Oranı :</b> %{stats['win_rate']:.1f} ({stats['win_trades']}/{stats['total_closed']} işlem)\n"
            f"🎯 <b>TP (Kâr Al)   :</b> {stats['tp_count']}\n"
            f"🛡️ <b>BE (Başabaş)  :</b> {stats['be_count']}\n"
            f"🛑 <b>SL (Zarar Durdur):</b> {stats['sl_count']}\n"
            f"⏳ <b>Time-Stop     :</b> {stats['time_stop_count']}\n"
            f"📂 <b>Açık İşlem    :</b> {stats['open_count']}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━"
        )

    def _close_position(
        self,
        pos: dict[str, Any],
        exit_price: float,
        reason: str,
        exit_time: Any,
        fee: float | None = None,
        risk_usd_per_r: float | None = None,
    ) -> None:
        fee_rate = (self.fee_bps_per_side / 10000.0) if fee is None else float(fee)
        usd_per_r = self.risk_usd_per_r if risk_usd_per_r is None else float(risk_usd_per_r)
        entry = float(pos["entry_price"])
        risk = max(1e-12, float(pos["risk"]))
        qty = float(pos.get("qty_remaining", 0.5 if pos.get("tp1_taken") else 1.0))

        pos["status"] = "CLOSED"
        pos["exit_price"] = float(exit_price)
        pos["exit_reason"] = reason
        pos["exit_time"] = _to_utc_timestamp(exit_time).isoformat()

        g_chunk = ((float(exit_price) - entry) if pos["side"] == "LONG" else (entry - float(exit_price))) / risk
        gross_chunk = qty * g_chunk
        cost_chunk = fee_rate * (entry + float(exit_price)) * qty / risk

        pos["gross_r"] = round(float(pos.get("gross_r", pos.get("realized_r", 0.0))) + gross_chunk, 4)
        pos["cost_r"] = round(float(pos.get("cost_r", 0.0)) + cost_chunk, 4)
        pos["realized_r"] = pos["gross_r"]
        pos["net_r"] = round(pos["gross_r"] - pos["cost_r"], 4)
        pos["net_pnl_usd"] = round(pos["net_r"] * usd_per_r, 2)
        pos["qty_remaining"] = 0.0

        if self.notifier:
            scoreboard = self.format_scoreboard_html()
            net_val = float(pos["net_r"])
            icon = "✅" if net_val > 0 else ("🛡️" if reason == "BE" else "❌")
            sign = "+" if net_val >= 0 else ""
            usd_val = float(pos["net_pnl_usd"])
            usd_sign = "+" if usd_val >= 0 else "-"
            msg = (
                f"{icon} <b>[PAPER POZİSYON KAPANDI]</b>\n\n"
                f"<b>Sembol:</b> <code>{pos['symbol']}</code> ({pos.get('timeframe', 'M5')}) | <b>Yön:</b> {pos['side']}\n"
                f"<b>Gerekçe:</b> <code>{reason}</code> ({pos.get('bars_held', 0)} bar)\n"
                f"<b>Çıkış Fiyatı:</b> <code>{float(exit_price):.5f}</code>\n"
                f"<b>İşlem Sonucu:</b> <b>{sign}{net_val:.2f}R Net</b> ({usd_sign}${abs(usd_val):.2f}) | Brüt: {pos['gross_r']:+.2f}R | Maliyet: -{pos['cost_r']:.2f}R\n\n"
                f"{scoreboard}"
            )
            send_telegram_alert(msg, self.notifier.bot_token, self.notifier.chat_id)


class MT5OrderExecutor:
    """Manages live MT5 order placement, lot sizing, and open position lifecycle."""

    def __init__(self, mt5_module=None, magic: int = TRAWMA_MAGIC_NUMBER, risk_pct: float = 0.5, notifier: ExecutionNotifier | None = None):
        if mt5_module is None:
            import MetaTrader5 as mt5_module
        self.mt5 = mt5_module
        self.magic = magic
        self.risk_pct = risk_pct
        self.notifier = notifier
        raise PermissionError(
            "GERCEK_ISLEM_ENGELI_AKTIF: MT5OrderExecutor kalici olarak kapatilmistir; "
            "gercek/canli MT5 emri gonderilemez."
        )

    def _ensure_connected(self) -> None:
        raise PermissionError(
            "GERCEK_ISLEM_ENGELI_AKTIF: MT5OrderExecutor baglantisi kalici olarak kapatilmistir."
        )

    def place_order(self, signal: OrderFlowSignal) -> dict[str, Any] | None:
        raise PermissionError(
            "GERCEK_ISLEM_ENGELI_AKTIF: Canli MT5 emir iletimi kalici olarak devre disidir."
        )
        from .symbol_entry_guard import account_entry_lock
        account = self.mt5.account_info()
        if account is None:
            raise RuntimeError("Cannot retrieve account for entry lock")
        with account_entry_lock(account.login):
            return self._place_order_locked(signal)

    def _place_order_locked(self, signal: OrderFlowSignal) -> dict[str, Any] | None:
        """Live MT5 order placement is permanently disabled."""
        raise PermissionError(
            "GERCEK_ISLEM_ENGELI_AKTIF: Canli MT5 emir iletimi kalici olarak devre disidir."
        )
        sym = signal.symbol
        # Direct alias mapping for broker compatibility (Binance -> The5ers MT5)
        BROKER_ALIASES = {
            "DOGEUSDT": "DOGUSD",
            "DOGEUSD": "DOGUSD",
            "BTCUSDT": "BTCUSD",
            "ETHUSDT": "ETHUSD",
            "SOLUSDT": "SOLUSD",
            "XRPUSDT": "XRPUSD",
            "LTCUSDT": "LTCUSD",
        }
        if sym.upper() in BROKER_ALIASES:
            candidate = BROKER_ALIASES[sym.upper()]
            alt_info = self.mt5.symbol_info(candidate)
            if alt_info is not None:
                sym = candidate
                info = alt_info
            else:
                info = self.mt5.symbol_info(sym)
        else:
            info = self.mt5.symbol_info(sym)
            if info is None and sym.endswith("USDT"):
                candidate = sym[:-1]  # e.g. BTCUSDT -> BTCUSD on The5ers
                alt_info = self.mt5.symbol_info(candidate)
                if alt_info is not None:
                    sym = candidate
                    info = alt_info
        if info is None:
            raise RuntimeError(f"Cannot retrieve MT5 symbol info for {signal.symbol} (resolved: {sym})")
        acc = self.mt5.account_info()
        if acc is None:
            raise RuntimeError("Cannot retrieve MT5 account info")

        lot = calculate_mt5_lot_size(acc.balance, signal.entry_price, signal.stop_loss, info, risk_pct=self.risk_pct)

        order_type = self.mt5.ORDER_TYPE_BUY if signal.side == "LONG" else self.mt5.ORDER_TYPE_SELL
        price = info.ask if signal.side == "LONG" else info.bid
        digits = int(getattr(info, "digits", 2))
        point = float(getattr(info, "point", 0.00001))
        stops_level = int(getattr(info, "trade_stops_level", 0) or 0)
        spread = int(getattr(info, "spread", 0) or 0)
        min_distance = max(stops_level, spread, 5) * point

        sl = float(signal.stop_loss)
        tp = float(signal.tp2)

        # Enforce minimum broker stops distance and valid digits
        if signal.side == "LONG":
            if sl >= price - min_distance:
                sl = price - min_distance * 1.5
            if tp <= price + min_distance:
                tp = price + min_distance * 2.0
        else:
            if sl <= price + min_distance:
                sl = price + min_distance * 1.5
            if tp >= price - min_distance:
                tp = price - min_distance * 2.0

        sl = round(sl, digits)
        tp = round(tp, digits)
        price = round(price, digits)

        # CRITICAL PROP FIRM SAFETY: Account-Wide Anti-Hedging & Anti-Stacking Guard
        existing_positions = self.mt5.positions_get()
        if existing_positions:
            for p in existing_positions:
                norm_p = p.symbol.upper().replace("USDT", "").replace("USD", "").replace("DOGE", "DOG")
                norm_sym = sym.upper().replace("USDT", "").replace("USD", "").replace("DOGE", "DOG")
                if norm_p == norm_sym or p.symbol.upper() == sym.upper():
                    existing_side = "LONG" if p.type == self.mt5.ORDER_TYPE_BUY else "SHORT"
                    if existing_side != signal.side:
                        err_msg = (
                            f"[CRITICAL VETO] HEDGING VIOLATION PREVENTED: Account already has an open {existing_side} "
                            f"position on {p.symbol} (Ticket #{p.ticket}). Cannot open opposing {signal.side} position!"
                        )
                        print(err_msg, flush=True)
                        if self.notifier:
                            alert = (
                                f"🚨 <b>[HEDGING VETOSU — HESAP KURALI KORUNDU]</b>\n\n"
                                f"<b>Kural:</b> The5ers Aynı Paritede Karşıt Yönlü (Hedge) Pozisyon Yasağı\n"
                                f"<b>Sembol:</b> <code>{sym}</code>\n"
                                f"<b>Açık Mevcut Pozisyon:</b> {existing_side} (Ticket #{p.ticket})\n"
                                f"<b>Engellenen Karşıt Emir:</b> {signal.side}\n"
                                f"<i>Hesap kurallarını ihlal etmemek için işlem derhal engellendi.</i>"
                            )
                            send_telegram_alert(alert, self.notifier.bot_token, self.notifier.chat_id)
                        return None
                    else:
                        print(f"[VETO] Duplicate position on {sym} already exists (Ticket #{p.ticket}). Stacking blocked.", flush=True)
                        return None

        # Determine supported filling mode dynamically
        if info.filling_mode & 2:
            filling_mode = self.mt5.ORDER_FILLING_IOC
        elif info.filling_mode & 1:
            filling_mode = self.mt5.ORDER_FILLING_FOK
        elif info.filling_mode & 4:
            filling_mode = self.mt5.ORDER_FILLING_RETURN
        else:
            filling_mode = self.mt5.ORDER_FILLING_IOC

        request = {
            "action": self.mt5.TRADE_ACTION_DEAL,
            "symbol": sym,
            "volume": lot,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "magic": self.magic,
            "comment": f"Trawma_{signal.divergence_type[:8]}",
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": filling_mode,
        }

        from .symbol_entry_guard import assert_symbol_free
        assert_symbol_free(self.mt5, acc.login, sym)
        result = self.mt5.order_send(request)
        if result is None or result.retcode != self.mt5.TRADE_RETCODE_DONE:
            err = result.comment if result else self.mt5.last_error()
            print(f"[MT5OrderExecutor Error] Order send failed: {err}", flush=True)
            return None

        print(f"[MT5OrderExecutor] Live Order OPENED: {signal.symbol} {signal.side} Lot: {lot} Ticket: {result.order}")
        return {"order": result.order, "lot": lot, "price": result.price}

    def close_open_positions_on_friday(self) -> int:
        """Enforces Weekend Gap Protection: disabled while live MT5 execution is locked."""
        raise PermissionError(
            "GERCEK_ISLEM_ENGELI_AKTIF: Canli MT5 pozisyon kapatma/emir iletimi kalici olarak devre disidir."
        )


class ExecutionBridge:
    """Unified bridge handling notify_only, paper, and mt5_live modes."""

    def __init__(
        self,
        mode: str = "notify_only",
        confirm_live: bool = False,
        risk_pct: float = 1.0,
        notifier: ExecutionNotifier | None = None,
        paper_path: Path | str = DEFAULT_PAPER_PATH,
    ):
        if mode not in ("notify_only", "paper", "mt5_live"):
            raise ValueError(f"Invalid mode: {mode}. Must be notify_only or paper (mt5_live is permanently disabled)")

        if mode == "mt5_live":
            raise PermissionError(
                "GERCEK_ISLEM_ENGELI_AKTIF: mt5_live modu kalici olarak kapatilmistir "
                "(--confirm-live dahil). Yalnizca notify_only veya paper kullanin."
            )

        self.mode = mode
        self.risk_pct = risk_pct
        self.notifier = notifier or ExecutionNotifier()
        self.paper_tracker = (
            PaperOrderTracker(
                storage_path=paper_path,
                notifier=self.notifier,
                risk_usd_per_r=10000.0 * (float(risk_pct) / 100.0),
            )
            if mode == "paper"
            else None
        )
        self.mt5_executor = None

    def execute_signal(self, signal: OrderFlowSignal) -> dict[str, Any]:
        """Dispatch signal according to selected mode."""
        if self.paper_tracker:
            stamp = pd.Timestamp(signal.bar_time)
            stamp = stamp.tz_localize('UTC') if stamp.tzinfo is None else stamp.tz_convert('UTC')
            for existing in self.paper_tracker._positions:
                if existing.get('symbol') != signal.symbol or existing.get('timeframe') != signal.timeframe:
                    continue
                previous = existing.get('signal_bar_time')
                if previous is None:
                    continue
                old = pd.Timestamp(previous)
                old = old.tz_localize('UTC') if old.tzinfo is None else old.tz_convert('UTC')
                if old == stamp:
                    return {"status": "DUPLICATE_SIGNAL", "position": existing}
            if self.paper_tracker.has_open_position(signal.symbol):
                return {"status": "SKIPPED_OPEN_POSITION", "symbol": signal.symbol}
        # 1. Monthly Scoreboard
        scoreboard = None
        if self.paper_tracker:
            scoreboard = self.paper_tracker.format_scoreboard_html()
        elif Path(DEFAULT_PAPER_PATH).exists():
            try:
                scoreboard = PaperOrderTracker(storage_path=DEFAULT_PAPER_PATH).format_scoreboard_html()
            except Exception:
                scoreboard = None

        # 2. Always notify Telegram & Console with Scoreboard
        delivered = self.notifier.notify(signal, scoreboard=scoreboard)

        # 3. Mode dispatch
        if self.mode == "notify_only":
            return {"status": "NOTIFIED" if delivered else "NOT_DELIVERED", "mode": "notify_only", "delivered": delivered}

        elif self.mode == "paper":
            pos = self.paper_tracker.open_position(signal, lot=1.0)
            return {"status": "PAPER_OPENED", "position": pos, "delivered": delivered}

        elif self.mode == "mt5_live":
            raise PermissionError(
                "GERCEK_ISLEM_ENGELI_AKTIF: execute_signal mt5_live yolu kalici olarak kilitlidir."
            )

        return {"status": "UNKNOWN"}
