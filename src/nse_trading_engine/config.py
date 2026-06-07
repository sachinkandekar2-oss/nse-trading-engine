"""Configuration management for NSE Trading Engine."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

load_dotenv(PROJECT_ROOT / ".env")


@dataclass
class FyersConfig:
    client_id: str = field(default_factory=lambda: os.getenv("FYERS_CLIENT_ID", ""))
    secret_key: str = field(default_factory=lambda: os.getenv("FYERS_SECRET_KEY", ""))
    redirect_uri: str = field(
        default_factory=lambda: os.getenv("FYERS_REDIRECT_URI", "http://localhost:8080/")
    )
    access_token: str = field(default_factory=lambda: os.getenv("FYERS_ACCESS_TOKEN", ""))

    @property
    def is_configured(self) -> bool:
        return bool(self.client_id and self.secret_key)

    @property
    def is_authenticated(self) -> bool:
        return bool(self.access_token)


# NSE F&O universe — large-cap stocks commonly traded
FNO_UNIVERSE: list[str] = [
    "RELIANCE",
    "HDFCBANK",
    "ICICIBANK",
    "INFY",
    "TCS",
    "LT",
    "SBIN",
    "BHARTIARTL",
    "HINDUNILVR",
    "ITC",
    "KOTAKBANK",
    "AXISBANK",
    "BAJFINANCE",
    "MARUTI",
    "HCLTECH",
    "WIPRO",
    "SUNPHARMA",
    "TITAN",
    "ULTRACEMCO",
    "NESTLEIND",
    "TATAMOTORS",
    "M&M",
    "ADANIENT",
    "ADANIPORTS",
    "POWERGRID",
    "NTPC",
    "ONGC",
    "JSWSTEEL",
    "TATASTEEL",
    "COALINDIA",
    "TECHM",
    "DRREDDY",
    "CIPLA",
    "DIVISLAB",
    "APOLLOHOSP",
    "EICHERMOT",
    "BAJAJFINSV",
    "HEROMOTOCO",
    "BPCL",
    "GRASIM",
    "BRITANNIA",
    "INDUSINDBK",
    "HINDALCO",
    "SHRIRAMFIN",
    "TRENT",
    "POLYCAB",
    "HAL",
    "BEL",
    "JIOFIN",
    "ZOMATO",
]

# Nifty indices
NIFTY_INDICES: dict[str, str] = {
    "NIFTY50": "NSE:NIFTY50-INDEX",
    "BANKNIFTY": "NSE:NIFTYBANK-INDEX",
    "FINNIFTY": "NSE:FINNIFTY-INDEX",
    "MIDCPNIFTY": "NSE:MIDCPNIFTY-INDEX",
}

# Scanner thresholds
SCANNER_THRESHOLDS = {
    "min_score_strong_buy": 95,
    "min_score_buy": 80,
    "min_score_watchlist": 65,
    "min_rs_leader": 80,
    "min_pullback_score": 70,
    "min_vcp_score": 60,
    "reject_profit_factor": 1.3,
    "reject_win_rate": 0.45,
    "reject_max_drawdown": 0.20,
}
