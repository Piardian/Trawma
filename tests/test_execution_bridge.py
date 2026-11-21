from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import pytest
import pandas as pd

from pragma.execution_bridge import (
    calculate_mt5_lot_size,
    PaperOrderTracker,
    ExecutionBridge,
)
from pragma.execution_notifier import OrderFlowSignal


@dataclass
class DummySymbolInfo:
    trade_tick_size: float = 0.01
    trade_tick_value: float = 1.0  # $1 per 0.01 move for 1 lot
    volume_min: float = 0.01
    volume_step: float = 0.01
    volume_max: float = 50.0
    point: float = 0.01


def test_calculate_mt5_lot_size():
    info = DummySymbolInfo()
    balance = 10000.0  # $10,000 balance
    risk_pct = 0.5     # $50 risk (0.5%)
    entry = 2700.0
    sl = 2695.0        # $5 distance = 500 ticks of 0.01 -> $500 loss per 1 lot

    lot = calculate_mt5_lot_size(balance, entry, sl, info, risk_pct=risk_pct)
    # Expected lot = $50 / $500 = 0.10 lot
    assert lot == 0.10


def test_calculate_mt5_lot_size_clamps_to_min_and_max():
    info = DummySymbolInfo(volume_min=0.05, volume_max=10.0)
    # Extremely small risk that would be 0.001 lot -> clamped to 0.05
    lot_min = calculate_mt5_lot_size(100.0, 2700.0, 2690.0, info, risk_pct=0.1)
    assert lot_min == 0.05

    # Extremely huge risk -> clamped to 10.0
    lot_max = calculate_mt5_lot_size(1000000.0, 2700.0, 2699.9, info, risk_pct=5.0)
    assert lot_max == 10.0


def test_execution_bridge_requires_confirm_live(tmp_path):
    with pytest.raises(PermissionError, match="--confirm-live"):
        ExecutionBridge(mode="mt5_live", confirm_live=False)
    with pytest.raises(PermissionError, match="kalici olarak kapatilmistir"):
        ExecutionBridge(mode="mt5_live", confirm_live=True)

    from pragma.execution_bridge import MT5OrderExecutor
    from unittest.mock import MagicMock

    mock_mt5 = MagicMock()
    with pytest.raises(PermissionError, match="kalici olarak kapatilmistir"):
        MT5OrderExecutor(mt5_module=mock_mt5)
    mock_mt5.initialize.assert_not_called()
    mock_mt5.order_send.assert_not_called()

    bypass = MT5OrderExecutor.__new__(MT5OrderExecutor)
    bypass.mt5 = mock_mt5
    bypass.magic = 202604
    bypass.risk_pct = 0.5
    dummy_sig = OrderFlowSignal(
        symbol="SOLUSDT", timeframe="H1", side="SHORT",
        entry_price=74.0, stop_loss=76.0, tp1=71.0, tp2=69.0,
        risk=2.0, bar_time="2026-11-14 14:00:00", poi_info={}, delta_metrics={},
    )
    for call in (
        lambda: bypass._ensure_connected(),
        lambda: bypass.place_order(dummy_sig),
        lambda: bypass._place_order_locked(dummy_sig),
        lambda: bypass.close_open_positions_on_friday(),
    ):
        with pytest.raises(PermissionError):
            call()
    mock_mt5.initialize.assert_not_called()
    mock_mt5.order_send.assert_not_called()

    bridge_notify = ExecutionBridge(mode="notify_only")
    assert bridge_notify.mode == "notify_only"
    bridge_paper = ExecutionBridge(mode="paper", paper_path=tmp_path / "paper_positions.json")
    assert bridge_paper.mode == "paper"
    assert bridge_paper.mt5_executor is None


