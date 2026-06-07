"""Market Data MCP tools — quotes, history, market depth."""

from __future__ import annotations

from typing import Any

from nse_trading_engine.auth import FyersAuth
from nse_trading_engine.data_feed import (
    fetch_history,
    fetch_market_depth,
    fetch_quotes,
    save_history_csv,
)


def register_market_data_tools(mcp: Any, auth: FyersAuth) -> None:
    """Register all market-data tools on the MCP server."""

    @mcp.tool()
    def get_quotes(symbols: str) -> str:
        """Get real-time quotes for one or more NSE symbols.

        Args:
            symbols: Comma-separated symbols, e.g. "RELIANCE,HDFCBANK,TCS"

        Returns:
            Live price, change, volume, OHLC for each symbol.
        """
        sym_list = [s.strip() for s in symbols.split(",")]
        data = fetch_quotes(auth.fyers, sym_list)

        lines = []
        for item in data:
            v = item.get("v", {})
            name = item.get("n", "")
            lines.append(
                f"{name}\n"
                f"  LTP: {v.get('lp', 'N/A')}  Change: {v.get('ch', 'N/A')} "
                f"({v.get('chp', 'N/A')}%)\n"
                f"  Open: {v.get('open_price', 'N/A')}  High: {v.get('high_price', 'N/A')}  "
                f"Low: {v.get('low_price', 'N/A')}  Close: {v.get('prev_close_price', 'N/A')}\n"
                f"  Volume: {v.get('volume', 'N/A')}  "
                f"Bid: {v.get('bid', 'N/A')}  Ask: {v.get('ask', 'N/A')}"
            )
        return "\n\n".join(lines) if lines else "No quote data returned."

    @mcp.tool()
    def get_history(
        symbol: str,
        resolution: str = "D",
        days: int = 365,
    ) -> str:
        """Get historical OHLCV data for a symbol.

        Args:
            symbol: NSE symbol, e.g. "RELIANCE"
            resolution: Candle size — "1","5","15","30","60","D","W","M"
            days: Number of days of history (default 365)

        Returns:
            Historical price data summary with latest candles.
        """
        df = fetch_history(auth.fyers, symbol, resolution=resolution, days=days)
        path = save_history_csv(df, symbol)

        latest = df.tail(5).to_string(index=False)
        return (
            f"Fetched {len(df)} candles for {symbol} ({resolution} resolution)\n"
            f"Date range: {df['Date'].iloc[0]} to {df['Date'].iloc[-1]}\n"
            f"Saved to: {path}\n\n"
            f"Latest 5 candles:\n{latest}"
        )

    @mcp.tool()
    def get_market_depth(symbol: str) -> str:
        """Get order book / market depth for a symbol.

        Args:
            symbol: NSE symbol, e.g. "RELIANCE"

        Returns:
            Top bids and asks with quantities, total buy/sell orders.
        """
        depth = fetch_market_depth(auth.fyers, symbol)

        # Format bids and asks
        bids = depth.get("bids", [])
        asks = depth.get("ask", [])
        ohlcv = depth.get("o", depth)

        lines = [f"Market Depth: {symbol}"]
        if ohlcv:
            lines.append(
                f"LTP: {ohlcv.get('ltp', 'N/A')}  "
                f"Open: {ohlcv.get('open', 'N/A')}  "
                f"High: {ohlcv.get('high', 'N/A')}  "
                f"Low: {ohlcv.get('low', 'N/A')}"
            )

        lines.append("\nBIDS:")
        for b in bids[:5]:
            lines.append(f"  {b.get('price', 'N/A'):>10} x {b.get('quantity', 'N/A')}")

        lines.append("\nASKS:")
        for a in asks[:5]:
            lines.append(f"  {a.get('price', 'N/A'):>10} x {a.get('quantity', 'N/A')}")

        total_bid = sum(b.get("quantity", 0) for b in bids)
        total_ask = sum(a.get("quantity", 0) for a in asks)
        lines.append(f"\nTotal Bid Qty: {total_bid}  Total Ask Qty: {total_ask}")
        if total_ask > 0:
            lines.append(f"Bid/Ask Ratio: {total_bid / total_ask:.2f}")

        return "\n".join(lines)

    @mcp.tool()
    def download_bulk_data(
        symbols: str = "",
        days: int = 1500,
    ) -> str:
        """Download historical data for multiple symbols and save to CSV.

        Args:
            symbols: Comma-separated symbols (defaults to F&O universe if empty)
            days: Number of days of history (default 1500 ~ 6 years)

        Returns:
            Download status for each symbol.
        """
        from nse_trading_engine.config import FNO_UNIVERSE
        from nse_trading_engine.data_feed import bulk_download

        sym_list = [s.strip() for s in symbols.split(",") if s.strip()] if symbols else FNO_UNIVERSE
        results = bulk_download(auth.fyers, sym_list, days=days)
        lines = [f"{sym}: {status}" for sym, status in results.items()]
        return "\n".join(lines)
