from __future__ import annotations

import logging
from datetime import datetime, time

import pandas as pd

from trading.config.schema import TPlusZeroConfig
from trading.strategy.base import BaseStrategy, TradeAction
from trading.strategy.indicators import calc_atr, calc_rsi, calc_vwap

logger = logging.getLogger(__name__)


class TPlusZeroStrategy(BaseStrategy):
    """VWAP mean-reversion T+0 strategy for A-shares.

    Core logic:
    - Calculates VWAP and ATR from intraday 5-min bars.
    - Buy (t_buy) when price drops below VWAP - k*ATR, optionally
      confirmed by RSI oversold.
    - Sell (t_sell) when price rises above VWAP + k*ATR, optionally
      confirmed by RSI overbought.
    - Close when price returns within 0.3*ATR of VWAP.
    - Force-close all T positions before 14:50.
    - Enforces a daily T-count limit.
    """

    def __init__(self, config: TPlusZeroConfig) -> None:
        self._cfg = config
        # Per-stock daily T count: {stock_code: count}
        self._daily_t_count: dict[str, int] = {}
        self._current_date: str = ""

    # -- public interface -----------------------------------------------------

    def analyze(
        self,
        stock_code: str,
        market_data: pd.DataFrame,
        current_price: float,
        positions: list[dict],
    ) -> list[TradeAction]:
        if not self._cfg.enabled:
            return []

        if len(market_data) < self._cfg.atr_period + 1:
            return []

        self._reset_daily_count_if_new_day(market_data)

        actions: list[TradeAction] = []

        vwap = calc_vwap(market_data)
        atr = calc_atr(market_data, period=self._cfg.atr_period)
        rsi = calc_rsi(market_data, period=self._cfg.atr_period)

        latest_vwap = vwap.iloc[-1]
        latest_atr = atr.iloc[-1]
        latest_rsi = rsi.iloc[-1]

        if pd.isna(latest_vwap) or pd.isna(latest_atr):
            return []

        t_count = self._daily_t_count.get(stock_code, 0)
        t_position = self._calc_t_position(stock_code, positions)

        # Check force-close time
        if self._is_after_close_cutoff():
            close_actions = self._force_close_positions(
                stock_code, positions, current_price
            )
            actions.extend(close_actions)
            return actions

        # Check close-to-VWAP exit for existing T positions
        close_actions = self._check_close_to_vwap(
            stock_code, positions, current_price, latest_vwap, latest_atr
        )
        actions.extend(close_actions)

        # Check new T signals if we haven't hit the daily limit
        if t_count < self._cfg.max_t_per_day and t_position > 0:
            signal_actions = self._check_signals(
                stock_code=stock_code,
                current_price=current_price,
                vwap=latest_vwap,
                atr=latest_atr,
                rsi=latest_rsi,
                market_data=market_data,
                t_position=t_position,
            )
            actions.extend(signal_actions)

        return actions

    # -- private helpers ------------------------------------------------------

    def _reset_daily_count_if_new_day(self, market_data: pd.DataFrame) -> None:
        """Reset the daily T counter when the trading date changes."""
        today = datetime.now().strftime("%Y-%m-%d")
        if "date" in market_data.columns:
            today = str(market_data["date"].iloc[-1])[:10]
        if today != self._current_date:
            self._current_date = today
            self._daily_t_count.clear()

    def _calc_t_position(
        self, stock_code: str, positions: list[dict]
    ) -> int:
        """Calculate the T-trade position size (shares), rounded to 100."""
        base = self._find_position(stock_code, positions)
        if base is None:
            return 0
        raw = int(base.get("volume", 0) * self._cfg.t_position_ratio)
        return (raw // 100) * 100

    def _check_signals(
        self,
        stock_code: str,
        current_price: float,
        vwap: float,
        atr: float,
        rsi: float,
        market_data: pd.DataFrame,
        t_position: int,
    ) -> list[TradeAction]:
        actions: list[TradeAction] = []
        deviation = self._cfg.deviation_k * atr

        # Volume confirmation
        volume_ok = True
        if self._cfg.confirm_volume:
            from trading.strategy.indicators import calc_volume_ratio

            vr = calc_volume_ratio(market_data)
            latest_vr = vr.iloc[-1]
            volume_ok = bool(pd.notna(latest_vr) and latest_vr > 1.0)

        # Buy signal: price below VWAP - k*ATR
        if current_price < vwap - deviation:
            rsi_ok = (not self._cfg.confirm_rsi) or (rsi < self._cfg.rsi_oversold)
            if rsi_ok and volume_ok:
                confidence = self._calc_confidence(
                    current_price, vwap, atr, rsi, "buy"
                )
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="t_buy",
                        quantity=t_position,
                        price=None,  # market price
                        strategy="t_plus_zero",
                        reason=(
                            f"VWAP mean-reversion buy: price {current_price:.2f} "
                            f"< VWAP {vwap:.2f} - {self._cfg.deviation_k}*ATR "
                            f"{atr:.2f}, RSI={rsi:.1f}"
                        ),
                        confidence=confidence,
                    )
                )
                self._daily_t_count[stock_code] = (
                    self._daily_t_count.get(stock_code, 0) + 1
                )

        # Sell signal: price above VWAP + k*ATR
        elif current_price > vwap + deviation:
            rsi_ok = (not self._cfg.confirm_rsi) or (rsi > self._cfg.rsi_overbought)
            if rsi_ok and volume_ok:
                confidence = self._calc_confidence(
                    current_price, vwap, atr, rsi, "sell"
                )
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="t_sell",
                        quantity=t_position,
                        price=None,
                        strategy="t_plus_zero",
                        reason=(
                            f"VWAP mean-reversion sell: price {current_price:.2f} "
                            f"> VWAP {vwap:.2f} + {self._cfg.deviation_k}*ATR "
                            f"{atr:.2f}, RSI={rsi:.1f}"
                        ),
                        confidence=confidence,
                    )
                )
                self._daily_t_count[stock_code] = (
                    self._daily_t_count.get(stock_code, 0) + 1
                )

        return actions

    def _check_close_to_vwap(
        self,
        stock_code: str,
        positions: list[dict],
        current_price: float,
        vwap: float,
        atr: float,
    ) -> list[TradeAction]:
        """Close T positions when price returns within 0.3*ATR of VWAP."""
        actions: list[TradeAction] = []
        close_threshold = 0.3 * atr

        for pos in positions:
            if pos.get("stock_code") != stock_code:
                continue
            if pos.get("strategy") != "t_plus_zero":
                continue

            available = pos.get("available_qty", 0)
            if available <= 0:
                continue

            if abs(current_price - vwap) <= close_threshold:
                actions.append(
                    TradeAction(
                        stock_code=stock_code,
                        action="sell",
                        quantity=available,
                        price=None,
                        strategy="t_plus_zero",
                        reason=(
                            f"VWAP convergence close: price {current_price:.2f} "
                            f"within 0.3*ATR ({close_threshold:.2f}) of VWAP "
                            f"{vwap:.2f}"
                        ),
                        confidence=0.8,
                    )
                )

        return actions

    def _force_close_positions(
        self,
        stock_code: str,
        positions: list[dict],
        current_price: float,
    ) -> list[TradeAction]:
        """Force-close all T+0 positions before market close."""
        actions: list[TradeAction] = []
        for pos in positions:
            if pos.get("stock_code") != stock_code:
                continue
            if pos.get("strategy") != "t_plus_zero":
                continue

            available = pos.get("available_qty", 0)
            if available <= 0:
                continue

            actions.append(
                TradeAction(
                    stock_code=stock_code,
                    action="sell",
                    quantity=available,
                    price=None,
                    strategy="t_plus_zero",
                    reason=f"Force close T+0 position before {self._cfg.close_before}",
                    confidence=1.0,
                )
            )

        return actions

    def _is_after_close_cutoff(self) -> bool:
        """Return True if current time is past the force-close cutoff."""
        cutoff_parts = self._cfg.close_before.split(":")
        cutoff = time(int(cutoff_parts[0]), int(cutoff_parts[1]))
        return datetime.now().time() >= cutoff

    def _calc_confidence(
        self,
        current_price: float,
        vwap: float,
        atr: float,
        rsi: float,
        direction: str,
    ) -> float:
        """Estimate confidence based on how far indicators align."""
        # Distance from VWAP in ATR units (further = more confident)
        distance = abs(current_price - vwap) / atr if atr > 0 else 0
        distance_score = min(distance / self._cfg.deviation_k, 1.0) * 0.4

        # RSI extremity
        if direction == "buy":
            rsi_score = max(0, (self._cfg.rsi_oversold - rsi) / self._cfg.rsi_oversold)
        else:
            rsi_score = max(0, (rsi - self._cfg.rsi_overbought) / (100 - self._cfg.rsi_overbought))
        rsi_score = min(rsi_score, 1.0) * 0.4

        # Base confidence
        base = 0.2

        return min(base + distance_score + rsi_score, 1.0)

    @staticmethod
    def _find_position(
        stock_code: str, positions: list[dict]
    ) -> dict | None:
        for pos in positions:
            if pos.get("stock_code") == stock_code:
                return pos
        return None
