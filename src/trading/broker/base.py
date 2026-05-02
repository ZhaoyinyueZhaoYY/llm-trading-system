from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class AccountInfo:
    """Immutable snapshot of a broker account."""

    total_asset: float
    cash: float
    market_value: float
    frozen_cash: float


class BaseBroker(ABC):
    """Abstract base class for all broker implementations."""

    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection to the broker backend."""
        ...

    @abstractmethod
    async def place_order(
        self,
        stock_code: str,
        action: str,
        quantity: int,
        price: float | None = None,
        strategy: str = "",
    ) -> dict:
        """Place a new order and return order details.

        Parameters
        ----------
        stock_code:
            A-share stock code, e.g. ``"600519.SH"``.
        action:
            ``"buy"`` or ``"sell"``.
        quantity:
            Number of shares (must be a multiple of 100 for A-shares).
        price:
            Limit price. ``None`` means market order.
        strategy:
            Name of the strategy that originated this order.

        Returns
        -------
        dict
            Order result with at least ``order_id`` and ``status`` keys.
        """
        ...

    @abstractmethod
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel a pending order by its ID."""
        ...

    @abstractmethod
    async def get_positions(self) -> list[dict]:
        """Return current positions as a list of dicts."""
        ...

    @abstractmethod
    async def get_account(self) -> AccountInfo:
        """Return account balance and asset information."""
        ...

    @abstractmethod
    async def get_today_trades(self) -> list[dict]:
        """Return today's completed trade records."""
        ...
