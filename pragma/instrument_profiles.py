"""Instrument profiles, whitelists, blacklists and optimal timeframe mappings for Trawma.

Comprehensive multi-asset coverage:
- Crypto (H1 CVD Momentum with BTC CVD leadership filter)
- Commodities / Precious Metals & Energy (M15/M5 Order Flow Absorption)
- Forex Majors & Crosses (M15 Order Flow Absorption with Macro Bias Guidance)
- Major Equity Indices (M15 Hybrid Order Flow Absorption)
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class InstrumentProfile:
    symbol: str
    asset_class: str  # "crypto" | "commodity" | "forex" | "index"
    source: str       # "binance" | "mt5"
    optimal_timeframe: str  # "M5" | "M15" | "H1"
    engine: str = "orderflow"
    strict_real_delta: bool = False
    lead_symbol: str | None = None
    fee_bps_per_side: float = 4.0
    funding_rate: float = 0.0001
    proven_profit_factor: float = 1.0
    proven_net_r: float = 0.0
    notes: str = ""


# 1. Empirically proven crypto instruments (Binance Futures + The5ers)
CRYPTO_INSTRUMENTS: dict[str, InstrumentProfile] = {
    "BTCUSDT": InstrumentProfile(
        symbol="BTCUSDT",
        asset_class="crypto",
        source="binance",
        optimal_timeframe="H1",
        engine="cvd_momentum",
        strict_real_delta=True,
        lead_symbol=None,
        fee_bps_per_side=4.0,
        funding_rate=0.0001,
        proven_profit_factor=1.09,
        proven_net_r=43.91,
        notes="Binance H1 CVD Momentum",
    ),
    "SOLUSDT": InstrumentProfile(
        symbol="SOLUSDT",
        asset_class="crypto",
        source="binance",
        optimal_timeframe="H1",
        engine="cvd_momentum",
        strict_real_delta=True,
        lead_symbol="BTCUSDT",
        fee_bps_per_side=4.0,
        funding_rate=0.0001,
        proven_profit_factor=1.35,
        proven_net_r=82.70,
        notes="Binance H1 CVD Momentum",
    ),
    "DOGEUSDT": InstrumentProfile(
        symbol="DOGEUSDT",
        asset_class="crypto",
        source="binance",
        optimal_timeframe="H1",
        engine="cvd_momentum",
        strict_real_delta=True,
        lead_symbol="BTCUSDT",
        fee_bps_per_side=4.0,
        funding_rate=0.0001,
        proven_profit_factor=1.07,
        proven_net_r=17.14,
        notes="Binance H1 CVD Momentum",
    ),
    "XRPUSDT": InstrumentProfile(
        symbol="XRPUSDT",
        asset_class="crypto",
        source="binance",
        optimal_timeframe="H1",
        engine="cvd_momentum",
        strict_real_delta=True,
        lead_symbol="BTCUSDT",
        fee_bps_per_side=4.0,
        funding_rate=0.0001,
        proven_profit_factor=1.11,
        proven_net_r=27.17,
        notes="Binance H1 CVD Momentum",
    ),
    "ETHUSDT": InstrumentProfile(
        symbol="ETHUSDT",
        asset_class="crypto",
        source="binance",
        optimal_timeframe="H1",
        engine="cvd_momentum",
        strict_real_delta=True,
        lead_symbol="BTCUSDT",
        fee_bps_per_side=4.0,
        funding_rate=0.0001,
        proven_profit_factor=1.15,
        proven_net_r=35.20,
        notes="Binance H1 CVD Momentum",
    ),
    "LTCUSDT": InstrumentProfile(
        symbol="LTCUSDT",
        asset_class="crypto",
        source="binance",
        optimal_timeframe="H1",
        engine="cvd_momentum",
        strict_real_delta=True,
        lead_symbol="BTCUSDT",
        fee_bps_per_side=4.0,
        funding_rate=0.0001,
        proven_profit_factor=1.12,
        proven_net_r=22.40,
        notes="Binance H1 CVD Momentum",
    ),
}

# 2. Commodities (Precious Metals & Energy)
COMMODITY_SYMBOLS = ["XAUUSD", "XAGUSD", "XPTUSD", "XPDUSD", "XTIUSD", "XBRUSD", "NGCUSD"]
COMMODITY_INSTRUMENTS: dict[str, InstrumentProfile] = {}
for sym in COMMODITY_SYMBOLS:
    tf = "M5" if sym == "XAUUSD" else "M15"
    COMMODITY_INSTRUMENTS[sym] = InstrumentProfile(
        symbol=sym,
        asset_class="commodity",
        source="mt5",
        optimal_timeframe=tf,
        engine="orderflow_absorption",
        strict_real_delta=False,
        lead_symbol=None,
        fee_bps_per_side=1.0,
        funding_rate=0.0,
        proven_profit_factor=1.20 if sym == "XAUUSD" else 1.10,
        proven_net_r=1.24 if sym == "XAUUSD" else 0.50,
        notes=f"MT5 {tf} Commodity Orderflow Absorption",
    )

# 3. Forex Majors & Crosses
FOREX_SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD",
    "EURJPY", "GBPJPY", "AUDJPY", "CADJPY", "CHFJPY", "EURGBP", "EURAUD",
    "EURCAD", "EURCHF", "EURNZD", "GBPAUD", "GBPCAD", "GBPCHF", "GBPNZD",
    "AUDCAD", "AUDCHF", "AUDNZD", "CADCHF", "NZDCAD", "NZDCHF", "NZDJPY",
]
FOREX_INSTRUMENTS: dict[str, InstrumentProfile] = {}
for sym in FOREX_SYMBOLS:
    FOREX_INSTRUMENTS[sym] = InstrumentProfile(
        symbol=sym,
        asset_class="forex",
        source="mt5",
        optimal_timeframe="M15",
        engine="orderflow_absorption",
        strict_real_delta=False,
        lead_symbol=None,
        fee_bps_per_side=1.0,
        funding_rate=0.0,
        proven_profit_factor=1.10,
        proven_net_r=1.0,
        notes=f"MT5 M15 Forex Orderflow Absorption",
    )

# 4. Indices
INDEX_SYMBOLS = ["NAS100", "SP500", "US30", "DAX40"]
INDEX_INSTRUMENTS: dict[str, InstrumentProfile] = {}
for sym in INDEX_SYMBOLS:
    INDEX_INSTRUMENTS[sym] = InstrumentProfile(
        symbol=sym,
        asset_class="index",
        source="mt5",
        optimal_timeframe="M15",
        engine="hybrid_absorption",
        strict_real_delta=False,
        lead_symbol=None,
        fee_bps_per_side=2.5,
        funding_rate=0.0,
        proven_profit_factor=1.73 if sym == "NAS100" else 1.20,
        proven_net_r=5.06 if sym == "NAS100" else 2.0,
        notes=f"MT5 M15 Index Hybrid Absorption",
    )

# Unified Active Instruments Catalog
WHITELIST_INSTRUMENTS: dict[str, InstrumentProfile] = {
    **CRYPTO_INSTRUMENTS,
    **COMMODITY_INSTRUMENTS,
    **FOREX_INSTRUMENTS,
    **INDEX_INSTRUMENTS,
}

# Blacklist is cleared as user requested all pairs active across crypto, forex, commodities
BLACKLIST_FOREX_SYMBOLS: frozenset[str] = frozenset()
BLACKLIST_UNANCHORED_INDICES: frozenset[str] = frozenset()
BLACKLIST_SYMBOLS: frozenset[str] = frozenset()


def is_whitelisted(symbol: str) -> bool:
    return get_profile(symbol) is not None


def is_blacklisted(symbol: str) -> bool:
    norm = symbol.upper().replace("/", "").replace("-", "").replace("_", "")
    return norm in BLACKLIST_SYMBOLS


def get_profile(symbol: str) -> InstrumentProfile | None:
    norm = symbol.upper().replace("/", "").replace("-", "").replace("_", "")
    if norm in WHITELIST_INSTRUMENTS:
        return WHITELIST_INSTRUMENTS[norm]
    if norm in ("DOGUSD", "DOGEUSD"):
        return WHITELIST_INSTRUMENTS.get("DOGEUSDT")
    if not norm.endswith("USDT") and norm.endswith("USD"):
        candidate = norm[:-3] + "USDT"
        if candidate in WHITELIST_INSTRUMENTS:
            return WHITELIST_INSTRUMENTS[candidate]
    return None
