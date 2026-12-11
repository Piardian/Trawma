"""Exact-observed-price Value Area utilities for H-002R v2.

Input rows are (price, base_quantity) pairs from one completed UTC session.
Each numerically distinct Decimal price is one ordered ladder level.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Iterable


def build_value_area(
    rows: Iterable[tuple[str | Decimal, str | Decimal]],
    fraction: str | Decimal = "0.70",
) -> dict:
    """Return POC and contiguous Value Area over exact observed price levels.

    Numeric-equivalent Decimal prices are combined. POC ties choose lower
    price. Expansion compares the next observed level on each side; if both
    sides exist and quantities tie, the lower-price side is added first.
    """
    target_fraction = Decimal(str(fraction))
    if not (Decimal("0") < target_fraction <= Decimal("1")):
        raise ValueError("fraction must be in (0, 1]")

    volume_at_price: dict[Decimal, Decimal] = {}
    for price_raw, quantity_raw in rows:
        price = Decimal(str(price_raw))
        quantity = Decimal(str(quantity_raw))
        if not price.is_finite() or price <= 0:
            raise ValueError(f"invalid price: {price_raw}")
        if not quantity.is_finite() or quantity <= 0:
            raise ValueError(f"invalid base quantity: {quantity_raw}")
        volume_at_price[price] = volume_at_price.get(price, Decimal(0)) + quantity

    if not volume_at_price:
        raise ValueError("profile must contain at least one price level")

    levels = sorted(volume_at_price.items(), key=lambda item: item[0])
    quantities = [quantity for _, quantity in levels]
    total = sum(quantities, Decimal(0))
    poc_index = max(range(len(levels)), key=lambda i: quantities[i])
    included = {poc_index}
    accumulated = quantities[poc_index]
    left, right = poc_index - 1, poc_index + 1
    target = total * target_fraction

    while accumulated < target and (left >= 0 or right < len(levels)):
        if left < 0:
            chosen, right = right, right + 1
        elif right >= len(levels):
            chosen, left = left, left - 1
        elif quantities[left] >= quantities[right]:
            chosen, left = left, left - 1
        else:
            chosen, right = right, right + 1
        included.add(chosen)
        accumulated += quantities[chosen]

    included_prices = [levels[i][0] for i in sorted(included)]
    return {
        "poc": levels[poc_index][0],
        "val": included_prices[0],
        "vah": included_prices[-1],
        "total_quantity": total,
        "included_quantity": accumulated,
        "target_fraction": target_fraction,
        "included_price_levels": included_prices,
        "observed_price_level_count": len(levels),
    }