def test_run_pipeline_cli_defaults_to_paper_and_blocks_mt5_live(monkeypatch):
    import sys
    import run_pipeline

    captured = {}

    def fake_sentinel(**kwargs):
        captured.update(kwargs)
        return 0

    monkeypatch.setattr(run_pipeline, "run_sentinel_pipeline", fake_sentinel)
    assert run_pipeline.main(["--scan-all"]) == 0
    assert captured["execute_mode"] == "paper"

    monkeypatch.setattr(sys, "argv", ["run_pipeline.py", "--scan-all", "--execute-mode", "mt5_live", "--confirm-live"])
    with pytest.raises(SystemExit):
        run_pipeline.main()


def test_paper_order_tracker_lifecycle(tmp_path):
    paper_file = tmp_path / "paper_positions.json"
    tracker = PaperOrderTracker(storage_path=paper_file)

    sig = OrderFlowSignal(
        symbol="XAUUSD",
        timeframe="M5",
        side="LONG",
        entry_price=2700.0,
        stop_loss=2695.0,
        tp1=2705.0,
        tp2=2710.0,
        risk=5.0,
        bar_time="2026-01-05 10:00:00",
        poi_info={},
        delta_metrics={},
    )

    pos = tracker.open_position(sig, lot=0.1)
    assert pos["status"] == "OPEN"
    assert pos["bars_held"] == 0

    # Bar 1: Price touches TP1 (2705.0) -> partial take profit & breakeven
    bar_tp1 = {"symbol": "XAUUSD", "low": 2698.0, "high": 2706.0, "close": 2704.0}
    t1 = pd.Timestamp("2026-01-05 10:05:00", tz="UTC")
    tracker.update(bar_tp1, t1)

    updated_pos = tracker.open_positions[0]
    assert updated_pos["tp1_taken"] is True
    assert updated_pos["stop_loss"] == 2700.0  # Moved to breakeven!
    assert updated_pos["qty_remaining"] == 0.5
    assert updated_pos["realized_r"] == 0.5

    # Bar 2: Price reaches TP2 (2710.0) -> 25% take profit & activate trailing runner
    bar_tp2 = {"symbol": "XAUUSD", "low": 2704.0, "high": 2711.0, "close": 2710.5}
    t2 = pd.Timestamp("2026-01-05 10:10:00", tz="UTC")
    tracker.update(bar_tp2, t2)

    updated_pos2 = tracker.open_positions[0]
    assert updated_pos2["tp2_taken"] is True
    assert updated_pos2["trailing_stop_active"] is True
    assert updated_pos2["qty_remaining"] == 0.25
    assert updated_pos2["realized_r"] == 1.0  # 0.5 * 1.0R (TP1) + 0.25 * 2.0R (TP2) = 1.0R

    # Bar 3: Price moves higher to 2715.0 -> Trailing stop moves up (2715 - 5 = 2710.0)
    bar_run = {"symbol": "XAUUSD", "low": 2709.0, "high": 2715.0, "close": 2714.0}
    t3 = pd.Timestamp("2026-01-05 10:15:00", tz="UTC")
    tracker.update(bar_run, t3)
    assert tracker.open_positions[0]["stop_loss"] == 2710.0

    # Bar 4: Price dips and hits trailing stop at 2710.0 -> full exit of the 25% runner
    bar_exit = {"symbol": "XAUUSD", "low": 2708.0, "high": 2712.0, "close": 2709.0}
    t4 = pd.Timestamp("2026-01-05 10:20:00", tz="UTC")
    tracker.update(bar_exit, t4)

    assert len(tracker.open_positions) == 0
    closed_pos = tracker._positions[0]
    assert closed_pos["status"] == "CLOSED"
    assert closed_pos["exit_reason"] == "TRAILING_STOP"
    # Total: TP1 (0.5*1R) + TP2 (0.25*2R) + Runner exit at 2710 (0.25*2R) = 0.5 + 0.5 + 0.5 = 1.5R
    assert closed_pos["realized_r"] == 1.5


