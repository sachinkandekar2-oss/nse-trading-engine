"""NSE data feed layer using Fyers API."""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Any, Optional

import pandas as pd
from fyers_apiv3 import fyersModel

from nse_trading_engine.config import DATA_DIR


def _fyers_symbol(symbol: str, exchange: str = "NSE", segment: str = "EQ") -> str:
    """Convert plain symbol to Fyers format: NSE:SYMBOL-EQ."""
    if ":" in symbol:
        return symbol
    return f"{exchange}:{symbol}-{segment}"


def fetch_history(
    fyers: fyersModel.FyersModel,
    symbol: str,
    resolution: str = "D",
    days: int = 365,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """Fetch historical OHLCV data from Fyers API.

    Args:
        fyers: Authenticated FyersModel instance.
        symbol: Stock symbol (e.g. "RELIANCE" or "NSE:RELIANCE-EQ").
        resolution: Candle resolution — "1", "5", "15", "30", "60", "D", "W", "M".
        days: Number of days of history to fetch.
        end_date: End date as "YYYY-MM-DD" (defaults to today).

    Returns:
        DataFrame with columns: Date, Open, High, Low, Close, Volume.
    """
    fyers_sym = _fyers_symbol(symbol)

    if end_date:
        to_dt = datetime.strptime(end_date, "%Y-%m-%d")
    else:
        to_dt = datetime.now()
    from_dt = to_dt - timedelta(days=days)

    data = {
        "symbol": fyers_sym,
        "resolution": resolution,
        "date_format": "1",
        "range_from": from_dt.strftime("%Y-%m-%d"),
        "range_to": to_dt.strftime("%Y-%m-%d"),
        "cont_flag": "1",
    }

    resp = fyers.history(data=data)

    if resp.get("s") != "ok" or "candles" not in resp:
        raise ValueError(f"Failed to fetch history for {symbol}: {resp.get('message', resp)}")

    candles = resp["candles"]
    df = pd.DataFrame(candles, columns=["Timestamp", "Open", "High", "Low", "Close", "Volume"])
    df["Date"] = pd.to_datetime(df["Timestamp"], unit="s")
    df = df[["Date", "Open", "High", "Low", "Close", "Volume"]]
    df = df.sort_values("Date").reset_index(drop=True)
    return df


def fetch_intraday(
    fyers: fyersModel.FyersModel,
    symbol: str,
    resolution: str = "5",
    days: int = 5,
) -> pd.DataFrame:
    """Fetch intraday OHLCV data."""
    return fetch_history(fyers, symbol, resolution=resolution, days=days)


def fetch_quotes(
    fyers: fyersModel.FyersModel,
    symbols: list[str],
) -> list[dict[str, Any]]:
    """Fetch real-time quotes for multiple symbols."""
    fyers_syms = [_fyers_symbol(s) for s in symbols]
    data = {"symbols": ",".join(fyers_syms)}
    resp = fyers.quotes(data=data)
    if resp.get("s") != "ok":
        raise ValueError(f"Failed to fetch quotes: {resp.get('message', resp)}")
    return resp.get("d", [])


def fetch_market_depth(
    fyers: fyersModel.FyersModel,
    symbol: str,
) -> dict[str, Any]:
    """Fetch market depth (order book) for a symbol."""
    data = {"symbol": _fyers_symbol(symbol), "ohlcv_flag": "1"}
    resp = fyers.depth(data=data)
    if resp.get("s") != "ok":
        raise ValueError(f"Failed to fetch depth for {symbol}: {resp.get('message', resp)}")
    return resp.get("d", {})


def _index_symbol(symbol: str) -> str:
    """Map common index names to Fyers API symbol format."""
    index_map = {
        "NIFTY": "NSE:NIFTY50-INDEX",
        "NIFTY50": "NSE:NIFTY50-INDEX",
        "BANKNIFTY": "NSE:NIFTYBANK-INDEX",
        "NIFTYBANK": "NSE:NIFTYBANK-INDEX",
        "FINNIFTY": "NSE:FINNIFTY-INDEX",
        "MIDCPNIFTY": "NSE:MIDCPNIFTY-INDEX",
    }
    return index_map.get(symbol.upper(), _fyers_symbol(symbol))


def fetch_option_chain(
    fyers: fyersModel.FyersModel,
    symbol: str,
    strike_count: int = 10,
) -> dict[str, Any]:
    """Fetch option chain data."""
    data = {
        "symbol": _index_symbol(symbol),
        "strikecount": strike_count,
        "timestamp": "",
    }
    resp = fyers.optionchain(data=data)
    if resp.get("s") != "ok":
        raise ValueError(f"Failed to fetch option chain for {symbol}: {resp.get('message', resp)}")
    return resp.get("data", {})


def save_history_csv(df: pd.DataFrame, symbol: str) -> str:
    """Save historical data to CSV."""
    path = DATA_DIR / f"{symbol.upper()}.csv"
    df.to_csv(path, index=False)
    return str(path)


def load_history_csv(symbol: str) -> pd.DataFrame:
    """Load historical data from CSV."""
    path = DATA_DIR / f"{symbol.upper()}.csv"
    if not path.exists():
        raise FileNotFoundError(f"No data file for {symbol} at {path}")
    df = pd.read_csv(path, parse_dates=["Date"])
    return df


def bulk_download(
    fyers: fyersModel.FyersModel,
    symbols: list[str],
    resolution: str = "D",
    days: int = 1500,
) -> dict[str, str]:
    """Download historical data for multiple symbols and save to CSV."""
    results: dict[str, str] = {}
    for sym in symbols:
        try:
            df = fetch_history(fyers, sym, resolution=resolution, days=days)
            path = save_history_csv(df, sym)
            results[sym] = f"OK — {len(df)} candles saved to {path}"
            time.sleep(0.3)  # rate limit
        except Exception as e:
            results[sym] = f"ERROR — {e}"
    return results
