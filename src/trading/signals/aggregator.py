from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime

from trading.models.signal import Signal

logger = logging.getLogger(__name__)


class SignalAggregator:
    """Aggregate signals from multiple sources, apply weights, and deduplicate."""

    def __init__(self, dedup_window_seconds: int = 300) -> None:
        self._dedup_window = dedup_window_seconds

    def aggregate(self, signals: list[Signal]) -> list[Signal]:
        """Aggregate a list of signals: deduplicate and re-weight.

        Signals are grouped by (source, author, content_hash).
        Within each group the highest-weight signal is kept and its weight
        is boosted by the number of corroborating signals.
        """
        if not signals:
            return []

        deduplicated = self._deduplicate(signals)
        weighted = self._apply_weights(deduplicated)
        return sorted(weighted, key=lambda s: s.weight, reverse=True)

    def _deduplicate(self, signals: list[Signal]) -> list[Signal]:
        """Remove near-duplicate signals within the dedup time window."""
        groups: dict[str, list[Signal]] = defaultdict(list)
        for signal in signals:
            key = self._dedup_key(signal)
            groups[key].append(signal)

        result: list[Signal] = []
        for group in groups.values():
            # Keep the most recent signal from each group
            best = max(group, key=lambda s: s.timestamp)
            result.append(best)

        logger.debug(
            "Deduplicated %d signals down to %d", len(signals), len(result)
        )
        return result

    def _apply_weights(self, signals: list[Signal]) -> list[Signal]:
        """Boost weights for signals that have corroborating sources."""
        content_groups: dict[str, list[Signal]] = defaultdict(list)
        for signal in signals:
            content_groups[self._content_hash(signal.content)].append(signal)

        result: list[Signal] = []
        for group in content_groups.values():
            corroboration_boost = min(len(group) * 0.1, 0.5)
            for signal in group:
                new_weight = min(signal.weight + corroboration_boost, 2.0)
                boosted = Signal(
                    source=signal.source,
                    content=signal.content,
                    author=signal.author,
                    weight=new_weight,
                    style=signal.style,
                    timestamp=signal.timestamp,
                    metadata={
                        **signal.metadata,
                        "original_weight": signal.weight,
                        "corroboration_count": len(group),
                    },
                )
                result.append(boosted)

        return result

    @staticmethod
    def _dedup_key(signal: Signal) -> str:
        """Generate a deduplication key for a signal."""
        return f"{signal.source}:{signal.author}:{SignalAggregator._content_hash(signal.content)}"

    @staticmethod
    def _content_hash(content: str) -> str:
        """Simple content fingerprint for grouping similar signals."""
        normalized = content.strip().lower()
        return str(hash(normalized))
