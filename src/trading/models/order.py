from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from uuid import uuid4


class OrderStatus(Enum):
    """Lifecycle status of a trading order."""

    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(frozen=True)
class Order:
    """An immutable representation of a trade order to be executed."""

    stock_code: str
    action: str  # "buy" | "sell"
    quantity: int
    price: float
    strategy: str = ""
    reason: str = ""
    confidence: float = 0.0
    order_id: str = field(default_factory=lambda: uuid4().hex)


@dataclass(frozen=True)
class OrderResult:
    """Immutable result returned after attempting to execute an Order."""

    order_id: str
    status: OrderStatus
    filled_qty: int = 0
    filled_price: float = 0.0
    message: str = ""
