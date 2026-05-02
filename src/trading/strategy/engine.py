from __future__ import annotations

import logging

import pandas as pd

from trading.config.schema import StrategyConfig
from trading.strategy.base import BaseStrategy, TradeAction
from trading.strategy.short_strategy import ShortStrategy
from trading.strategy.t_plus_zero import TPlusZeroStrategy
from trading.strategy.trend_strategy import TrendStrategy

logger = logging.getLogger(__name__)


class StrategyEngine:
    """Orchestrator that runs all registered strategies and collects actions.

    Each strategy is independent; the engine aggregates their outputs and
    lets the risk manager filter / reject before any orders are placed.
    """

    def __init__(self, config: StrategyConfig) -> None:
        self._strategies: list[BaseStrategy] = [
            TrendStrategy(config.trend),
            ShortStrategy(config.short),
            TPlusZeroStrategy(config.t_plus_zero),
        ]

    def run_all(
        self,
        stock_code: str,
        market_data: pd.DataFrame,
        current_price: float,
        positions: list[dict],
    ) -> list[TradeAction]:
        """Run every strategy and return the combined list of actions.

        Parameters
        ----------
        stock_code:
            Ticker symbol, e.g. ``"600519.SH"``.
        market_data:
            OHLCV DataFrame with columns ``open``, ``high``, ``low``,
            ``close``, ``volume``.
        current_price:
            Latest traded price.
        positions:
            Current portfolio positions.

        Returns
        -------
        list[TradeAction]
            All proposed actions from every strategy (unfiltered).
        """
        actions: list[TradeAction] = []

        for strategy in self._strategies:
            try:
                result = strategy.analyze(
                    stock_code=stock_code,
                    market_data=market_data,
                    current_price=current_price,
                    positions=positions,
                )
                actions.extend(result)
            except Exception:
                logger.exception(
                    "Strategy %s raised an exception for %s",
                    type(strategy).__name__,
                    stock_code,
                )

        return actions
