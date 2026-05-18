"""
Unit tests for models module.

Tests OrderRequest, OrderResponse, and enum behavior.
"""

import pytest
from pydantic import ValidationError as PydanticValidationError

from bot.models import (
    OrderSide,
    OrderType,
    TimeInForce,
    OrderStatus,
    OrderRequest,
    OrderResponse,
    APIConfig,
)


class TestOrderSide:
    """Tests for OrderSide enum."""

    def test_order_side_values(self):
        """OrderSide should have BUY and SELL values."""
        assert OrderSide.BUY.value == "BUY"
        assert OrderSide.SELL.value == "SELL"

    def test_order_side_from_string(self):
        """OrderSide can be created from string."""
        assert OrderSide("BUY") == OrderSide.BUY
        assert OrderSide("SELL") == OrderSide.SELL


class TestOrderType:
    """Tests for OrderType enum."""

    def test_order_type_values(self):
        """OrderType should have LIMIT and MARKET values."""
        assert OrderType.LIMIT.value == "LIMIT"
        assert OrderType.MARKET.value == "MARKET"


class TestTimeInForce:
    """Tests for TimeInForce enum."""

    def test_time_in_force_values(self):
        """TimeInForce should have GTC, IOC, FOK values."""
        assert TimeInForce.GTC.value == "GTC"
        assert TimeInForce.IOC.value == "IOC"
        assert TimeInForce.FOK.value == "FOK"


class TestOrderStatus:
    """Tests for OrderStatus enum."""

    def test_order_status_values(self):
        """OrderStatus should have all expected values."""
        assert OrderStatus.NEW.value == "NEW"
        assert OrderStatus.PARTIALLY_FILLED.value == "PARTIALLY_FILLED"
        assert OrderStatus.FILLED.value == "FILLED"
        assert OrderStatus.CANCELED.value == "CANCELED"
        assert OrderStatus.REJECTED.value == "REJECTED"
        assert OrderStatus.EXPIRED.value == "EXPIRED"


class TestOrderRequest:
    """Tests for OrderRequest model."""

    def test_valid_market_order(self):
        """Valid market order should construct successfully."""
        order = OrderRequest(
            symbol="BTCUSDT",
            side=OrderSide.BUY,
            type=OrderType.MARKET,
            quantity=0.01,
        )
        assert order.symbol == "BTCUSDT"
        assert order.side == OrderSide.BUY
        assert order.type == OrderType.MARKET
        assert order.quantity == 0.01

    def test_valid_limit_order(self):
        """Valid limit order should construct successfully."""
        order = OrderRequest(
            symbol="BTCUSDT",
            side=OrderSide.SELL,
            type=OrderType.LIMIT,
            quantity=0.01,
            price=50000.0,
            time_in_force=TimeInForce.GTC,
        )
        assert order.price == 50000.0
        assert order.time_in_force == TimeInForce.GTC

    def test_default_values(self):
        """Default values should be applied."""
        order = OrderRequest(
            symbol="BTCUSDT",
            side=OrderSide.BUY,
            type=OrderType.MARKET,
            quantity=0.01,
        )
        assert order.reduce_only is False
        assert order.new_client_order_id is None
        assert order.recv_window == 5000
        assert order.time_in_force == TimeInForce.GTC

    def test_invalid_quantity_zero(self):
        """Zero quantity should fail validation."""
        with pytest.raises(PydanticValidationError):
            OrderRequest(
                symbol="BTCUSDT",
                side=OrderSide.BUY,
                type=OrderType.MARKET,
                quantity=0,
            )

    def test_invalid_quantity_negative(self):
        """Negative quantity should fail validation."""
        with pytest.raises(PydanticValidationError):
            OrderRequest(
                symbol="BTCUSDT",
                side=OrderSide.BUY,
                type=OrderType.MARKET,
                quantity=-0.01,
            )

    def test_recv_window_bounds(self):
        """recv_window should enforce bounds."""
        # Valid bounds
        OrderRequest(
            symbol="BTCUSDT",
            side=OrderSide.BUY,
            type=OrderType.MARKET,
            quantity=0.01,
            recv_window=1,
        )
        OrderRequest(
            symbol="BTCUSDT",
            side=OrderSide.BUY,
            type=OrderType.MARKET,
            quantity=0.01,
            recv_window=60000,
        )
        # Invalid - too low
        with pytest.raises(PydanticValidationError):
            OrderRequest(
                symbol="BTCUSDT",
                side=OrderSide.BUY,
                type=OrderType.MARKET,
                quantity=0.01,
                recv_window=0,
            )
        # Invalid - too high
        with pytest.raises(PydanticValidationError):
            OrderRequest(
                symbol="BTCUSDT",
                side=OrderSide.BUY,
                type=OrderType.MARKET,
                quantity=0.01,
                recv_window=70000,
            )


