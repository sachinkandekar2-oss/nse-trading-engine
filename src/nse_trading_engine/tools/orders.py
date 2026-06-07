"""Order Management MCP tools — place, modify, cancel orders."""

from __future__ import annotations

from typing import Any

from nse_trading_engine.auth import FyersAuth


def register_order_tools(mcp: Any, auth: FyersAuth) -> None:
    """Register order management tools on the MCP server."""

    @mcp.tool()
    def place_order(
        symbol: str,
        quantity: int,
        order_type: str = "MARKET",
        side: str = "BUY",
        product_type: str = "CNC",
        limit_price: float = 0,
        stop_price: float = 0,
        disclosed_quantity: int = 0,
        validity: str = "DAY",
    ) -> str:
        """Place a new order on NSE.

        Args:
            symbol: NSE symbol, e.g. "RELIANCE" or "NSE:RELIANCE-EQ"
            quantity: Number of shares
            order_type: MARKET, LIMIT, SL, SL-M
            side: BUY or SELL
            product_type: CNC (delivery), INTRADAY, MARGIN, BO, CO
            limit_price: Limit price (for LIMIT/SL orders)
            stop_price: Stop/trigger price (for SL/SL-M orders)
            disclosed_quantity: Disclosed quantity (0 = full)
            validity: DAY or IOC

        Returns:
            Order ID and status.
        """
        from nse_trading_engine.data_feed import _fyers_symbol

        fyers_sym = _fyers_symbol(symbol)

        side_map = {"BUY": 1, "SELL": -1}
        type_map = {"MARKET": 2, "LIMIT": 1, "SL": 3, "SL-M": 4}

        data = {
            "symbol": fyers_sym,
            "qty": quantity,
            "type": type_map.get(order_type.upper(), 2),
            "side": side_map.get(side.upper(), 1),
            "productType": product_type.upper(),
            "limitPrice": limit_price,
            "stopPrice": stop_price,
            "disclosedQty": disclosed_quantity,
            "validity": validity.upper(),
            "offlineOrder": False,
        }

        resp = auth.fyers.place_order(data=data)
        if resp.get("s") == "ok":
            order_id = resp.get("id", "N/A")
            return (
                f"Order placed successfully!\nOrder ID: {order_id}\n"
                f"{side} {quantity} {symbol} @ {order_type}"
            )
        return f"Order failed: {resp.get('message', resp)}"

    @mcp.tool()
    def modify_order(
        order_id: str,
        quantity: int = 0,
        limit_price: float = 0,
        stop_price: float = 0,
        order_type: str = "",
    ) -> str:
        """Modify an existing pending order.

        Args:
            order_id: The order ID to modify
            quantity: New quantity (0 = unchanged)
            limit_price: New limit price (0 = unchanged)
            stop_price: New stop price (0 = unchanged)
            order_type: New order type (empty = unchanged)

        Returns:
            Modification status.
        """
        type_map = {"MARKET": 2, "LIMIT": 1, "SL": 3, "SL-M": 4}

        data: dict[str, Any] = {"id": order_id}
        if quantity > 0:
            data["qty"] = quantity
        if limit_price > 0:
            data["limitPrice"] = limit_price
        if stop_price > 0:
            data["stopPrice"] = stop_price
        if order_type:
            data["type"] = type_map.get(order_type.upper(), 2)

        resp = auth.fyers.modify_order(data=data)
        if resp.get("s") == "ok":
            return f"Order {order_id} modified successfully."
        return f"Modify failed: {resp.get('message', resp)}"

    @mcp.tool()
    def cancel_order(order_id: str) -> str:
        """Cancel a pending order.

        Args:
            order_id: The order ID to cancel

        Returns:
            Cancellation status.
        """
        data = {"id": order_id}
        resp = auth.fyers.cancel_order(data=data)
        if resp.get("s") == "ok":
            return f"Order {order_id} cancelled successfully."
        return f"Cancel failed: {resp.get('message', resp)}"

    @mcp.tool()
    def get_orders() -> str:
        """Get all orders for today (pending, completed, rejected).

        Returns:
            Order book with status, type, quantity, price for each order.
        """
        resp = auth.fyers.orderbook()
        if resp.get("s") != "ok":
            return f"Error: {resp.get('message', resp)}"

        orders = resp.get("orderBook", [])
        if not orders:
            return "No orders today."

        side_map = {1: "BUY", -1: "SELL"}
        type_map = {1: "LIMIT", 2: "MARKET", 3: "SL", 4: "SL-M"}
        status_map = {
            1: "CANCELLED",
            2: "TRADED",
            3: "TRANSIT",
            4: "REJECTED",
            5: "PENDING",
            6: "EXPIRED",
        }

        lines = [
            f"{'ID':<20} {'Symbol':<20} {'Side':<5} {'Type':<8} "
            f"{'Qty':>5} {'Price':>10} {'Status':<12}",
            "-" * 90,
        ]

        for o in orders:
            lines.append(
                f"{o.get('id', ''):<20} {o.get('symbol', ''):<20} "
                f"{side_map.get(o.get('side', 0), '?'):<5} "
                f"{type_map.get(o.get('type', 0), '?'):<8} "
                f"{o.get('qty', 0):>5} {o.get('limitPrice', 0):>10.2f} "
                f"{status_map.get(o.get('status', 0), str(o.get('status', ''))):<12}"
            )

        return "\n".join(lines)

    @mcp.tool()
    def get_tradebook() -> str:
        """Get today's executed trades.

        Returns:
            Trade book with execution details for each fill.
        """
        resp = auth.fyers.tradebook()
        if resp.get("s") != "ok":
            return f"Error: {resp.get('message', resp)}"

        trades = resp.get("tradeBook", [])
        if not trades:
            return "No trades executed today."

        side_map = {1: "BUY", -1: "SELL"}
        lines = [
            f"{'Symbol':<20} {'Side':<5} {'Qty':>6} {'Price':>10} {'Time':<12}",
            "-" * 60,
        ]

        for t in trades:
            lines.append(
                f"{t.get('symbol', ''):<20} "
                f"{side_map.get(t.get('side', 0), '?'):<5} "
                f"{t.get('tradedQty', 0):>6} "
                f"{t.get('tradePrice', 0):>10.2f} "
                f"{t.get('orderDateTime', ''):<12}"
            )

        return "\n".join(lines)
