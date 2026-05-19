"""
test_validators.py - Unit tests for the validators module.

Tests all validation functions with valid inputs, edge cases,
and invalid inputs to ensure clear error messages are raised.

Run with:
  python -m pytest tests/ -v
"""

import pytest
import sys
import os

# Ensure the project root is on the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
    validate_all,
    ValidationError,
)


# ── validate_symbol ────────────────────────────────────────────────────────────
class TestValidateSymbol:
    def test_valid_symbol_uppercase(self):
        assert validate_symbol("BTCUSDT") == "BTCUSDT"

    def test_valid_symbol_lowercase(self):
        """Should normalize to uppercase."""
        assert validate_symbol("btcusdt") == "BTCUSDT"

    def test_valid_symbol_mixed_case(self):
        assert validate_symbol("ethUsdt") == "ETHUSDT"

    def test_invalid_symbol_raises(self):
        with pytest.raises(ValidationError, match="Invalid symbol"):
            validate_symbol("FAKECOIN")

    def test_empty_symbol_raises(self):
        with pytest.raises(ValidationError):
            validate_symbol("")

    def test_symbol_with_whitespace(self):
        """Leading/trailing whitespace should be stripped."""
        assert validate_symbol("  BTCUSDT  ") == "BTCUSDT"


# ── validate_side ─────────────────────────────────────────────────────────────
class TestValidateSide:
    def test_buy(self):
        assert validate_side("BUY") == "BUY"

    def test_sell(self):
        assert validate_side("SELL") == "SELL"

    def test_lowercase_buy(self):
        assert validate_side("buy") == "BUY"

    def test_invalid_side_raises(self):
        with pytest.raises(ValidationError, match="Invalid side"):
            validate_side("LONG")

    def test_empty_side_raises(self):
        with pytest.raises(ValidationError):
            validate_side("")


# ── validate_order_type ───────────────────────────────────────────────────────
class TestValidateOrderType:
    def test_market(self):
        assert validate_order_type("MARKET") == "MARKET"

    def test_limit(self):
        assert validate_order_type("LIMIT") == "LIMIT"

    def test_stop_market(self):
        assert validate_order_type("STOP_MARKET") == "STOP_MARKET"

    def test_stop_limit(self):
        assert validate_order_type("STOP_LIMIT") == "STOP_LIMIT"

    def test_lowercase_market(self):
        assert validate_order_type("market") == "MARKET"

    def test_invalid_type_raises(self):
        with pytest.raises(ValidationError, match="Invalid order type"):
            validate_order_type("TWAP")


# ── validate_quantity ─────────────────────────────────────────────────────────
class TestValidateQuantity:
    def test_valid_quantity(self):
        assert validate_quantity(0.01) == 0.01

    def test_integer_quantity_converted_to_float(self):
        assert isinstance(validate_quantity(1), float)

    def test_zero_quantity_raises(self):
        with pytest.raises(ValidationError, match="positive"):
            validate_quantity(0)

    def test_negative_quantity_raises(self):
        with pytest.raises(ValidationError, match="positive"):
            validate_quantity(-0.5)

    def test_below_minimum_raises(self):
        with pytest.raises(ValidationError, match="minimum"):
            validate_quantity(0.00001, "BTCUSDT")

    def test_string_type_raises(self):
        with pytest.raises(ValidationError):
            validate_quantity("abc")  # type: ignore


# ── validate_price ────────────────────────────────────────────────────────────
class TestValidatePrice:
    def test_limit_order_requires_price(self):
        with pytest.raises(ValidationError, match="required"):
            validate_price(None, "LIMIT")

    def test_limit_order_with_valid_price(self):
        assert validate_price(50000.0, "LIMIT") == 50000.0

    def test_market_order_price_is_none(self):
        """MARKET orders should return None even if price is None."""
        assert validate_price(None, "MARKET") is None

    def test_market_order_ignores_price(self):
        """MARKET orders accept a price param (will warn but not fail)."""
        result = validate_price(50000.0, "MARKET")
        assert result == 50000.0

    def test_negative_price_raises(self):
        with pytest.raises(ValidationError, match="positive"):
            validate_price(-100.0, "LIMIT")

    def test_zero_price_raises(self):
        with pytest.raises(ValidationError, match="positive"):
            validate_price(0, "LIMIT")

    def test_stop_limit_requires_price(self):
        with pytest.raises(ValidationError, match="required"):
            validate_price(None, "STOP_LIMIT")


# ── validate_stop_price ───────────────────────────────────────────────────────
class TestValidateStopPrice:
    def test_stop_market_requires_stop_price(self):
        with pytest.raises(ValidationError, match="required"):
            validate_stop_price(None, "STOP_MARKET")

    def test_stop_limit_requires_stop_price(self):
        with pytest.raises(ValidationError, match="required"):
            validate_stop_price(None, "STOP_LIMIT")

    def test_valid_stop_price(self):
        assert validate_stop_price(60000.0, "STOP_MARKET") == 60000.0

    def test_negative_stop_price_raises(self):
        with pytest.raises(ValidationError, match="positive"):
            validate_stop_price(-1.0, "STOP_MARKET")

    def test_limit_order_no_stop_price_needed(self):
        assert validate_stop_price(None, "LIMIT") is None

    def test_market_order_no_stop_price_needed(self):
        assert validate_stop_price(None, "MARKET") is None


# ── validate_all ──────────────────────────────────────────────────────────────
class TestValidateAll:
    def test_valid_market_order(self):
        result = validate_all(
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=0.01,
        )
        assert result["symbol"] == "BTCUSDT"
        assert result["side"] == "BUY"
        assert result["order_type"] == "MARKET"
        assert result["quantity"] == 0.01
        assert result["price"] is None

    def test_valid_limit_order(self):
        result = validate_all(
            symbol="ETHUSDT",
            side="SELL",
            order_type="LIMIT",
            quantity=0.1,
            price=3000.0,
        )
        assert result["price"] == 3000.0

    def test_valid_stop_market_order(self):
        result = validate_all(
            symbol="BTCUSDT",
            side="BUY",
            order_type="STOP_MARKET",
            quantity=0.01,
            stop_price=60000.0,
        )
        assert result["stop_price"] == 60000.0

    def test_valid_stop_limit_order(self):
        result = validate_all(
            symbol="BTCUSDT",
            side="SELL",
            order_type="STOP_LIMIT",
            quantity=0.01,
            price=59800.0,
            stop_price=60000.0,
        )
        assert result["price"] == 59800.0
        assert result["stop_price"] == 60000.0

    def test_limit_order_missing_price_raises(self):
        with pytest.raises(ValidationError):
            validate_all(
                symbol="BTCUSDT",
                side="BUY",
                order_type="LIMIT",
                quantity=0.01,
            )

    def test_stop_order_missing_stop_price_raises(self):
        with pytest.raises(ValidationError):
            validate_all(
                symbol="BTCUSDT",
                side="BUY",
                order_type="STOP_MARKET",
                quantity=0.01,
            )

    def test_invalid_symbol_raises(self):
        with pytest.raises(ValidationError, match="Invalid symbol"):
            validate_all(
                symbol="MOONTOKEN",
                side="BUY",
                order_type="MARKET",
                quantity=0.01,
            )
