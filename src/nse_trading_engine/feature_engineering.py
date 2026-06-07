"""Feature Engineering V7 — technical indicators and derived features for NSE stocks.

Computes momentum, trend, volume, volatility, breakout, and VCP features
from raw OHLCV data.  Output is a feature-enriched DataFrame suitable for
the scanner, ML models, or backtesting.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add all V7 features to an OHLCV DataFrame.

    Expects columns: Date, Open, High, Low, Close, Volume.
    Returns a copy with ~50 additional feature columns.
    """
    df = df.copy()
    df = df.sort_values("Date").reset_index(drop=True)

    # ------------------------------------------------------------------
    # MOVING AVERAGES
    # ------------------------------------------------------------------
    for period in (10, 20, 50, 100, 200):
        df[f"SMA{period}"] = df["Close"].rolling(period).mean()
    for period in (9, 20, 21, 50):
        df[f"EMA{period}"] = df["Close"].ewm(span=period, adjust=False).mean()

    # ------------------------------------------------------------------
    # TREND POSITION — price relative to key MAs
    # ------------------------------------------------------------------
    df["Above_SMA20"] = (df["Close"] > df["SMA20"]).astype(int)
    df["Above_SMA50"] = (df["Close"] > df["SMA50"]).astype(int)
    df["Above_SMA200"] = (df["Close"] > df["SMA200"]).astype(int)
    df["SMA20_Dist"] = (df["Close"] - df["SMA20"]) / df["SMA20"]
    df["SMA50_Dist"] = (df["Close"] - df["SMA50"]) / df["SMA50"]
    df["SMA200_Dist"] = (df["Close"] - df["SMA200"]) / df["SMA200"]

    # ------------------------------------------------------------------
    # RSI (14 and 21)
    # ------------------------------------------------------------------
    for period in (14, 21):
        delta = df["Close"].diff()
        gain = delta.where(delta > 0, 0.0).rolling(period).mean()
        loss = (-delta.where(delta < 0, 0.0)).rolling(period).mean()
        rs = gain / loss.replace(0, np.nan)
        df[f"RSI{period}"] = 100 - (100 / (1 + rs))

    # ------------------------------------------------------------------
    # MACD
    # ------------------------------------------------------------------
    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["MACD_Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACD_Hist"] = df["MACD"] - df["MACD_Signal"]

    # ------------------------------------------------------------------
    # ATR (14)
    # ------------------------------------------------------------------
    high_low = df["High"] - df["Low"]
    high_close = (df["High"] - df["Close"].shift(1)).abs()
    low_close = (df["Low"] - df["Close"].shift(1)).abs()
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df["ATR14"] = true_range.rolling(14).mean()
    df["ATR_Pct"] = df["ATR14"] / df["Close"] * 100

    # ------------------------------------------------------------------
    # ADX (14)
    # ------------------------------------------------------------------
    plus_dm = df["High"].diff()
    minus_dm = -df["Low"].diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)
    atr14_smooth = true_range.ewm(span=14, adjust=False).mean()
    plus_di = 100 * (plus_dm.ewm(span=14, adjust=False).mean() / atr14_smooth)
    minus_di = 100 * (minus_dm.ewm(span=14, adjust=False).mean() / atr14_smooth)
    dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan))
    df["ADX14"] = dx.ewm(span=14, adjust=False).mean()

    # ------------------------------------------------------------------
    # VOLUME FEATURES
    # ------------------------------------------------------------------
    df["Vol20"] = df["Volume"].rolling(20).mean()
    df["Vol50"] = df["Volume"].rolling(50).mean()
    df["Volume_Ratio"] = df["Volume"] / df["Vol20"].replace(0, np.nan)
    df["Volume_Contraction"] = df["Vol20"] / df["Vol50"].replace(0, np.nan)

    # ------------------------------------------------------------------
    # VCP VOLATILITY FEATURES (V7)
    # ------------------------------------------------------------------
    df["DailyReturn"] = df["Close"].pct_change()
    df["Volatility20"] = df["DailyReturn"].rolling(20).std()
    df["Volatility50"] = df["DailyReturn"].rolling(50).std()
    df["VolatilityContraction"] = df["Volatility20"] / df["Volatility50"].replace(0, np.nan)

    # ------------------------------------------------------------------
    # RANGE COMPRESSION (V7)
    # ------------------------------------------------------------------
    rolling_high_20 = df["High"].rolling(20).max()
    rolling_low_20 = df["Low"].rolling(20).min()
    df["RangeCompression"] = (rolling_high_20 - rolling_low_20) / df["Close"]

    # ------------------------------------------------------------------
    # BREAKOUT LEVELS
    # ------------------------------------------------------------------
    high20 = df["Close"].rolling(20).max()
    high55 = df["Close"].rolling(55).max()
    high100 = df["Close"].rolling(100).max()
    df["Breakout20"] = df["Close"] / high20.replace(0, np.nan)
    df["Breakout55"] = df["Close"] / high55.replace(0, np.nan)
    df["Breakout100"] = df["Close"] / high100.replace(0, np.nan)

    # ------------------------------------------------------------------
    # 52-WEEK HIGH / LOW
    # ------------------------------------------------------------------
    high_52w = df["Close"].rolling(252).max()
    low_52w = df["Close"].rolling(252).min()
    df["RS_52W"] = df["Close"] / high_52w.replace(0, np.nan)
    df["Distance_52W_High"] = (df["Close"] - high_52w) / high_52w
    df["Distance_52W_Low"] = (df["Close"] - low_52w) / low_52w.replace(0, np.nan)

    # ------------------------------------------------------------------
    # BOLLINGER BANDS
    # ------------------------------------------------------------------
    df["BB_Mid"] = df["SMA20"]
    bb_std = df["Close"].rolling(20).std()
    df["BB_Upper"] = df["BB_Mid"] + 2 * bb_std
    df["BB_Lower"] = df["BB_Mid"] - 2 * bb_std
    df["BB_Width"] = (df["BB_Upper"] - df["BB_Lower"]) / df["BB_Mid"]
    df["BB_Position"] = (df["Close"] - df["BB_Lower"]) / (
        (df["BB_Upper"] - df["BB_Lower"]).replace(0, np.nan)
    )

    # ------------------------------------------------------------------
    # STOCHASTIC RSI
    # ------------------------------------------------------------------
    rsi = df["RSI14"]
    rsi_low14 = rsi.rolling(14).min()
    rsi_high14 = rsi.rolling(14).max()
    stoch_rsi = (rsi - rsi_low14) / (rsi_high14 - rsi_low14).replace(0, np.nan)
    df["StochRSI_K"] = stoch_rsi.rolling(3).mean() * 100
    df["StochRSI_D"] = df["StochRSI_K"].rolling(3).mean()

    # ------------------------------------------------------------------
    # MOMENTUM
    # ------------------------------------------------------------------
    df["ROC_20"] = df["Close"].pct_change(20)
    df["ROC_60"] = df["Close"].pct_change(60)
    df["Momentum_Score"] = (
        df["ROC_20"].rank(pct=True) * 0.4
        + df["ROC_60"].rank(pct=True) * 0.3
        + df["RS_52W"].rank(pct=True) * 0.3
    )

    # ------------------------------------------------------------------
    # FORWARD RETURNS (for ML / backtest labeling)
    # ------------------------------------------------------------------
    df["Forward_1D_Return"] = df["Close"].pct_change(1).shift(-1)
    df["Forward_5D_Return"] = df["Close"].pct_change(5).shift(-5)
    df["Forward_10D_Return"] = df["Close"].pct_change(10).shift(-10)

    return df


def compute_relative_strength(
    stock_df: pd.DataFrame,
    index_df: pd.DataFrame,
    periods: tuple[int, ...] = (20, 50, 100, 252),
) -> pd.DataFrame:
    """Compute relative strength of stock versus an index.

    Both DataFrames must have Date and Close columns.
    """
    stock = stock_df[["Date", "Close"]].copy()
    idx = index_df[["Date", "Close"]].rename(columns={"Close": "Index_Close"})
    merged = stock.merge(idx, on="Date", how="left")

    for p in periods:
        stock_ret = merged["Close"].pct_change(p)
        index_ret = merged["Index_Close"].pct_change(p)
        merged[f"RS_{p}D"] = stock_ret - index_ret

    merged["RS_Composite"] = sum(
        merged[f"RS_{p}D"] * w for p, w in zip(periods, (0.4, 0.3, 0.2, 0.1))
    )
    return merged
