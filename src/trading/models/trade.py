from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4


@dataclass(frozen=True)
class TradeRecord:
    """An immutable record of a completed trade execution."""

    order_id: str
    stock_code: str
    action: str
    quantity: int
    price: float
    strategy: str = ""
    trade_id: str = field(default_factory=lambda: uuid4().hex)
    timestamp: datetime = field(default_factory=datetime.now)
    commission: float = 0.0
