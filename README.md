# PrimeTrade Bot 🤖

A clean, modular Python trading bot for **Binance Futures Testnet (USDT-M)**.

Built as an internship assignment for [Primetrade.ai](https://primetrade.ai).

---

## Features

| Feature | Status |
|---|---|
| MARKET orders (BUY/SELL) | ✅ |
| LIMIT orders (BUY/SELL) | ✅ |
| STOP_MARKET orders | ✅ (Bonus) |
| STOP_LIMIT orders | ✅ (Bonus) |
| CLI via `argparse` | ✅ |
| Input validation with clear errors | ✅ |
| Structured logging to file + console | ✅ |
| Retry on transient network failures | ✅ |
| Dry-run mode (no real API call) | ✅ |
| JSON report output | ✅ |
| `.env` credential management | ✅ |
| Unit tests (pytest) | ✅ |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package metadata
│   ├── client.py            # Binance API client (HMAC auth, retry, logging)
│   ├── orders.py            # High-level order logic + console output
│   ├── validators.py        # Input validation with actionable error messages
│   └── logging_config.py   # Dual-channel logging (file + console)
├── tests/
│   ├── __init__.py
│   ├── test_validators.py   # Unit tests for all validators
│   └── test_orders.py       # Mocked order placement tests
├── logs/
│   ├── sample_market_order.log   # Sample MARKET order log (deliverable)
│   ├── sample_limit_order.log    # Sample LIMIT order log (deliverable)
│   └── sample_stop_order.log     # Sample STOP_MARKET order log (bonus)
├── cli.py                   # CLI entry point
├── .env.example             # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Clone the Repository

```bash
git clone https://github.com/<your-username>/primetrade-bot.git
cd primetrade-bot
```

### 2. Create a Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure API Credentials

```bash
# Copy the template
cp .env.example .env
```

Open `.env` and add your **Binance Futures Testnet** credentials:

```env
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

> **How to get Testnet credentials:**
> 1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
> 2. Log in with your GitHub account
> 3. Navigate to **API Management** → **Create New Key**
> 4. Copy the **API Key** and **Secret Key**

---

## Usage

All commands are run from the `trading_bot/` directory.

### Test Connectivity

```bash
python cli.py ping
```

```
  ╔══════════════════════════════════════════════╗
  ║       PrimeTrade Bot — Futures Testnet       ║
  ║         Binance USDT-M Perpetuals            ║
  ╚══════════════════════════════════════════════╝

  ✓ Connected to Binance Futures Testnet
  Server time: 2026-05-19 09:00:02 UTC
```

---

### Check Account Balance

```bash
python cli.py account
```

---

### List Open Orders

```bash
# All open orders
python cli.py orders

# Filtered by symbol
python cli.py orders --symbol BTCUSDT
```

---

### Place a MARKET Order

```bash
# BUY 0.01 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# SELL 0.1 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.1
```

**Example output:**

```
──────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
──────────────────────────────────────────────────
  Symbol:              BTCUSDT
  Side:                BUY
  Order Type:          MARKET
  Quantity:            0.01
──────────────────────────────────────────────────

──────────────────────────────────────────────────
  ✓ ORDER PLACED SUCCESSFULLY
──────────────────────────────────────────────────
  Order ID:            4611686018427387904
  Status:              FILLED
  Symbol:              BTCUSDT
  Side:                BUY
  Type:                MARKET
  Orig Qty:            0.01
  Executed Qty:        0.01
  Avg Price:           65243.10
  Time In Force:       GTC
──────────────────────────────────────────────────
```

---

### Place a LIMIT Order

```bash
# SELL 0.5 ETH at limit price of $3,200
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.5 --price 3200
```

---

### Place a STOP_MARKET Order *(Bonus)*

```bash
# BUY 0.01 BTC if price rises above $68,000
python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 68000
```

---

### Place a STOP_LIMIT Order *(Bonus)*

```bash
# SELL 0.01 BTC with stop at $60,000, limit at $59,800
python cli.py place --symbol BTCUSDT --side SELL --type STOP_LIMIT --quantity 0.01 --stop-price 60000 --price 59800
```

---

### Dry Run Mode

Validate and preview an order without submitting to the exchange:

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
```

---

### Save JSON Report

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 \
  --output-json reports/btcusdt_market_buy.json
```

**Example JSON report:**

```json
{
  "timestamp": "2026-05-19T09:01:15Z",
  "success": true,
  "params": {
    "symbol": "BTCUSDT",
    "side": "BUY",
    "order_type": "MARKET",
    "quantity": 0.01,
    "price": null,
    "stop_price": null
  },
  "response": {
    "orderId": 4611686018427387904,
    "symbol": "BTCUSDT",
    "status": "FILLED",
    "executedQty": "0.01",
    "avgPrice": "65243.10"
  },
  "error": null
}
```

---

### Pass Credentials via CLI Flag (instead of .env)

```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET place \
  --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

---

## Running Tests

```bash
# Install pytest if not already installed
pip install pytest

# Run all tests
python -m pytest tests/ -v

# Run only validator tests
python -m pytest tests/test_validators.py -v

# Run only order tests (uses mocks — no API calls)
python -m pytest tests/test_orders.py -v
```

Tests run **fully offline** (mocked API) with no credentials needed.

---

## Logging

Logs are written to `logs/trading_bot_YYYYMMDD.log` (rotating, max 5MB each).

Log levels:
- **DEBUG** (file only): Full request/response bodies, signing details
- **INFO** (file + console): Order placements, connection status, account info
- **ERROR** (file + console): API errors, validation failures, network issues

Sample logs are included in `logs/`:
- `sample_market_order.log` — MARKET BUY order
- `sample_limit_order.log` — LIMIT SELL order
- `sample_stop_order.log` — STOP_MARKET BUY order (bonus)

---

## Architecture

```
┌─────────────────────────────────────────────┐
│                  cli.py                      │
│   (argparse CLI — user input & output)       │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│              bot/orders.py                   │
│   (validate → format → call → display)      │
└────────┬────────────────────┬───────────────┘
         │                    │
         ▼                    ▼
┌────────────────┐   ┌────────────────────────┐
│ bot/validators │   │     bot/client.py       │
│ (input checks) │   │ (HMAC auth, HTTP, retry)│
└────────────────┘   └────────────────────────┘
                              │
                              ▼
                  ┌───────────────────────┐
                  │  bot/logging_config   │
                  │  (file + console log) │
                  └───────────────────────┘
```

---

## Assumptions & Risk Controls

1. **Testnet only** — The `base_url` is hardcoded to `https://testnet.binancefuture.com`. No real funds are at risk.
2. **Minimum quantity validation** — Orders below symbol-specific minimums are rejected before hitting the API.
3. **Price required for LIMIT/STOP_LIMIT** — Validated client-side with a clear error message.
4. **Retry logic** — Transient HTTP 429/5xx errors are automatically retried (3 times with exponential backoff).
5. **Rotating log files** — Prevents unbounded disk usage (5MB per file, 3 backups).
6. **No credentials in code** — All secrets come from `.env` file or CLI flags; `.env` is gitignored.
7. **Dry-run mode** — Allows full validation without submitting orders — safe for testing.

---

## Limitations

- Symbol list in `validators.py` is a hardcoded subset. For production, fetch from `/exchangeInfo`.
- `STOP_LIMIT` requires both `--price` and `--stop-price`. Missing either gives a clear error.
- Testnet API rate limits apply (1200 requests/min weight).

---

*Built by a candidate for Primetrade.ai Stock Market Trading Internship, May 2026.*
