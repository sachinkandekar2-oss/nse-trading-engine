"""Backtest MCP tools — run and analyze strategy backtests."""

from __future__ import annotations

from typing import Any

from nse_trading_engine.auth import FyersAuth


def register_backtest_tools(mcp: Any, auth: FyersAuth) -> None:
    """Register backtest tools on the MCP server."""

    @mcp.tool()
    def run_backtest(
        symbol: str,
        strategy: str = "RS_LEADER",
        days: int = 1500,
        initial_capital: float = 100_000,
        risk_per_trade: float = 0.02,
        stop_atr_mult: float = 2.0,
        target_atr_mult: float = 4.0,
        max_holding_days: int = 20,
    ) -> str:
        """Run a backtest for a single stock using a given strategy.

        Args:
            symbol: NSE symbol, e.g. "RELIANCE"
            strategy: Strategy to test — RS_LEADER, PULLBACK, or VCP
            days: Days of history (default 1500 ~ 6 years)
            initial_capital: Starting capital (default 100000)
            risk_per_trade: Risk per trade as fraction (default 0.02 = 2%)
            stop_atr_mult: Stop loss ATR multiplier (default 2.0)
            target_atr_mult: Target ATR multiplier (default 4.0)
            max_holding_days: Max days to hold (default 20)

        Returns:
            Backtest metrics — win rate, profit factor, Sharpe, CAGR, max drawdown.
        """
        from nse_trading_engine.backtest import backtest_swing, format_backtest_result
        from nse_trading_engine.data_feed import fetch_history
        from nse_trading_engine.feature_engineering import compute_features
        from nse_trading_engine.scanner import scan_pullback, scan_rs_leader, scan_vcp

        df = fetch_history(auth.fyers, symbol, resolution="D", days=days)
        df = compute_features(df)

        # Generate entry signals based on strategy
        strategy_map = {
            "RS_LEADER": scan_rs_leader,
            "PULLBACK": scan_pullback,
            "VCP": scan_vcp,
        }

        scanner_fn = strategy_map.get(strategy.upper())
        if not scanner_fn:
            return f"Unknown strategy: {strategy}. Use RS_LEADER, PULLBACK, or VCP."

        # Walk through data and mark entries using rolling window
        df["Signal_Entry"] = False
        window = 252
        for i in range(window, len(df)):
            window_df = df.iloc[max(0, i - window) : i + 1].copy()
            result = scanner_fn(window_df, symbol)
            if result and result.score >= 65:
                df.loc[df.index[i], "Signal_Entry"] = True

        bt = backtest_swing(
            df,
            symbol,
            strategy=strategy,
            entry_col="Signal_Entry",
            initial_capital=initial_capital,
            risk_per_trade=risk_per_trade,
            stop_atr_mult=stop_atr_mult,
            target_atr_mult=target_atr_mult,
            max_holding_days=max_holding_days,
        )

        return format_backtest_result(bt)

    @mcp.tool()
    def run_portfolio_backtest(
        symbols: str = "RELIANCE,HDFCBANK,INFY,TCS,SBIN,ICICIBANK,LT,BHARTIARTL,ITC,TATAMOTORS",
        strategy: str = "RS_LEADER",
        days: int = 1500,
        initial_capital: float = 1_000_000,
        max_positions: int = 10,
    ) -> str:
        """Run a portfolio backtest across multiple stocks.

        Args:
            symbols: Comma-separated symbols (default: top 10 large-caps)
            strategy: Strategy — RS_LEADER, PULLBACK, or VCP
            days: Days of history
            initial_capital: Total starting capital
            max_positions: Max simultaneous positions

        Returns:
            Per-stock and aggregate backtest results.
        """
        import time

        import numpy as np

        from nse_trading_engine.backtest import backtest_swing
        from nse_trading_engine.data_feed import fetch_history
        from nse_trading_engine.feature_engineering import compute_features
        from nse_trading_engine.scanner import scan_pullback, scan_rs_leader, scan_vcp

        sym_list = [s.strip() for s in symbols.split(",")]
        per_stock_capital = initial_capital / max(max_positions, 1)

        strategy_map = {
            "RS_LEADER": scan_rs_leader,
            "PULLBACK": scan_pullback,
            "VCP": scan_vcp,
        }

        scanner_fn = strategy_map.get(strategy.upper())
        if not scanner_fn:
            return f"Unknown strategy: {strategy}"

        all_results: list[Any] = []
        for sym in sym_list:
            try:
                df = fetch_history(auth.fyers, sym, resolution="D", days=days)
                df = compute_features(df)

                df["Signal_Entry"] = False
                window = 252
                for i in range(window, len(df)):
                    window_df = df.iloc[max(0, i - window) : i + 1].copy()
                    result = scanner_fn(window_df, sym)
                    if result and result.score >= 65:
                        df.loc[df.index[i], "Signal_Entry"] = True

                bt = backtest_swing(
                    df,
                    sym,
                    strategy=strategy,
                    entry_col="Signal_Entry",
                    initial_capital=per_stock_capital,
                )
                all_results.append(bt)
                time.sleep(0.3)
            except Exception:
                all_results.append(None)

        lines = [f"=== PORTFOLIO BACKTEST: {strategy} ===\n"]
        lines.append(
            f"{'Symbol':<12} {'Trades':>7} {'Win%':>6} {'PF':>6} "
            f"{'Return%':>9} {'CAGR%':>7} {'Sharpe':>7} {'MaxDD%':>7} {'Verdict':>8}"
        )
        lines.append("-" * 85)

        total_trades = 0
        total_winners = 0

        for bt in all_results:
            if bt is None:
                continue
            verdict = (
                "PASS"
                if (bt.profit_factor >= 1.3 and bt.win_rate >= 0.45 and bt.max_drawdown <= 20)
                else "FAIL"
            )
            lines.append(
                f"{bt.symbol:<12} {bt.total_trades:>7} {bt.win_rate * 100:>5.1f}% "
                f"{bt.profit_factor:>6.2f} {bt.total_return:>8.1f}% "
                f"{bt.cagr:>6.1f}% {bt.sharpe_ratio:>7.2f} "
                f"{bt.max_drawdown:>6.1f}% {verdict:>8}"
            )
            total_trades += bt.total_trades
            total_winners += bt.winning_trades

        valid = [bt for bt in all_results if bt is not None]
        if valid:
            avg_pf = np.mean([bt.profit_factor for bt in valid])
            avg_wr = total_winners / max(total_trades, 1)
            avg_sharpe = np.mean([bt.sharpe_ratio for bt in valid])
            lines.append("-" * 85)
            lines.append(
                f"{'AGGREGATE':<12} {total_trades:>7} {avg_wr * 100:>5.1f}% "
                f"{avg_pf:>6.2f} {'':>9} {'':>7} {avg_sharpe:>7.2f}"
            )

        return "\n".join(lines)

    @mcp.tool()
    def compare_strategies(
        symbol: str = "RELIANCE",
        days: int = 1500,
    ) -> str:
        """Compare all three strategies (RS Leader, Pullback, VCP) on a single stock.

        Args:
            symbol: NSE symbol to test
            days: Days of history

        Returns:
            Side-by-side comparison of all strategies.
        """
        lines = [f"=== STRATEGY COMPARISON: {symbol} ===\n"]

        for strategy in ("RS_LEADER", "PULLBACK", "VCP"):
            try:
                result = run_backtest(
                    symbol=symbol,
                    strategy=strategy,
                    days=days,
                )
                lines.append(result)
                lines.append("")
            except Exception as e:
                lines.append(f"{strategy}: Error — {e}\n")

        return "\n".join(lines)
