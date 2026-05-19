"""
cli.py - Command-line interface for the PrimeTrade Trading Bot.

Provides a clean CLI using Python's argparse with subcommands:
  - place    → place a single order (market, limit, stop)
  - account  → show account balance
  - orders   → list open orders
  - ping     → test connectivity to the testnet

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3000
  python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 60000
  python cli.py account
  python cli.py orders --symbol BTCUSDT
  python cli.py ping
"""

import argparse
import json
import os
import sys
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv

from bot.client import BinanceClient, BinanceAPIError, NetworkError, AuthenticationError
from bot.orders import place_order, print_error
from bot.logging_config import setup_logger

# Load .env file from project root (if present)
load_dotenv()

logger = setup_logger("cli")

# ── ANSI Colors ───────────────────────────────────────────────────────────────
BOLD = "\033[1m"
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
RESET = "\033[0m"

BANNER = f"""
{CYAN}{BOLD}
  ╔══════════════════════════════════════════════╗
  ║       PrimeTrade Bot — Futures Testnet       ║
  ║         Binance USDT-M Perpetuals            ║
  ╚══════════════════════════════════════════════╝
{RESET}"""


# ── Client Initialization ─────────────────────────────────────────────────────
def _get_client(args: argparse.Namespace) -> BinanceClient:
    """
    Initialise BinanceClient from CLI args or environment variables.

    Priority order:
      1. --api-key / --api-secret CLI flags
      2. BINANCE_API_KEY / BINANCE_API_SECRET env vars (or .env file)

    Args:
        args: Parsed argparse Namespace.

    Returns:
        Authenticated BinanceClient instance.

    Raises:
        SystemExit: If credentials are missing.
    """
    api_key = getattr(args, "api_key", None) or os.getenv("BINANCE_API_KEY", "")
    api_secret = getattr(args, "api_secret", None) or os.getenv("BINANCE_API_SECRET", "")

    if not api_key or not api_secret:
        print_error(
            "API credentials missing.\n"
            "  Set BINANCE_API_KEY and BINANCE_API_SECRET in your .env file,\n"
            "  or pass --api-key and --api-secret as CLI arguments."
        )
        sys.exit(1)

    try:
        return BinanceClient(api_key=api_key, api_secret=api_secret)
    except AuthenticationError as exc:
        print_error(str(exc))
        sys.exit(1)


# ── Subcommand Handlers ───────────────────────────────────────────────────────

def cmd_ping(args: argparse.Namespace) -> None:
    """Test connectivity to the Binance Futures Testnet."""
    client = _get_client(args)
    try:
        server_time = client.get_server_time()
        ts = datetime.fromtimestamp(server_time / 1000).strftime("%Y-%m-%d %H:%M:%S UTC")
        print(f"\n{GREEN}{BOLD}  ✓ Connected to Binance Futures Testnet{RESET}")
        print(f"  Server time: {CYAN}{ts}{RESET}\n")
        logger.info("Ping successful — server time: %s", ts)
    except (BinanceAPIError, NetworkError) as exc:
        print_error(str(exc))
        sys.exit(1)


def cmd_account(args: argparse.Namespace) -> None:
    """Display account balance and margin info."""
    client = _get_client(args)
    try:
        info = client.get_account_info()
        print(f"\n{BOLD}{'─' * 55}{RESET}")
        print(f"{BOLD}  ACCOUNT OVERVIEW{RESET}")
        print(f"{BOLD}{'─' * 55}{RESET}")
        print(f"  {'Total Wallet Balance':<28}{CYAN}{info.get('totalWalletBalance', 'N/A')} USDT{RESET}")
        print(f"  {'Unrealized PnL':<28}{CYAN}{info.get('totalUnrealizedProfit', 'N/A')} USDT{RESET}")
        print(f"  {'Margin Balance':<28}{CYAN}{info.get('totalMarginBalance', 'N/A')} USDT{RESET}")
        print(f"  {'Available Balance':<28}{CYAN}{info.get('availableBalance', 'N/A')} USDT{RESET}")
        print(f"{BOLD}{'─' * 55}{RESET}\n")

        # Asset breakdown
        assets = [a for a in info.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        if assets:
            print(f"  {BOLD}Assets with balance:{RESET}")
            for asset in assets:
                print(f"    {asset['asset']}: {CYAN}{asset['walletBalance']}{RESET}")
            print()

    except (BinanceAPIError, NetworkError) as exc:
        print_error(str(exc))
        sys.exit(1)


def cmd_orders(args: argparse.Namespace) -> None:
    """List open orders, optionally filtered by symbol."""
    client = _get_client(args)
    symbol = getattr(args, "symbol", None)
    try:
        orders = client.get_open_orders(symbol=symbol)
        if not orders:
            print(f"\n{YELLOW}  No open orders found.{RESET}\n")
            return

        print(f"\n{BOLD}{'─' * 70}{RESET}")
        print(f"{BOLD}  OPEN ORDERS ({len(orders)} total){RESET}")
        print(f"{BOLD}{'─' * 70}{RESET}")
        for o in orders:
            side_color = GREEN if o.get("side") == "BUY" else RED
            print(
                f"  [{o.get('orderId')}] "
                f"{BOLD}{o.get('symbol')}{RESET}  "
                f"{side_color}{o.get('side')}{RESET} "
                f"{o.get('type')}  "
                f"qty={CYAN}{o.get('origQty')}{RESET}  "
                f"price={CYAN}{o.get('price')}{RESET}  "
                f"status={YELLOW}{o.get('status')}{RESET}"
            )
        print(f"{BOLD}{'─' * 70}{RESET}\n")
    except (BinanceAPIError, NetworkError) as exc:
        print_error(str(exc))
        sys.exit(1)


def cmd_place(args: argparse.Namespace) -> None:
    """Place a new order on the testnet."""
    client = _get_client(args)

    result = place_order(
        client=client,
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.quantity,
        price=getattr(args, "price", None),
        stop_price=getattr(args, "stop_price", None),
        reduce_only=getattr(args, "reduce_only", False),
        dry_run=getattr(args, "dry_run", False),
    )

    # ── JSON Report Output ────────────────────────────────────────────────────
    if getattr(args, "output_json", None):
        report = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "success": result["success"],
            "params": result["params"],
            "response": result["response"],
            "error": result["error"],
        }
        os.makedirs(os.path.dirname(args.output_json) or ".", exist_ok=True)
        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print(f"{CYAN}  JSON report saved → {args.output_json}{RESET}\n")
        logger.info("JSON report written to %s", args.output_json)

    if not result["success"]:
        sys.exit(1)


