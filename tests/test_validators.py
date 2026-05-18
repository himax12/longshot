"""
Unit tests for validators module.

Tests both positive cases (valid orders) and negative cases (invalid input).
"""

import pytest

from bot.validators import validate_order_request, validate_symbol_format, validate_positive_number
from bot.exceptions import ValidationError
from bot.models import OrderSide, OrderType, TimeInForce


class TestValidateOrderRequest:
    """Tests for validate_order_request function."""

    # ========== POSITIVE CASES ==========

    def test_validators_market_buy_valid(self):
        """Market buy order with all valid fields should pass."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "quantity": 0.01,
        }
        result = validate_order_request(data)
        assert result.symbol == "BTCUSDT"
        assert result.side == OrderSide.BUY
        assert result.type == OrderType.MARKET
        assert result.quantity == 0.01

    def test_validators_market_sell_valid(self):
        """Market sell order with all valid fields should pass."""
        data = {
            "symbol": "ETHUSDT",
            "side": "SELL",
            "type": "MARKET",
            "quantity": 1.5,
        }
        result = validate_order_request(data)
        assert result.symbol == "ETHUSDT"
        assert result.side == OrderSide.SELL
        assert result.type == OrderType.MARKET
        assert result.quantity == 1.5

    def test_validators_limit_buy_valid(self):
        """Limit buy order with price should pass."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "LIMIT",
            "quantity": 0.01,
            "price": 50000.0,
        }
        result = validate_order_request(data)
        assert result.symbol == "BTCUSDT"
        assert result.side == OrderSide.BUY
        assert result.type == OrderType.LIMIT
        assert result.quantity == 0.01
        assert result.price == 50000.0
        assert result.time_in_force == TimeInForce.GTC

    def test_validators_limit_sell_valid(self):
        """Limit sell order with price should pass."""
        data = {
            "symbol": "BTCUSDT",
            "side": "SELL",
            "type": "LIMIT",
            "quantity": 0.02,
            "price": 55000.0,
            "time_in_force": "GTC",
        }
        result = validate_order_request(data)
        assert result.symbol == "BTCUSDT"
        assert result.side == OrderSide.SELL
        assert result.type == OrderType.LIMIT
        assert result.quantity == 0.02
        assert result.price == 55000.0

    def test_validators_with_reduce_only(self):
        """Order with reduce_only flag should pass."""
        data = {
            "symbol": "BTCUSDT",
            "side": "SELL",
            "type": "MARKET",
            "quantity": 0.01,
            "reduce_only": True,
        }
        result = validate_order_request(data)
        assert result.reduce_only is True

    def test_validators_with_client_order_id(self):
        """Order with custom client order ID should pass."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "quantity": 0.01,
            "new_client_order_id": "my-order-123",
        }
        result = validate_order_request(data)
        assert result.new_client_order_id == "my-order-123"

    def test_validators_symbol_uppercase_normalized(self):
        """Symbol should be normalized to uppercase."""
        data = {
            "symbol": "btcusdt",
            "side": "buy",
            "type": "market",
            "quantity": 0.01,
        }
        result = validate_order_request(data)
        assert result.symbol == "BTCUSDT"

    # ========== NEGATIVE CASES ==========

    def test_validators_missing_symbol(self):
        """Missing symbol should raise ValidationError."""
        data = {
            "side": "BUY",
            "type": "MARKET",
            "quantity": 0.01,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "symbol is required" in str(exc_info.value)

    def test_validators_empty_symbol(self):
        """Empty symbol should raise ValidationError."""
        data = {
            "symbol": "",
            "side": "BUY",
            "type": "MARKET",
            "quantity": 0.01,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "symbol" in str(exc_info.value).lower()

    def test_validators_invalid_side(self):
        """Invalid side value should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "HOLD",
            "type": "MARKET",
            "quantity": 0.01,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "side must be one of" in str(exc_info.value)

    def test_validators_missing_side(self):
        """Missing side should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "type": "MARKET",
            "quantity": 0.01,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "side is required" in str(exc_info.value)

    def test_validators_invalid_type(self):
        """Invalid order type should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "STOP",
            "quantity": 0.01,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "type must be one of" in str(exc_info.value)

    def test_validators_missing_type(self):
        """Missing type should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "quantity": 0.01,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "type is required" in str(exc_info.value)

    def test_validators_negative_quantity(self):
        """Negative quantity should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "quantity": -0.01,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "quantity must be greater than 0" in str(exc_info.value)

    def test_validators_zero_quantity(self):
        """Zero quantity should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "quantity": 0,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "quantity must be greater than 0" in str(exc_info.value)

    def test_validators_missing_quantity(self):
        """Missing quantity should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "quantity is required" in str(exc_info.value)

    def test_validators_limit_order_missing_price(self):
        """LIMIT order without price should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "LIMIT",
            "quantity": 0.01,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "price is required for LIMIT orders" in str(exc_info.value)

    def test_validators_negative_price(self):
        """Negative price should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "LIMIT",
            "quantity": 0.01,
            "price": -50000.0,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "price must be greater than 0" in str(exc_info.value)

    def test_validators_zero_price(self):
        """Zero price should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "LIMIT",
            "quantity": 0.01,
            "price": 0,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "price must be greater than 0" in str(exc_info.value)

    def test_validators_invalid_time_in_force(self):
        """Invalid time_in_force should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "LIMIT",
            "quantity": 0.01,
            "price": 50000.0,
            "time_in_force": "INVALID",
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "time_in_force must be one of" in str(exc_info.value)

    def test_validators_client_order_id_too_long(self):
        """Client order ID exceeding 36 chars should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "quantity": 0.01,
            "new_client_order_id": "x" * 37,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "new_client_order_id must not exceed 36 characters" in str(exc_info.value)

    def test_validators_invalid_recv_window_too_low(self):
        """recv_window below 1ms should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "quantity": 0.01,
            "recv_window": 0,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "recv_window must be between 1 and 60000" in str(exc_info.value)

    def test_validators_invalid_recv_window_too_high(self):
        """recv_window above 60000ms should raise ValidationError."""
        data = {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "quantity": 0.01,
            "recv_window": 70000,
        }
        with pytest.raises(ValidationError) as exc_info:
            validate_order_request(data)
        assert "recv_window must be between 1 and 60000" in str(exc_info.value)


