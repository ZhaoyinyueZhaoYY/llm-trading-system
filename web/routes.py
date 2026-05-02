from __future__ import annotations

import logging

from fastapi import APIRouter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


@router.get("/positions")
async def get_positions() -> dict:
    """Get current positions across all accounts.

    Returns a mapping of strategy name to its position list.
    """
    # TODO: Wire up to AccountManager.get_all_positions()
    return {
        "trend": [],
        "short": [],
    }


@router.get("/signals")
async def get_signals() -> dict:
    """Get recent aggregated signals.

    Returns signals sorted by weight (descending).
    """
    # TODO: Wire up to SignalAggregator
    return {"signals": []}


@router.post("/signal")
async def add_signal(data: dict) -> dict:
    """Manually add a trading signal.

    Expected body::

        {
            "content": "Signal text",
            "author": "manual",
            "weight": 1.0,
            "style": "trend"
        }
    """
    content = data.get("content", "")
    if not content:
        return {"success": False, "error": "content is required"}

    # TODO: Wire up to ManualInputCollector.add_signal()
    logger.info("Manual signal added: %s", content[:80])
    return {"success": True, "message": "Signal added"}


@router.get("/status")
async def get_status() -> dict:
    """Get system status overview.

    Returns broker connection state, scheduler state, and basic metrics.
    """
    # TODO: Wire up to TradingSystem components
    return {
        "broker_connected": False,
        "scheduler_running": False,
        "trading_day": False,
        "trading_hours": False,
    }
