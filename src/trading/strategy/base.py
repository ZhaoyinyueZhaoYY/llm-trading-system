from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class TradeAction:
    """Immutable representation of a proposed trade action."""

    stock_code: str      # e.g. "600519.SH"
    action: str          # "buy" | "sell" | "t_buy" | "t_sell"
    quantity: int
    price: float | None  # None means market price
    strategy: str        # "trend" | "short" | "t_plus_zero"
    reason: str
    confidence: float    # 0.0 - 1.0


class BaseStrategy(ABC):
    """Abstract base class for all trading strategies."""

    @abstractmethod
    def analyze(
        self,
        stock_code: str,
        market_data: pd.DataFrame,
        current_price: float,
        positions: list[dict],
    ) -> list[TradeAction]:
        """Analyze market data and return a list of proposed trade actions.

        Parameters
        ----------
        stock_code:
            Ticker symbol, e.g. ``"600519.SH"``.
        market_data:
            OHLCV DataFrame.  Columns: open, high, low, close, volume.
            Index is a DatetimeIndex (or at least monotonic).
        current_price:
            Latest traded price for the stock.
        positions:
            List of position dicts for the current portfolio.  Each dict
            contains at least ``stock_code``, ``volume``, ``available_qty``,
            ``avg_price``, ``strategy``.

        Returns
        -------
        list[TradeAction]
            Zero or more proposed actions.
        """
        ...
