from __future__ import annotations

from abc import ABC, abstractmethod

from trading.models.signal import Signal


class BaseSignalCollector(ABC):
    """Abstract base class for all signal collectors."""

    @abstractmethod
    async def collect(self) -> list[Signal]:
        """Collect and return a list of signals from this source."""
        ...
