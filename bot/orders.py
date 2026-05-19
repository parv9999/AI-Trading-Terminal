"""
orders.py - High-level order placement logic.

Bridges the validated user inputs (from validators.py)
and the raw API calls (from client.py).

Responsibilities:
  - Building the final order payload
  - Formatting and printing order summaries to the console
  - Returning structured dicts for JSON report generation
"""

from typing import Optional
from bot.client import BinanceClient, BinanceAPIError, NetworkError
from bot.validators import validate_all, ValidationError
from bot.logging_config import setup_logger

logger = setup_logger("orders")

# ── Console Colors (ANSI escape codes — degrade gracefully on Windows) ────────
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def _fmt(label: str, value: str, color: str = CYAN) -> str:
    """Format a key-value line for console output."""
    return f"  {BOLD}{label:<20}{RESET}{color}{value}{RESET}"


def print_order_summary(params: dict) -> None:
    """Print the order request summary before submission."""
    print(f"\n{BOLD}{'─' * 50}{RESET}")
    print(f"{BOLD}  ORDER REQUEST SUMMARY{RESET}")
    print(f"{BOLD}{'─' * 50}{RESET}")
    print(_fmt("Symbol:", params["symbol"]))
    print(_fmt("Side:", params["side"], GREEN if params["side"] == "BUY" else RED))
    print(_fmt("Order Type:", params["order_type"]))
    print(_fmt("Quantity:", str(params["quantity"])))
    if params.get("price"):
        print(_fmt("Limit Price:", str(params["price"])))
    if params.get("stop_price"):
        print(_fmt("Stop Price:", str(params["stop_price"])))
    print(f"{BOLD}{'─' * 50}{RESET}\n")


def print_order_response(response: dict) -> None:
    """Print the order response details after submission."""
    status = response.get("status", "UNKNOWN")
    color = GREEN if status in ("FILLED", "NEW") else YELLOW

    print(f"\n{BOLD}{'─' * 50}{RESET}")
    print(f"{GREEN}{BOLD}  ✓ ORDER PLACED SUCCESSFULLY{RESET}")
    print(f"{BOLD}{'─' * 50}{RESET}")
    print(_fmt("Order ID:", str(response.get("orderId", "N/A"))))
    print(_fmt("Status:", status, color))
    print(_fmt("Symbol:", response.get("symbol", "N/A")))
    print(_fmt("Side:", response.get("side", "N/A")))
    print(_fmt("Type:", response.get("type", "N/A")))
    print(_fmt("Orig Qty:", str(response.get("origQty", "N/A"))))
    print(_fmt("Executed Qty:", str(response.get("executedQty", "N/A"))))
    avg_price = response.get("avgPrice", "0")
    print(_fmt("Avg Price:", avg_price if avg_price != "0" else "pending"))
    print(_fmt("Time In Force:", response.get("timeInForce", "N/A")))
    print(f"{BOLD}{'─' * 50}{RESET}\n")


def print_error(message: str) -> None:
    """Print a red error message to console."""
    print(f"\n{RED}{BOLD}  ✗ ERROR: {message}{RESET}\n")


# ── Core Order Functions ──────────────────────────────────────────────────────

def place_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
    reduce_only: bool = False,
    dry_run: bool = False,
) -> dict:
    """
    Validate inputs, place an order, and return a structured result dict.

    This is the single entry point for all order types. It:
      1. Validates all inputs via validators.validate_all()
      2. Prints the request summary
      3. (Optional) dry-run mode — skips API call
      4. Calls client.place_order()
      5. Prints the response summary
      6. Returns a structured result dict

    Args:
        client:      Authenticated BinanceClient instance.
        symbol:      Trading pair (e.g., 'BTCUSDT').
        side:        'BUY' or 'SELL'.
        order_type:  'MARKET', 'LIMIT', 'STOP_MARKET', 'STOP_LIMIT'.
        quantity:    Number of contracts.
        price:       Limit/stop-limit price.
        stop_price:  Stop trigger price for stop orders.
        reduce_only: Only reduce existing position if True.
        dry_run:     If True, validate and print but do NOT submit the order.

    Returns:
        dict with keys:
          - success (bool)
          - params (validated input dict)
          - response (Binance response dict, or None on error/dry-run)
          - error (error message string, or None)

    Raises:
        Does NOT raise — all exceptions are caught and returned in the result dict.
    """
    result = {
        "success": False,
        "params": {},
        "response": None,
        "error": None,
    }

    # ── Step 1: Validate ──────────────────────────────────────────────────────
    try:
        validated = validate_all(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
        result["params"] = validated
    except ValidationError as exc:
        msg = str(exc)
        print_error(msg)
        logger.error("Validation failed: %s", msg)
        result["error"] = msg
        return result

    # ── Step 2: Print Request Summary ─────────────────────────────────────────
    print_order_summary(validated)

    # ── Step 3: Dry Run ───────────────────────────────────────────────────────
    if dry_run:
        print(f"{YELLOW}{BOLD}  [DRY RUN] Order NOT submitted to exchange.{RESET}\n")
        logger.info("Dry run — order not submitted.")
        result["success"] = True
        return result

    # ── Step 4: Place Order ───────────────────────────────────────────────────
    try:
        response = client.place_order(
            symbol=validated["symbol"],
            side=validated["side"],
            order_type=validated["order_type"],
            quantity=validated["quantity"],
            price=validated.get("price"),
            stop_price=validated.get("stop_price"),
            reduce_only=reduce_only,
        )
    except ValidationError as exc:
        msg = str(exc)
        print_error(msg)
        logger.error("Validation error during placement: %s", msg)
        result["error"] = msg
        return result
    except BinanceAPIError as exc:
        print_error(str(exc))
        logger.error("API error during order placement: %s", exc)
        result["error"] = str(exc)
        return result
    except NetworkError as exc:
        msg = f"Network failure: {exc}"
        print_error(msg)
        logger.error(msg)
        result["error"] = msg
        return result
    except Exception as exc:
        msg = f"Unexpected error: {exc}"
        print_error(msg)
        logger.exception("Unexpected error during order placement")
        result["error"] = msg
        return result

    # ── Step 5: Print Response ─────────────────────────────────────────────────
    print_order_response(response)
    result["success"] = True
    result["response"] = response
    return result


def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    reduce_only: bool = False,
    dry_run: bool = False,
) -> dict:
    """Convenience wrapper for MARKET orders."""
    return place_order(
        client=client,
        symbol=symbol,
        side=side,
        order_type="MARKET",
        quantity=quantity,
        reduce_only=reduce_only,
        dry_run=dry_run,
    )


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    reduce_only: bool = False,
    dry_run: bool = False,
) -> dict:
    """Convenience wrapper for LIMIT orders."""
    return place_order(
        client=client,
        symbol=symbol,
        side=side,
        order_type="LIMIT",
        quantity=quantity,
        price=price,
        reduce_only=reduce_only,
        dry_run=dry_run,
    )


def place_stop_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    stop_price: float,
    price: Optional[float] = None,
    reduce_only: bool = False,
    dry_run: bool = False,
) -> dict:
    """
    Convenience wrapper for stop orders.

    Uses STOP_LIMIT if price is provided, STOP_MARKET otherwise.
    """
    order_type = "STOP_LIMIT" if price is not None else "STOP_MARKET"
    return place_order(
        client=client,
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        reduce_only=reduce_only,
        dry_run=dry_run,
    )
