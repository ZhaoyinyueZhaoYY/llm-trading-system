from __future__ import annotations

import logging
from datetime import datetime
from uuid import uuid4

from trading.broker.base import AccountInfo, BaseBroker

logger = logging.getLogger(__name__)


class PaperBroker(BaseBroker):
    """Simulated broker for paper trading.

    Executes orders instantly at the requested price (or a default price of 0
    if none is provided).  Maintains an in-memory ledger of cash, positions,
    and trade history suitable for strategy development and testing.
    """

    def __init__(self, initial_cash: float = 100_000.0) -> None:
        self.cash: float = initial_cash
        self.positions: dict[str, dict] = {}  # stock_code -> position dict
        self.orders: list[dict] = []
        self.trades: list[dict] = []
        self._connected = False

    # -- connection ----------------------------------------------------------

    async def connect(self) -> bool:
        """No real connection needed for paper trading."""
        self._connected = True
        logger.info("PaperBroker connected (simulated).")
        return True

    # -- order management ----------------------------------------------------

    async def place_order(
        self,
        stock_code: str,
        action: str,
        quantity: int,
        price: float | None = None,
        strategy: str = "",
    ) -> dict:
        """Simulate order execution.

        For **buy** orders the cost is ``quantity * price`` plus a simulated
        commission of 0.03 % (minimum 5 yuan).  For **sell** orders the
        proceeds are ``quantity * price`` minus the same commission.

        All orders are filled immediately at the requested price.
        """
        if not self._connected:
            await self.connect()

        exec_price = price if price is not None else 0.0
        commission = max(exec_price * quantity * 0.0003, 5.0) if exec_price > 0 else 0.0
        order_id = uuid4().hex

        order_record: dict = {
            "order_id": order_id,
            "stock_code": stock_code,
            "action": action,
            "quantity": quantity,
            "price": exec_price,
            "strategy": strategy,
            "status": "filled",
            "timestamp": datetime.now().isoformat(),
        }

        if action == "buy":
            cost = exec_price * quantity + commission
            if cost > self.cash:
                order_record["status"] = "rejected"
                order_record["message"] = (
                    f"Insufficient cash: need {cost:.2f}, have {self.cash:.2f}"
                )
                self.orders.append(order_record)
                logger.warning("Order rejected: %s", order_record["message"])
                return order_record

            self.cash -= cost
            self._update_position_buy(stock_code, quantity, exec_price)
            self._record_trade(
                order_id, stock_code, action, quantity, exec_price, commission, strategy
            )

        elif action == "sell":
            pos = self.positions.get(stock_code)
            if pos is None or pos["volume"] < quantity:
                available = pos["volume"] if pos else 0
                order_record["status"] = "rejected"
                order_record["message"] = (
                    f"Insufficient position: need {quantity}, have {available}"
                )
                self.orders.append(order_record)
                logger.warning("Order rejected: %s", order_record["message"])
                return order_record

            proceeds = exec_price * quantity - commission
            self.cash += proceeds
            self._update_position_sell(stock_code, quantity)
            self._record_trade(
                order_id, stock_code, action, quantity, exec_price, commission, strategy
            )

        else:
            order_record["status"] = "rejected"
            order_record["message"] = f"Unknown action: {action}"
            self.orders.append(order_record)
            return order_record

        self.orders.append(order_record)
        logger.info(
            "Paper order filled: %s %s %d @ %.2f (strategy=%s)",
            action,
            stock_code,
            quantity,
            exec_price,
            strategy,
        )
        return order_record

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel a pending order.

        Since paper orders fill instantly, this only succeeds for orders that
        are still in ``"pending"`` status (which should not normally occur).
        """
        for order in self.orders:
            if order["order_id"] == order_id and order["status"] == "pending":
                order["status"] = "cancelled"
                return True
        return False

    # -- queries -------------------------------------------------------------

    async def get_positions(self) -> list[dict]:
        """Return current positions as a list of dicts."""
        return [dict(pos) for pos in self.positions.values() if pos["volume"] > 0]

    async def get_account(self) -> AccountInfo:
        """Return simulated account information."""
        market_value = sum(
            p["volume"] * p["current_price"] for p in self.positions.values()
        )
        return AccountInfo(
            total_asset=self.cash + market_value,
            cash=self.cash,
            market_value=market_value,
            frozen_cash=0.0,
        )

    async def get_today_trades(self) -> list[dict]:
        """Return today's simulated trade records."""
        today = datetime.now().strftime("%Y-%m-%d")
        return [t for t in self.trades if t["timestamp"].startswith(today)]

    # -- internal helpers ----------------------------------------------------

    def _update_position_buy(
        self, stock_code: str, quantity: int, price: float
    ) -> None:
        """Update position after a buy fill."""
        if stock_code not in self.positions:
            self.positions[stock_code] = {
                "stock_code": stock_code,
                "volume": 0,
                "available_qty": 0,
                "avg_price": 0.0,
                "current_price": price,
                "market_value": 0.0,
                "profit": 0.0,
                "profit_pct": 0.0,
            }

        pos = self.positions[stock_code]
        old_volume = pos["volume"]
        old_avg = pos["avg_price"]
        new_volume = old_volume + quantity

        # Weighted average cost
        if new_volume > 0:
            pos["avg_price"] = (old_avg * old_volume + price * quantity) / new_volume

        pos["volume"] = new_volume
        pos["available_qty"] = new_volume
        pos["current_price"] = price
        pos["market_value"] = new_volume * price
        pos["profit"] = (price - pos["avg_price"]) * new_volume
        pos["profit_pct"] = (
            (price / pos["avg_price"] - 1) if pos["avg_price"] > 0 else 0.0
        )

    def _update_position_sell(self, stock_code: str, quantity: int) -> None:
        """Update position after a sell fill."""
        pos = self.positions[stock_code]
        pos["volume"] -= quantity
        pos["available_qty"] = pos["volume"]
        price = pos["current_price"]
        pos["market_value"] = pos["volume"] * price
        pos["profit"] = (price - pos["avg_price"]) * pos["volume"]
        pos["profit_pct"] = (
            (price / pos["avg_price"] - 1) if pos["avg_price"] > 0 else 0.0
        )

        if pos["volume"] <= 0:
            del self.positions[stock_code]

    def _record_trade(
        self,
        order_id: str,
        stock_code: str,
        action: str,
        quantity: int,
        price: float,
        commission: float,
        strategy: str,
    ) -> None:
        """Append a trade record."""
        self.trades.append(
            {
                "trade_id": uuid4().hex,
                "order_id": order_id,
                "stock_code": stock_code,
                "action": action,
                "quantity": quantity,
                "price": price,
                "commission": commission,
                "strategy": strategy,
                "timestamp": datetime.now().isoformat(),
            }
        )
