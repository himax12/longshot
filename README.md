# Binance Futures Testnet Trading Bot

Reliability-oriented execution client that safely transforms human trading intent into authenticated Binance Futures API operations.

**Scope:** Market orders, Limit orders, BUY/SELL, CLI interface, structured logging, classified error handling.

**Out of scope:** Trading strategies, WebSockets, databases, distributed systems.

---

## Quick Start

```bash
cd trading_bot
uv sync --extra dev
cp .env.example .env
# Edit .env with your Binance testnet API keys
uv run python cli.py test
uv run python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

---

## Setup

### 1. Install Dependencies

```bash
uv sync --extra dev
```

### 2. Configure API Keys

```bash
cp .env.example .env
```

Edit `.env` with your testnet credentials.

**Ed25519 (recommended):**
```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=-----BEGIN PRIVATE KEY-----\nYOUR_PRIVATE_KEY_CONTENT\n-----END PRIVATE KEY-----
```

**RSA:**
```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=-----BEGIN RSA PRIVATE KEY-----\nYOUR_PRIVATE_KEY_CONTENT\n-----END RSA PRIVATE KEY-----
```

**HMAC (legacy):**
```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

### 3. Get API Keys

1. Go to https://testnet.binancefuture.com
2. API Management -> Create API Key (select Ed25519)
3. Download private key file
4. Convert to single-line format (replace `\n` with actual line breaks, then join into one line, replacing actual newlines with `\n`)

---

## Commands

| Command | Description |
|---------|-------------|
| `uv run python cli.py test` | Test API connectivity |
| `uv run python cli.py time` | Get Binance server time |
| `uv run python cli.py status --symbol BTCUSDT --order-id 123` | Query order status |
| `uv run python cli.py order -s BTCUSDT -b BUY -t MARKET -q 0.001` | Place order |
| `uv run python cli.py market-buy -s BTCUSDT -q 0.001` | Market buy |
| `uv run python cli.py market-sell -s BTCUSDT -q 0.001` | Market sell |
| `uv run python cli.py limit-buy -s BTCUSDT -q 0.001 -p 50000` | Limit buy |
| `uv run python cli.py limit-sell -s BTCUSDT -q 0.001 -p 55000` | Limit sell |

### Order Options

| Option | Required | Description |
|--------|----------|-------------|
| `-s, --symbol` | Yes | Trading pair (e.g., BTCUSDT) |
| `-b, --side` | Yes | BUY or SELL |
| `-t, --type` | Yes | MARKET or LIMIT |
| `-q, --quantity` | Yes | Order quantity |
| `-p, --price` | No | Limit price (required for LIMIT) |
| `-f, --time-in-force` | No | GTC, IOC, FOK (default: GTC) |
| `-r, --reduce-only` | No | Reduce only flag |
| `-c, --client-order-id` | No | Custom order ID |

---

## Architecture

```
CLI Input
    |
validators.py    (local validation)
    |
models.py        (typed request/response)
    |
orders.py        (orchestration)
    |
client.py        (auth + API dispatch)
    |
Binance Futures API
    |
Structured Logging
    |
Human Output
```

### Module Responsibilities

| Module | Purpose |
|--------|---------|
| `cli.py` | CLI interface, argument parsing |
| `validators.py` | Input validation |
| `models.py` | Pydantic data models |
| `client.py` | Binance API communication |
| `orders.py` | Business flow orchestration |
| `exceptions.py` | Classified error types |
| `logging_config.py` | Structured logging |

---

## Error Handling

| Error | Cause |
|-------|-------|
| `ValidationError` | Invalid input |
| `AuthenticationError` | Invalid API credentials |
| `ExchangeRejectionError` | Binance rejected request |
| `NetworkError` | Connection failure |
| `TimeoutAmbiguityError` | Timeout with ambiguous state |

**Important:** A timeout does NOT mean the order failed. Always check order status before retrying.

---

## Logging

Logs: `logs/trading_bot_YYYY-MM-DD.log`

**Logged:** timestamps, request intent, exchange responses, error context

**Never logged:** API keys, secrets, signatures

---

## Testing

```bash
uv run python -m pytest tests/ -v
```

55 tests covering positive/negative validation cases and model behavior.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py         (API client)
│   ├── exceptions.py     (error types)
│   ├── logging_config.py (logging)
│   ├── models.py         (data models)
│   ├── orders.py         (orchestration)
│   └── validators.py     (validation)
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   └── test_validators.py
├── logs/
├── cli.py
├── pyproject.toml
├── .env.example
└── README.md
```

---

## Limitations

- REST only (no WebSocket)
- No automatic retry on ambiguous failures
- No local order persistence (Binance is source of truth)
- Testnet only (not production)

---

## Assumptions

1. User has Python 3.10+ installed
2. User understands testnet ≠ mainnet (real money risk)
3. API keys are kept secure and never committed to git
4. User will verify order status for ambiguous timeout cases
5. Testnet has sufficient balance for order testing