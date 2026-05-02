from __future__ import annotations

import logging

import pandas as pd

from trading.config.schema import ShortStrategyConfig
from trading.strategy.base import BaseStrategy, TradeAction
from trading.strategy.indicators import (
    calc_atr,
    calc_rsi,
    calc_volume_ratio,
)

logger = logging.getLogger(__name__)


class ShortStrategy(BaseStrategy):
    """Short-term momentum strategy.

    Signals:
    - RSI oversold (< 30) + volume ratio > 1.5 => buy (放量突破).
    - RSI overbought (> 70) + volume ratio > 1.5 => sell.
    - Max holding period: 3 days (configurable).
    - Tighter stop-loss via ATR multiplier.
    """

    def __init__(self, config: ShortStrategyConfig) -> None:
        self._cfg = config

    def analyze(
        self,
        stock_code: str,
        market_data: pd.DataFrame,
        current_price: float,
        positions: list[dict],
    ) -> list[TradeAction]:
        if len(market_data) < 14:
            return []

        actions: list[TradeAction] = []

        rsi = calc_rsi(market_data)
        volume_ratio = calc_volume_ratio(market_data)
        atr = calc_atr(market_data)

        latest_rsi = rsi.iloc[-1]
        latest_vr = volume_ratio.iloc[-1]
        latest_atr = atr.iloc[-1]

        if any(pd.isna(v) for v in [latest_rsi, latest_vr, latest_atr]):
            return []

        volume_confirmed = latest_vr > 1.5

        existing = self._find_position(stock_code, positions)

        # -- Buy: RSI oversold + volume breakout -----------------------------
        if latest_rsi < 30 and volume_confirmed:
            if existing is None or existing.get("volume", 0) == 0:
                confidence = self._calc_momentum_confidence(
                    latest_rsi, latest_vr, direction="buy"
                )
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="buy",
                        quantity=0,  # sized by risk manager
                        price=None,
                        strategy="short",
                        reason=(
                            f"Short buy: RSI={latest_rsi:.1f} (oversold), "
                            f"volume_ratio={latest_vr:.2f} (放量突破)"
                        ),
                        confidence=confidence,
                    )
                )

        # -- Sell: RSI overbought + volume spike -----------------------------
        elif latest_rsi > 70 and volume_confirmed:
            if existing is not None and existing.get("available_qty", 0) > 0:
                confidence = self._calc_momentum_confidence(
                    latest_rsi, latest_vr, direction="sell"
                )
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="sell",
                        quantity=existing["available_qty"],
                        price=None,
                        strategy="short",
                        reason=(
                            f"Short sell: RSI={latest_rsi:.1f} (overbought), "
                            f"volume_ratio={latest_vr:.2f}"
                        ),
                        confidence=confidence,
                    )
                )

        # -- Hold period check: force close if held too long ------------------
        if existing is not None and existing.get("available_qty", 0) > 0:
            hold_action = self._check_hold_period(
                stock_code, existing, current_price
            )
            if hold_action is not None:
                actions.append(hold_action)

        return actions

    def _check_hold_period(
        self,
        stock_code: str,
        position: dict,
        current_price: float,
    ) -> TradeAction | None:
        """Force-close if position has been held longer than max_hold_days."""
        entry_date = position.get("entry_date")
        if entry_date is None:
            return None

        try:
            if isinstance(entry_date, str):
                from datetime import datetime

                entry_dt = datetime.fromisoformat(entry_date)
            else:
                entry_dt = entry_date
            from datetime import datetime

            days_held = (datetime.now() - entry_dt).days
        except (ValueError, TypeError):
            return None

        if days_held >= self._cfg.max_hold_days:
            return TradeAction(
                stock_code=stock_code,
                action="sell",
                quantity=position["available_qty"],
                price=None,
                strategy="short",
                reason=(
                    f"Max hold period reached: {days_held} days "
                    f">= {self._cfg.max_hold_days} day limit"
                ),
                confidence=0.9,
            )

        return None

    @staticmethod
    def _calc_momentum_confidence(
        rsi: float, volume_ratio: float, direction: str
    ) -> float:
        """Confidence based on RSI extremity and volume surge."""
        if direction == "buy":
            rsi_score = max(0, (30 - rsi) / 30) * 0.4
        else:
            rsi_score = max(0, (rsi - 70) / 30) * 0.4

        vr_score = min((volume_ratio - 1.0) / 2.0, 1.0) * 0.3
        base = 0.3

        return min(base + rsi_score + vr_score, 1.0)

    @staticmethod
    def _find_position(
        stock_code: str, positions: list[dict]
    ) -> dict | None:
        for pos in positions:
            if pos.get("stock_code") == stock_code:
                return pos
        return None
