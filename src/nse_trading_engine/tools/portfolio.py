"""Portfolio & Account MCP tools — funds, holdings, positions, profile."""

from __future__ import annotations

from typing import Any

from nse_trading_engine.auth import FyersAuth


def register_portfolio_tools(mcp: Any, auth: FyersAuth) -> None:
    """Register portfolio/account tools on the MCP server."""

    @mcp.tool()
    def get_profile() -> str:
        """Get Fyers account profile information.

        Returns:
            Account name, email, broker details, PAN, exchanges enabled.
        """
        resp = auth.fyers.get_profile()
        if resp.get("s") != "ok":
            return f"Error: {resp.get('message', resp)}"

        d = resp.get("data", {})
        return (
            f"Name: {d.get('name', 'N/A')}\n"
            f"Email: {d.get('email_id', 'N/A')}\n"
            f"PAN: {d.get('PAN', 'N/A')}\n"
            f"Broker: {d.get('display_name', 'N/A')}\n"
            f"FY ID: {d.get('fy_id', 'N/A')}\n"
            f"Exchanges: {', '.join(d.get('exch', []))}"
        )

    @mcp.tool()
    def get_funds() -> str:
        """Get account balance, margin, and fund details.

        Returns:
            Available balance, used margin, total collateral, P&L summary.
        """
        resp = auth.fyers.funds()
        if resp.get("s") != "ok":
            return f"Error: {resp.get('message', resp)}"

        funds = resp.get("fund_limit", [])
        lines = ["=== ACCOUNT FUNDS ==="]
        for item in funds:
            title = item.get("title", "")
            equity = item.get("equityAmount", 0)
            commodity = item.get("commodityAmount", 0)
            if equity or commodity:
                lines.append(f"{title}: Equity={equity:.2f}  Commodity={commodity:.2f}")

        return "\n".join(lines) if len(lines) > 1 else "No fund data available."

    @mcp.tool()
    def get_holdings() -> str:
        """Get portfolio holdings with P&L details.

        Returns:
            Each holding with quantity, avg cost, current value, P&L, % change.
        """
        resp = auth.fyers.holdings()
        if resp.get("s") != "ok":
            return f"Error: {resp.get('message', resp)}"

        holdings = resp.get("holdings", [])
        if not holdings:
            return "No holdings in portfolio."

        lines = [
            f"{'Symbol':<20} {'Qty':>6} {'Avg Cost':>10} {'LTP':>10} "
            f"{'Value':>12} {'P&L':>10} {'%':>7}",
            "-" * 85,
        ]

        total_invested = 0.0
        total_current = 0.0

        for h in holdings:
            sym = h.get("symbol", "")
            qty = h.get("quantity", 0)
            avg = h.get("costPrice", 0)
            ltp = h.get("ltp", 0)
            value = qty * ltp
            invested = qty * avg
            pnl = value - invested
            pct = (pnl / invested * 100) if invested > 0 else 0

            total_invested += invested
            total_current += value

            lines.append(
                f"{sym:<20} {qty:>6} {avg:>10.2f} {ltp:>10.2f} "
                f"{value:>12.2f} {pnl:>10.2f} {pct:>6.1f}%"
            )

        total_pnl = total_current - total_invested
        total_pct = (total_pnl / total_invested * 100) if total_invested > 0 else 0
        lines.append("-" * 85)
        lines.append(
            f"{'TOTAL':<20} {'':>6} {'':>10} {'':>10} "
            f"{total_current:>12.2f} {total_pnl:>10.2f} {total_pct:>6.1f}%"
        )

        return "\n".join(lines)

    @mcp.tool()
    def get_positions() -> str:
        """Get current trading positions (intraday + delivery).

        Returns:
            Open positions with entry price, LTP, quantity, P&L.
        """
        resp = auth.fyers.positions()
        if resp.get("s") != "ok":
            return f"Error: {resp.get('message', resp)}"

        positions = resp.get("netPositions", [])
        if not positions:
            return "No open positions."

        lines = [
            f"{'Symbol':<20} {'Side':<6} {'Qty':>6} {'Avg':>10} "
            f"{'LTP':>10} {'P&L':>10} {'Type':<10}",
            "-" * 80,
        ]

        for p in positions:
            sym = p.get("symbol", "")
            qty = p.get("netQty", 0)
            side = "LONG" if qty > 0 else "SHORT" if qty < 0 else "FLAT"
            avg = p.get("avgPrice", 0)
            ltp = p.get("ltp", 0)
            pnl = p.get("pl", 0)
            prod_type = p.get("productType", "")

            lines.append(
                f"{sym:<20} {side:<6} {abs(qty):>6} {avg:>10.2f} "
                f"{ltp:>10.2f} {pnl:>10.2f} {prod_type:<10}"
            )

        total_pnl = sum(p.get("pl", 0) for p in positions)
        lines.append("-" * 80)
        lines.append(f"Total P&L: {total_pnl:.2f}")

        return "\n".join(lines)