class TestOrderResponse:
    """Tests for OrderResponse model."""

    def test_is_accepted_new_status(self):
        """NEW status should be accepted."""
        response = OrderResponse(
            order_id=123,
            status=OrderStatus.NEW,
        )
        assert response.is_accepted() is True
        assert response.is_filled() is False

    def test_is_accepted_partially_filled(self):
        """PARTIALLY_FILLED status should be accepted."""
        response = OrderResponse(
            order_id=123,
            status=OrderStatus.PARTIALLY_FILLED,
        )
        assert response.is_accepted() is True

    def test_is_filled_status(self):
        """FILLED status should be filled."""
        response = OrderResponse(
            order_id=123,
            status=OrderStatus.FILLED,
        )
        assert response.is_filled() is True
        assert response.is_accepted() is False

    def test_is_final_filled(self):
        """FILLED should be final."""
        response = OrderResponse(status=OrderStatus.FILLED)
        assert response.is_final() is True

    def test_is_final_canceled(self):
        """CANCELED should be final."""
        response = OrderResponse(status=OrderStatus.CANCELED)
        assert response.is_final() is True

    def test_is_final_rejected(self):
        """REJECTED should be final."""
        response = OrderResponse(status=OrderStatus.REJECTED)
        assert response.is_final() is True

    def test_is_final_expired(self):
        """EXPIRED should be final."""
        response = OrderResponse(status=OrderStatus.EXPIRED)
        assert response.is_final() is True

    def test_is_not_final_new(self):
        """NEW should not be final."""
        response = OrderResponse(status=OrderStatus.NEW)
        assert response.is_final() is False

    def test_is_not_final_partially_filled(self):
        """PARTIALLY_FILLED should not be final."""
        response = OrderResponse(status=OrderStatus.PARTIALLY_FILLED)
        assert response.is_final() is False


class TestAPIConfig:
    """Tests for APIConfig model."""

    def test_valid_config(self):
        """Valid config should construct successfully."""
        config = APIConfig(
            api_key="test_key",
            api_secret="test_secret",
        )
        assert config.api_key == "test_key"
        assert config.api_secret == "test_secret"
        assert config.testnet_endpoint == "https://testnet.binancefuture.com"
        assert config.recv_window == 5000

    def test_custom_endpoint(self):
        """Custom endpoint should be accepted."""
        config = APIConfig(
            api_key="test_key",
            api_secret="test_secret",
            testnet_endpoint="https://custom.endpoint.com",
        )
        assert config.testnet_endpoint == "https://custom.endpoint.com"

    def test_empty_api_key_fails(self):
        """Empty API key should fail validation."""
        with pytest.raises(PydanticValidationError):
            APIConfig(
                api_key="",
                api_secret="test_secret",
            )

    def test_empty_api_secret_fails(self):
        """Empty API secret should fail validation."""
        with pytest.raises(PydanticValidationError):
            APIConfig(
                api_key="test_key",
                api_secret="",
            )