def test_paper_order_tracker_time_stop_after_16_bars(tmp_path):
    paper_file = tmp_path / "paper_positions.json"
    tracker = PaperOrderTracker(storage_path=paper_file)

    sig = OrderFlowSignal(
        symbol="XAUUSD",
        timeframe="M5",
        side="LONG",
        entry_price=2700.0,
        stop_loss=2695.0,
        tp1=2705.0,
        tp2=2710.0,
        risk=5.0,
        bar_time="2026-01-05 10:00:00",
        poi_info={},
        delta_metrics={},
    )
    tracker.open_position(sig, lot=0.1)

    # Simulate 16 sideways bars without hitting SL or TP1
    stale_bar = {"symbol": "XAUUSD", "low": 2698.0, "high": 2702.0, "close": 2701.0}
    times = pd.date_range("2026-01-05 10:05:00", periods=16, freq="5min", tz="UTC")
    for t in times:
        tracker.update(stale_bar, t)

    assert len(tracker.open_positions) == 0
    closed = tracker._positions[0]
    assert closed["status"] == "CLOSED"
    assert closed["exit_reason"] == "TIME_STOP"


def test_paper_order_tracker_monthly_stats_and_scoreboard(tmp_path):
    paper_file = tmp_path / "paper_positions.json"
    tracker = PaperOrderTracker(storage_path=paper_file)

    # 1. Add a winning trade (TP2 -> +1.5R)
    tracker._positions.append({
        "id": "p1",
        "symbol": "SOLUSDT",
        "status": "CLOSED",
        "tp1_taken": True,
        "exit_reason": "TP2",
        "entry_time": "2026-10-01 10:00:00",
        "exit_time": "2026-10-01 11:00:00",
        "realized_r": 1.5,
    })

    # 2. Add a loss (SL -> -1.0R)
    tracker._positions.append({
        "id": "p2",
        "symbol": "XAUUSD",
        "status": "CLOSED",
        "tp1_taken": False,
        "exit_reason": "SL",
        "entry_time": "2026-10-02 14:00:00",
        "exit_time": "2026-10-02 14:15:00",
        "realized_r": -1.0,
    })

    # 3. Add a breakeven trade (TP1 + BE SL -> +0.5R)
    tracker._positions.append({
        "id": "p3",
        "symbol": "SOLUSDT",
        "status": "CLOSED",
        "tp1_taken": True,
        "exit_reason": "SL",
        "entry_time": "2026-10-03 09:00:00",
        "exit_time": "2026-10-03 10:30:00",
        "realized_r": 0.5,
    })

    # 4. Add a time-stop trade (TIME_STOP -> -0.1R)
    tracker._positions.append({
        "id": "p4",
        "symbol": "XAUUSD",
        "status": "CLOSED",
        "tp1_taken": False,
        "exit_reason": "TIME_STOP",
        "entry_time": "2026-10-04 12:00:00",
        "exit_time": "2026-10-04 13:20:00",
        "realized_r": -0.1,
    })

    stats = tracker.get_monthly_stats(target_month="2026-10")
    assert stats["total_closed"] == 4
    assert stats["tp_count"] == 1  # p1 only (mutually exclusive from BE)
    assert stats["sl_count"] == 1  # p2
    assert stats["be_count"] == 1  # p3
    assert stats["time_stop_count"] == 1  # p4
    assert stats["tp_count"] + stats["be_count"] + stats["sl_count"] + stats["time_stop_count"] == stats["total_closed"]
    assert pytest.approx(stats["net_r"], 0.01) == 0.90  # 1.5 - 1.0 + 0.5 - 0.1 = 0.90R
    assert stats["win_rate"] == 50.0  # 2 wins out of 4

    scoreboard = tracker.format_scoreboard_html(target_month="2026-10")
    assert "AYLIK PERFORMANS SAYACI" in scoreboard
    assert "+0.90R" in scoreboard
    assert "TP (Kâr Al)   :</b> 1" in scoreboard
    assert "BE (Başabaş)  :</b> 1" in scoreboard
    assert "SL (Zarar Durdur):</b> 1" in scoreboard


