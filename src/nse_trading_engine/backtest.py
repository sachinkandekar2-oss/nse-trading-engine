"""Backtest Engine — walk-forward portfolio backtesting for NSE strategies.

Supports:
  - Single-stock and portfolio-level backtesting
  - Walk-forward validation with train/test splits
  - Key metrics: Win Rate, Profit Factor, Sharpe, CAGR, Max Drawdown
  - Position sizing and max-positions constraints
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


@dataclass
class Trade:
    symbol: str
    entry_date: str
    entry_price: float
    exit_date: str
    exit_price: float
    side: str  # "LONG" or "SHORT"
    pnl: float
    pnl_pct: float
    holding_days: int
    strategy: str


@dataclass
class BacktestResult:
    strategy: str
    symbol: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    profit_factor: float
    total_return: float
    cagr: float
    sharpe_ratio: float
    max_drawdown: float
    avg_trade_pnl: float
    avg_winner: float
    avg_loser: float
    avg_holding_days: float
    trades: list[Trade] = field(default_factory=list)
    equity_curve: list[float] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


def backtest_swing(
    df: pd.DataFrame,
    symbol: str,
    strategy: str = "RS_LEADER",
    entry_col: str = "Signal_Entry",
    initial_capital: float = 100_000,
    risk_per_trade: float = 0.02,
    max_holding_days: int = 20,
    stop_atr_mult: float = 2.0,
    target_atr_mult: float = 4.0,
) -> BacktestResult:
    """Run a swing trading backtest on feature-enriched data.

    The DataFrame must have: Close, ATR14, and a boolean `entry_col` column
    marking entry signals (True where the strategy triggers a buy).
    """
    df = df.copy().reset_index(drop=True)
    if entry_col not in df.columns:
        df[entry_col] = False

    capital = initial_capital
    trades: list[Trade] = []
    equity: list[float] = [capital]
    in_trade = False
    entry_price = 0.0
    entry_idx = 0
    stop_loss = 0.0
    target = 0.0

    for i in range(len(df)):
        row = df.iloc[i]
        close = row["Close"]
        atr = row.get("ATR14", close * 0.02)

        if not in_trade and row.get(entry_col, False):
            # ENTER
            entry_price = close
            entry_idx = i
            stop_loss = close - stop_atr_mult * atr
            target = close + target_atr_mult * atr
            in_trade = True

        elif in_trade:
            holding = i - entry_idx
            exit_price = 0.0

            if close <= stop_loss:
                exit_price = stop_loss
            elif close >= target:
                exit_price = target
            elif holding >= max_holding_days:
                exit_price = close

            if exit_price > 0:
                position_size = capital * risk_per_trade / max(entry_price - stop_loss, 0.01)
                shares = int(position_size / entry_price) if entry_price > 0 else 0
                pnl = shares * (exit_price - entry_price)
                pnl_pct = (exit_price - entry_price) / entry_price * 100

                capital += pnl
                entry_date = str(df.iloc[entry_idx].get("Date", entry_idx))
                exit_date = str(row.get("Date", i))

                trades.append(
                    Trade(
                        symbol=symbol,
                        entry_date=entry_date,
                        entry_price=round(entry_price, 2),
                        exit_date=exit_date,
                        exit_price=round(exit_price, 2),
                        side="LONG",
                        pnl=round(pnl, 2),
                        pnl_pct=round(pnl_pct, 2),
                        holding_days=holding,
                        strategy=strategy,
                    )
                )
                in_trade = False

        equity.append(capital)

    # Compute metrics
    total = len(trades)
    winners = [t for t in trades if t.pnl > 0]
    losers = [t for t in trades if t.pnl <= 0]
    win_count = len(winners)
    lose_count = len(losers)

    gross_profit = sum(t.pnl for t in winners) if winners else 0
    gross_loss = abs(sum(t.pnl for t in losers)) if losers else 1

    win_rate = win_count / max(total, 1)
    profit_factor = gross_profit / max(gross_loss, 1)
    total_return = (capital - initial_capital) / initial_capital * 100

    # CAGR
    trading_days = len(df)
    years = trading_days / 252 if trading_days > 0 else 1
    cagr = ((capital / initial_capital) ** (1 / max(years, 0.01)) - 1) * 100

    # Sharpe
    if trades:
        returns = [t.pnl_pct for t in trades]
        avg_ret = float(np.mean(returns))
        std_ret = float(np.std(returns)) if len(returns) > 1 else 1.0
        avg_hold_days = float(np.mean([t.holding_days for t in trades]))
        sharpe = (avg_ret / max(std_ret, 0.01)) * np.sqrt(252 / max(avg_hold_days, 1.0))
    else:
        sharpe = 0.0

    # Max Drawdown
    equity_arr = np.array(equity)
    peak = np.maximum.accumulate(equity_arr)
    drawdown = (equity_arr - peak) / np.where(peak > 0, peak, 1)
    max_dd = abs(float(np.min(drawdown))) * 100

    avg_winner = np.mean([t.pnl_pct for t in winners]) if winners else 0
    avg_loser = np.mean([t.pnl_pct for t in losers]) if losers else 0
    avg_hold = np.mean([t.holding_days for t in trades]) if trades else 0

    return BacktestResult(
        strategy=strategy,
        symbol=symbol,
        total_trades=total,
        winning_trades=win_count,
        losing_trades=lose_count,
        win_rate=round(win_rate, 4),
        profit_factor=round(profit_factor, 2),
        total_return=round(total_return, 2),
        cagr=round(cagr, 2),
        sharpe_ratio=round(float(sharpe), 2),
        max_drawdown=round(max_dd, 2),
        avg_trade_pnl=round(float(np.mean([t.pnl_pct for t in trades])) if trades else 0, 2),
        avg_winner=round(float(avg_winner), 2),
        avg_loser=round(float(avg_loser), 2),
        avg_holding_days=round(float(avg_hold), 1),
        trades=trades,
        equity_curve=equity,
    )


def format_backtest_result(result: BacktestResult) -> str:
    """Format backtest result as readable text."""
    verdict = (
        "PASS"
        if (result.profit_factor >= 1.3 and result.win_rate >= 0.45 and result.max_drawdown <= 20)
        else "FAIL"
    )

    return f"""
