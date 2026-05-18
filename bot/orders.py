"""
Order orchestration layer.

Coordinates:
- Input validation
- Request assembly
- API client invocation
- Response interpretation
- Operational logging

This is the main business flow coordinator.
"""

from bot.client import BinanceFuturesClient
from bot.exceptions import TradingBotException
from bot.logging_config import default_logger, log_exception
from bot.models import OrderResponse, APIConfig
from bot.validators import validate_order_request


class OrderOrchestrator:
    """
    Orchestrates the order placement workflow.

    Coordinates validation, client invocation, and response handling
    according to the instruction.md pipeline:

    Human Intent → Validation → Request Construction →
    Authenticated Remote Communication → Exchange Response Interpretation →
    Observable Human Feedback
    """

    def __init__(self, config: APIConfig):
        """
        Initialize orchestrator with API configuration.

        Args:
            config: API credentials and settings
        """
        self.client = BinanceFuturesClient(config)
        self.logger = default_logger

    def place_order(self, order_data: dict) -> OrderResponse:
        """
        Place an order through the full validation and execution pipeline.

        Args:
            order_data: Raw order data from CLI

        Returns:
            OrderResponse from Binance

        Raises:
            ValidationError: If local validation fails
            AuthenticationError: If credentials are invalid
            ExchangeRejectionError: If Binance rejects the order
            TimeoutAmbiguityError: If request times out
        """
        self.logger.info(f"Received order request: {order_data}")

        # Step 1: Validate input
        validated_order = validate_order_request(order_data)

        # Step 2: Log validated intent
        self.logger.info(
            f"Validated order | symbol={validated_order.symbol} | "
            f"side={validated_order.side.value} | type={validated_order.type.value} | "
            f"quantity={validated_order.quantity}"
        )

        # Step 3: Build request params
        order_params = {
            "symbol": validated_order.symbol,
            "side": validated_order.side,
            "type": validated_order.type,
            "quantity": validated_order.quantity,
            "price": validated_order.price,
            "time_in_force": validated_order.time_in_force,
            "reduce_only": validated_order.reduce_only,
            "new_client_order_id": validated_order.new_client_order_id,
        }

        # Step 4: Execute via client
        try:
            response = self.client.place_order(order_params)
        except Exception as e:
            log_exception(self.logger, e, {"order_params": validated_order.model_dump_safe()})
            raise

        # Step 5: Log response
        self.logger.info(
            f"Order response | order_id={response.order_id} | "
            f"status={response.status.value if response.status else 'UNKNOWN'} | "
            f"symbol={response.symbol}"
        )

        return response

    def execute_market_buy(self, symbol: str, quantity: float) -> OrderResponse:
        """
        Convenience method for market buy orders.

        Args:
            symbol: Trading pair
            quantity: Order quantity

        Returns:
            OrderResponse from Binance
        """
        return self.place_order({
            "symbol": symbol,
            "side": "BUY",
            "type": "MARKET",
            "quantity": quantity,
        })

    def execute_market_sell(self, symbol: str, quantity: float) -> OrderResponse:
        """
        Convenience method for market sell orders.

        Args:
            symbol: Trading pair
            quantity: Order quantity

        Returns:
            OrderResponse from Binance
        """
        return self.place_order({
            "symbol": symbol,
            "side": "SELL",
            "type": "MARKET",
            "quantity": quantity,
        })

    def execute_limit_buy(self, symbol: str, quantity: float, price: float) -> OrderResponse:
        """
        Convenience method for limit buy orders.

        Args:
            symbol: Trading pair
            quantity: Order quantity
            price: Limit price

        Returns:
            OrderResponse from Binance
        """
        return self.place_order({
            "symbol": symbol,
            "side": "BUY",
            "type": "LIMIT",
            "quantity": quantity,
            "price": price,
        })

    def execute_limit_sell(self, symbol: str, quantity: float, price: float) -> OrderResponse:
        """
        Convenience method for limit sell orders.

        Args:
            symbol: Trading pair
            quantity: Order quantity
            price: Limit price

        Returns:
            OrderResponse from Binance
        """
        return self.place_order({
            "symbol": symbol,
            "side": "SELL",
            "type": "LIMIT",
            "quantity": quantity,
            "price": price,
        })

    def query_order_status(self, symbol: str, order_id: int) -> OrderResponse:
        """
        Query the status of an existing order.

        Use this to resolve ambiguous states (e.g., after a timeout).

        Args:
            symbol: Trading pair
            order_id: Binance order ID

        Returns:
            OrderResponse with current status
        """
        self.logger.info(f"Querying order status | symbol={symbol} | order_id={order_id}")
        return self.client.query_order(symbol=symbol, order_id=order_id)


def format_order_summary(response: OrderResponse) -> str:
    """
    Format an order response into human-readable output.

    Distinguishes between ACCEPTED (NEW) and FILLED states.

    Args:
        response: OrderResponse from Binance

    Returns:
        Human-readable order summary
    """
    lines = []

    if response.order_id:
        lines.append(f"Order ID: {response.order_id}")

    lines.append(f"Symbol: {response.symbol or 'N/A'}")
    lines.append(f"Side: {response.side or 'N/A'}")
    lines.append(f"Type: {response.type or 'N/A'}")

    if response.status:
        status_str = response.status.value
        if response.status.value == "NEW":
            status_str += " (Accepted)"
        elif response.status.value == "FILLED":
            status_str += " (Complete)"
        lines.append(f"Status: {status_str}")

    if response.price:
        lines.append(f"Price: {response.price}")

    lines.append(f"Quantity: {response.orig_quantity or 'N/A'}")
    lines.append(f"Executed: {response.executed_quantity or '0'}")

    if response.avg_price and response.avg_price != "0":
        lines.append(f"Avg Fill Price: {response.avg_price}")

    if response.client_order_id:
        lines.append(f"Client Order ID: {response.client_order_id}")

    return "\n".join(lines)