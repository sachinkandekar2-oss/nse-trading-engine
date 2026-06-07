"""Institutional Swing Scanner V6.4.

Scans stocks for three strategy setups:
  1. RS Leader — relative strength momentum leaders
  2. Pullback — trend pullbacks to key moving averages
  3. VCP — volatility contraction patterns (Minervini-style)

Each stock receives a composite score and grade (A+, A, B, C, D).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


@dataclass
class ScanResult:
    symbol: str
    strategy: str
    score: float
    grade: str
    signal: str
    rsi: float
    rs_52w: float
    entry: float
    stop_loss: float
    target1: float
    target2: float
    risk_pct: float
    reward_pct: float
    risk_reward: float
    atr_pct: float
    quality_score: float
    market_regime: str = ""
    option_verdict: str = ""
    smart_money_score: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)


def _compute_rr_score(risk_pct: float, reward_pct: float) -> float:
    """Score risk/reward ratio (0-100)."""
    if risk_pct <= 0:
        return 0
    rr = reward_pct / risk_pct
    if rr >= 3:
        return 100
    if rr >= 2:
        return 80
    if rr >= 1.5:
        return 60
    if rr >= 1:
        return 40
    return 20


def _grade(score: float) -> str:
    if score >= 95:
        return "A+"
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    return "D"


def _signal(score: float) -> str:
    if score >= 95:
        return "STRONG BUY"
    if score >= 80:
        return "BUY"
    if score >= 65:
        return "WATCHLIST"
    return "AVOID"


def detect_market_regime(df: pd.DataFrame) -> str:
    """Detect market regime from index/stock data."""
    if len(df) < 200:
        return "UNKNOWN"
    latest = df.iloc[-1]
    sma50 = latest.get("SMA50", np.nan)
    sma200 = latest.get("SMA200", np.nan)
    adx = latest.get("ADX14", np.nan)

    if pd.isna(sma50) or pd.isna(sma200):
        return "UNKNOWN"

    if sma50 > sma200:
        if adx > 25:
            return "STRONG UPTREND"
        return "UPTREND"
    else:
        if adx > 25:
            return "STRONG DOWNTREND"
        return "DOWNTREND"


def scan_rs_leader(df: pd.DataFrame, symbol: str) -> ScanResult | None:
    """RS Leader strategy — stocks showing relative strength momentum."""
    if len(df) < 252:
        return None

    latest = df.iloc[-1]
    rs_52w = latest.get("RS_52W", 0)
    rsi = latest.get("RSI14", 50)
    adx = latest.get("ADX14", 0)
    above_sma50 = latest.get("Above_SMA50", 0)
    above_sma200 = latest.get("Above_SMA200", 0)
    roc_20 = latest.get("ROC_20", 0)
    close = latest["Close"]
    atr = latest.get("ATR14", 0)
    atr_pct = latest.get("ATR_Pct", 0)

    score = 0.0
    # RS near 52-week high
    if rs_52w > 0.95:
        score += 30
    elif rs_52w > 0.90:
        score += 20
    elif rs_52w > 0.85:
        score += 10

    # RSI bullish zone
    if 55 <= rsi <= 75:
        score += 20
    elif 45 <= rsi <= 55:
        score += 10

    # ADX trend strength
    if adx > 30:
        score += 15
    elif adx > 20:
        score += 10

    # Above key MAs
    if above_sma50 and above_sma200:
        score += 20
    elif above_sma50:
        score += 10

    # Momentum
    if roc_20 > 0.05:
        score += 15
    elif roc_20 > 0.02:
        score += 10

    if score < 50:
        return None

    # Trade plan
    entry = close
    stop_loss = close - 2 * atr
    target1 = close + 2 * atr
    target2 = close + 4 * atr
    risk_pct = (close - stop_loss) / close * 100 if close > 0 else 0
    reward_pct = (target1 - close) / close * 100 if close > 0 else 0
    rr_score = _compute_rr_score(risk_pct, reward_pct)

    quality = round(score * 0.45 + rr_score * 0.35 + max(0, 100 - atr_pct * 10) * 0.20, 2)

    return ScanResult(
        symbol=symbol,
        strategy="RS_LEADER",
        score=score,
        grade=_grade(score),
        signal=_signal(score),
        rsi=round(rsi, 2),
        rs_52w=round(rs_52w, 4),
        entry=round(entry, 2),
        stop_loss=round(stop_loss, 2),
        target1=round(target1, 2),
        target2=round(target2, 2),
        risk_pct=round(risk_pct, 2),
        reward_pct=round(reward_pct, 2),
        risk_reward=round(reward_pct / max(risk_pct, 0.01), 2),
        atr_pct=round(atr_pct, 2),
        quality_score=quality,
    )


def scan_pullback(df: pd.DataFrame, symbol: str) -> ScanResult | None:
    """Pullback strategy — trend stocks pulling back to EMAs."""
    if len(df) < 100:
        return None

    latest = df.iloc[-1]
    close = latest["Close"]
    ema20 = latest.get("EMA20", np.nan)
    ema50 = latest.get("EMA50", np.nan)
    sma200 = latest.get("SMA200", np.nan)
    rsi = latest.get("RSI14", 50)
    rs_52w = latest.get("RS_52W", 0)
    atr = latest.get("ATR14", 0)
    atr_pct = latest.get("ATR_Pct", 0)
    vol_ratio = latest.get("Volume_Ratio", 1)

    if pd.isna(ema20) or pd.isna(ema50):
        return None

    score = 0.0

    # EMA alignment (bullish)
    if ema20 > ema50:
        score += 20

    # Price near EMA20 (pullback zone)
    dist_ema20 = abs(close - ema20) / close
    if dist_ema20 < 0.02:
        score += 25
    elif dist_ema20 < 0.04:
        score += 15

    # Above SMA200 (major trend)
    if not pd.isna(sma200) and close > sma200:
        score += 15

    # RSI in pullback zone
    if 40 <= rsi <= 55:
        score += 20
    elif 55 < rsi <= 65:
        score += 10

    # RS strength
    if rs_52w > 0.85:
        score += 10

    # Volume contraction on pullback
    if vol_ratio < 0.8:
        score += 10

    if score < 50:
        return None

    entry = close
    stop_loss = min(ema20, ema50) - atr if not pd.isna(ema50) else close - 2 * atr
    target1 = close + 2 * atr
    target2 = close + 4 * atr
    risk_pct = (close - stop_loss) / close * 100 if close > 0 else 0
    reward_pct = (target1 - close) / close * 100 if close > 0 else 0
    rr_score = _compute_rr_score(risk_pct, reward_pct)

    quality = round(score * 0.45 + rr_score * 0.35 + max(0, 100 - atr_pct * 10) * 0.20, 2)

    return ScanResult(
        symbol=symbol,
        strategy="PULLBACK",
        score=score,
        grade=_grade(score),
        signal=_signal(score),
        rsi=round(rsi, 2),
        rs_52w=round(rs_52w, 4),
        entry=round(entry, 2),
        stop_loss=round(stop_loss, 2),
        target1=round(target1, 2),
        target2=round(target2, 2),
        risk_pct=round(risk_pct, 2),
        reward_pct=round(reward_pct, 2),
        risk_reward=round(reward_pct / max(risk_pct, 0.01), 2),
        atr_pct=round(atr_pct, 2),
        quality_score=quality,
    )


def scan_vcp(df: pd.DataFrame, symbol: str) -> ScanResult | None:
    """VCP (Volatility Contraction Pattern) V6.4 strategy."""
    if len(df) < 100:
        return None

    latest = df.iloc[-1]
    close = latest["Close"]
    rsi = latest.get("RSI14", 50)
    rs_52w = latest.get("RS_52W", 0)
    atr = latest.get("ATR14", 0)
    atr_pct = latest.get("ATR_Pct", 0)

    vol_contraction = latest.get("VolatilityContraction", 1)
    volume_contraction = latest.get("Volume_Contraction", 1)
    range_compression = latest.get("RangeCompression", 1)
    breakout55 = latest.get("Breakout55", 0)

    score = 0.0

    # Volatility contracting
    if vol_contraction < 0.85:
        score += 30

    # Volume contracting
    if volume_contraction < 0.85:
        score += 25

    # Range compressing
    if range_compression < 0.15:
        score += 20

    # Near breakout level
    if breakout55 > 0.90:
        score += 15

    # RS strength
    if rs_52w > 0.85:
        score += 10

    if score < 40:
        return None

    entry = close
    stop_loss = close - 1.5 * atr
    target1 = close + 3 * atr
    target2 = close + 5 * atr
    risk_pct = (close - stop_loss) / close * 100 if close > 0 else 0
    reward_pct = (target1 - close) / close * 100 if close > 0 else 0
    rr_score = _compute_rr_score(risk_pct, reward_pct)

    quality = round(score * 0.45 + rr_score * 0.35 + max(0, 100 - atr_pct * 10) * 0.20, 2)

    return ScanResult(
        symbol=symbol,
        strategy="VCP",
        score=score,
        grade=_grade(score),
        signal=_signal(score),
        rsi=round(rsi, 2),
        rs_52w=round(rs_52w, 4),
        entry=round(entry, 2),
        stop_loss=round(stop_loss, 2),
        target1=round(target1, 2),
        target2=round(target2, 2),
        risk_pct=round(risk_pct, 2),
        reward_pct=round(reward_pct, 2),
        risk_reward=round(reward_pct / max(risk_pct, 0.01), 2),
        atr_pct=round(atr_pct, 2),
        quality_score=quality,
    )


def run_full_scan(
    features_map: dict[str, pd.DataFrame],
) -> list[ScanResult]:
    """Run all scanner strategies across a universe of stocks.

    Args:
        features_map: Dict mapping symbol -> feature-enriched DataFrame.

    Returns:
        List of ScanResult sorted by quality_score descending.
    """
    results: list[ScanResult] = []

    for symbol, df in features_map.items():
        for scanner_fn in (scan_rs_leader, scan_pullback, scan_vcp):
            result = scanner_fn(df, symbol)
            if result is not None:
                results.append(result)

    results.sort(key=lambda r: r.quality_score, reverse=True)
    return results


def format_scan_results(results: list[ScanResult]) -> str:
    """Format scan results as a readable table string."""
    if not results:
        return "No setups found matching criteria."

    lines = [
        f"{'Symbol':<12} {'Strategy':<12} {'Score':>6} {'Grade':<4} "
        f"{'Signal':<14} {'RSI':>6} {'RS_52W':>7} {'Entry':>10} "
        f"{'Stop':>10} {'T1':>10} {'T2':>10} {'R:R':>5} {'Quality':>8}",
        "-" * 130,
    ]

    for r in results:
        lines.append(
            f"{r.symbol:<12} {r.strategy:<12} {r.score:>6.0f} {r.grade:<4} "
            f"{r.signal:<14} {r.rsi:>6.1f} {r.rs_52w:>7.4f} {r.entry:>10.2f} "
            f"{r.stop_loss:>10.2f} {r.target1:>10.2f} {r.target2:>10.2f} "
            f"{r.risk_reward:>5.1f} {r.quality_score:>8.2f}"
        )

    # Summary
    strategies: dict[str, int] = {}
    for r in results:
        strategies[r.strategy] = strategies.get(r.strategy, 0) + 1
    summary_parts = [f"{k}: {v}" for k, v in sorted(strategies.items())]

    trade_ready = [r for r in results if r.signal in ("STRONG BUY", "BUY")]
    watchlist = [r for r in results if r.signal == "WATCHLIST"]

    lines.append("")
    lines.append(f"Total setups: {len(results)} ({', '.join(summary_parts)})")
    lines.append(f"TRADE READY: {len(trade_ready)}")
    lines.append(f"WATCHLIST: {len(watchlist)}")

    if trade_ready:
        best = trade_ready[0]
        lines.append(f"Best setup: {best.symbol} ({best.strategy}) — Score {best.score:.0f}")

    return "\n".join(lines)
