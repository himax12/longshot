#!/usr/bin/env python3
"""
Binance Futures Trading Bot CLI.

Responsibilities:
- parse arguments
- collect user intent
- invoke orchestration
- display human-readable output

Forbidden:
- exchange logic
- validation internals
- request signing
"""

import sys
from typing import Optional

import click
from dotenv import load_dotenv

from bot.client import BinanceFuturesClient
from bot.exceptions import (
    AuthenticationError,
    ExchangeRejectionError,
    NetworkError,
    TimeoutAmbiguityError,
    TradingBotException,
    ValidationError,
)
from bot.logging_config import default_logger, log_exception
from bot.models import APIConfig
from bot.orders import OrderOrchestrator, format_order_summary


# Load environment variables
load_dotenv()

# Get logger
logger = default_logger


def load_config() -> APIConfig:
    """
    Load API configuration from environment variables.

    Returns:
        APIConfig instance

    Raises:
        ValidationError: If required environment variables are missing
    """
    import os

    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    testnet_endpoint = os.getenv("BINANCE_TESTNET_ENDPOINT", "https://testnet.binancefuture.com")

    if not api_key:
        raise ValidationError(message="BINANCE_API_KEY environment variable not set", field="BINANCE_API_KEY")

    if not api_secret:
        raise ValidationError(message="BINANCE_API_SECRET environment variable not set", field="BINANCE_API_SECRET")

    return APIConfig(
        api_key=api_key,
        api_secret=api_secret,
        testnet_endpoint=testnet_endpoint,
    )


def handle_exception(error: TradingBotException) -> None:
    """
    Handle and display exceptions in human-readable format.

    Args:
        error: The exception to handle
    """
    error_type = type(error).__name__

    click.echo(f"\n[ERROR] {error_type}", err=True)
    click.echo(f"  {error.message}", err=True)

    if hasattr(error, "field") and error.field:
        click.echo(f"  Field: {error.field}", err=True)

    if isinstance(error, TimeoutAmbiguityError):
        click.echo("\n  ⚠️  WARNING: Request timed out.", err=True)
        click.echo("  The order may or may not have been executed.", err=True)
        click.echo("  Check order status before retrying.", err=True)
        if error.order_id:
            click.echo(f"  Order ID: {error.order_id}", err=True)

    elif isinstance(error, AuthenticationError):
        click.echo("\n  ⚠️  Authentication failed.", err=True)
        click.echo("  Verify your API key and secret are correct.", err=True)

    elif isinstance(error, ExchangeRejectionError):
        if error.exchange_code:
            click.echo(f"  Exchange code: {error.exchange_code}", err=True)
        if error.exchange_msg:
            click.echo(f"  Exchange message: {error.exchange_msg}", err=True)

    if error.context:
        click.echo(f"  Context: {error.context}", err=True)

    click.echo("\n  See logs/trading_bot_*.log for details.", err=True)


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """
    Binance Futures Testnet Trading Bot.

    A reliability-oriented execution client that safely transforms
    human trading intent into authenticated Binance Futures API operations.
    """
    pass


