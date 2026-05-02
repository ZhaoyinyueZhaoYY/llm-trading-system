from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class OHLCV:
    """Immutable single-bar market data."""

    open: float
    high: float
    low: float
    close: float
    volume: float
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class MarketData:
    """Immutable snapshot of market data for a single stock."""

    stock_code: str
    current_price: float = 0.0
    ohlcv_list: tuple[OHLCV, ...] = field(default_factory=tuple)
    intraday_data: tuple[OHLCV, ...] = field(default_factory=tuple)
    volume_ratio: float = 0.0
    metadata: dict[str, object] = field(default_factory=dict)
