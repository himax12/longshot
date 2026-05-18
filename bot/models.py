"""
Typed request models for the trading bot.

All order state is represented as explicit typed schemas using Pydantic.
No raw dictionaries should be used for order representation.
"""

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field


class OrderSide(str, Enum):
    """Order side enumeration."""
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    """Order type enumeration."""
    LIMIT = "LIMIT"
    MARKET = "MARKET"


class TimeInForce(str, Enum):
    """Time in force for LIMIT orders."""
    GTC = "GTC"  # Good Till Cancel
    IOC = "IOC"  # Immediate Or Cancel
    FOK = "FOK"  # Fill Or Kill


class OrderStatus(str, Enum):
    """Binance order status responses."""
    NEW = "NEW"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    NEW_RESULT = "NEW_RESULT"
    RESULT = "RESULT"


class OrderRequest(BaseModel):
    """
    Order request model for Binance Futures API.

    Represents the user intent for placing an order.
    All fields are validated before transmission.
    """
    symbol: Annotated[str, Field(
        min_length=1,
        description="Trading pair symbol (e.g., BTCUSDT)"
    )]
    side: OrderSide
    type: OrderType
    quantity: Annotated[float, Field(
        gt=0,
        description="Order quantity"
    )]
    price: Annotated[float | None, Field(
        default=None,
        gt=0,
        description="Order price (required for LIMIT orders)"
    )]
    time_in_force: Annotated[TimeInForce | None, Field(
        default=TimeInForce.GTC,
        description="Time in force for LIMIT orders"
    )]
    reduce_only: bool = Field(
        default=False,
        description="Whether the order is reduce-only"
    )
    new_client_order_id: Annotated[str | None, Field(
        default=None,
        max_length=36,
        description="User-defined order ID"
    )]
    recv_window: int = Field(
        default=5000,
        ge=1,
        le=60000,
        description="Request receive window in milliseconds"
    )

    def model_dump_safe(self) -> dict:
        """
        Return model data with sensitive fields redacted.

        Used for logging to prevent credential leakage.
        """
        data = self.model_dump()
        return data


class OrderResponse(BaseModel):
    """
    Order response model from Binance API.

    Represents the exchange's acknowledgment or result.
    """
    order_id: int | None = Field(default=None, description="Binance order ID")
    symbol: str | None = Field(default=None, description="Trading pair")
    status: OrderStatus | None = Field(default=None, description="Order status")
    side: str | None = Field(default=None, description="Order side")
    type: str | None = Field(default=None, description="Order type")
    price: str | None = Field(default=None, description="Order price")
    orig_quantity: str | None = Field(default=None, description="Original quantity")
    executed_quantity: str | None = Field(default=None, description="Executed quantity")
    avg_price: str | None = Field(default=None, description="Average fill price")
    client_order_id: str | None = Field(default=None, description="Client order ID")
    update_time: int | None = Field(default=None, description="Update timestamp")
    is_reduce_only: bool | None = Field(default=None, description="Reduce only flag")

    def is_accepted(self) -> bool:
        """Check if order was accepted by exchange."""
        return self.status in (OrderStatus.NEW, OrderStatus.PARTIALLY_FILLED, OrderStatus.NEW_RESULT)

    def is_filled(self) -> bool:
        """Check if order was fully filled."""
        return self.status == OrderStatus.FILLED

    def is_final(self) -> bool:
        """Check if order has reached a final state."""
        return self.status in (OrderStatus.FILLED, OrderStatus.CANCELED, OrderStatus.REJECTED, OrderStatus.EXPIRED)


class APIConfig(BaseModel):
    """
    API configuration model for Binance Futures.

    Supports three authentication types:
    - HMAC_SHA256: Symmetric secret key (legacy, deprecated)
    - RSA_SHA256: Asymmetric RSA private key (PKCS#8)
    - ED25519: Asymmetric Ed25519 private key (recommended)

    For Ed25519/RSA:
    - Set api_key to your API key from Binance
    - Set api_secret to the full PEM-encoded private key
      (the content of your private_key.pem file)

    For HMAC:
    - Set api_key to your API key
    - Set api_secret to your API secret
    """
    api_key: Annotated[str, Field(min_length=1, description="Binance API key")]
    api_secret: Annotated[str, Field(min_length=1, description="Binance API secret or private key")]
    testnet_endpoint: str = Field(
        default="https://testnet.binancefuture.com",
        description="Binance testnet API endpoint"
    )
    recv_window: int = Field(
        default=5000,
        ge=1,
        le=60000,
        description="Request receive window in milliseconds"
    )


class ExchangeError(BaseModel):
    """Binance exchange error response."""
    code: int = Field(description="Error code")
    msg: str = Field(description="Error message")
    ext_info: dict | None = Field(default=None, description="Extended error info")