from types import SimpleNamespace as NS
import pandas as pd
import pytest
from scripts.minute_replay_validation import step,needs_minutes


def position():
    return NS(side='LONG',entry=100.,risk=1.,stop=99.,tp1=101.3,tp2=102.5,qty_remaining=1.,tp1_taken=False,realized_r=0.,audit_fee_r=0.,audit_tp1_time=None)


def test_early_low_before_tp1_does_not_create_later_breakeven():
    p=position()
    assert needs_minutes(p,NS(low=99.8,high=103.))
    first=step(p,NS(open=100.,low=99.8,high=100.5),pd.Timestamp('2021-01-01T08:00Z'),.0004,1)
    assert not first.closed
    second=step(p,NS(open=100.5,low=100.4,high=103.),pd.Timestamp('2021-01-01T08:01Z'),.0004,1)
    assert second.closed and second.reason=='TP2'
    assert p.realized_r+p.audit_fee_r==pytest.approx(1.9)


def test_real_same_minute_collision_stays_conservative():
    p=position()
    result=step(p,NS(open=100.,low=99.8,high=103.),pd.Timestamp('2021-01-01T08:00Z'),.0004,1)
    assert result.reason=='TP1_BE_COLLISION_M1'
    assert p.realized_r+p.audit_fee_r==pytest.approx(.65)


def test_adverse_gap_does_not_fill_at_unavailable_stop():
    p=position()
    result=step(p,NS(open=98.,low=97.8,high=98.2),pd.Timestamp('2021-01-01T08:00Z'),.0004,1)
    assert result.reason=='SL'
    assert p.realized_r+p.audit_fee_r==pytest.approx(-2.)
