"""
validators.py - Input validation for trading orders.

Validates all user-supplied parameters before any API call is made,
providing clear, actionable error messages on failure.
"""

from typing import Optional
from bot.logging_config import setup_logger

logger = setup_logger("validators")

# Binance Futures Testnet supported symbols (common subset)
VALID_SYMBOLS = {
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "ADAUSDT", "XRPUSDT",
    "SOLUSDT", "DOGEUSDT", "DOTUSDT", "LTCUSDT", "LINKUSDT",
    "MATICUSDT", "AVAXUSDT", "UNIUSDT", "ATOMUSDT", "TRXUSDT",
}

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"}

# Min quantity constraints (approximate, for validation only)
MIN_QUANTITIES = {
    "BTCUSDT": 0.001,
    "ETHUSDT": 0.001,
    "DEFAULT": 0.001,
}


class ValidationError(ValueError):
    """Raised when user input fails validation checks."""
    pass


def validate_symbol(symbol: str) -> str:
    """
    Validate and normalize the trading symbol.

    Args:
        symbol: Trading pair string (e.g., 'btcusdt', 'BTCUSDT').

    Returns:
        Uppercased, validated symbol string.

    Raises:
        ValidationError: If the symbol is not supported.
    """
    normalized = symbol.strip().upper()
    if normalized not in VALID_SYMBOLS:
        suggestion = ", ".join(sorted(VALID_SYMBOLS))
        raise ValidationError(
            f"Invalid symbol '{symbol}'. Supported symbols: {suggestion}"
        )
    logger.debug("Symbol validated: %s", normalized)
    return normalized


def validate_side(side: str) -> str:
    """
    Validate the order side (BUY or SELL).

    Args:
        side: Order direction string.

    Returns:
        Uppercased, validated side string.

    Raises:
        ValidationError: If side is not BUY or SELL.
    """
    normalized = side.strip().upper()
    if normalized not in VALID_SIDES:
        raise ValidationError(
            f"Invalid side '{side}'. Must be one of: {', '.join(VALID_SIDES)}"
        )
    logger.debug("Side validated: %s", normalized)
    return normalized


def validate_order_type(order_type: str) -> str:
    """
    Validate the order type.

    Args:
        order_type: Order type string (MARKET, LIMIT, STOP_MARKET, STOP_LIMIT).

    Returns:
        Uppercased, validated order type string.

    Raises:
        ValidationError: If the order type is not recognized.
    """
    normalized = order_type.strip().upper()
    if normalized not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. Must be one of: {', '.join(VALID_ORDER_TYPES)}"
        )
    logger.debug("Order type validated: %s", normalized)
    return normalized


def validate_quantity(quantity: float, symbol: str = "DEFAULT") -> float:
    """
    Validate that the order quantity is positive and meets minimum requirements.

    Args:
        quantity: Number of contracts/coins to trade.
        symbol: Trading symbol (used for symbol-specific min qty checks).

    Returns:
        Validated float quantity.

    Raises:
        ValidationError: If quantity is invalid.
    """
    if not isinstance(quantity, (int, float)):
        raise ValidationError(f"Quantity must be a number, got: {type(quantity).__name__}")
    if quantity <= 0:
        raise ValidationError(f"Quantity must be positive, got: {quantity}")

    min_qty = MIN_QUANTITIES.get(symbol.upper(), MIN_QUANTITIES["DEFAULT"])
    if quantity < min_qty:
        raise ValidationError(
            f"Quantity {quantity} is below minimum required {min_qty} for {symbol}"
        )
    logger.debug("Quantity validated: %s", quantity)
    return float(quantity)


def validate_price(price: Optional[float], order_type: str) -> Optional[float]:
    """
    Validate price based on the order type.

    MARKET orders do not need a price.
    LIMIT and STOP_LIMIT orders require a positive price.

    Args:
        price: The limit/stop price.
        order_type: The order type ('MARKET', 'LIMIT', etc.).

    Returns:
        Validated float price, or None for MARKET/STOP_MARKET orders.

    Raises:
        ValidationError: If price is required but missing or invalid.
    """
    price_required_types = {"LIMIT", "STOP_LIMIT"}

    if order_type.upper() in price_required_types:
        if price is None:
            raise ValidationError(
                f"Price is required for {order_type} orders. Use --price <value>"
            )
        if not isinstance(price, (int, float)):
            raise ValidationError(f"Price must be a number, got: {type(price).__name__}")
        if price <= 0:
            raise ValidationError(f"Price must be positive, got: {price}")
        logger.debug("Price validated: %s", price)
        return float(price)

    if price is not None:
        logger.warning(
            "Price %s provided for %s order — it will be ignored by the exchange.",
            price,
            order_type,
        )
    return price


def validate_stop_price(stop_price: Optional[float], order_type: str) -> Optional[float]:
    """
    Validate stop price for STOP_MARKET and STOP_LIMIT orders.

    Args:
        stop_price: The trigger/stop price.
        order_type: The order type.

    Returns:
        Validated float stop price or None.

    Raises:
        ValidationError: If stop price is required but missing or invalid.
    """
    stop_types = {"STOP_MARKET", "STOP_LIMIT"}

    if order_type.upper() in stop_types:
        if stop_price is None:
            raise ValidationError(
                f"--stop-price is required for {order_type} orders."
            )
        if stop_price <= 0:
            raise ValidationError(f"Stop price must be positive, got: {stop_price}")
        logger.debug("Stop price validated: %s", stop_price)
        return float(stop_price)

    return None


def validate_all(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
) -> dict:
    """
    Run all validations and return a clean, validated parameters dict.

    Args:
        symbol: Trading pair.
        side: BUY or SELL.
        order_type: MARKET, LIMIT, STOP_MARKET, or STOP_LIMIT.
        quantity: Order quantity.
        price: Limit price (required for LIMIT/STOP_LIMIT).
        stop_price: Stop trigger price (required for STOP_MARKET/STOP_LIMIT).

    Returns:
        Dict with validated parameters ready to pass to the API client.

    Raises:
        ValidationError: On any validation failure.
    """
    logger.debug(
        "Validating inputs — symbol=%s side=%s type=%s qty=%s price=%s stop=%s",
        symbol, side, order_type, quantity, price, stop_price,
    )

    validated = {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity": validate_quantity(quantity, symbol),
        "price": validate_price(price, order_type),
        "stop_price": validate_stop_price(stop_price, order_type),
    }

    logger.info(
        "Validation passed — %s %s %s qty=%s",
        validated["symbol"],
        validated["side"],
        validated["order_type"],
        validated["quantity"],
    )
    return validated
