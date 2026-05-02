from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Position:
    """An immutable snapshot of a current stock holding."""

    stock_code: str
    volume: int
    available_qty: int
    avg_price: float
    market_value: float
    profit: float
    profit_pct: float
    strategy: str = ""
    intraday_qty: int = 0
