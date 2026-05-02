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


class DingTalkNotifier(BaseNotifier):
    """Send notifications via DingTalk (钉钉) custom robot webhook.

    Setup: create a custom robot in a DingTalk group and copy the webhook URL.
    """

    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url

    async def send(self, title: str, content: str, level: str = "info") -> bool:
        """POST a markdown message to the DingTalk webhook."""
        emoji = _LEVEL_EMOJI.get(level, "")
        md_text = f"{emoji} **{title}**\n\n{content}"

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": title,
                "text": md_text,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(self.webhook_url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                if data.get("errcode", 0) != 0:
                    logger.error("DingTalk API error: %s", data)
                    return False
                return True
        except Exception as exc:
            logger.error("DingTalk notification failed: %s", exc)
            return False
