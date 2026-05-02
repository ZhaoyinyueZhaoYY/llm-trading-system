from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Signal:
    """An immutable trading signal collected from an external source."""

    source: str
    content: str
    author: str = ""
    weight: float = 1.0
    style: str = "trend"
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict[str, object] = field(default_factory=dict)
