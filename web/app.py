from __future__ import annotations

import logging

from fastapi import FastAPI

from web.routes import router

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Trading System API",
    description="A-share quantitative trading system control and notification API",
    version="0.1.0",
)

app.include_router(router)


# -- Webhook endpoints (receive replies from notification channels) ---------


@app.post("/webhook/wecom")
async def wecom_webhook(data: dict) -> dict:
    """Receive messages from Enterprise WeChat.

    WeChat Work sends a JSON payload with a MsgType field. We extract
    the text content and return an acknowledgement.
    """
    msg_type = data.get("MsgType", "")
    logger.info("WeCom webhook received: MsgType=%s", msg_type)

    if msg_type == "text":
        content = data.get("Text", {}).get("Content", "")
        logger.info("WeCom text message: %s", content)
        # TODO: Route to signal pipeline or command handler

    return {"errcode": 0, "errmsg": "ok"}


@app.post("/webhook/dingtalk")
async def dingtalk_webhook(data: dict) -> dict:
    """Receive messages from DingTalk.

    DingTalk custom robot callbacks include text.content and senderNick.
    """
    text_content = data.get("text", {}).get("content", "")
    sender = data.get("senderNick", "")
    logger.info("DingTalk webhook from '%s': %s", sender, text_content)
    # TODO: Route to signal pipeline or command handler

    return {"errcode": 0, "errmsg": "success"}


# -- Health check -----------------------------------------------------------


@app.get("/health")
async def health() -> dict:
    """Simple health check endpoint."""
    return {"status": "ok"}
