"""
test_orders.py - Unit tests for order placement using a mocked BinanceClient.

We mock the BinanceClient so NO real API calls are made.
This lets tests run offline and verifies that:
  - The correct parameters are passed to client.place_order()
  - Successful responses are formatted properly
  - API errors and network failures are handled gracefully
"""

import pytest
import sys
import os
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bot.orders import place_order, place_market_order, place_limit_order, place_stop_order
from bot.client import BinanceAPIError, NetworkError
from bot.validators import ValidationError


# ── Fixtures ──────────────────────────────────────────────────────────────────
@pytest.fixture
def mock_client():
    """Return a MagicMock that mimics BinanceClient."""
    client = MagicMock()
    client.place_order.return_value = {
        "orderId": 123456789,
        "symbol": "BTCUSDT",
        "status": "FILLED",
        "side": "BUY",
        "type": "MARKET",
        "origQty": "0.01",
        "executedQty": "0.01",
        "avgPrice": "65000.00",
        "timeInForce": "GTC",
    }
    return client


# ── Market Order Tests ────────────────────────────────────────────────────────
class TestPlaceMarketOrder:
    def test_market_buy_success(self, mock_client, capsys):
        result = place_market_order(
            client=mock_client,
            symbol="BTCUSDT",
            side="BUY",
            quantity=0.01,
        )
        assert result["success"] is True
        assert result["error"] is None
        assert result["response"]["orderId"] == 123456789
        mock_client.place_order.assert_called_once_with(
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=0.01,
            price=None,
            stop_price=None,
            reduce_only=False,
        )

    def test_market_sell_success(self, mock_client):
        mock_client.place_order.return_value["side"] = "SELL"
        result = place_market_order(
            client=mock_client, symbol="ETHUSDT", side="SELL", quantity=0.1
        )
        assert result["success"] is True

    def test_market_order_dry_run(self, mock_client):
        result = place_market_order(
            client=mock_client, symbol="BTCUSDT", side="BUY", quantity=0.01, dry_run=True
        )
        assert result["success"] is True
        assert result["response"] is None  # No API call in dry run
        mock_client.place_order.assert_not_called()

    def test_market_order_invalid_symbol(self, mock_client):
        result = place_market_order(
            client=mock_client, symbol="FAKECOIN", side="BUY", quantity=0.01
        )
        assert result["success"] is False
        assert "Invalid symbol" in result["error"]
        mock_client.place_order.assert_not_called()

    def test_market_order_zero_quantity(self, mock_client):
        result = place_market_order(
            client=mock_client, symbol="BTCUSDT", side="BUY", quantity=0
        )
        assert result["success"] is False
        assert "positive" in result["error"]

    def test_market_order_api_error(self, mock_client):
        mock_client.place_order.side_effect = BinanceAPIError(400, -1121, "Invalid symbol.")
        result = place_market_order(
            client=mock_client, symbol="BTCUSDT", side="BUY", quantity=0.01
        )
        assert result["success"] is False
        assert "-1121" in result["error"] or "Invalid symbol" in result["error"]

    def test_market_order_network_error(self, mock_client):
        mock_client.place_order.side_effect = NetworkError("Connection timed out")
        result = place_market_order(
            client=mock_client, symbol="BTCUSDT", side="BUY", quantity=0.01
        )
        assert result["success"] is False
        assert "Network failure" in result["error"]


# ── Limit Order Tests ─────────────────────────────────────────────────────────
class TestPlaceLimitOrder:
    def test_limit_buy_success(self, mock_client):
        mock_client.place_order.return_value.update(
            {"type": "LIMIT", "status": "NEW", "avgPrice": "0"}
        )
        result = place_limit_order(
            client=mock_client,
            symbol="BTCUSDT",
            side="BUY",
            quantity=0.01,
            price=60000.0,
        )
        assert result["success"] is True
        mock_client.place_order.assert_called_once_with(
            symbol="BTCUSDT",
            side="BUY",
            order_type="LIMIT",
            quantity=0.01,
            price=60000.0,
            stop_price=None,
            reduce_only=False,
        )

    def test_limit_order_missing_price(self, mock_client):
        """Calling place_limit_order without price should raise TypeError — price is required."""
        with pytest.raises(TypeError):
            place_limit_order(
                client=mock_client,
                symbol="BTCUSDT",
                side="BUY",
                quantity=0.01,
            )

    def test_limit_order_negative_price(self, mock_client):
        result = place_limit_order(
            client=mock_client, symbol="BTCUSDT", side="BUY", quantity=0.01, price=-100
        )
        assert result["success"] is False
        assert "positive" in result["error"]

    def test_limit_sell_dry_run(self, mock_client):
        result = place_limit_order(
            client=mock_client,
            symbol="ETHUSDT",
            side="SELL",
            quantity=0.5,
            price=3000.0,
            dry_run=True,
        )
        assert result["success"] is True
        mock_client.place_order.assert_not_called()


# ── Stop Order Tests ──────────────────────────────────────────────────────────
class TestPlaceStopOrder:
    def test_stop_market_order(self, mock_client):
        mock_client.place_order.return_value.update({"type": "STOP_MARKET"})
        result = place_stop_order(
            client=mock_client,
            symbol="BTCUSDT",
            side="BUY",
            quantity=0.01,
            stop_price=60000.0,
        )
        assert result["success"] is True
        # No price → STOP_MARKET
        call_kwargs = mock_client.place_order.call_args.kwargs
        assert call_kwargs["order_type"] == "STOP_MARKET"
        assert call_kwargs["stop_price"] == 60000.0

    def test_stop_limit_order(self, mock_client):
        mock_client.place_order.return_value.update({"type": "STOP_LIMIT"})
        result = place_stop_order(
            client=mock_client,
            symbol="BTCUSDT",
            side="SELL",
            quantity=0.01,
            stop_price=60000.0,
            price=59800.0,
        )
        assert result["success"] is True
        call_kwargs = mock_client.place_order.call_args.kwargs
        assert call_kwargs["order_type"] == "STOP_LIMIT"
        assert call_kwargs["price"] == 59800.0

    def test_stop_order_missing_stop_price(self, mock_client):
        result = place_stop_order(
            client=mock_client,
            symbol="BTCUSDT",
            side="BUY",
            quantity=0.01,
            stop_price=None,  # missing!
        )
        assert result["success"] is False


# ── Generic place_order Tests ─────────────────────────────────────────────────
class TestPlaceOrder:
    def test_result_dict_structure_on_success(self, mock_client):
        result = place_order(
            client=mock_client,
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=0.01,
        )
        assert "success" in result
        assert "params" in result
        assert "response" in result
        assert "error" in result

    def test_result_dict_structure_on_failure(self, mock_client):
        result = place_order(
            client=mock_client,
            symbol="INVALID",
            side="BUY",
            order_type="MARKET",
            quantity=0.01,
        )
        assert result["success"] is False
        assert result["error"] is not None
        assert result["response"] is None
