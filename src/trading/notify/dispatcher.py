from __future__ import annotations

import logging

from trading.config.schema import NotifyConfig
from trading.models.order import Order
from trading.notify.base import BaseNotifier
from trading.notify.dingtalk import DingTalkNotifier
from trading.notify.serverchan import ServerChanNotifier
from trading.notify.wecom import WeComNotifier

logger = logging.getLogger(__name__)


class NotifyDispatcher:
    """Multi-channel notification dispatcher.

    Reads the ``NotifyConfig`` and initialises only the channels that are
    enabled.  All subsequent ``notify*`` calls fan out to every active channel.
    """

    def __init__(self, config: NotifyConfig) -> None:
        self.notifiers: list[BaseNotifier] = []
        self._init_notifiers(config)

    def _init_notifiers(self, config: NotifyConfig) -> None:
        """Create notifier instances for each enabled channel."""
        channels = config.channels

        wecom_cfg = channels.get("wecom")
        if wecom_cfg and wecom_cfg.enabled and wecom_cfg.webhook_url:
            self.notifiers.append(WeComNotifier(wecom_cfg.webhook_url))
            logger.info("WeCom notifier enabled")

        dingtalk_cfg = channels.get("dingtalk")
        if dingtalk_cfg and dingtalk_cfg.enabled and dingtalk_cfg.webhook_url:
            self.notifiers.append(DingTalkNotifier(dingtalk_cfg.webhook_url))
            logger.info("DingTalk notifier enabled")

        serverchan_cfg = channels.get("serverchan")
        if serverchan_cfg and serverchan_cfg.enabled and serverchan_cfg.send_key:
            self.notifiers.append(ServerChanNotifier(serverchan_cfg.send_key))
            logger.info("ServerChan notifier enabled")

        if not self.notifiers:
            logger.warning("No notification channels enabled")

    # -- public API ----------------------------------------------------------

    async def notify(self, title: str, content: str, level: str = "info") -> None:
        """Send a notification to all enabled channels.

        Failures in individual channels are logged but do not prevent the
        remaining channels from being notified.
        """
        for notifier in self.notifiers:
            try:
                success = await notifier.send(title, content, level)
                if not success:
                    logger.error(
                        "Notification via %s returned False",
                        type(notifier).__name__,
                    )
            except Exception as exc:
                logger.error(
                    "Notification via %s failed: %s",
                    type(notifier).__name__,
                    exc,
                )

    async def notify_trade(self, action: str, order: Order, result: dict) -> None:
        """Format and send a trade execution notification."""
        status = result.get("status", "unknown")
        level = "info" if status == "filled" else "warning"

        title = f"Trade {'Executed' if status == 'filled' else status.upper()}"
        lines = [
            f"- **Action:** {action.upper()}",
            f"- **Stock:** {order.stock_code}",
            f"- **Quantity:** {order.quantity}",
            f"- **Price:** {order.price:.2f}",
            f"- **Strategy:** {order.strategy or 'N/A'}",
            f"- **Status:** {status}",
        ]
        if result.get("message"):
            lines.append(f"- **Message:** {result['message']}")
        content = "\n".join(lines)

        await self.notify(title, content, level)

    async def notify_risk_alert(self, message: str) -> None:
        """Send a risk alert notification at critical level."""
        await self.notify("Risk Alert", message, level="critical")

    async def notify_signal(self, source: str, content: str) -> None:
        """Send a signal notification at info level."""
        await self.notify(f"Signal from {source}", content, level="info")
