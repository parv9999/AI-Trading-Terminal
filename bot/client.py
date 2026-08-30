"""
client.py - Binance Futures Testnet API client wrapper.

Handles:
  - HMAC-SHA256 request signing (required by Binance)
  - Authenticated GET / POST requests with retry logic
  - Full logging of every request, response, and error
  - Clean exception hierarchy for downstream error handling
"""

import hashlib
import hmac
import time
import urllib.parse
from typing import Any, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from bot.logging_config import setup_logger

logger = setup_logger("client")

# ── Constants ─────────────────────────────────────────────────────────────────
TESTNET_BASE_URL = "https://testnet.binancefuture.com"
API_VERSION = "/fapi/v1"
API_VERSION_V2 = "/fapi/v2"  # Some endpoints (e.g. account) moved to v2
DEFAULT_TIMEOUT = 10  # seconds
MAX_RETRIES = 3
BACKOFF_FACTOR = 0.5


# ── Custom Exceptions ─────────────────────────────────────────────────────────
class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, status_code: int, error_code: int, message: str):
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        super().__init__(f"[HTTP {status_code}] Binance Error {error_code}: {message}")


class NetworkError(ConnectionError):
    """Raised on network-level failures (timeout, DNS, etc.)."""
    pass


class AuthenticationError(BinanceAPIError):
    """Raised specifically for auth/signature errors (codes -1100, -2014, etc.)."""
    pass


