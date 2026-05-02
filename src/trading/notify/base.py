from __future__ import annotations

from abc import ABC, abstractmethod


class BaseNotifier(ABC):
    """Abstract base class for all notification channel implementations."""

    @abstractmethod
    async def send(self, title: str, content: str, level: str = "info") -> bool:
        """Send a notification message.

        Parameters
        ----------
        title:
            Short summary of the notification.
        content:
            Full message body (may contain markdown).
        level:
            Severity level: ``"info"``, ``"warning"``, or ``"critical"``.

        Returns
        -------
        bool
            ``True`` if the message was delivered successfully.
        """
        ...
