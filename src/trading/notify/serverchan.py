from __future__ import annotations

import logging

import httpx

from trading.notify.base import BaseNotifier

logger = logging.getLogger(__name__)

_LEVEL_EMOJI: dict[str, str] = {
    "info": "\U0001f7e2",
    "warning": "\U0001f7e1",
    "critical": "\U0001f534",
}


class ServerChanNotifier(BaseNotifier):
    """Send notifications via Server酱 (ServerChan).

    Server酱 pushes messages to the recipient's personal WeChat.
    Setup: register at https://sct.ftqq.com/ and obtain a ``send_key``.
    """

    def __init__(self, send_key: str) -> None:
        self.send_key = send_key

    async def send(self, title: str, content: str, level: str = "info") -> bool:
        """POST a message to the ServerChan API."""
        emoji = _LEVEL_EMOJI.get(level, "")
        full_title = f"{emoji} {title}" if emoji else title

        url = f"https://sctapi.ftqq.com/{self.send_key}.send"
        params = {
            "title": full_title,
            "desp": content,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url, data=params)
                resp.raise_for_status()
                data = resp.json()
                if data.get("code") != 0:
                    logger.error("ServerChan API error: %s", data)
                    return False
                return True
        except Exception as exc:
            logger.error("ServerChan notification failed: %s", exc)
            return False
