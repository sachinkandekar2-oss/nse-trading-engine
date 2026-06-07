"""NSE Trading Engine — FastMCP Server.

Main entry point that registers all MCP tools and starts the server.
Run with: python -m nse_trading_engine.server
Or via: nse-trading-engine (after pip install)
"""

from __future__ import annotations

from fastmcp import FastMCP

from nse_trading_engine.auth import FyersAuth
from nse_trading_engine.config import FyersConfig
from nse_trading_engine.tools.analysis import register_analysis_tools
from nse_trading_engine.tools.backtest_tools import register_backtest_tools
from nse_trading_engine.tools.market_data import register_market_data_tools
from nse_trading_engine.tools.orders import register_order_tools
from nse_trading_engine.tools.portfolio import register_portfolio_tools
from nse_trading_engine.tools.scanner_tools import register_scanner_tools

mcp = FastMCP(
    "NSE Trading Engine",
    instructions=(
        "NSE Trading Engine with Fyers API integration. "
        "Provides market data, portfolio management, order execution, "
        "institutional swing scanning, option chain analysis, "
        "backtesting, and technical analysis for Indian stock markets. "
        "Authenticate first with the authenticate() tool before using "
        "trading or market data tools."
    ),
)

# Shared state
config = FyersConfig()
auth = FyersAuth(config)


# ── Authentication tools (registered directly) ──────────────────────────


@mcp.tool()
def authenticate() -> str:
    """Authenticate with Fyers API using OAuth.

    Opens a browser window for secure login. After successful login,
    the access token is saved automatically for this session.

    Returns:
        Authentication status message.
    """
    return auth.authenticate()


@mcp.tool()
def check_auth_status() -> str:
    """Check current Fyers API authentication status.

    Returns:
        Whether you are authenticated, and account details if so.
    """
    return auth.check_status()


# ── Register all tool groups ─────────────────────────────────────────────

register_market_data_tools(mcp, auth)
register_portfolio_tools(mcp, auth)
register_order_tools(mcp, auth)
register_analysis_tools(mcp, auth)
register_scanner_tools(mcp, auth)
register_backtest_tools(mcp, auth)


# ── Entry point ──────────────────────────────────────────────────────────


def main() -> None:
    """Start the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
