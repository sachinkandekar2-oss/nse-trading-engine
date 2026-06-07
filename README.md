# NSE Trading Engine

A comprehensive NSE (National Stock Exchange) trading engine with **Fyers MCP integration** for VS Code. Provides institutional-grade swing scanning, technical analysis, backtesting, and order management — all accessible as MCP tools from VS Code Copilot, Claude, or any MCP-compatible AI assistant.

## Features

### MCP Tools (27 tools)

| Category | Tools | Description |
|----------|-------|-------------|
| **Auth** | `authenticate`, `check_auth_status` | OAuth login with Fyers API |
| **Market Data** | `get_quotes`, `get_history`, `get_market_depth`, `download_bulk_data` | Real-time and historical price data |
| **Portfolio** | `get_profile`, `get_funds`, `get_holdings`, `get_positions` | Account and portfolio management |
| **Orders** | `place_order`, `modify_order`, `cancel_order`, `get_orders`, `get_tradebook` | Full order lifecycle management |
| **Analysis** | `analyze_option_chain`, `options_dashboard`, `market_regime_analysis`, `sector_analysis`, `technical_analysis` | Derivatives and technical analysis |
| **Scanner** | `institutional_swing_scanner`, `scan_trade_ready`, `scan_breakout_candidates`, `futures_oi_scanner`, `top_swing_opportunities` | Strategy scanning with grades and trade plans |
| **Backtest** | `run_backtest`, `run_portfolio_backtest`, `compare_strategies` | Walk-forward backtesting with full metrics |

### Strategies

- **RS Leader** — Relative strength momentum leaders near 52-week highs
- **Pullback** — Trend stocks pulling back to EMA20/50 support
- **VCP** — Volatility Contraction Patterns (Minervini-style) with range compression

### Feature Engineering V7

50+ technical features including:
- Moving averages (SMA/EMA 9–200)
- RSI (14, 21), MACD, ADX, Stochastic RSI
- ATR, Bollinger Bands, volume ratios
- VCP volatility contraction and range compression
- Breakout levels (20/55/100-day)
- 52-week relative strength
- Forward returns (for ML labeling)

## Quick Start

### 1. Install

```bash
# Clone
git clone https://github.com/YOUR_USERNAME/nse-trading-engine.git
cd nse-trading-engine

# Install with pip
pip install -e ".[dev]"

# Or with uv
uv pip install -e ".[dev]"
```

### 2. Configure Fyers API

1. Create an app at [Fyers API Dashboard](https://myapi.fyers.in/dashboard/)
2. Set redirect URI to `http://localhost:8080/`
3. Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

```env
FYERS_CLIENT_ID=YOUR_APP_ID-100
FYERS_SECRET_KEY=YOUR_SECRET_KEY
FYERS_REDIRECT_URI=http://localhost:8080/
```

### 3. VS Code MCP Setup

The `.vscode/mcp.json` is already configured. Just:

1. Open this project in VS Code
2. Ensure the MCP extension / Copilot Chat is enabled
3. The tools will appear automatically

For **Claude Desktop**, add to your config:

```json
{
  "mcpServers": {
    "nse-trading-engine": {
      "command": "python",
      "args": ["-m", "nse_trading_engine.server"],
      "cwd": "/path/to/nse-trading-engine",
      "env": {
        "PYTHONPATH": "/path/to/nse-trading-engine/src"
      }
    }
  }
}
```

### 4. Authenticate

In your AI assistant, say:
```
authenticate
```

A browser window will open for Fyers login. After login, the token is saved automatically.

## Usage Examples

### Daily Scan
```
Run the institutional swing scanner on the F&O universe and show only Grade A+ and A stocks.
```

### Trade Ready Stocks
```
Show only TRADE READY stocks ranked by score with full trade plans.
```

### Top 5 Opportunities
```
Find the top 5 institutional swing candidates and explain why each qualifies.
```

### Option Chain Analysis
```
Analyze NIFTY option chain — show PCR, max pain, support, resistance, and sentiment.
```

### Breakout Watchlist
```
Show stocks within 3% of their 55-day breakout level.
```

### Full Dashboard
```
Run the complete institutional trading dashboard:
- Swing Scanner results
- Option Chain analysis for NIFTY and BANKNIFTY
- Market regime assessment
- Top trade-ready setups with risk/reward
```

### Backtest
```
Backtest the RS Leader strategy on RELIANCE with 6 years of data.
Compare all three strategies (RS Leader, Pullback, VCP) on HDFCBANK.
```

## Architecture

```
src/nse_trading_engine/
├── server.py              # FastMCP server entry point
├── auth.py                # Fyers OAuth authentication
├── config.py              # Configuration and constants
├── data_feed.py           # NSE data ingestion via Fyers API
├── feature_engineering.py # V7 technical indicators (50+ features)
├── scanner.py             # V6.4 institutional swing scanner
├── backtest.py            # Walk-forward backtesting engine
└── tools/                 # MCP tool registrations
    ├── market_data.py     # Quotes, history, depth
    ├── portfolio.py       # Funds, holdings, positions
    ├── orders.py          # Place, modify, cancel orders
    ├── analysis.py        # Option chain, regime, sector, technicals
    ├── scanner_tools.py   # Swing scanner, breakout finder, futures OI
    └── backtest_tools.py  # Backtest runners and comparisons
```

## NSE Large-Cap Universe

The scanner defaults to the F&O universe (50 stocks):

| Symbol | Sector | Symbol | Sector |
|--------|--------|--------|--------|
| RELIANCE | Energy | HDFCBANK | Banking |
| ICICIBANK | Banking | INFY | IT |
| TCS | IT | LT | Infra |
| SBIN | Banking | BHARTIARTL | Telecom |
| HINDUNILVR | FMCG | ITC | FMCG |
| ... | ... | ... | ... |

## Requirements

- Python 3.10+
- Fyers trading account with API access
- Dependencies: `fastmcp`, `fyers-apiv3`, `pandas`, `numpy`, `ta`, `python-dotenv`

## Optional ML Dependencies

For advanced swing prediction models:

```bash
pip install -e ".[ml]"
```

Adds: `scikit-learn`, `xgboost`, `catboost`, `lightgbm`

## License

MIT
