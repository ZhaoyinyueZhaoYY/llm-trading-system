from __future__ import annotations

import logging

import pandas as pd

from trading.config.schema import TrendStrategyConfig
from trading.strategy.base import BaseStrategy, TradeAction
from trading.strategy.indicators import (
    calc_atr,
    calc_bollinger,
    calc_macd,
    calc_rsi,
)

logger = logging.getLogger(__name__)


class TrendStrategy(BaseStrategy):
    """Trend-following strategy using MACD, Bollinger Bands, and ATR.

    Signals:
    - MACD > 0 => uptrend (buy bias); MACD < 0 => downtrend (sell bias).
    - Price near lower Bollinger Band in uptrend => buy entry.
    - Price near upper Bollinger Band in downtrend => sell entry.
    - ATR-based stop-loss and take-profit placement.
    - Confidence derived from indicator alignment.
    """

    def __init__(self, config: TrendStrategyConfig) -> None:
        self._cfg = config

    def analyze(
        self,
        stock_code: str,
        market_data: pd.DataFrame,
        current_price: float,
        positions: list[dict],
    ) -> list[TradeAction]:
        if len(market_data) < 26:  # need enough bars for MACD
            return []

        actions: list[TradeAction] = []

        macd_line, signal_line, histogram = calc_macd(market_data)
        upper, middle, lower = calc_bollinger(market_data)
        atr = calc_atr(market_data)
        rsi = calc_rsi(market_data)

        latest_macd = macd_line.iloc[-1]
        latest_signal = signal_line.iloc[-1]
        latest_hist = histogram.iloc[-1]
        latest_upper = upper.iloc[-1]
        latest_middle = middle.iloc[-1]
        latest_lower = lower.iloc[-1]
        latest_atr = atr.iloc[-1]
        latest_rsi = rsi.iloc[-1]

        if any(
            pd.isna(v)
            for v in [
                latest_macd,
                latest_signal,
                latest_hist,
                latest_upper,
                latest_lower,
                latest_atr,
            ]
        ):
            return []

        is_uptrend = latest_macd > 0
        macd_cross_up = latest_hist > 0 and histogram.iloc[-2] <= 0
        macd_cross_down = latest_hist < 0 and histogram.iloc[-2] >= 0

        existing = self._find_position(stock_code, positions)

        # -- Buy signal: uptrend + price near lower band ----------------------
        if is_uptrend and current_price <= latest_lower:
            confidence = self._calc_buy_confidence(
                current_price, latest_lower, latest_middle, latest_atr, latest_rsi
            )
            # Only buy if we don't already have a large position
            if existing is None or existing.get("volume", 0) == 0:
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="buy",
                        quantity=0,  # sized by risk manager
                        price=None,
                        strategy="trend",
                        reason=(
                            f"Trend buy: MACD={latest_macd:.3f} (uptrend), "
                            f"price {current_price:.2f} at lower BB "
                            f"{latest_lower:.2f}, ATR={latest_atr:.2f}"
                        ),
                        confidence=confidence,
                    )
                )

        # -- MACD golden cross in uptrend -> add position ---------------------
        elif macd_cross_up and is_uptrend and existing is not None:
            qty = existing.get("volume", 0)
            if qty > 0:
                confidence = self._calc_signal_confidence(
                    latest_macd, latest_signal, latest_atr
                )
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="buy",
                        quantity=0,
                        price=None,
                        strategy="trend",
                        reason=(
                            f"Trend add: MACD golden cross, "
                            f"MACD={latest_macd:.3f}, signal={latest_signal:.3f}"
                        ),
                        confidence=confidence,
                    )
                )

        # -- Sell signal: downtrend + price near upper band -------------------
        if not is_uptrend and current_price >= latest_upper:
            if existing is not None and existing.get("available_qty", 0) > 0:
                confidence = self._calc_sell_confidence(
                    current_price, latest_upper, latest_middle, latest_atr, latest_rsi
                )
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="sell",
                        quantity=existing["available_qty"],
                        price=None,
                        strategy="trend",
                        reason=(
                            f"Trend sell: MACD={latest_macd:.3f} (downtrend), "
                            f"price {current_price:.2f} at upper BB "
                            f"{latest_upper:.2f}"
                        ),
                        confidence=confidence,
                    )
                )

        # -- MACD death cross in downtrend -> close ---------------------------
        elif macd_cross_down and not is_uptrend:
            if existing is not None and existing.get("available_qty", 0) > 0:
                confidence = self._calc_signal_confidence(
                    latest_macd, latest_signal, latest_atr
                )
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="sell",
                        quantity=existing["available_qty"],
                        price=None,
                        strategy="trend",
                        reason=(
                            f"Trend close: MACD death cross, "
                            f"MACD={latest_macd:.3f}, signal={latest_signal:.3f}"
                        ),
                        confidence=confidence,
                    )
                )

        return actions

    # -- confidence helpers ---------------------------------------------------

    def _calc_buy_confidence(
        self,
        price: float,
        lower: float,
        middle: float,
        atr: float,
        rsi: float,
    ) -> float:
        # How close to the lower band (closer = higher confidence)
        band_range = middle - lower
        if band_range <= 0:
            band_score = 0.0
        else:
            band_score = (lower - price) / band_range  # positive if below band
            band_score = max(0.0, min(band_score, 1.0)) * 0.35

        # RSI oversold bonus
        rsi_score = max(0, (50 - rsi) / 50) * 0.25

        base = 0.3
        return min(base + band_score + rsi_score, 1.0)

    def _calc_sell_confidence(
        self,
        price: float,
        upper: float,
        middle: float,
        atr: float,
        rsi: float,
    ) -> float:
        band_range = upper - middle
        if band_range <= 0:
            band_score = 0.0
        else:
            band_score = (price - upper) / band_range
            band_score = max(0.0, min(band_score, 1.0)) * 0.35

        rsi_score = max(0, (rsi - 50) / 50) * 0.25

        base = 0.3
        return min(base + band_score + rsi_score, 1.0)

    @staticmethod
    def _calc_signal_confidence(
        macd: float, signal: float, atr: float
    ) -> float:
        spread = abs(macd - signal)
        normalized = spread / atr if atr > 0 else 0
        return min(0.4 + normalized * 0.3, 1.0)

    @staticmethod
    def _find_position(
        stock_code: str, positions: list[dict]
    ) -> dict | None:
        for pos in positions:
            if pos.get("stock_code") == stock_code:
                return pos
        return None
