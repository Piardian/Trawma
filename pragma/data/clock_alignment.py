"""Explicit correction for the empirically audited non-UTC broker feed.

The normal API contract is UTC. FivePercentOnline-Real reported epochs were
10800 seconds ahead on Oct22/23, confirmed independently over the month by BTC
returns. A fresh heartbeat must confirm this mapping on EVERY retrieval.
Unexpected clock/DST changes fail closed instead of silently changing offsets.
"""
import pandas as pd

AUDITED_OFFSETS = {'FivePercentOnline-Real': (7200, 10800)}


def observed_offset_seconds(mt5, *, now=None):
    account = mt5.account_info() if hasattr(mt5, 'account_info') else None
    server = getattr(account, 'server', '')
    allowed = AUDITED_OFFSETS.get(server)
    if not allowed:
        return 0
    if isinstance(allowed, int):
        allowed = (allowed,)
    # A continuously traded heartbeat avoids inferring an offset from stale FX
    # quotes at a weekend. No symbol selection or account mutation is performed.
    tick = mt5.symbol_info_tick('BTCUSD')
    clock = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz='UTC')
    if clock.tzinfo is None:
        raise ValueError('UTC-aware clock required')
    if tick is None:
        raise ValueError('Audited broker clock: tick is None; data blocked')
    diff = float(tick.time) - clock.timestamp()
    matched_offset = None
    for candidate in allowed:
        if abs(diff - candidate) <= 60:
            matched_offset = candidate
            break
    if matched_offset is None:
        raise ValueError(f'Audited broker clock diff ({diff:.1f}s) not in allowed {allowed}; data blocked')
    return matched_offset


def normalize_reported_frame(frame, offset_seconds, *, server=''):
    if frame.attrs.get('broker_clock_normalized'):
        raise ValueError('Broker timestamps already normalized')
    out=frame.copy()
    ix=pd.DatetimeIndex(out.index)
    if ix.tz is None:
        raise ValueError('Raw reported epochs must be explicitly UTC-labelled')
    out.index=ix-pd.Timedelta(seconds=offset_seconds)
    out.attrs.update(broker_clock_normalized=True,reported_epoch_offset_seconds=offset_seconds,broker_server=server)
    return out
