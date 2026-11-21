"""Live sentinel scanner for Trawma order flow signals.

Supports:
- MT5 Whitelist scanning with Begonya macro gate alignment (--scan-begonya)
- Binance Futures crypto scanning with BTC CVD leadership (--scan-crypto)
- Quiet execution (no repeated spam when no new bar has closed)
- Deduplicated notifications via Console and Telegram Bot API
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Sequence

import pandas as pd

from .instrument_profiles import (
    WHITELIST_INSTRUMENTS,
    BLACKLIST_FOREX_SYMBOLS,
    is_whitelisted,
    is_blacklisted,
    get_profile,
)
from .macro_gate import read_macro_bias, is_macro_aligned, find_macro_bias_file
from .execution_notifier import ExecutionNotifier, OrderFlowSignal
from .execution_bridge import ExecutionBridge
from .orderflow_engine import (
    OrderFlowConfig,
    calculate_orderflow_features,
    detect_orderflow_pools,
    evaluate_orderflow_trigger,
    evaluate_cvd_momentum_trigger,
)
from .backtest_engine import btc_cvd_regime_filter


class LiveSentinelScanner:
    """Orchestrates live scanning, macro gating, and signal emission."""

    def __init__(
        self,
        notifier: ExecutionNotifier | None = None,
        bridge: ExecutionBridge | None = None,
        macro_path: Path | str | None = None,
        config: OrderFlowConfig | None = None,
    ):
        self.notifier = notifier or ExecutionNotifier()
        self.bridge = bridge or ExecutionBridge(mode="notify_only", notifier=self.notifier)
        self.macro_path = macro_path or find_macro_bias_file()
        self.config = config or OrderFlowConfig()
        self._last_processed_bar_time: dict[tuple[str, str], pd.Timestamp] = {}
        self._symbol_cooldowns: dict[str, pd.Timestamp] = {}
        from .benchmark_recorder import BenchmarkRecorder
        self.benchmark_recorder = BenchmarkRecorder(macro_gate_path=self.macro_path)

    def scan_mt5_symbol(self, client, symbol: str, macro_required: bool = True) -> OrderFlowSignal | None:
        """Scan a single MT5 instrument (e.g. XAUUSD)."""
        if is_blacklisted(symbol):
            return None
        profile = get_profile(symbol)
        tf = profile.optimal_timeframe if profile else "M5"

        from .data.mt5_data import filter_closed_bars

        # 1. Fetch recent bars (e.g. 150 bars is enough for ATR, VWAP and recent pools)
        raw_bars = client.rates(symbol, tf, count=150)
        closed = filter_closed_bars(raw_bars, tf)
        if closed.empty or len(closed) < 50:
            return None

        if self.bridge.paper_tracker is not None:
            updates = self.bridge.paper_tracker.update_from_bars(symbol, closed, fee_bps_per_side=4.0)
            if updates:
                try:
                    self.benchmark_recorder.sync()
                except Exception:
                    pass

        last_bar_time = closed.index[-1]
        key = (symbol.upper(), tf.upper())

        # 2. Quiet check: do nothing if no new bar has closed
        if self._last_processed_bar_time.get(key) == last_bar_time:
            return None

        self._last_processed_bar_time[key] = last_bar_time

        # Asya Seansı Kalkanı: 00:00 - 09:00 TSİ (UTC 21:00 - 06:00) yeni işlem yasağı
        try:
            bar_dt = pd.to_datetime(last_bar_time)
            tsi_hour = (bar_dt.hour + 3) % 24
            if 0 <= tsi_hour < 9:
                self.benchmark_recorder.record_rejection(
                    symbol=symbol, timeframe=tf, bar_time=last_bar_time,
                    reason="ASIAN_SESSION_SHIELD_ACTIVE",
                    close_price=float(closed.iloc[-1]["close"])
                )
                return None
        except Exception:
            pass

        # Sembol Soğuma Kalkanı: Aynı sembole 3 saat (180 dk) peş peşe giriş yasağı
        sym_key = symbol.upper()
        if sym_key in self._symbol_cooldowns:
            last_cd = self._symbol_cooldowns[sym_key]
            try:
                cur_dt = pd.to_datetime(last_bar_time)
                if (cur_dt - last_cd).total_seconds() < 3 * 3600:
                    self.benchmark_recorder.record_rejection(
                        symbol=symbol, timeframe=tf, bar_time=last_bar_time,
                        reason="SYMBOL_COOLDOWN_ACTIVE",
                        close_price=float(closed.iloc[-1]["close"])
                    )
                    return None
            except Exception:
                pass

        # 3. Check Begonya Macro Gate
        macro_decision = read_macro_bias(symbol, path=self.macro_path)
        # Global capital preservation and emergency freeze vetoes always apply
        if macro_decision.capital_preservation_mode or any(f in str(macro_decision.raw_gate) for f in ("FREEZE", "STRESS", "CAPITAL_PRESERVATION")):
            self.benchmark_recorder.record_rejection(symbol=symbol, timeframe=tf, bar_time=last_bar_time, reason=f"MACRO_FREEZE_{macro_decision.raw_gate}", macro_gate=macro_decision.raw_gate)
            return None

        if macro_required and not macro_decision.is_executable:
            self.benchmark_recorder.record_rejection(symbol=symbol, timeframe=tf, bar_time=last_bar_time, reason=f"MACRO_BLOCKED_{macro_decision.raw_gate}", macro_gate=macro_decision.raw_gate, allowed_side=macro_decision.allowed_side)
            return None

        # 4. Compute order flow features
        features = calculate_orderflow_features(closed, config=self.config)
        pools = detect_orderflow_pools(features, config=self.config)
        last_bar = features.iloc[-1]
        atr = float(last_bar.atr_14) if "atr_14" in last_bar else 0.0
        if atr <= 0:
            return None

        touched = [p for p in pools if float(last_bar.low) <= p.upper and float(last_bar.high) >= p.lower]
        if not touched:
            return None

        pool = next((p for p in reversed(touched) if p.side in ("LONG", "SHORT")), None)
        if pool is None:
            return None

        side = pool.side

        # Macro alignment check (strictly enforced if macro has active directional bias)
        if macro_decision.is_executable and macro_decision.allowed_side not in (side, "BOTH"):
            self.benchmark_recorder.record_rejection(symbol=symbol, timeframe=tf, bar_time=last_bar_time, reason="MACRO_SIDE_MISMATCH", trigger_side=side, macro_gate=macro_decision.raw_gate, allowed_side=macro_decision.allowed_side, close_price=float(last_bar.close))
            return None
        elif macro_required and macro_decision.allowed_side not in (side, "BOTH"):
            self.benchmark_recorder.record_rejection(symbol=symbol, timeframe=tf, bar_time=last_bar_time, reason="MACRO_SIDE_MISMATCH", trigger_side=side, macro_gate=macro_decision.raw_gate, allowed_side=macro_decision.allowed_side, close_price=float(last_bar.close))
            return None

        # 5. Evaluate trigger
        decision = evaluate_orderflow_trigger(
            features,
            side,
            poi=pool,
            config=self.config,
            strict_real_delta=False,
        )

        if decision.action != "EXECUTE":
            return None

        entry_price = float(last_bar.close)
        risk = max(atr * 1.0, entry_price * 0.0001 * 2.5)
        stop_loss = entry_price - risk if side == "LONG" else entry_price + risk
        tp1 = entry_price + 1.0 * risk * (1 if side == "LONG" else -1)
        # Find opposing liquidity pool for TP2 if available
        opposing_side = "SHORT" if side == "LONG" else "LONG"
        opposing_pools = [p for p in pools if p.side == opposing_side]
        opposing_target = None
        if opposing_pools:
            if side == "LONG":
                valid_targets = [p.level for p in opposing_pools if p.level > entry_price + 1.2 * risk]
                if valid_targets:
                    opposing_target = min(valid_targets)
            else:
                valid_targets = [p.level for p in opposing_pools if p.level < entry_price - 1.2 * risk]
                if valid_targets:
                    opposing_target = max(valid_targets)

        tp2 = opposing_target if opposing_target is not None else (entry_price + 2.0 * risk * (1 if side == "LONG" else -1))
        planned_rr = abs(tp2 - entry_price) / risk if risk > 0 else 0.0
        if planned_rr < 1.5:
            self.benchmark_recorder.record_rejection(
                symbol=symbol, timeframe=tf, bar_time=last_bar_time,
                reason="LOW_PLANNED_RR",
                close_price=float(last_bar.close)
            )
            return None

        sig = OrderFlowSignal(
            symbol=symbol,
            timeframe=tf,
            side=side,
            entry_price=entry_price,
            stop_loss=stop_loss,
            tp1=tp1,
            tp2=tp2,
            risk=risk,
            bar_time=str(last_bar_time),
            poi_info={"kind": pool.kind, "level": pool.level, "lower": pool.lower, "upper": pool.upper},
            delta_metrics=decision.metrics,
            divergence_type=str(decision.metrics.get("cvd_divergence_type", "ABSORPTION")),
            macro_bias=macro_decision.raw_gate,
            engine="TRAWMA_ORDERFLOW",
        )

        self._symbol_cooldowns[sym_key] = pd.to_datetime(last_bar_time)
        self._symbol_cooldowns[sym_key] = pd.to_datetime(last_bar_time)
        self.bridge.execute_signal(sig)
        return sig

    def scan_crypto_symbol(self, client, symbol: str, btc_frame: pd.DataFrame | None = None) -> OrderFlowSignal | None:
        """Scan a single Binance Futures crypto instrument (e.g. BTCUSDT, SOLUSDT)."""
        profile = get_profile(symbol)
        tf = profile.optimal_timeframe if profile else "H1"

        from .data.binance_data import filter_closed_bars

        # 1. Fetch recent closed bars directly for target timeframe
        raw = client.rates(symbol, tf, count=150)
        frame = filter_closed_bars(raw, tf)
        if frame.empty or len(frame) < 50:
            return None

        if "tick_volume" not in frame and "volume" in frame:
            frame["tick_volume"] = frame["volume"]

        if self.bridge.paper_tracker is not None:
            updates = self.bridge.paper_tracker.update_from_bars(symbol, frame, fee_bps_per_side=4.0)
            if updates:
                try:
                    self.benchmark_recorder.sync()
                except Exception:
                    pass

        last_bar_time = frame.index[-1]
        key = (symbol.upper(), tf.upper())

        # 2. Quiet check: do nothing if no new bar has closed
        if self._last_processed_bar_time.get(key) == last_bar_time:
            return None

        self._last_processed_bar_time[key] = last_bar_time

        # Asya Seansı Kalkanı: 00:00 - 09:00 TSİ yeni işlem yasağı
        try:
            bar_dt = pd.to_datetime(last_bar_time)
            tsi_hour = (bar_dt.hour + 3) % 24
            if 0 <= tsi_hour < 9:
                return None
        except Exception:
            pass

        # Sembol Soğuma Kalkanı: 3 saat (180 dk)
        sym_key = symbol.upper()
        if sym_key in self._symbol_cooldowns:
            last_cd = self._symbol_cooldowns[sym_key]
            try:
                cur_dt = pd.to_datetime(last_bar_time)
                if (cur_dt - last_cd).total_seconds() < 3 * 3600:
                    return None
            except Exception:
                pass

        # 3. Altcoin BTC CVD leadership check
        if symbol.upper() != "BTCUSDT" and btc_frame is not None:
            btc_regimes = btc_cvd_regime_filter(btc_frame, config=self.config)
            eligible = btc_regimes.loc[btc_regimes.index <= last_bar_time]
            regime = str(eligible.iloc[-1]) if not eligible.empty else "NEUTRAL"
            if regime == "NEUTRAL":
                return None
        else:
            regime = "LEADER_DIRECT"

        # 4. Features calculation
        features = calculate_orderflow_features(frame, config=self.config)
        last_bar = features.iloc[-1]
        atr = float(last_bar.atr_14) if "atr_14" in last_bar else 0.0
        if atr <= 0:
            return None

        # 5. Evaluate trigger (CVD Momentum or Orderflow Absorption)
        if profile and profile.engine == "cvd_momentum":
            decision = evaluate_cvd_momentum_trigger(
                features,
                config=self.config,
                strict_real_delta=True,
                fee_bps_per_side=4.0,
            )
            if decision.action != "EXECUTE":
                return None
            side = decision.side
            if symbol.upper() != "BTCUSDT":
                if side == "LONG" and regime != "IMBALANCE_BULL":
                    return None
                if side == "SHORT" and regime != "IMBALANCE_BEAR":
                    return None

            entry_price = float(last_bar.close)
            risk = float(decision.metrics.get("risk", atr * 1.2))
            stop_loss = float(decision.metrics.get("stop_loss", entry_price - risk if side == "LONG" else entry_price + risk))
            tp1 = float(decision.metrics.get("tp1", entry_price + 1.3 * risk if side == "LONG" else entry_price - 1.3 * risk))

            # Find opposing liquidity pool for CVD momentum TP2 if available
            pools = detect_orderflow_pools(features, config=self.config)
            opposing_side = "SHORT" if side == "LONG" else "LONG"
            opposing_pools = [p for p in pools if p.side == opposing_side]
            opposing_target = None
            if opposing_pools:
                if side == "LONG":
                    valid_targets = [p.level for p in opposing_pools if p.level > entry_price + 1.5 * risk]
                    if valid_targets:
                        opposing_target = min(valid_targets)
                else:
                    valid_targets = [p.level for p in opposing_pools if p.level < entry_price - 1.5 * risk]
                    if valid_targets:
                        opposing_target = max(valid_targets)

            tp2 = opposing_target if opposing_target is not None else float(decision.metrics.get("tp2", entry_price + 2.5 * risk if side == "LONG" else entry_price - 2.5 * risk))

            sig = OrderFlowSignal(
                symbol=symbol,
                timeframe=tf,
                side=side,
                entry_price=entry_price,
                stop_loss=stop_loss,
                tp1=tp1,
                tp2=tp2,
                risk=risk,
                bar_time=str(last_bar_time),
                poi_info={"kind": "EMA20_VWAP_PULLBACK", "level": entry_price},
                delta_metrics=decision.metrics,
                divergence_type="CVD_MOMENTUM_PULLBACK",
                macro_bias=f"BTC_REGIME_{regime}",
                engine="CVD_MOMENTUM",
            )
        else:
            pools = detect_orderflow_pools(features, config=self.config)
            touched = [p for p in pools if float(last_bar.low) <= p.upper and float(last_bar.high) >= p.lower]
            if not touched:
                return None
            pool = next((p for p in reversed(touched) if p.side in ("LONG", "SHORT")), None)
            if pool is None:
                return None
            side = pool.side
            if symbol.upper() != "BTCUSDT":
                if side == "LONG" and regime != "IMBALANCE_BULL":
                    return None
                if side == "SHORT" and regime != "IMBALANCE_BEAR":
                    return None
            decision = evaluate_orderflow_trigger(
                features,
                side,
                poi=pool,
                config=self.config,
                strict_real_delta=True,
            )
            if decision.action != "EXECUTE":
                return None
            entry_price = float(last_bar.close)
            risk = max(atr * 1.0, entry_price * 0.0004 * 2.5)
            stop_loss = entry_price - risk if side == "LONG" else entry_price + risk
            tp1 = entry_price + 1.0 * risk * (1 if side == "LONG" else -1)
            # Find opposing liquidity pool for TP2 if available
            opposing_side = "SHORT" if side == "LONG" else "LONG"
            opposing_pools = [p for p in pools if p.side == opposing_side]
            opposing_target = None
            if opposing_pools:
                if side == "LONG":
                    valid_targets = [p.level for p in opposing_pools if p.level > entry_price + 1.2 * risk]
                    if valid_targets:
                        opposing_target = min(valid_targets)
                else:
                    valid_targets = [p.level for p in opposing_pools if p.level < entry_price - 1.2 * risk]
                    if valid_targets:
                        opposing_target = max(valid_targets)

            tp2 = opposing_target if opposing_target is not None else (entry_price + 2.0 * risk * (1 if side == "LONG" else -1))
            sig = OrderFlowSignal(
                symbol=symbol,
                timeframe=tf,
                side=side,
                entry_price=entry_price,
                stop_loss=stop_loss,
                tp1=tp1,
                tp2=tp2,
                risk=risk,
                bar_time=str(last_bar_time),
                poi_info={"kind": pool.kind, "level": pool.level, "lower": pool.lower, "upper": pool.upper},
                delta_metrics=decision.metrics,
                divergence_type=str(decision.metrics.get("cvd_divergence_type", "ABSORPTION")),
                macro_bias=f"BTC_REGIME_{regime}",
                engine="TRAWMA_ORDERFLOW",
            )

        self._symbol_cooldowns[sym_key] = pd.to_datetime(last_bar_time)
        self.bridge.execute_signal(sig)
        return sig


def mt5_watch_symbols() -> list[str]:
    """Use the configured native MT5 profiles, including NAS100, in the watcher."""
    return [symbol for symbol, profile in WHITELIST_INSTRUMENTS.items()
            if profile.source == 'mt5' and not is_blacklisted(symbol)]


def crypto_watch_symbols() -> list[str]:
    """Retrieve all whitelisted crypto instruments for live scanning."""
    return [symbol for symbol, profile in WHITELIST_INSTRUMENTS.items()
            if profile.asset_class == 'crypto' and not is_blacklisted(symbol)]


def run_sentinel_pipeline(
    scan_begonya: bool = False,
    scan_crypto: bool = False,
    watch: bool = False,
    interval_sec: int = 15,
    refresh_macro: bool = True,
    macro_path: Path | str | None = None,
    execute_mode: str = "notify_only",
    confirm_live: bool = False,
    risk_pct: float = 1.0,
) -> int:
    """Main CLI entrypoint for Trawma sentinel watch mode."""
    bridge = ExecutionBridge(mode=execute_mode, confirm_live=confirm_live, risk_pct=risk_pct)
    scanner = LiveSentinelScanner(bridge=bridge, macro_path=macro_path)

    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    print("\n=======================================================")
    print(f"[TRAWMA LIVE SENTINEL WATCHER ACTIVE — MODE: {execute_mode.upper()}]")
    print("=======================================================")
    if scan_begonya:
        print(f"  - MT5 Emtia/Forex/Endeks: AKTIF ({len(mt5_watch_symbols())} parite)")
    if scan_crypto:
        print(f"  - Kripto Pariteleri    : AKTIF ({len(crypto_watch_symbols())} parite)")
    print(f"  - Surekli Izleme (--watch): {'ACIK' if watch else 'KAPALI (Tek Gecis)'}")
    print(f"  - Tarama Periyodu      : {interval_sec} saniye")
    print(f"  - Risk Orani           : %{risk_pct:.2f}")
    macro_file = find_macro_bias_file([Path(macro_path)] if macro_path else None)
    print(f"  - Begonya Makro Dosyasi: {macro_file or 'Bulunamadi'}")
    print("=======================================================\n", flush=True)

    iteration = 0
    try:
        while True:
            iteration += 1
            now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

            try:
                # 1. Begonya / MT5 scan
                if scan_begonya:
                    try:
                        from .data.mt5_data import MT5DataClient
                        with MT5DataClient() as mt5_client:
                            # Scan Whitelisted MT5 symbols (e.g. XAUUSD)
                            for sym in mt5_watch_symbols():
                                try:
                                    scanner.scan_mt5_symbol(mt5_client, sym, macro_required=False)
                                except Exception:
                                    continue
                    except Exception as exc:
                        print(f"[{now_str}] MT5 Tarama Hatası: {exc}", flush=True)

                # 2. Crypto scan
                if scan_crypto:
                    try:
                        from .data.binance_data import BinanceDataClient, filter_closed_bars
                        with BinanceDataClient(futures_only=True) as bnc_client:
                            # First get BTC reference frame for leadership
                            btc_h1 = bnc_client.rates("BTCUSDT", "H1", count=150)
                            btc_h1 = filter_closed_bars(btc_h1, "H1")
                            for sym in crypto_watch_symbols():
                                btc_ref = None if sym.upper() == "BTCUSDT" else btc_h1
                                scanner.scan_crypto_symbol(bnc_client, sym, btc_frame=btc_ref)
                    except Exception as exc:
                        print(f"[{now_str}] Binance Tarama Hatası: {exc}", flush=True)

                if not watch:
                    print(f"[{now_str}] Tek geçişli tarama tamamlandı.")
                    break

                try:
                    scanner.benchmark_recorder.sync()
                except Exception:
                    pass

            except Exception as loop_err:
                print(f"[{now_str}] Sentinel döngü koruması (devam ediliyor): {loop_err}", flush=True)
                time.sleep(2)

            time.sleep(max(1, interval_sec))

    except KeyboardInterrupt:
        print("\n[Sentinel] Canlı nöbetçi modu kullanıcı tarafından sonlandırıldı.")
        return 0

    return 0
