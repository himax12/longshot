"""
Binance Futures API client.

Handles:
- HMAC SHA256, RSA, and Ed25519 signature generation
- Authenticated API request dispatch
- Exchange communication
- Response interpretation

Forbidden:
- CLI parsing
- presentation logic
- validation orchestration
"""

import base64
import hashlib
import hmac
import time
from enum import Enum
from pathlib import Path
from typing import Any

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, ec, ed25519
from cryptography.hazmat.primitives.serialization import load_pem_private_key

from bot.exceptions import (
    AuthenticationError,
    ExchangeRejectionError,
    NetworkError,
    TimeoutAmbiguityError,
    ValidationError,
)
from bot.logging_config import default_logger, log_request, log_response


class KeyType(Enum):
    """API key authentication type."""
    HMAC_SHA256 = "HMAC_SHA256"
    RSA_SHA256 = "RSA_SHA256"
    ED25519 = "ED25519"


class BinanceFuturesClient:
    """
    Binance Futures API client with multi-key authentication support.

    Supports:
    - HMAC SHA256 (symmetric secret)
    - RSA SHA256 (asymmetric private key)
    - Ed25519 (asymmetric private key)

    Handles request signing, dispatch, and response interpretation
    according to Binance Futures testnet API specification.
    """

    def __init__(self, config: "APIConfig"):
        """
        Initialize the client with API configuration.

        Args:
            config: API configuration with credentials and endpoint
        """
        self.config = config
        self.endpoint = config.testnet_endpoint.rstrip("/")
        self.logger = default_logger

        # Determine key type and load appropriate signer
        self.key_type = self._detect_key_type(config)
        self._signer = self._load_signer()

    def _detect_key_type(self, config: "APIConfig") -> KeyType:
        """
        Detect the authentication key type from configuration.

        Args:
            config: API configuration

        Returns:
            Detected KeyType
        """
        # Check if api_secret is a file path
        if config.api_secret:
            secret = config.api_secret.strip()
            if secret.startswith("-----BEGIN"):
                # It's a PEM-encoded private key
                if "EC PRIVATE KEY" in secret or " PRIVATE KEY" in secret and "RSA" not in secret:
                    # Check if it's Ed25519 by尝试loading it
                    try:
                        key = load_pem_private_key(secret.encode(), password=None)
                        if isinstance(key, ed25519.Ed25519PrivateKey):
                            return KeyType.ED25519
                    except Exception:
                        pass
                    # Try RSA
                    return KeyType.RSA_SHA256

        return KeyType.HMAC_SHA256

    def _load_signer(self) -> callable:
        """
        Load the appropriate signing function based on key type.

        Returns:
            Callable that takes query_string and returns signature
        """
        secret = self.config.api_secret.strip()

        if self.key_type == KeyType.HMAC_SHA256:
            def hmac_signer(query_string: str) -> str:
                return hmac.new(
                    secret.encode("utf-8"),
                    query_string.encode("utf-8"),
                    hashlib.sha256
                ).hexdigest()
            return hmac_signer

        elif self.key_type == KeyType.RSA_SHA256:
            # Load RSA private key from PEM string
            private_key = load_pem_private_key(
                secret.encode("utf-8"),
                password=None
            )
            def rsa_signer(query_string: str) -> str:
                signature = private_key.sign(
                    query_string.encode("utf-8"),
                    padding.PKCS1v15(),
                    hashes.SHA256()
                )
                return base64.b64encode(signature).decode("utf-8")
            return rsa_signer

        elif self.key_type == KeyType.ED25519:
            # Load Ed25519 private key from PEM string
            private_key = load_pem_private_key(
                secret.encode("utf-8"),
                password=None
            )
            def ed25519_signer(query_string: str) -> str:
                signature = private_key.sign(query_string.encode("ascii"))
                return base64.b64encode(signature).decode("utf-8")
            return ed25519_signer

        else:
            raise ValidationError(
                message=f"Unsupported key type: {self.key_type}",
                field="api_secret"
            )

    def _generate_signature(self, query_string: str) -> str:
        """
        Generate signature for request authentication.

        Args:
            query_string: URL-encoded query string of parameters

        Returns:
            Signature string (hex for HMAC, base64 for RSA/Ed25519)
        """
        return self._signer(query_string)

    def _build_query_string(self, params: dict[str, Any]) -> str:
        """
        Build URL-encoded query string from parameters.

        Args:
            params: Dictionary of parameter key-value pairs

        Returns:
            URL-encoded query string with timestamp and signature
        """
        # Add timestamp and recv_window to params
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = self.config.recv_window

        # Build query string (sorted for consistency)
        query_parts = []
        for key in sorted(params.keys()):
            value = params[key]
            if value is not None:
                query_parts.append(f"{key}={value}")

        query_string = "&".join(query_parts)
        return query_string

    def _sign_request(self, params: dict[str, Any]) -> tuple[str, str]:
        """
        Sign request parameters with appropriate algorithm.

        Args:
            params: Dictionary of parameter key-value pairs

        Returns:
            Tuple of (query_string, signature)
        """
        query_string = self._build_query_string(params)
        signature = self._generate_signature(query_string)
        return query_string, signature

    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        signed: bool = True,
        timeout: int = 10,
    ) -> dict[str, Any]:
        """
        Make an authenticated request to Binance API.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            params: Request parameters
            signed: Whether the endpoint requires signature
            timeout: Request timeout in seconds

        Returns:
            Parsed JSON response

        Raises:
            AuthenticationError: If API credentials are invalid
            ExchangeRejectionError: If Binance rejects the request
            NetworkError: If network communication fails
            TimeoutAmbiguityError: If request times out
        """
        url = f"{self.endpoint}{endpoint}"
        params = params or {}

        # Sign the request if required
        if signed:
            query_string, signature = self._sign_request(params)
            url_with_params = f"{url}?{query_string}&signature={signature}"
        else:
            query_string = self._build_query_string(params)
            url_with_params = f"{url}?{query_string}"

        # Prepare headers
        headers = {
            "X-MBX-APIKEY": self.config.api_key,
            "Content-Type": "application/json",
        }

        # Log the request (without sensitive data)
        self.logger.debug(f"Making {method} request to {url}")
        log_request(self.logger, f"{method} {endpoint}", {
            k: v for k, v in params.items()
            if k.lower() not in ("signature",)
        })

        try:
            if method == "GET":
                response = requests.get(url_with_params, headers=headers, timeout=timeout)
            elif method == "POST":
                response = requests.post(url_with_params, headers=headers, timeout=timeout)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

        except requests.Timeout:
            raise TimeoutAmbiguityError(
                message=f"Request timed out after {timeout} seconds",
                context={"method": method, "endpoint": endpoint}
            )
        except requests.ConnectionError as e:
            raise NetworkError(
                message=f"Connection failed: {str(e)}",
                original_error=e,
                context={"method": method, "endpoint": endpoint}
            )
        except requests.RequestException as e:
            raise NetworkError(
                message=f"Request failed: {str(e)}",
                original_error=e,
                context={"method": method, "endpoint": endpoint}
            )

        # Parse response
        try:
            response_data = response.json()
        except ValueError:
            raise NetworkError(
                message="Invalid JSON response from exchange",
                context={"status_code": response.status_code, "text": response.text[:500]}
            )

        # Check for API errors
        if response.status_code != 200:
            self._handle_error_response(response, response_data)

        # Log successful response
        log_response(self.logger, f"{method} {endpoint}", response_data, success=True)

        return response_data

    def _handle_error_response(self, response: requests.Response, data: dict[str, Any]) -> None:
        """
        Handle Binance API error responses.

        Args:
            response: HTTP response object
            data: Parsed JSON response data

        Raises:
            AuthenticationError: If credentials are invalid
            ExchangeRejectionError: If Binance rejects the request
        """
        code = data.get("code")
        msg = data.get("msg", "")

        # Check for authentication errors
        if response.status_code in (401, 403) or code in (-1022, -2014, -2015, -2019):
            raise AuthenticationError(
                message=f"Authentication failed: {msg}",
                context={"code": code, "status_code": response.status_code}
            )

        # General exchange rejection
        raise ExchangeRejectionError(
            message=f"Exchange rejected request: {msg}",
            exchange_code=str(code) if code else None,
            exchange_msg=msg,
            context={"status_code": response.status_code}
        )

    def place_order(self, order_params: dict[str, Any]) -> "OrderResponse":
        """
        Place an order on Binance Futures testnet.

        Args:
            order_params: Order parameters (symbol, side, type, quantity, price, etc.)

        Returns:
            OrderResponse with exchange acknowledgment

        Raises:
            ValidationError: If local validation fails
            AuthenticationError: If API credentials are invalid
            ExchangeRejectionError: If Binance rejects the order
            TimeoutAmbiguityError: If request times out
        """
        # Convert order params to API format
        api_params = {
            "symbol": order_params["symbol"],
            "side": order_params["side"].value,
            "type": order_params["type"].value,
            "quantity": str(order_params["quantity"]),
        }

        # Add optional parameters - only for LIMIT orders
        if order_params.get("price") is not None:
            api_params["price"] = str(order_params["price"])

        # timeInForce is only valid for LIMIT orders
        if order_params.get("time_in_force") and order_params.get("type", "").value == "LIMIT":
            api_params["timeInForce"] = order_params["time_in_force"].value

        if order_params.get("reduce_only"):
            api_params["reduceOnly"] = "true" if order_params["reduce_only"] else "false"

        if order_params.get("new_client_order_id"):
            api_params["newClientOrderId"] = order_params["new_client_order_id"]

        # Set response type to get full result
        api_params["newOrderRespType"] = "RESULT"

        self.logger.info(f"Placing order: {api_params}")

        # Make the request
        response_data = self._make_request("POST", "/fapi/v1/order", api_params)

        # Parse response into OrderResponse
        return self._parse_order_response(response_data)

    def _parse_order_response(self, response_data: dict[str, Any]) -> "OrderResponse":
        """Parse Binance order response into OrderResponse model."""
        from bot.models import OrderStatus
        status = None
        if response_data.get("status"):
            try:
                status = OrderStatus(response_data["status"])
            except ValueError:
                pass

        return OrderResponse(
            order_id=response_data.get("orderId"),
            symbol=response_data.get("symbol"),
            status=status,
            side=response_data.get("side"),
            type=response_data.get("type"),
            price=response_data.get("price"),
            orig_quantity=response_data.get("origQty"),
            executed_quantity=response_data.get("executedQty"),
            avg_price=response_data.get("avgPrice"),
            client_order_id=response_data.get("clientOrderId"),
            update_time=response_data.get("updateTime"),
            is_reduce_only=response_data.get("reduceOnly"),
        )

    def query_order(self, symbol: str, order_id: int | None = None, orig_client_order_id: str | None = None) -> "OrderResponse":
        """
        Query the status of an order.

        Args:
            symbol: Trading pair symbol
            order_id: Binance order ID
            orig_client_order_id: Client order ID

        Returns:
            OrderResponse with current order status

        Raises:
            AuthenticationError: If API credentials are invalid
            ExchangeRejectionError: If Binance cannot find the order
        """
        params = {"symbol": symbol}

        if order_id is not None:
            params["orderId"] = str(order_id)
        if orig_client_order_id is not None:
            params["origClientOrderId"] = orig_client_order_id

        response_data = self._make_request("GET", "/fapi/v1/order", params)
        return self._parse_order_response(response_data)

    def get_server_time(self) -> int:
        """
        Get current server time from Binance.

        Returns:
            Server timestamp in milliseconds
        """
        response = self._make_request("GET", "/fapi/v1/time", signed=False)
        return response["serverTime"]

    def get_account_info(self) -> dict[str, Any]:
        """
        Get account information.

        Returns:
            Account information dict

        Raises:
            AuthenticationError: If API credentials are invalid
        """
        return self._make_request("GET", "/fapi/v1/account")


# Import OrderResponse for type hints
from bot.models import OrderResponse