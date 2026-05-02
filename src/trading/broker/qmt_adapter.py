from __future__ import annotations

import logging
import random

from trading.broker.base import AccountInfo, BaseBroker

logger = logging.getLogger(__name__)


class QMTBroker(BaseBroker):
    """QMT MiniQMT broker adapter.

    **STATUS: STUB** -- QMT (迅投极速交易) is not yet configured in this
    environment.  All public methods raise ``NotImplementedError`` until the
    ``xtquant`` SDK is available and MiniQMT is running.

    To enable:
    1. Install the ``xtquant`` SDK from the QMT client directory.
    2. Start MiniQMT and log in with a valid brokerage account.
    3. Set ``broker.mode`` to ``"qmt"`` and configure ``broker.qmt.userdata_path``.
    """

    def __init__(self, userdata_path: str, session_id: int = 0) -> None:
        self.userdata_path = userdata_path
        self.session_id = session_id or random.randint(10000, 99999)
        self._trader = None  # Will be XtQuantTrader instance
        self._account = None  # Will be StockAccount instance
        self._connected = False

    # -- connection ----------------------------------------------------------

    async def connect(self) -> bool:
        """Connect to MiniQMT.

        TODO: Implement when QMT SDK is available.
        Expected flow:
        1. ``from xtquant.xttrader import XtQuantTrader, XtQuantTraderCallback``
        2. ``from xtquant.xttype import StockAccount``
        3. Create ``XtQuantTrader(userdata_path, session_id)``
        4. Register a callback handler
        5. Start the trader and connect
        6. Subscribe to account updates
        """
        raise NotImplementedError(
            "QMT not yet configured. Set broker.mode='paper' for simulation."
        )

    # -- order management ----------------------------------------------------

    async def place_order(
        self,
        stock_code: str,
        action: str,
        quantity: int,
        price: float | None = None,
        strategy: str = "",
    ) -> dict:
        """Place an order via MiniQMT.

        TODO: Implement using ``xt_trader.order_stock()`` or
        ``xt_trader.order_stock_async()``.

        Expected mapping:
        - action ``"buy"``  -> ``xtconstant.STOCK_BUY``
        - action ``"sell"`` -> ``xtconstant.STOCK_SELL``
        """
        if not self._connected:
            await self.connect()

        # TODO: Translate action to xtquant constants
        # TODO: Call self._trader.order_stock(
        #     account=self._account,
        #     stock_code=stock_code,
        #     order_type=order_type,
        #     order_volume=quantity,
        #     price_type=price_type,
        #     price=price,
        # )
        raise NotImplementedError("QMT place_order not yet implemented.")

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an order by ID.

        TODO: Implement using ``xt_trader.cancel_order_stock(account, order_id)``.
        """
        if not self._connected:
            await self.connect()

        raise NotImplementedError("QMT cancel_order not yet implemented.")

    # -- queries -------------------------------------------------------------

    async def get_positions(self) -> list[dict]:
        """Query current positions.

        TODO: Implement using ``xt_trader.query_stock_positions(account)``.
        """
        if not self._connected:
            await self.connect()

        raise NotImplementedError("QMT get_positions not yet implemented.")

    async def get_account(self) -> AccountInfo:
        """Query account asset information.

        TODO: Implement using ``xt_trader.query_stock_asset(account)``.
        """
        if not self._connected:
            await self.connect()

        raise NotImplementedError("QMT get_account not yet implemented.")

    async def get_today_trades(self) -> list[dict]:
        """Query today's completed trades.

        TODO: Implement using ``xt_trader.query_stock_orders(account)`` and
        filtering for filled orders.
        """
        if not self._connected:
            await self.connect()

        raise NotImplementedError("QMT get_today_trades not yet implemented.")
