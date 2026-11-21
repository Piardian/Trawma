from types import SimpleNamespace as NS
import pytest
from pragma import symbol_entry_guard as guard
from pragma.mt5_demo_trial import DemoTrial, OrderRejected
from tests.test_mt5_demo_trial import FakeMT5, config


@pytest.mark.parametrize('kind', ['positions', 'orders'])
@pytest.mark.parametrize('side', [0, 1])
def test_any_owner_any_direction_blocks(kind, side, tmp_path, monkeypatch):
    monkeypatch.setattr(guard, 'ROOT', tmp_path)
    item=NS(symbol='SOLUSD', ticket=77, magic=0, type=side)
    mt5=NS(positions_get=lambda: [item] if kind=='positions' else [],
           orders_get=lambda: [item] if kind=='orders' else [])
    with pytest.raises(RuntimeError, match='Symbol busy'):
        guard.assert_symbol_free(mt5,123,'SOLUSDT')
    guard.assert_symbol_free(mt5,123,'XRPUSD')


@pytest.mark.parametrize('kind', ['positions', 'orders'])
def test_broker_read_failure_blocks(kind, tmp_path, monkeypatch):
    monkeypatch.setattr(guard,'ROOT',tmp_path)
    mt5=NS(positions_get=lambda: None if kind=='positions' else [],
           orders_get=lambda: None if kind=='orders' else [])
    with pytest.raises(RuntimeError,match='Cannot verify'):
        guard.assert_symbol_free(mt5,123,'SOLUSD')


def test_pause_blocks_entries(tmp_path,monkeypatch):
    monkeypatch.setattr(guard,'ROOT',tmp_path)
    guard.pause_path(123).parent.mkdir()
    guard.pause_path(123).touch()
    with pytest.raises(RuntimeError,match='paused'):
        guard.assert_symbol_free(NS(),123,'SOLUSD')


def test_final_recheck_catches_position_appearing_during_order_check(tmp_path,monkeypatch):
    monkeypatch.setattr(guard,'ROOT',tmp_path)
    mt5=FakeMT5(); positions=[]
    mt5.positions_get=lambda: positions
    mt5.orders_get=lambda: []
    def check(request):
        positions.append(NS(symbol='SOLUSD',ticket=8))
        return NS(retcode=0)
    mt5.order_check=check
    trial=DemoTrial(mt5,config(),tmp_path)
    trial._entry_lock_held=True
    with pytest.raises(OrderRejected,match='Symbol busy'):
        trial.send(dict(action=1,symbol='SOLUSD'))
    assert not mt5.sends


def test_position_exit_is_allowed_even_when_entries_paused(tmp_path,monkeypatch):
    monkeypatch.setattr(guard,'ROOT',tmp_path)
    guard.pause_path(123).parent.mkdir()
    guard.pause_path(123).touch()
    mt5=FakeMT5()
    DemoTrial(mt5,config(),tmp_path).send(dict(action=1,position=77,symbol='SOLUSD',type=0))
    assert len(mt5.sends)==1


def test_unlocked_entry_send_blocked(tmp_path):
    mt5=FakeMT5()
    with pytest.raises(OrderRejected,match='shared account lock'):
        DemoTrial(mt5,config(),tmp_path).send(dict(action=1,symbol='SOLUSD'))
    assert not mt5.sends


def test_account_lock_blocks_second_writer_and_releases():
    with guard.account_entry_lock(999001):
        with pytest.raises(RuntimeError,match='account lock'):
            with guard.account_entry_lock(999001):
                pass
    with guard.account_entry_lock(999001):
        pass

