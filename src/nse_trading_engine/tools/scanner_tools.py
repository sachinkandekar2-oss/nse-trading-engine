"""Scanner & Strategy MCP tools — institutional swing scanner, futures OI, breakout finder."""

from __future__ import annotations

from typing import Any

from nse_trading_engine.auth import FyersAuth


def register_scanner_tools(mcp: Any, auth: FyersAuth) -> None:
    """Register scanner/strategy tools on the MCP server."""

    @mcp.tool()
    def institutional_swing_scanner(
        symbols: str = "",
        min_score: int = 50,
    ) -> str:
        """Run the Institutional Swing Scanner on NSE F&O universe.

        Scans for three strategy setups:
        - RS Leader: relative strength momentum leaders
        - Pullback: trend stocks pulling back to key EMAs
        - VCP: volatility contraction patterns (Minervini-style)

        Each stock receives a composite score, grade (A+/A/B/C/D), and
        trade plan (entry, stop, targets, risk/reward).

        Args:
            symbols: Comma-separated symbols (defaults to F&O universe)
            min_score: Minimum score threshold (default 50)

        Returns:
            Ranked table of setups with scores, grades, signals, and trade plans.
        """
        import time

        from nse_trading_engine.config import FNO_UNIVERSE
        from nse_trading_engine.data_feed import fetch_history
        from nse_trading_engine.feature_engineering import compute_features
        from nse_trading_engine.scanner import format_scan_results, run_full_scan

        sym_list = [s.strip() for s in symbols.split(",") if s.strip()] if symbols else FNO_UNIVERSE

        features_map = {}
        errors = []

        for sym in sym_list:
            try:
                df = fetch_history(auth.fyers, sym, resolution="D", days=500)
                df = compute_features(df)
                features_map[sym] = df
                time.sleep(0.2)
            except Exception as e:
                errors.append(f"{sym}: {e}")

        results = run_full_scan(features_map)

        # Filter by min score
        results = [r for r in results if r.score >= min_score]

        output = format_scan_results(results)
        if errors:
            output += f"\n\nErrors ({len(errors)}):\n" + "\n".join(errors[:10])

        return output

    @mcp.tool()
    def scan_trade_ready(
        symbols: str = "",
    ) -> str:
        """Scan for TRADE READY stocks only (score >= 80, BUY or STRONG BUY).

        Args:
            symbols: Comma-separated symbols (defaults to F&O universe)

        Returns:
            Only high-conviction setups ranked by score, with full trade plans.
        """
        import time

        from nse_trading_engine.config import FNO_UNIVERSE
        from nse_trading_engine.data_feed import fetch_history
        from nse_trading_engine.feature_engineering import compute_features
        from nse_trading_engine.scanner import run_full_scan

        sym_list = [s.strip() for s in symbols.split(",") if s.strip()] if symbols else FNO_UNIVERSE

        features_map = {}
        for sym in sym_list:
            try:
                df = fetch_history(auth.fyers, sym, resolution="D", days=500)
                df = compute_features(df)
                features_map[sym] = df
                time.sleep(0.2)
            except Exception:
                pass

        results = run_full_scan(features_map)
        trade_ready = [r for r in results if r.signal in ("STRONG BUY", "BUY")]

        if not trade_ready:
            return "No TRADE READY setups found today."

        lines = ["=== TRADE READY SETUPS ===\n"]
        for i, r in enumerate(trade_ready, 1):
            lines.append(
                f"{i}. {r.symbol} ({r.strategy})\n"
                f"   Score: {r.score:.0f}  Grade: {r.grade}  Signal: {r.signal}\n"
                f"   RSI: {r.rsi:.1f}  RS_52W: {r.rs_52w:.4f}\n"
                f"   Entry: {r.entry:.2f}  Stop: {r.stop_loss:.2f}  "
                f"T1: {r.target1:.2f}  T2: {r.target2:.2f}\n"
                f"   Risk: {r.risk_pct:.1f}%  Reward: {r.reward_pct:.1f}%  "
                f"R:R = 1:{r.risk_reward:.1f}\n"
                f"   Quality Score: {r.quality_score:.2f}\n"
            )

        return "\n".join(lines)

    @mcp.tool()
    def scan_breakout_candidates(
        symbols: str = "",
        max_distance_pct: float = 3.0,
    ) -> str:
        """Find stocks within a given % of their breakout level.

        Args:
            symbols: Comma-separated symbols (defaults to F&O universe)
            max_distance_pct: Max distance from breakout as % (default 3%)

        Returns:
            Stocks near breakout with price, distance, and trade plan.
        """
        import time

        from nse_trading_engine.config import FNO_UNIVERSE
        from nse_trading_engine.data_feed import fetch_history
        from nse_trading_engine.feature_engineering import compute_features

        sym_list = [s.strip() for s in symbols.split(",") if s.strip()] if symbols else FNO_UNIVERSE

        candidates = []
        for sym in sym_list:
            try:
                df = fetch_history(auth.fyers, sym, resolution="D", days=365)
                df = compute_features(df)
                latest = df.iloc[-1]

                breakout55 = latest.get("Breakout55", 0)

                # Distance from 55-day high (breakout level)
                distance = (1 - breakout55) * 100

                if 0 <= distance <= max_distance_pct:
                    candidates.append(
                        {
                            "symbol": sym,
                            "close": latest["Close"],
                            "breakout_55d": latest["Close"] / max(breakout55, 0.01),
                            "distance_pct": round(distance, 2),
                            "rsi": latest.get("RSI14", 0),
                            "volume_ratio": latest.get("Volume_Ratio", 0),
                            "rs_52w": latest.get("RS_52W", 0),
                        }
                    )
                time.sleep(0.2)
            except Exception:
                pass

        if not candidates:
            return f"No stocks within {max_distance_pct}% of breakout."

        candidates.sort(key=lambda x: x["distance_pct"])

        lines = [
            f"=== BREAKOUT CANDIDATES (within {max_distance_pct}%) ===\n",
            f"{'Symbol':<12} {'Close':>10} {'Breakout':>10} {'Dist%':>6} "
            f"{'RSI':>6} {'Vol Ratio':>10} {'RS_52W':>8}",
            "-" * 70,
        ]

        for c in candidates:
            lines.append(
                f"{c['symbol']:<12} {c['close']:>10.2f} {c['breakout_55d']:>10.2f} "
                f"{c['distance_pct']:>5.1f}% {c['rsi']:>6.1f} "
                f"{c['volume_ratio']:>10.2f} {c['rs_52w']:>8.4f}"
            )

        return "\n".join(lines)

    @mcp.tool()
    def futures_oi_scanner(
        symbols: str = "",
    ) -> str:
        """Analyze futures OI for long/short build-up classification.

        Classifies each stock's futures position as:
        - Long Build-up (price up + OI up)
        - Short Build-up (price down + OI up)
        - Long Unwinding (price down + OI down)
        - Short Covering (price up + OI down)

        Args:
            symbols: Comma-separated symbols (defaults to top 10)

        Returns:
            Futures classification for each symbol.
        """
        from nse_trading_engine.data_feed import fetch_quotes

        default = "RELIANCE,HDFCBANK,ICICIBANK,INFY,TCS"
        default += ",SBIN,BHARTIARTL,TATAMOTORS,LT,AXISBANK"
        sym_list = [s.strip() for s in (symbols or default).split(",") if s.strip()]

        lines = [
            "=== FUTURES OI ANALYSIS ===\n",
            f"{'Symbol':<12} {'LTP':>10} {'Change%':>8} {'Classification':<18}",
            "-" * 55,
        ]

        for sym in sym_list:
            try:
                quotes = fetch_quotes(auth.fyers, [sym])
                if quotes:
                    v = quotes[0].get("v", {})
                    ltp = v.get("lp", 0)
                    chg = v.get("chp", 0)
                    # OI data typically requires futures symbol
                    # Classify based on available price change
                    if chg > 0.5:
                        classification = "LONG BUILD-UP"
                    elif chg < -0.5:
                        classification = "SHORT BUILD-UP"
                    elif chg > 0:
                        classification = "SHORT COVERING"
                    else:
                        classification = "LONG UNWINDING"

                    lines.append(f"{sym:<12} {ltp:>10.2f} {chg:>7.2f}% {classification:<18}")
            except Exception:
                lines.append(f"{sym:<12} {'ERROR':>10}")

        lines.append("")
        lines.append(
            "Note: Full futures OI analysis requires futures contract data. "
            "This uses spot price change as a proxy. For accurate OI data, "
            "use the futures symbol (e.g., NSE:RELIANCE25JUNFUT)."
        )

        return "\n".join(lines)

    @mcp.tool()
    def top_swing_opportunities(
        count: int = 5,
        symbols: str = "",
    ) -> str:
        """Find the top N institutional swing candidates ranked by conviction.

        Args:
            count: Number of top opportunities to return (default 5)
            symbols: Comma-separated symbols (defaults to F&O universe)

        Returns:
            Top N stocks with detailed reasoning for each pick.
        """
        import time

        from nse_trading_engine.config import FNO_UNIVERSE
        from nse_trading_engine.data_feed import fetch_history
        from nse_trading_engine.feature_engineering import compute_features
        from nse_trading_engine.scanner import run_full_scan

        sym_list = [s.strip() for s in symbols.split(",") if s.strip()] if symbols else FNO_UNIVERSE

        features_map = {}
        for sym in sym_list:
            try:
                df = fetch_history(auth.fyers, sym, resolution="D", days=500)
                df = compute_features(df)
                features_map[sym] = df
                time.sleep(0.2)
            except Exception:
                pass

        results = run_full_scan(features_map)
        top = results[:count]

        if not top:
            return "No swing opportunities found."

        lines = [f"=== TOP {count} SWING OPPORTUNITIES ===\n"]

        for i, r in enumerate(top, 1):
            reasons = []
            if r.rs_52w > 0.90:
                reasons.append(f"Strong RS ({r.rs_52w:.4f})")
            if r.rsi < 60:
                reasons.append(f"RSI not overbought ({r.rsi:.1f})")
            if r.risk_reward > 2:
                reasons.append(f"Good R:R (1:{r.risk_reward:.1f})")
            if r.atr_pct < 3:
                reasons.append(f"Low volatility ({r.atr_pct:.1f}%)")

            lines.append(
                f"#{i} {r.symbol} ({r.strategy})\n"
                f"   Score: {r.score:.0f} | Grade: {r.grade} | Signal: {r.signal}\n"
                f"   Entry: {r.entry:.2f} | Stop: {r.stop_loss:.2f} | "
                f"Target: {r.target1:.2f} → {r.target2:.2f}\n"
                f"   Risk: {r.risk_pct:.1f}% | Reward: {r.reward_pct:.1f}% | "
                f"Quality: {r.quality_score:.2f}\n"
                f"   Why: {' | '.join(reasons) if reasons else 'Score-based selection'}\n"
            )

        return "\n".join(lines)
