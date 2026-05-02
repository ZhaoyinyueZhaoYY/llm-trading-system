from __future__ import annotations

from datetime import datetime

from trading.models.signal import Signal
from trading.signals.base import BaseSignalCollector


class ManualInputCollector(BaseSignalCollector):
    """Collector that creates signals from manually provided text content."""

    def __init__(self) -> None:
        self._pending: list[Signal] = []

    def add_signal(
        self,
        content: str,
        author: str = "manual",
        source: str = "manual_input",
        weight: float = 1.0,
        style: str = "trend",
        metadata: dict[str, object] | None = None,
    ) -> None:
        """Queue a new signal for collection."""
        signal = Signal(
            source=source,
            content=content,
            author=author,
            weight=weight,
            style=style,
            timestamp=datetime.now(),
            metadata=metadata or {},
        )
        self._pending.append(signal)

    async def collect(self) -> list[Signal]:
        """Return all pending signals and clear the queue."""
        signals = list(self._pending)
        self._pending = []
        return signals