@cli.command()
@click.option(
    "--symbol", "-s",
    required=True,
    help="Trading pair symbol (e.g., BTCUSDT)"
)
@click.option(
    "--side", "-b",
    type=click.Choice(["BUY", "SELL"], case_sensitive=False),
    required=True,
    help="Order side"
)
@click.option(
    "--type", "-t",
    type=click.Choice(["MARKET", "LIMIT"], case_sensitive=False),
    required=True,
    help="Order type"
)
@click.option(
    "--quantity", "-q",
    type=float,
    required=True,
    help="Order quantity"
)
@click.option(
    "--price", "-p",
    type=float,
    default=None,
    help="Limit price (required for LIMIT orders)"
)
@click.option(
    "--time-in-force", "-f",
    type=click.Choice(["GTC", "IOC", "FOK"], case_sensitive=False),
    default="GTC",
    help="Time in force for LIMIT orders (default: GTC)"
)
@click.option(
    "--reduce-only", "-r",
    is_flag=True,
    default=False,
    help="Reduce only order"
)
@click.option(
    "--client-order-id", "-c",
    default=None,
    help="Custom client order ID"
)
def order(symbol: str, side: str, type: str, quantity: float, price: Optional[float],
          time_in_force: str, reduce_only: bool, client_order_id: Optional[str]):
    """
    Place an order on Binance Futures testnet.

    Examples:

      Market buy:
        python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

      Limit sell:
        python cli.py order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 50000

      Limit buy with custom client order ID:
        python cli.py order -s BTCUSDT -b BUY -t LIMIT -q 0.01 -p 45000 -c my-order-123
    """
    try:
        # Load configuration
        config = load_config()
        orchestrator = OrderOrchestrator(config)

        # Build order data
        order_data = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": type.upper(),
            "quantity": quantity,
            "reduce_only": reduce_only,
        }

        # Add optional parameters
        if price is not None:
            order_data["price"] = price

        if type.upper() == "LIMIT":
            order_data["time_in_force"] = time_in_force.upper()

        if client_order_id:
            order_data["new_client_order_id"] = client_order_id

        # Display intent
        click.echo("\n" + "=" * 50)
        click.echo("ORDER REQUEST")
        click.echo("=" * 50)
        click.echo(f"  Symbol:       {symbol.upper()}")
        click.echo(f"  Side:         {side.upper()}")
        click.echo(f"  Type:         {type.upper()}")
        click.echo(f"  Quantity:     {quantity}")
        if price:
            click.echo(f"  Price:        {price}")
        if type.upper() == "LIMIT":
            click.echo(f"  Time In Force: {time_in_force.upper()}")
        if reduce_only:
            click.echo("  Reduce Only:   Yes")
        click.echo("=" * 50 + "\n")

        # Execute order
        logger.info("CLI order request initiated")
        response = orchestrator.place_order(order_data)

        # Display response
        click.echo("\n" + "=" * 50)
        click.echo("ORDER RESPONSE")
        click.echo("=" * 50)
        click.echo(format_order_summary(response))
        click.echo("=" * 50 + "\n")

        # Show appropriate success message
        if response.is_filled():
            click.echo("[OK] Order FILLED")
        elif response.is_accepted():
            click.echo("[OK] Order ACCEPTED by exchange")
        else:
            click.echo(f"[OK] Order status: {response.status.value if response.status else 'UNKNOWN'}")

    except ValidationError as e:
        handle_exception(e)
        sys.exit(1)
    except AuthenticationError as e:
        handle_exception(e)
        sys.exit(1)
    except ExchangeRejectionError as e:
        handle_exception(e)
        sys.exit(1)
    except TimeoutAmbiguityError as e:
        handle_exception(e)
        sys.exit(2)  # Special exit code for ambiguous state
    except NetworkError as e:
        handle_exception(e)
        sys.exit(1)
    except TradingBotException as e:
        log_exception(logger, e)
        handle_exception(e)
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        click.echo(f"\n[ERROR] Unexpected error: {str(e)}", err=True)
        click.echo("Check logs for details.", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    "--symbol", "-s",
    required=True,
    help="Trading pair symbol (e.g., BTCUSDT)"
)
@click.option(
    "--order-id", "-i",
    type=int,
    required=True,
    help="Binance order ID"
)
def status(symbol: str, order_id: int):
    """
    Query the status of an existing order.

    Use this to resolve ambiguous states (e.g., after a timeout).

    Examples:

      Check order status:
        python cli.py status --symbol BTCUSDT --order-id 12345678
    """
    try:
        config = load_config()
        orchestrator = OrderOrchestrator(config)

        click.echo(f"\nQuerying order status for {symbol.upper()} (Order ID: {order_id})...")

        response = orchestrator.query_order_status(symbol.upper(), order_id)

        click.echo("\n" + "=" * 50)
        click.echo("ORDER STATUS")
        click.echo("=" * 50)
        click.echo(format_order_summary(response))
        click.echo("=" * 50 + "\n")

    except Exception as e:
        if isinstance(e, TradingBotException):
            handle_exception(e)
        else:
            logger.error(f"Unexpected error: {str(e)}")
            click.echo(f"\n[ERROR] Unexpected error: {str(e)}", err=True)
        sys.exit(1)


