from types import SimpleNamespace
from pragma import live_scanner as module
from pragma.data import mt5_data


def test_real_watch_dispatches_configured_nas100_without_sending_orders(monkeypatch):
    called=[]
    class Client:
        def __enter__(self):return self
        def __exit__(self,*args):pass
    class Scanner:
        def __init__(self,**kwargs):pass
        def scan_mt5_symbol(self,client,symbol,macro_required):
            called.append((symbol,macro_required))
    monkeypatch.setattr(module,'LiveSentinelScanner',Scanner)
    monkeypatch.setattr(module,'ExecutionBridge',lambda **kw:SimpleNamespace())
    monkeypatch.setattr(mt5_data,'MT5DataClient',Client)
    assert module.run_sentinel_pipeline(scan_begonya=True,watch=False)==0
    assert ('NAS100',True) in called and ('XAUUSD',True) in called
