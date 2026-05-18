"""
Input validation layer for the trading bot.

Validates user input locally before any exchange communication.
Uses hybrid validation:
- Local: fast feedback, prevents invalid requests
- Exchange: balance checks, leverage rules (delegated to Binance)
"""

from typing import Any

from bot.exceptions import ValidationError
from bot.models import OrderSide, OrderType, OrderRequest, TimeInForce


def validate_order_request(data: dict[str, Any]) -> OrderRequest:
    """
    Validate raw order input data and return a typed OrderRequest.

    Performs both syntax and semantic validation:
    - Required field presence
    - Enum validity
    - Numeric constraints
    - Business rules (e.g., LIMIT requires price)

    Args:
        data: Raw order data dictionary

    Returns:
        Validated OrderRequest instance

    Raises:
        ValidationError: If validation fails
    """
    errors: list[str] = []

    # Extract and validate required string fields
    symbol = data.get("symbol")
    if not symbol:
        errors.append("symbol is required")
    elif not isinstance(symbol, str) or not symbol.strip():
        errors.append("symbol must be a non-empty string")
    else:
        symbol = symbol.strip().upper()

    # Validate side
    side_raw = data.get("side")
    side = None
    if not side_raw:
        errors.append("side is required")
    else:
        side_upper = str(side_raw).upper().strip()
        try:
            side = OrderSide(side_upper)
        except ValueError:
            errors.append(f"side must be one of: {', '.join([s.value for s in OrderSide])}")

    # Validate type
    type_raw = data.get("type")
    order_type = None
    if not type_raw:
        errors.append("type is required")
    else:
        type_upper = str(type_raw).upper().strip()
        try:
            order_type = OrderType(type_upper)
        except ValueError:
            errors.append(f"type must be one of: {', '.join([t.value for t in OrderType])}")

    # Validate quantity
    quantity = data.get("quantity")
    if quantity is None:
        errors.append("quantity is required")
    else:
        try:
            quantity = float(quantity)
            if quantity <= 0:
                errors.append("quantity must be greater than 0")
        except (ValueError, TypeError):
            errors.append("quantity must be a valid number")

    # Validate price (required for LIMIT orders)
    price = data.get("price")
    price_value = None
    if price is not None and price != "":
        try:
            price_value = float(price)
            if price_value <= 0:
                errors.append("price must be greater than 0")
        except (ValueError, TypeError):
            errors.append("price must be a valid number")

    # Semantic validation: LIMIT requires price
    if order_type == OrderType.LIMIT and price_value is None:
        errors.append("price is required for LIMIT orders")

    # Validate time in force
    time_in_force = data.get("time_in_force")
    time_in_force_value = None
    if time_in_force is not None:
        tif_upper = str(time_in_force).upper().strip()
        try:
            time_in_force_value = TimeInForce(tif_upper)
        except ValueError:
            errors.append(f"time_in_force must be one of: {', '.join([t.value for t in TimeInForce])}")
    else:
        time_in_force_value = TimeInForce.GTC  # Default

    # Validate recv_window
    recv_window = data.get("recv_window", 5000)
    try:
        recv_window = int(recv_window)
        if recv_window < 1 or recv_window > 60000:
            errors.append("recv_window must be between 1 and 60000 milliseconds")
    except (ValueError, TypeError):
        errors.append("recv_window must be a valid integer")

    # Validate reduce_only
    reduce_only = data.get("reduce_only", False)
    if not isinstance(reduce_only, bool):
        reduce_only = str(reduce_only).lower() in ("true", "1", "yes")

    # Validate new_client_order_id
    new_client_order_id = data.get("new_client_order_id")
    if new_client_order_id is not None:
        if not isinstance(new_client_order_id, str):
            errors.append("new_client_order_id must be a string")
        elif len(new_client_order_id) > 36:
            errors.append("new_client_order_id must not exceed 36 characters")

    # Raise aggregate errors
    if errors:
        raise ValidationError(
            message=f"Validation failed: {'; '.join(errors)}",
            context={"errors": errors, "received_data": {k: v for k, v in data.items() if k not in ("api_key", "api_secret", "signature")}}
        )

    # Construct and return validated OrderRequest
    return OrderRequest(
        symbol=symbol,
        side=side,
        type=order_type,
        quantity=quantity,
        price=price_value,
        time_in_force=time_in_force_value,
        reduce_only=reduce_only,
        new_client_order_id=new_client_order_id,
        recv_window=recv_window,
    )


def validate_symbol_format(symbol: str) -> bool:
    """
    Validate basic symbol format.

    Binance futures symbols typically follow patterns like:
    - BTCUSDT (base quote)
    - ETHUSDT

    Args:
        symbol: Trading pair symbol

    Returns:
        True if format appears valid

    Raises:
        ValidationError: If symbol format is invalid
    """
    if not symbol:
        raise ValidationError(message="Symbol cannot be empty", field="symbol")

    # Basic length check
    if len(symbol) < 5 or len(symbol) > 12:
        raise ValidationError(
            message=f"Symbol format appears invalid: '{symbol}'",
            field="symbol"
        )

    # Should contain only alphanumeric
    if not symbol.isalnum():
        raise ValidationError(
            message=f"Symbol must be alphanumeric: '{symbol}'",
            field="symbol"
        )

    return True


def validate_positive_number(value: Any, field_name: str) -> float:
    """
    Validate that a value is a positive number.

    Args:
        value: Value to validate
        field_name: Name of the field for error messages

    Returns:
        Validated float value

    Raises:
        ValidationError: If validation fails
    """
    try:
        float_value = float(value)
    except (ValueError, TypeError):
        raise ValidationError(
            message=f"{field_name} must be a valid number",
            field=field_name
        )

    if float_value <= 0:
        raise ValidationError(
            message=f"{field_name} must be greater than 0",
            field=field_name
        )

    return float_value


def validate_enum(value: Any, enum_class: type, field_name: str):
    """
    Validate that a value is a valid enum member.

    Args:
        value: Value to validate
        enum_class: Enum class to validate against
        field_name: Name of the field for error messages

    Returns:
        Validated enum value

    Raises:
        ValidationError: If validation fails
    """
    try:
        return enum_class(str(value).upper().strip())
    except ValueError:
        valid_values = [e.value for e in enum_class]
        raise ValidationError(
            message=f"{field_name} must be one of: {', '.join(valid_values)}",
            field=field_name
        )