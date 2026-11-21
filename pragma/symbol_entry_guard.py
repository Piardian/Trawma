"""Cooperative account lock and fail-closed symbol entry checks."""
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pause_path(login):
    return ROOT / "artifacts" / f"entries_paused_{login}.json"


def symbol_key(symbol):
    # Explicit quote aliases only; do not strip arbitrary broker suffixes.
    name = symbol.upper()
    for quote in ("USDT", "USD"):
        if name.endswith(quote):
            name = name[:-len(quote)]
            break
    if name == "DOG":
        return "DOGE"
    return name


def assert_symbol_free(mt5, login, symbol):
    if pause_path(login).exists():
        raise RuntimeError("New entries paused by account control")
    positions = mt5.positions_get()
    orders = mt5.orders_get()
    if positions is None or orders is None:
        raise RuntimeError("Cannot verify account positions/pending orders; entry blocked")
    for item in (*positions, *orders):
        if symbol_key(item.symbol) == symbol_key(symbol):
            raise RuntimeError(f"Symbol busy: {item.symbol}, ticket={item.ticket}; one position/order per symbol")


@contextmanager
def account_entry_lock(login):
    import msvcrt
    path = ROOT / "artifacts" / f"demo_risk_{login}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        try:
            lock.seek(0)
            if not lock.read(1):
                lock.write(b"0"); lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Another entry owns the account lock") from exc
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
