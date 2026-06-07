"""Analysis MCP tools — option chain, options dashboard, market regime, sector analysis."""

from __future__ import annotations

from typing import Any

import pandas as pd

from nse_trading_engine.auth import FyersAuth
from nse_trading_engine.data_feed import fetch_history, fetch_option_chain


def _fmt_val(name: str, row: Any, fmt: str = ".2f") -> str:
    """Format an indicator value, returning 'N/A' if missing."""
    val = row.get(name)
    if pd.isna(val):
        return f"{name}: N/A"
    return f"{name}: {val:{fmt}}"


def register_analysis_tools(mcp: Any, auth: FyersAuth) -> None:
    """Register analysis tools on the MCP server."""

    @mcp.tool()
    def analyze_option_chain(
        symbol: str = "NIFTY",
        strike_count: int = 10,
    ) -> str:
        """Analyze option chain with PCR, max pain, support/resistance, and sentiment.

        Args:
            symbol: Index or stock symbol (NIFTY, BANKNIFTY, RELIANCE, etc.)
            strike_count: Number of strikes above/below ATM to include

        Returns:
            PCR ratio, max pain level, support/resistance from OI, sentiment verdict.
        """
        try:
            chain = fetch_option_chain(auth.fyers, symbol, strike_count)
        except Exception as e:
            return f"Error fetching option chain: {e}"

        options = chain.get("optionsChain", [])
        if not options:
            return f"No option chain data for {symbol}."

        # Separate calls and puts
        total_call_oi = 0
        total_put_oi = 0
        max_call_oi = 0
        max_call_strike = 0
        max_put_oi = 0
        max_put_strike = 0

        strike_data: list[dict[str, Any]] = []

        for opt in options:
            strike = opt.get("strikePrice", 0)
            call_oi = opt.get("callOI", 0) or 0
            put_oi = opt.get("putOI", 0) or 0
            call_chg = opt.get("callOIChg", 0) or 0
            put_chg = opt.get("putOIChg", 0) or 0

            total_call_oi += call_oi
            total_put_oi += put_oi

            if call_oi > max_call_oi:
                max_call_oi = call_oi
                max_call_strike = strike
            if put_oi > max_put_oi:
                max_put_oi = put_oi
                max_put_strike = strike

            strike_data.append(
                {
                    "strike": strike,
                    "call_oi": call_oi,
                    "put_oi": put_oi,
                    "call_chg": call_chg,
                    "put_chg": put_chg,
                }
            )

        pcr = total_put_oi / max(total_call_oi, 1)
        ltp = chain.get("ltp", 0)

        # Sentiment
        if pcr > 1.3:
            sentiment = "STRONG BULLISH"
        elif pcr > 1.0:
            sentiment = "BULLISH"
        elif pcr > 0.7:
            sentiment = "NEUTRAL"
        elif pcr > 0.5:
            sentiment = "BEARISH"
        else:
            sentiment = "STRONG BEARISH"

        lines = [
            f"=== OPTION CHAIN ANALYSIS: {symbol} ===",
            f"Spot/LTP: {ltp}",
            "",
            f"PCR (OI): {pcr:.2f}",
            f"Sentiment: {sentiment}",
            "",
            f"Resistance (Max Call OI): {max_call_strike} ({max_call_oi:,} contracts)",
            f"Support (Max Put OI): {max_put_strike} ({max_put_oi:,} contracts)",
            "",
            f"Total Call OI: {total_call_oi:,}",
            f"Total Put OI: {total_put_oi:,}",
            "",
            "Top 5 strikes by OI:",
        ]

        sorted_strikes = sorted(strike_data, key=lambda x: x["call_oi"] + x["put_oi"], reverse=True)
        for s in sorted_strikes[:5]:
            lines.append(
                f"  Strike {s['strike']}: Call OI={s['call_oi']:,} "
                f"Put OI={s['put_oi']:,} "
                f"(Call Chg={s['call_chg']:+,} Put Chg={s['put_chg']:+,})"
            )

        return "\n".join(lines)

    @mcp.tool()
    def options_dashboard() -> str:
        """Get NIFTY & BANKNIFTY options overview — PCR, support, resistance, sentiment.

        Returns:
            Combined dashboard for major indices with OI analysis.
        """
        sections = []
        for idx in ("NIFTY", "BANKNIFTY"):
            try:
                result = analyze_option_chain(symbol=idx, strike_count=10)
                sections.append(result)
            except Exception as e:
                sections.append(f"=== {idx} === Error: {e}")

        return "\n\n" + "=" * 60 + "\n\n".join(sections)

    @mcp.tool()
    def market_regime_analysis(symbol: str = "NIFTY50") -> str:
        """Detect current market regime (trend direction and strength).

        Args:
            symbol: Index symbol (NIFTY50, BANKNIFTY, etc.) or stock symbol.

        Returns:
            Market regime classification, trend direction, breadth analysis.
        """
        from nse_trading_engine.config import NIFTY_INDICES
        from nse_trading_engine.feature_engineering import compute_features
        from nse_trading_engine.scanner import detect_market_regime

        fyers_sym = NIFTY_INDICES.get(symbol.upper(), f"NSE:{symbol}-EQ")

        try:
            df = fetch_history(auth.fyers, fyers_sym, resolution="D", days=365)
        except Exception as e:
            return f"Error fetching data: {e}"

        df = compute_features(df)
        regime = detect_market_regime(df)
        latest = df.iloc[-1]

        lines = [
            f"=== MARKET REGIME: {symbol} ===",
            f"Regime: {regime}",
            "",
            f"Price: {latest['Close']:.2f}",
            _fmt_val("SMA20", latest, ".2f"),
            _fmt_val("SMA50", latest, ".2f"),
            _fmt_val("SMA200", latest, ".2f"),
            _fmt_val("RSI14", latest, ".1f"),
            _fmt_val("ADX14", latest, ".1f"),
            "",
        ]

        # Trend alignment
        above_20 = latest.get("Above_SMA20", 0)
        above_50 = latest.get("Above_SMA50", 0)
        above_200 = latest.get("Above_SMA200", 0)
        alignment = sum([above_20, above_50, above_200])

        if alignment == 3:
            lines.append("Trend Alignment: ALL BULLISH (above all MAs)")
        elif alignment == 2:
            lines.append("Trend Alignment: MOSTLY BULLISH")
        elif alignment == 1:
            lines.append("Trend Alignment: MIXED")
        else:
            lines.append("Trend Alignment: BEARISH (below all MAs)")

        return "\n".join(lines)

    @mcp.tool()
    def sector_analysis(
        symbols: str = "RELIANCE,HDFCBANK,INFY,TCS,ITC,SBIN,LT,BHARTIARTL,TATAMOTORS,HINDALCO",
    ) -> str:
        """Analyze sector/stock relative strength across multiple names.

        Args:
            symbols: Comma-separated symbols to compare

        Returns:
            Relative strength ranking, momentum scores, and sector heatmap.
        """
        from nse_trading_engine.feature_engineering import compute_features

        sym_list = [s.strip() for s in symbols.split(",")]
        results = []

        for sym in sym_list:
            try:
                df = fetch_history(auth.fyers, sym, resolution="D", days=365)
                df = compute_features(df)
                latest = df.iloc[-1]
                results.append(
                    {
                        "symbol": sym,
                        "close": latest["Close"],
                        "roc_20": latest.get("ROC_20", 0),
                        "roc_60": latest.get("ROC_60", 0),
                        "rs_52w": latest.get("RS_52W", 0),
                        "rsi": latest.get("RSI14", 0),
                        "momentum": latest.get("Momentum_Score", 0),
                    }
                )
            except Exception:
                results.append(
                    {
                        "symbol": sym,
                        "close": 0,
                        "roc_20": 0,
                        "roc_60": 0,
                        "rs_52w": 0,
                        "rsi": 0,
                        "momentum": 0,
                    }
                )

        results.sort(key=lambda x: x["momentum"], reverse=True)

        lines = [
            f"{'Rank':>4} {'Symbol':<12} {'Close':>10} {'20D%':>8} {'60D%':>8} "
            f"{'RS_52W':>8} {'RSI':>6} {'Momentum':>10}",
            "-" * 75,
        ]

        for i, r in enumerate(results, 1):
            lines.append(
                f"{i:>4} {r['symbol']:<12} {r['close']:>10.2f} "
                f"{r['roc_20'] * 100:>7.1f}% {r['roc_60'] * 100:>7.1f}% "
                f"{r['rs_52w']:>8.4f} {r['rsi']:>6.1f} {r['momentum']:>10.4f}"
            )

        return "\n".join(lines)

    @mcp.tool()
    def technical_analysis(symbol: str, days: int = 365) -> str:
        """Run comprehensive technical analysis on a single stock.

        Args:
            symbol: NSE symbol, e.g. "RELIANCE"
            days: Days of history to analyze

        Returns:
            Full technical breakdown — trend, momentum, volatility, levels.
        """
        from nse_trading_engine.feature_engineering import compute_features

        df = fetch_history(auth.fyers, symbol, resolution="D", days=days)
        df = compute_features(df)
        latest = df.iloc[-1]

        lines = [
            f"=== TECHNICAL ANALYSIS: {symbol} ===",
            f"Price: {latest['Close']:.2f}",
            "",
            "--- TREND ---",
            f"SMA20:  {latest.get('SMA20', 0):.2f}"
            f"  (Dist: {latest.get('SMA20_Dist', 0) * 100:.1f}%)",
            f"SMA50:  {latest.get('SMA50', 0):.2f}"
            f"  (Dist: {latest.get('SMA50_Dist', 0) * 100:.1f}%)",
            f"SMA200: {latest.get('SMA200', 0):.2f}"
            f"  (Dist: {latest.get('SMA200_Dist', 0) * 100:.1f}%)",
            f"EMA20:  {latest.get('EMA20', 0):.2f}",
            f"EMA50:  {latest.get('EMA50', 0):.2f}",
            f"ADX14:  {latest.get('ADX14', 0):.1f}",
            "",
            "--- MOMENTUM ---",
            f"RSI14: {latest.get('RSI14', 0):.1f}",
            f"RSI21: {latest.get('RSI21', 0):.1f}",
            f"MACD:  {latest.get('MACD', 0):.2f}"
            f" (Signal: {latest.get('MACD_Signal', 0):.2f},"
            f" Hist: {latest.get('MACD_Hist', 0):.2f})",
            f"StochRSI K/D: {latest.get('StochRSI_K', 0):.1f} / {latest.get('StochRSI_D', 0):.1f}",
            f"ROC 20D: {latest.get('ROC_20', 0) * 100:.1f}%",
            f"ROC 60D: {latest.get('ROC_60', 0) * 100:.1f}%",
            "",
            "--- VOLATILITY ---",
            f"ATR14: {latest.get('ATR14', 0):.2f} ({latest.get('ATR_Pct', 0):.2f}%)",
            f"BB Width: {latest.get('BB_Width', 0):.4f}",
            f"BB Position: {latest.get('BB_Position', 0):.2f}",
            f"Vol Contraction: {latest.get('VolatilityContraction', 0):.2f}",
            f"Range Compression: {latest.get('RangeCompression', 0):.4f}",
            "",
            "--- VOLUME ---",
            f"Volume: {latest.get('Volume', 0):,.0f}",
            f"Vol Ratio (vs 20D avg): {latest.get('Volume_Ratio', 0):.2f}x",
            f"Vol Contraction (20/50): {latest.get('Volume_Contraction', 0):.2f}",
            "",
            "--- LEVELS ---",
            f"52W High Distance: {latest.get('Distance_52W_High', 0) * 100:.1f}%",
            f"52W Low Distance: {latest.get('Distance_52W_Low', 0) * 100:.1f}%",
            f"Breakout 20D: {latest.get('Breakout20', 0):.4f}",
            f"Breakout 55D: {latest.get('Breakout55', 0):.4f}",
            f"Breakout 100D: {latest.get('Breakout100', 0):.4f}",
        ]

        return "\n".join(lines)
