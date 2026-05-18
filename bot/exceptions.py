"""
Custom exception hierarchy for the trading bot.

All failures are classified with explicit types to ensure
operational visibility and actionable error handling.
"""


class TradingBotException(Exception):
    """Base exception for all trading bot errors."""

    def __init__(self, message: str, context: dict | None = None):
        super().__init__(message)
        self.message = message
        self.context = context or {}

    def __str__(self) -> str:
        return self.message


class ValidationError(TradingBotException):
    """Local validation failure - invalid input before exchange communication."""

    def __init__(self, message: str, field: str | None = None, context: dict | None = None):
        super().__init__(message, context)
        self.field = field


class AuthenticationError(TradingBotException):
    """Failed authentication with Binance - invalid credentials or signature."""

    pass


class NetworkError(TradingBotException):
    """Network-level failure - connection issues, DNS, timeouts."""

    def __init__(self, message: str, original_error: Exception | None = None, context: dict | None = None):
        super().__init__(message, context)
        self.original_error = original_error


class ExchangeRejectionError(TradingBotException):
    """Binance rejected the request - validation failed on exchange side."""

    def __init__(self, message: str, exchange_code: str | None = None, exchange_msg: str | None = None, context: dict | None = None):
        super().__init__(message, context)
        self.exchange_code = exchange_code
        self.exchange_msg = exchange_msg


class TimeoutAmbiguityError(TradingBotException):
    """
    Request timed out with ambiguous final state.

    IMPORTANT: Timeout does NOT mean the order failed. The exchange may have
    executed the order successfully while the response delivery failed.

    Always verify order status via query endpoint before retrying.
    """

    def __init__(self, message: str, order_id: str | None = None, context: dict | None = None):
        super().__init__(message, context)
        self.order_id = order_id