def test_execution_bridge_blocks_stacked_open_position(tmp_path):
    from unittest.mock import patch

    bridge = ExecutionBridge(mode="paper", paper_path=tmp_path / "paper_positions.json")
    sig1 = OrderFlowSignal(
        symbol="SOLUSDT",
        timeframe="H1",
        side="SHORT",
        entry_price=100.0,
        stop_loss=102.0,
        tp1=97.4,
        tp2=95.0,
        risk=2.0,
        bar_time="2026-11-10 14:00:00+00:00",
        poi_info={},
        delta_metrics={},
        engine="CVD_MOMENTUM",
    )
    sig2 = OrderFlowSignal(
        symbol="SOLUSDT",
        timeframe="H1",
        side="SHORT",
        entry_price=99.5,
        stop_loss=101.5,
        tp1=96.9,
        tp2=94.5,
        risk=2.0,
        bar_time="2026-11-10 15:00:00+00:00",
        poi_info={},
        delta_metrics={},
        engine="CVD_MOMENTUM",
    )
    with patch("pragma.execution_notifier.ExecutionNotifier.notify", return_value=True) as mock_notify:
        res1 = bridge.execute_signal(sig1)
        res2 = bridge.execute_signal(sig2)
        assert res1["status"] == "PAPER_OPENED"
        assert res2["status"] == "SKIPPED_OPEN_POSITION"
        assert mock_notify.call_count == 1
        assert len(bridge.paper_tracker.open_positions) == 1


def test_paper_order_tracker_update_from_bars_causal_and_costs(tmp_path):
    paper_file = tmp_path / "paper_positions.json"
    tracker = PaperOrderTracker(storage_path=paper_file, fee_bps_per_side=4.0, risk_usd_per_r=50.0)

    # CVD_MOMENTUM LONG: entry 100, risk 2, TP1 = 102.6 (1.3R), TP2 = 105.0 (2.5R)
    sig = OrderFlowSignal(
        symbol="ETHUSDT",
        timeframe="H1",
        side="LONG",
        entry_price=100.0,
        stop_loss=98.0,
        tp1=102.6,
        tp2=105.0,
        risk=2.0,
        bar_time="2026-11-12 10:00:00+00:00",
        poi_info={},
        delta_metrics={},
        engine="CVD_MOMENTUM",
    )
    pos = tracker.open_position(sig)
    assert pos["entry_time"] == "2026-11-12T11:00:00+00:00"

    # Bars include pre-entry signal bar (10:00 - must be ignored),
    # Bar 1 (11:00) spans both TP1 and TP2 -> must stop at TP1 and NOT jump to TP2 on same bar,
    # Bar 2 (12:00) dips to 99.9 (< entry BE 100.0!) -> must close at BE (not recover to TP2 on bar 3!)
    idx = pd.to_datetime([
        "2026-11-12 10:00:00+00:00",
        "2026-11-12 11:00:00+00:00",
        "2026-11-12 12:00:00+00:00",
        "2026-11-12 13:00:00+00:00",
    ])
    bars = pd.DataFrame({
        "open": [100.0, 100.0, 102.5, 101.0],
        "high": [106.0, 105.5, 104.0, 106.0],
        "low": [97.0, 99.0, 99.9, 101.0],
        "close": [100.0, 102.7, 100.5, 105.5],
    }, index=idx)

    events = tracker.update_from_bars("ETHUSDT", bars)
    assert len(events) == 2  # event 1: TP1 taken on bar 1, event 2: BE close on bar 2
    closed = tracker.positions[0]
    assert closed["status"] == "CLOSED"
    assert closed["exit_reason"] == "BE"
    assert closed["tp1_taken"] is True
    assert closed["bars_held"] == 2  # 11:00 and 12:00 only (10:00 ignored, 13:00 after close)
    assert closed["exit_time"] == "2026-11-12T12:00:00+00:00"
    assert pytest.approx(closed["gross_r"], abs=1e-4) == 0.65  # 0.5 * 1.3R + 0.5 * 0R
    assert closed["cost_r"] > 0.0
    assert closed["net_r"] == round(closed["gross_r"] - closed["cost_r"], 4)
    assert closed["net_pnl_usd"] == round(closed["net_r"] * 50.0, 2)


