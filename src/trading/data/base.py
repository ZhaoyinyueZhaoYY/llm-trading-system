from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

import pandas as pd


@dataclass(frozen=True)
class StockInfo:
    """Immutable stock information record."""

    code: str    # e.g. "600519.SH"
    name: str    # e.g. "贵州茅台"
    market: str  # "SH" or "SZ"

    @property
    def pure_code(self) -> str:
        """Return the numeric code without market suffix."""
        return self.code.split(".")[0]


class BaseDataProvider(ABC):
    """Abstract base class for all data providers.

    Every concrete provider must implement these four methods so that the
    DataManager can treat them uniformly and fall back between sources.
    """

    @abstractmethod
    async def get_realtime_quote(self, stock_code: str) -> dict:
        """Fetch a real-time quote for *stock_code*.

        Returns a dict with at least the keys:
        ``code``, ``name``, ``price``, ``change``, ``change_pct``,
        ``volume``, ``amount``, ``bid1``, ``ask1``.
        """
        ...

    @abstractmethod
    async def get_history_data(
        self,
        stock_code: str,
        period: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """Fetch historical OHLCV data.

        Parameters
        ----------
        stock_code:
            Stock identifier, e.g. ``"600519.SH"``.
        period:
            Bar size -- ``"daily"``, ``"weekly"``, or ``"monthly"``.
        start_date:
            Inclusive start in ``YYYYMMDD`` format.
        end_date:
            Inclusive end in ``YYYYMMDD`` format.

        Returns
        -------
        pd.DataFrame
            Columns: ``date``, ``open``, ``high``, ``low``, ``close``,
            ``volume``.  ``date`` should be parseable by ``pd.to_datetime``.
        """
        ...

    @abstractmethod
    async def get_intraday_data(
        self, stock_code: str, period: str = "5m"
    ) -> pd.DataFrame:
        """Fetch intraday (minute-level) data.

        Parameters
        ----------
        stock_code:
            Stock identifier, e.g. ``"600519.SH"``.
        period:
            Minute bar size -- ``"1m"``, ``"5m"``, ``"15m"``, ``"30m"``,
            ``"60m"``.

        Returns
        -------
        pd.DataFrame
            Columns: ``datetime``, ``open``, ``high``, ``low``, ``close``,
            ``volume``.
        """
        ...

    @abstractmethod
    async def search_stock(self, keyword: str) -> list[StockInfo]:
        """Search for stocks matching *keyword* (code or name fragment).

        Returns a list of ``StockInfo`` objects (may be empty).
        """
        ...