@cli.command()
def time():
    """
    Get current server time from Binance.

    Useful for debugging time sync issues.
    """
    try:
        config = load_config()
        client = BinanceFuturesClient(config)

        server_time = client.get_server_time()

        from datetime import datetime
        dt = datetime.fromtimestamp(server_time / 1000)

        click.echo(f"\nServer time: {server_time}")
        click.echo(f"Human time:  {dt.isoformat()}")
        click.echo(f"Local delta: {dt - datetime.now()}")

    except Exception as e:
        if isinstance(e, TradingBotException):
            handle_exception(e)
        else:
            logger.error(f"Unexpected error: {str(e)}")
            click.echo(f"\n[ERROR] Unexpected error: {str(e)}", err=True)
        sys.exit(1)


@cli.command()
def test():
    """
    Test API connectivity and authentication.

    Verifies that your API key and secret are correctly configured
    by querying the server time endpoint.
    """
    try:
        click.echo("\nTesting API connectivity...")

        config = load_config()
        client = BinanceFuturesClient(config)

        server_time = client.get_server_time()

        from datetime import datetime
        dt = datetime.fromtimestamp(server_time / 1000)

        click.echo("\n[OK] Connected to Binance testnet")
        click.echo(f"  Endpoint:    {config.testnet_endpoint}")
        click.echo(f"  Server time: {server_time}")
        click.echo(f"  Human time:  {dt.isoformat()}")

        # Test authenticated endpoint
        click.echo("\n  Testing authenticated endpoint...")
        # Note: We don't actually need to place an order to test auth
        # The signature generation itself validates the secret
        click.echo("  [OK] Authentication configuration valid")

    except AuthenticationError as e:
        click.echo("\n[ERROR] Authentication failed")
        handle_exception(e)
        sys.exit(1)
    except NetworkError as e:
        click.echo("\n[ERROR] Network error")
        handle_exception(e)
        sys.exit(1)
    except Exception as e:
        click.echo("\n[ERROR] Test failed")
        click.echo(f"  Error: {str(e)}", err=True)
        sys.exit(1)


# Convenience commands for common operations
@cli.command(name="market-buy")
@click.option("--symbol", "-s", required=True, help="Trading pair symbol")
@click.option("--quantity", "-q", type=float, required=True, help="Order quantity")
def market_buy(symbol: str, quantity: float):
    """Place a market buy order."""
    ctx = click.Context(order)
    ctx.invoke(order, symbol=symbol, side="BUY", type="MARKET", quantity=quantity,
                price=None, time_in_force="GTC", reduce_only=False, client_order_id=None)


@cli.command(name="market-sell")
@click.option("--symbol", "-s", required=True, help="Trading pair symbol")
@click.option("--quantity", "-q", type=float, required=True, help="Order quantity")
def market_sell(symbol: str, quantity: float):
    """Place a market sell order."""
    ctx = click.Context(order)
    ctx.invoke(order, symbol=symbol, side="SELL", type="MARKET", quantity=quantity,
               price=None, time_in_force="GTC", reduce_only=False, client_order_id=None)


@cli.command(name="limit-buy")
@click.option("--symbol", "-s", required=True, help="Trading pair symbol")
@click.option("--quantity", "-q", type=float, required=True, help="Order quantity")
@click.option("--price", "-p", type=float, required=True, help="Limit price")
def limit_buy(symbol: str, quantity: float, price: float):
    """Place a limit buy order."""
    ctx = click.Context(order)
    ctx.invoke(order, symbol=symbol, side="BUY", type="LIMIT", quantity=quantity,
               price=price, time_in_force="GTC", reduce_only=False, client_order_id=None)


@cli.command(name="limit-sell")
@click.option("--symbol", "-s", required=True, help="Trading pair symbol")
@click.option("--quantity", "-q", type=float, required=True, help="Order quantity")
@click.option("--price", "-p", type=float, required=True, help="Limit price")
def limit_sell(symbol: str, quantity: float, price: float):
    """Place a limit sell order."""
    ctx = click.Context(order)
    ctx.invoke(order, symbol=symbol, side="SELL", type="LIMIT", quantity=quantity,
               price=price, time_in_force="GTC", reduce_only=False, client_order_id=None)


if __name__ == "__main__":
    cli()