class TestValidateSymbolFormat:
    """Tests for validate_symbol_format function."""

    def test_valid_symbol_format(self):
        """Valid symbol format should return True."""
        assert validate_symbol_format("BTCUSDT") is True
        assert validate_symbol_format("ETHUSDT") is True
        assert validate_symbol_format("BNBUSDT") is True

    def test_empty_symbol_raises(self):
        """Empty symbol should raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validate_symbol_format("")
        assert "Symbol cannot be empty" in str(exc_info.value)

    def test_symbol_too_short(self):
        """Symbol shorter than 5 chars should raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validate_symbol_format("BTC")
        assert "Symbol format appears invalid" in str(exc_info.value)

    def test_symbol_with_special_chars(self):
        """Symbol with non-alphanumeric chars should raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validate_symbol_format("BTC-USDT")
        assert "Symbol must be alphanumeric" in str(exc_info.value)


class TestValidatePositiveNumber:
    """Tests for validate_positive_number function."""

    def test_valid_positive_number(self):
        """Valid positive numbers should be returned as float."""
        assert validate_positive_number(5, "test") == 5.0
        assert validate_positive_number(0.01, "test") == 0.01
        assert validate_positive_number("100", "test") == 100.0

    def test_zero_raises(self):
        """Zero should raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validate_positive_number(0, "test_field")
        assert "test_field must be greater than 0" in str(exc_info.value)

    def test_negative_raises(self):
        """Negative should raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validate_positive_number(-10, "test_field")
        assert "test_field must be greater than 0" in str(exc_info.value)

    def test_invalid_type_raises(self):
        """Non-numeric should raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validate_positive_number("invalid", "test_field")
        assert "test_field must be a valid number" in str(exc_info.value)