# ── Argument Parser ───────────────────────────────────────────────────────────
def build_parser() -> argparse.ArgumentParser:
    """
    Build the full CLI argument parser with all subcommands.

    Returns:
        Configured argparse.ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="PrimeTrade Bot — Binance Futures Testnet order placement CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py ping
  python cli.py account
  python cli.py orders --symbol BTCUSDT
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3000
  python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 60000
  python cli.py place --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.01 --stop-price 60000 --price 59800
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
        """,
    )

    # ── Global flags ──────────────────────────────────────────────────────────
    parser.add_argument(
        "--api-key",
        dest="api_key",
        default=None,
        metavar="KEY",
        help="Binance Testnet API key (overrides BINANCE_API_KEY env var)",
    )
    parser.add_argument(
        "--api-secret",
        dest="api_secret",
        default=None,
        metavar="SECRET",
        help="Binance Testnet API secret (overrides BINANCE_API_SECRET env var)",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.required = True

    # ── ping ──────────────────────────────────────────────────────────────────
    subparsers.add_parser(
        "ping",
        help="Test connectivity to the Binance Futures Testnet",
    ).set_defaults(func=cmd_ping)

    # ── account ───────────────────────────────────────────────────────────────
    subparsers.add_parser(
        "account",
        help="Show account balance and margin info",
    ).set_defaults(func=cmd_account)

    # ── orders ────────────────────────────────────────────────────────────────
    orders_parser = subparsers.add_parser(
        "orders",
        help="List open orders",
    )
    orders_parser.add_argument(
        "--symbol", "-s",
        default=None,
        help="Filter by symbol (e.g., BTCUSDT). Omit to list all.",
    )
    orders_parser.set_defaults(func=cmd_orders)

    # ── place ─────────────────────────────────────────────────────────────────
    place_parser = subparsers.add_parser(
        "place",
        help="Place a new order on the testnet",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    place_parser.add_argument(
        "--symbol", "-s",
        required=True,
        help="Trading pair symbol, e.g. BTCUSDT",
    )
    place_parser.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        help="Order direction: BUY or SELL",
    )
    place_parser.add_argument(
        "--type", "-t",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"],
        dest="type",
        help="Order type: MARKET | LIMIT | STOP_MARKET | STOP_LIMIT",
    )
    place_parser.add_argument(
        "--quantity", "-q",
        required=True,
        type=float,
        help="Number of contracts to trade",
    )
    place_parser.add_argument(
        "--price", "-p",
        type=float,
        default=None,
        help="Limit price (required for LIMIT and STOP_LIMIT orders)",
    )
    place_parser.add_argument(
        "--stop-price",
        type=float,
        default=None,
        dest="stop_price",
        help="Stop trigger price (required for STOP_MARKET and STOP_LIMIT orders)",
    )
    place_parser.add_argument(
        "--reduce-only",
        action="store_true",
        default=False,
        dest="reduce_only",
        help="Only reduce an existing position (no new position)",
    )
    place_parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        dest="dry_run",
        help="Validate and display order, but do NOT submit to the exchange",
    )
    place_parser.add_argument(
        "--output-json",
        default=None,
        dest="output_json",
        metavar="FILE",
        help="Save the full order result as a JSON report to FILE",
    )
    place_parser.set_defaults(func=cmd_place)

    return parser


# ── Entry Point ───────────────────────────────────────────────────────────────
def main() -> None:
    """Main entry point — parse args and dispatch to subcommand handler."""
    print(BANNER)
    parser = build_parser()
    args = parser.parse_args()
    logger.debug("CLI invoked — command=%s args=%s", args.command, vars(args))
    args.func(args)


if __name__ == "__main__":
    main()