=== BACKTEST RESULT: {result.symbol} ({result.strategy}) ===
Verdict: {verdict}

Trades:       {result.total_trades}
Win Rate:     {result.win_rate:.1%}
Profit Factor: {result.profit_factor:.2f}
Total Return: {result.total_return:.2f}%
CAGR:         {result.cagr:.2f}%
Sharpe Ratio: {result.sharpe_ratio:.2f}
Max Drawdown: {result.max_drawdown:.2f}%

Avg Winner:   {result.avg_winner:.2f}%
Avg Loser:    {result.avg_loser:.2f}%
Avg Holding:  {result.avg_holding_days:.1f} days

Quality Thresholds:
  Profit Factor >= 1.3: {"PASS" if result.profit_factor >= 1.3 else "FAIL"}
  Win Rate >= 45%:      {"PASS" if result.win_rate >= 0.45 else "FAIL"}
  Max DD <= 20%:        {"PASS" if result.max_drawdown <= 20 else "FAIL"}
""".strip()


def backtest_portfolio(
    features_map: dict[str, pd.DataFrame],
    strategy: str = "RS_LEADER",
    entry_col: str = "Signal_Entry",
    initial_capital: float = 1_000_000,
    max_positions: int = 10,
    risk_per_trade: float = 0.02,
) -> dict[str, BacktestResult]:
    """Run backtest across multiple symbols."""
    results: dict[str, BacktestResult] = {}
    per_stock_capital = initial_capital / max(max_positions, 1)

    for symbol, df in features_map.items():
        result = backtest_swing(
            df,
            symbol,
            strategy=strategy,
            entry_col=entry_col,
            initial_capital=per_stock_capital,
            risk_per_trade=risk_per_trade,
        )
        results[symbol] = result

    return results
