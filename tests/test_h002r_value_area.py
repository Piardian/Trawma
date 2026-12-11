from decimal import Decimal

import pytest

from scripts.h002r_value_area import build_value_area


def test_poc_tie_breaks_to_lower_price():
    result = build_value_area([("100", "5"), ("101", "5"), ("102", "1")])
    assert result["poc"] == Decimal("100")


def test_expansion_tie_adds_lower_price_first():
    result = build_value_area([("100", "3"), ("101", "4"), ("102", "3")], "0.65")
    assert result["included_price_levels"] == [Decimal("100"), Decimal("101")]
    assert result["val"] == Decimal("100")
    assert result["vah"] == Decimal("101")


def test_numeric_equivalent_decimal_prices_are_combined():
    result = build_value_area([("100.0", "2"), ("100.00", "3"), ("101", "1")])
    assert result["observed_price_level_count"] == 2
    assert result["poc"] == Decimal("100.0")
    assert result["total_quantity"] == Decimal("6")


def test_expands_over_observed_levels_even_with_price_gap():
    result = build_value_area([("100", "1"), ("100.5", "5"), ("105", "1")], "0.9")
    assert result["val"] == Decimal("100")
    assert result["vah"] == Decimal("105")


@pytest.mark.parametrize("fraction", ["0", "-0.1", "1.1"])
def test_rejects_invalid_fraction(fraction):
    with pytest.raises(ValueError):
        build_value_area([("100", "1")], fraction)


@pytest.mark.parametrize("row", [("0", "1"), ("-1", "1"), ("100", "0"), ("100", "-1")])
def test_rejects_nonpositive_price_or_quantity(row):
    with pytest.raises(ValueError):
        build_value_area([row])