# ── Retry Session Factory ─────────────────────────────────────────────────────
def _build_session() -> requests.Session:
    """
    Build a requests.Session with automatic retry on transient failures.

    Retries on:
      - 429 (rate limit), 500, 502, 503, 504 (server errors)
      - Connection/read errors
    """
    session = requests.Session()
    retry_strategy = Retry(
        total=MAX_RETRIES,
        backoff_factor=BACKOFF_FACTOR,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST", "DELETE"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


# ── BinanceClient ─────────────────────────────────────────────────────────────
class BinanceClient:
    """
    Thin wrapper around the Binance Futures Testnet REST API.

    Responsibilities:
      - Signing requests with HMAC-SHA256
      - Injecting API key headers
      - Logging all outbound requests and inbound responses
      - Mapping HTTP/API errors to typed Python exceptions
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = TESTNET_BASE_URL):
        """
        Initialise the client.

        Args:
            api_key:    Binance Testnet API key.
            api_secret: Binance Testnet API secret (used for HMAC signing).
            base_url:   Base URL override (useful for mocking in tests).
        """
        if not api_key or not api_secret:
            raise AuthenticationError(0, 0, "API key and secret must not be empty.")

        self.api_key = api_key
        self._api_secret = api_secret.encode()  # bytes for hmac
        self.base_url = base_url.rstrip("/")
        self._session = _build_session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/json",
            }
        )
        self.time_offset = 0
        logger.info("BinanceClient initialised — base_url=%s", self.base_url)
        self.sync_time()

    # ── Signing ───────────────────────────────────────────────────────────────
    def _sign(self, params: dict) -> dict:
        """
        Add a timestamp and HMAC-SHA256 signature to a parameter dict.

        Binance requires:
          1. A 'timestamp' field (Unix ms)
          2. A 'signature' field = HMAC_SHA256(secret, query_string)
        """
        params["timestamp"] = int(time.time() * 1000) + getattr(self, 'time_offset', 0)
        query_string = urllib.parse.urlencode(params)
        signature = hmac.new(
            self._api_secret,
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    # ── Raw HTTP Helpers ──────────────────────────────────────────────────────
    def _get(self, endpoint: str, params: Optional[dict] = None, signed: bool = True) -> Any:
        """
        Issue a signed GET request and return the parsed JSON body.

        Args:
            endpoint: API endpoint path (e.g., '/order').
            params:   Query parameters dict.
            signed:   Whether to add timestamp + signature.

        Returns:
            Parsed JSON response as a Python dict or list.

        Raises:
            BinanceAPIError, NetworkError
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{self.base_url}{API_VERSION}{endpoint}"
        logger.debug("GET %s  params=%s", url, {k: v for k, v in params.items() if k != "signature"})

        try:
            response = self._session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
        except requests.exceptions.Timeout:
            raise NetworkError(f"GET {endpoint} timed out after {DEFAULT_TIMEOUT}s")
        except requests.exceptions.ConnectionError as exc:
            raise NetworkError(f"Connection failed for GET {endpoint}: {exc}")

        return self._handle_response(response, "GET", endpoint)

    def _delete(self, endpoint: str, params: Optional[dict] = None, signed: bool = True) -> Any:
        """
        Issue a signed DELETE request and return the parsed JSON body.

        Args:
            endpoint: API endpoint path.
            params:   Query parameters dict.
            signed:   Whether to add timestamp + signature.

        Returns:
            Parsed JSON response.

        Raises:
            BinanceAPIError, NetworkError
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{self.base_url}{API_VERSION}{endpoint}"
        logger.debug("DELETE %s  params=%s", url, {k: v for k, v in params.items() if k != "signature"})

        try:
            response = self._session.delete(url, params=params, timeout=DEFAULT_TIMEOUT)
        except requests.exceptions.Timeout:
            raise NetworkError(f"DELETE {endpoint} timed out after {DEFAULT_TIMEOUT}s")
        except requests.exceptions.ConnectionError as exc:
            raise NetworkError(f"Connection failed for DELETE {endpoint}: {exc}")

        return self._handle_response(response, "DELETE", endpoint)

    def _post(self, endpoint: str, params: Optional[dict] = None, signed: bool = True) -> Any:
        """
        Issue a signed POST request and return the parsed JSON body.

        Args:
            endpoint: API endpoint path.
            params:   Form parameters dict.
            signed:   Whether to add timestamp + signature.

        Returns:
            Parsed JSON response.

        Raises:
            BinanceAPIError, NetworkError
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{self.base_url}{API_VERSION}{endpoint}"
        logger.debug("POST %s  params=%s", url, {k: v for k, v in params.items() if k != "signature"})

        try:
            response = self._session.post(url, data=params, timeout=DEFAULT_TIMEOUT)
        except requests.exceptions.Timeout:
            raise NetworkError(f"POST {endpoint} timed out after {DEFAULT_TIMEOUT}s")
        except requests.exceptions.ConnectionError as exc:
            raise NetworkError(f"Connection failed for POST {endpoint}: {exc}")

        return self._handle_response(response, "POST", endpoint)

    # ── Response Handler ──────────────────────────────────────────────────────
    def _handle_response(self, response: requests.Response, method: str, endpoint: str) -> Any:
        """
        Parse and validate a Binance API response.

        Logs the full response body at DEBUG level.
        Maps non-2xx status codes to typed exceptions.

        Args:
            response: Raw requests.Response object.
            method:   HTTP method string (for logging).
            endpoint: API endpoint (for logging).

        Returns:
            Parsed JSON body.

        Raises:
            BinanceAPIError, AuthenticationError
        """
        logger.debug(
            "%s %s → HTTP %s | body=%s",
            method, endpoint, response.status_code, response.text[:500],
        )

        try:
            data = response.json()
        except ValueError:
            raise BinanceAPIError(
                response.status_code, -1, f"Non-JSON response: {response.text[:200]}"
            )

        if response.status_code == 200:
            logger.debug("Request successful: %s %s", method, endpoint)
            return data

        # Binance returns {"code": <negative int>, "msg": "<description>"}
        error_code = data.get("code", -1)
        message = data.get("msg", "Unknown error")

        logger.error(
            "%s %s failed — HTTP %s | code=%s | msg=%s",
            method, endpoint, response.status_code, error_code, message,
        )

        # Auth-specific codes
        if error_code in (-2014, -2015, -1100, -1022):
            raise AuthenticationError(response.status_code, error_code, message)

        raise BinanceAPIError(response.status_code, error_code, message)

    # ── Public API Methods ────────────────────────────────────────────────────
    def get_server_time(self) -> int:
        """
        Fetch the Binance server timestamp (ms since epoch).

        Useful for verifying connectivity and clock sync.

        Returns:
            Server time as int (milliseconds).
        """
        data = self._get("/time", signed=False)
        server_time = data["serverTime"]
        logger.info("Server time: %s ms", server_time)
        return server_time

    def sync_time(self) -> None:
        """
        Synchronise local time offset with Binance server time to prevent
        HTTP 400 -1021 Timestamp errors on signed requests.
        """
        server_time = self.get_server_time()
        local_time = int(time.time() * 1000)
        self.time_offset = server_time - local_time
        logger.info("Time synced. Offset adjusted by: %s ms", self.time_offset)

    def get_account_info(self) -> dict:
        """
        Retrieve futures account information including balances.

        NOTE: Binance moved this endpoint to /fapi/v2/account in 2023.

        Returns:
            Dict with account details from Binance.
        """
        # Use v2 endpoint directly (bypasses the default API_VERSION prefix)
        params = self._sign({})
        url = f"{self.base_url}{API_VERSION_V2}/account"
        logger.debug("GET %s", url)
        try:
            response = self._session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
        except requests.exceptions.Timeout:
            raise NetworkError(f"GET /account timed out after {DEFAULT_TIMEOUT}s")
        except requests.exceptions.ConnectionError as exc:
            raise NetworkError(f"Connection failed for GET /account: {exc}")
        data = self._handle_response(response, "GET", "/fapi/v2/account")
        logger.info(
            "Account info retrieved — totalWalletBalance=%s USDT",
            data.get("totalWalletBalance", "N/A"),
        )
        return data

    def get_exchange_info(self) -> dict:
        """
        Retrieve exchange trading rules and symbol filters.

        Returns:
            Dict with exchange info and symbol list.
        """
        return self._get("/exchangeInfo", signed=False)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> dict:
        """
        Place a new order on Binance Futures Testnet.

        Args:
            symbol:        Trading pair (e.g., 'BTCUSDT').
            side:          'BUY' or 'SELL'.
            order_type:    'MARKET', 'LIMIT', 'STOP_MARKET', 'STOP_LIMIT'.
            quantity:      Number of contracts.
            price:         Limit price (required for LIMIT / STOP_LIMIT).
            stop_price:    Stop trigger price (required for STOP_MARKET / STOP_LIMIT).
            time_in_force: 'GTC', 'IOC', 'FOK' (ignored for MARKET orders).
            reduce_only:   If True, order only reduces existing position.

        Returns:
            Full order response dict from Binance.

        Raises:
            BinanceAPIError, NetworkError
        """
        params: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if order_type in ("LIMIT", "STOP_LIMIT"):
            params["price"] = price
            params["timeInForce"] = time_in_force

        if order_type in ("STOP_MARKET", "STOP_LIMIT") and stop_price is not None:
            params["stopPrice"] = stop_price

        if reduce_only:
            params["reduceOnly"] = "true"

        logger.info(
            "Placing order — %s %s %s qty=%s price=%s stop=%s",
            symbol, side, order_type, quantity, price, stop_price,
        )

        response = self._post("/order", params=params)

        logger.info(
            "Order placed ✓ — orderId=%s status=%s executedQty=%s avgPrice=%s",
            response.get("orderId"),
            response.get("status"),
            response.get("executedQty"),
            response.get("avgPrice"),
        )
        return response

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """
        Retrieve all open orders, optionally filtered by symbol.

        Args:
            symbol: Trading pair filter (optional).

        Returns:
            List of open order dicts.
        """
        params = {}
        if symbol:
            params["symbol"] = symbol
        orders = self._get("/openOrders", params=params)
        logger.info("Open orders retrieved: %d orders", len(orders))
        return orders

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """
        Cancel an open order by orderId.

        Args:
            symbol:   Trading pair.
            order_id: Binance order ID.

        Returns:
            Cancellation response dict.
        """
        params = {"symbol": symbol, "orderId": order_id}
        response = self._delete("/order", params=params)
        logger.info("Order cancelled — orderId=%s", order_id)
        return response

    def get_positions(self, symbol: Optional[str] = None) -> list:
        """
        Retrieve open futures positions using /fapi/v2/positionRisk.

        Filters out positions with zero size so only active trades are returned.

        Args:
            symbol: Optional symbol filter (e.g. 'BTCUSDT').

        Returns:
            List of position dicts containing:
              symbol, positionAmt, entryPrice, markPrice,
              unRealizedProfit, liquidationPrice, leverage, positionSide
        """
        params = self._sign({"symbol": symbol} if symbol else {})
        url = f"{self.base_url}{API_VERSION_V2}/positionRisk"
        logger.debug("GET %s", url)
        try:
            response = self._session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
        except requests.exceptions.Timeout:
            raise NetworkError(f"GET /positionRisk timed out after {DEFAULT_TIMEOUT}s")
        except requests.exceptions.ConnectionError as exc:
            raise NetworkError(f"Connection failed for GET /positionRisk: {exc}")

        data = self._handle_response(response, "GET", "/fapi/v2/positionRisk")

        # Filter only active positions (positionAmt != 0)
        active = [p for p in data if float(p.get("positionAmt", 0)) != 0]
        logger.info("Positions retrieved: %d active", len(active))
        return active
