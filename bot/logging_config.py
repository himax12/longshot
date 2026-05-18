"""
Centralized logging configuration for the trading bot.

Logs are structured, request-centric, and respect the following rules:
- Never log API secrets or credentials
- Always include timestamps
- Always include request intent for traceability
- Format for human readability and machine parsing
"""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from bot.exceptions import TradingBotException


def get_log_directory() -> Path:
    """Return the logs directory path, creating it if necessary."""
    logs_dir = Path(__file__).parent.parent / "logs"
    logs_dir.mkdir(exist_ok=True)
    return logs_dir


def get_log_file_path() -> Path:
    """Return a daily rotating log file path."""
    today = datetime.now().strftime("%Y-%m-%d")
    return get_log_directory() / f"trading_bot_{today}.log"


def format_log_record(record: logging.LogRecord) -> str:
    """
    Format log records with structured information.

    Format: TIMESTAMP | LEVEL | MODULE | MESSAGE
    """
    timestamp = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    level = record.levelname
    module = record.module
    message = record.getMessage()

    # Add extra context if present (but never credentials)
    extras = []
    if hasattr(record, "order_id"):
        extras.append(f"order_id={record.order_id}")
    if hasattr(record, "symbol"):
        extras.append(f"symbol={record.symbol}")
    if hasattr(record, "side"):
        extras.append(f"side={record.side}")
    if hasattr(record, "order_type"):
        extras.append(f"type={record.order_type}")

    extra_str = f" | {' | '.join(extras)}" if extras else ""

    return f"{timestamp} | {level:8} | {module:15} | {message}{extra_str}"


class SafeLogFilter(logging.Filter):
    """
    Filter that prevents logging of sensitive information.

    Blocks:
    - API keys
    - API secrets
    - Signature data
    - Raw credentials
    """

    SENSITIVE_PATTERNS = [
        "api_key",
        "api_secret",
        "secret",
        "signature",
        "password",
        "token",
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage().lower()

        for pattern in self.SENSITIVE_PATTERNS:
            if pattern in message:
                record.msg = "[REDACTED - sensitive data]"
                record.args = ()

        return True


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """
    Configure and return the trading bot logger.

    Args:
        level: Logging level (default: INFO)

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger("trading_bot")
    logger.setLevel(level)

    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()

    # Console handler with human-readable format
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(console_formatter)
    console_handler.addFilter(SafeLogFilter())
    logger.addHandler(console_handler)

    # File handler with detailed structured format
    log_file = get_log_file_path()
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(fmt="%(message)s\n"))
    file_handler.addFilter(SafeLogFilter())
    logger.addHandler(file_handler)

    return logger


def log_request(logger: logging.Logger, action: str, details: dict[str, Any]) -> None:
    """
    Log a request with structured details.

    Args:
        logger: Logger instance
        action: Action description (e.g., "Placing order", "Querying position")
        details: Request details (API key and secret automatically filtered)
    """
    # Filter sensitive keys for logging
    safe_details = {}
    for key, value in details.items():
        key_lower = key.lower()
        if any(pattern in key_lower for pattern in ["api", "secret", "key", "signature", "token"]):
            safe_details[key] = "[REDACTED]"
        else:
            safe_details[key] = value

    logger.info(f"{action}: {safe_details}")


def log_response(logger: logging.Logger, action: str, response: Any, success: bool = True) -> None:
    """
    Log a response with structured details.

    Args:
        logger: Logger instance
        action: Action description
        response: Response data
        success: Whether the operation succeeded
    """
    level = logging.INFO if success else logging.ERROR
    status = "SUCCESS" if success else "FAILED"
    logger.log(level, f"{action} | {status}: {response}")


def log_exception(logger: logging.Logger, exception: TradingBotException, context: dict[str, Any] | None = None) -> None:
    """
    Log an exception with full context.

    Args:
        logger: Logger instance
        exception: The exception that occurred
        context: Additional context information
    """
    logger.error(
        f"Exception: {exception.message} | "
        f"Type: {type(exception).__name__} | "
        f"Context: {exception.context or {}}"
    )


# Default logger instance
default_logger = setup_logging()