from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class RiskRule:
    """A single risk-management rule.

    ``check`` is a callable ``(context) -> bool`` that returns ``True``
    when the rule *passes*.  It is not serializable; it exists only for
    in-process use.
    """

    name: str
    check: Callable  # (context) -> bool -- not serializable
    threshold: float
    message: str
