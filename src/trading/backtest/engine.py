from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import backtrader as bt
import pandas as pd

logger = logging.getLogger(__name__)


class TradingStrategy(bt.Strategy):
    """Generic backtrader strategy wrapper.

    Built-in types:
    * "trend"  -- simple moving-average cross (SMA 20 / SMA 60).
    * "mean_reversion" -- Bollinger-Band mean reversion.
    * "breakout" -- Donchian channel breakout.

    Each type honours stop_loss_pct and take_profit_pct for risk management.
    """

    params = (
        ("strategy_type", "trend"),
        ("stop_loss_pct", 0.05),
        ("take_profit_pct", 0.15),
        ("sma_short", 20),
        ("sma_long", 60),
        ("bb_period", 20),
        ("bb_dev", 2.0),
        ("donchian_period", 20),
    )

    def __init__(self) -> None:
        self.order: bt.Order | None = None
        self.trades: list[dict[str, Any]] = []
        self.entry_price: float = 0.0

        self.sma_short = bt.indicators.SMA(self.data.close, period=self.params.sma_short)
        self.sma_long = bt.indicators.SMA(self.data.close, period=self.params.sma_long)
        self.crossover = bt.indicators.CrossOver(self.sma_short, self.sma_long)

        self.bb = bt.indicators.BollingerBands(
            self.data.close, period=self.params.bb_period, devfactor=self.params.bb_dev
        )

        self.donchian_high = bt.indicators.Highest(
            self.data.high, period=self.params.donchian_period
        )
        self.donchian_low = bt.indicators.Lowest(
            self.data.low, period=self.params.donchian_period
        )

    def notify_order(self, order: bt.Order) -> None:
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status == order.Completed:
            if order.isbuy():
                self.entry_price = order.executed.price
                logger.debug("BUY executed @ %.2f", order.executed.price)
            else:
                logger.debug("SELL executed @ %.2f", order.executed.price)
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            logger.warning("Order rejected/cancelled: %s", order.status)

        self.order = None

    def notify_trade(self, trade: bt.Trade) -> None:
        if trade.isclosed:
            self.trades.append(
                {
                    "ref": trade.ref,
                    "pnl": trade.pnl,
                    "pnlcomm": trade.pnlcomm,
                    "open_date": bt.num2date(trade.dtopen).isoformat(),
                    "close_date": bt.num2date(trade.dtclose).isoformat(),
                    "size": trade.size,
                    "price": trade.price,
                }
            )

    def next(self) -> None:
        if self.order:
            return

        strategy_type = self.params.strategy_type

        if strategy_type == "trend":
            self._trend_next()
        elif strategy_type == "mean_reversion":
            self._mean_reversion_next()
        elif strategy_type == "breakout":
            self._breakout_next()
        else:
            logger.warning("Unknown strategy_type '%s' -- doing nothing", strategy_type)

    def _trend_next(self) -> None:
        if not self.position:
            if self.crossover > 0:
                self.order = self.buy()
        else:
            if self.crossover < 0:
                self.order = self.sell()
            else:
                self._check_risk_management()

    def _mean_reversion_next(self) -> None:
        if not self.position:
            if self.data.close[0] < self.bb.lines.bot[0]:
                self.order = self.buy()
        else:
            if self.data.close[0] > self.bb.lines.top[0]:
                self.order = self.sell()
            else:
                self._check_risk_management()

    def _breakout_next(self) -> None:
        if not self.position:
            if self.data.close[0] > self.donchian_high[-1]:
                self.order = self.buy()
        else:
            if self.data.close[0] < self.donchian_low[-1]:
                self.order = self.sell()
            else:
                self._check_risk_management()

    def _check_risk_management(self) -> None:
        """Apply stop-loss and take-profit to the current position."""
        if not self.position or self.entry_price == 0:
            return

        current_price = self.data.close[0]
        pct_change = (current_price - self.entry_price) / self.entry_price

        if pct_change <= -self.params.stop_loss_pct:
            logger.debug("Stop-loss triggered (%.2f%%)", pct_change * 100)
            self.order = self.sell()
        elif pct_change >= self.params.take_profit_pct:
            logger.debug("Take-profit triggered (%.2f%%)", pct_change * 100)
            self.order = self.sell()


class BacktestEngine:
    """High-level wrapper around backtrader.Cerebro.

    Usage::

        engine = BacktestEngine(initial_cash=1_000_000)
        engine.add_data(df, stock_code="600519.SH")
        engine.add_strategy("trend", stop_loss_pct=0.03)
        results = engine.run()
        report = BacktestReporter.generate_report(results)
    """

    def __init__(
        self,
        initial_cash: float = 100_000.0,
        commission: float = 0.001,
        stamp_duty: float = 0.001,
    ) -> None:
        self.cerebro = bt.Cerebro()
        self.cerebro.broker.setcash(initial_cash)
        self.cerebro.broker.setcommission(commission=commission)
        self._initial_cash = initial_cash
        self._stamp_duty = stamp_duty
        self._data_added: dict[str, bt.feeds.PandasData] = {}

    def add_strategy(self, strategy_type: str = "trend", **params: Any) -> None:
        """Register a TradingStrategy with the given type and parameters."""
        self.cerebro.addstrategy(TradingStrategy, strategy_type=strategy_type, **params)

    def add_data(self, df: pd.DataFrame, stock_code: str = "unknown") -> None:
        """Add a pandas DataFrame as a backtrader data feed.

        The DataFrame must contain at least the columns:
        date (or datetime), open, high, low, close, volume.
        """
        df = df.copy()

        if "date" in df.columns and "datetime" not in df.columns:
            df = df.rename(columns={"date": "datetime"})

        if "datetime" in df.columns:
            df["datetime"] = pd.to_datetime(df["datetime"])
            df = df.set_index("datetime")

        data = bt.feeds.PandasData(dataname=df)
        self.cerebro.adddata(data, name=stock_code)
        self._data_added[stock_code] = data

    def set_sizer(self, sizer_class: type[bt.Sizer], **kwargs: Any) -> None:
        """Set a custom position sizer (e.g. bt.sizers.PercentSizer)."""
        self.cerebro.addsizer(sizer_class, **kwargs)

    def run(self) -> dict[str, Any]:
        """Execute the backtest and return a results dictionary."""
        logger.info("Starting backtest (cash=%.2f)", self._initial_cash)
        results = self.cerebro.run()
        strategy: TradingStrategy = results[0]

        final_value = self.cerebro.broker.getvalue()
        total_return = (final_value - self._initial_cash) / self._initial_cash
        total_return_abs = final_value - self._initial_cash

        trades = strategy.trades
        total_trades = len(trades)
        wins = [t for t in trades if t["pnlcomm"] > 0]
        losses = [t for t in trades if t["pnlcomm"] <= 0]
        win_trades = len(wins)
        loss_trades = len(losses)
        win_rate = win_trades / total_trades if total_trades > 0 else 0.0

        gross_profit = sum(t["pnlcomm"] for t in wins)
        gross_loss = abs(sum(t["pnlcomm"] for t in losses))
        avg_win = gross_profit / win_trades if win_trades > 0 else 0.0
        avg_loss = gross_loss / loss_trades if loss_trades > 0 else 0.0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

        max_drawdown = self._compute_max_drawdown(strategy)
        sharpe = self._compute_sharpe(strategy)
        annual_return = self._estimate_annual_return(total_return, strategy)

        return {
            "start_value": self._initial_cash,
            "final_value": final_value,
            "total_return": total_return,
            "total_return_abs": total_return_abs,
            "annual_return": annual_return,
            "max_drawdown": max_drawdown,
            "sharpe_ratio": sharpe,
            "total_trades": total_trades,
            "win_trades": win_trades,
            "loss_trades": loss_trades,
            "win_rate": win_rate,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "profit_factor": profit_factor,
            "trades": trades,
        }

    def plot(self) -> None:
        """Launch the interactive backtrader chart."""
        self.cerebro.plot(style="candlestick")

    @staticmethod
    def _compute_max_drawdown(strategy: TradingStrategy) -> float:
        """Walk the broker equity history to find max drawdown."""
        try:
            equity_curve: list[float] = []
            for i in range(len(strategy.data)):
                strategy.data.go(i)
                equity_curve.append(strategy.broker.getvalue())

            if not equity_curve:
                return 0.0

            peak = equity_curve[0]
            max_dd = 0.0
            for val in equity_curve:
                if val > peak:
                    peak = val
                dd = (peak - val) / peak if peak != 0 else 0.0
                if dd > max_dd:
                    max_dd = dd
            return max_dd

        except Exception:
            logger.debug("Could not compute max drawdown", exc_info=True)
            return 0.0

    @staticmethod
    def _compute_sharpe(strategy: TradingStrategy, risk_free_rate: float = 0.03) -> float:
        """Rough annualised Sharpe ratio from daily equity changes."""
        try:
            equity_curve: list[float] = []
            for i in range(len(strategy.data)):
                strategy.data.go(i)
                equity_curve.append(strategy.broker.getvalue())

            if len(equity_curve) < 2:
                return 0.0

            import numpy as np

            returns = np.diff(equity_curve) / np.array(equity_curve[:-1])
            if returns.std() == 0:
                return 0.0

            daily_rf = risk_free_rate / 252
            sharpe = (returns.mean() - daily_rf) / returns.std() * (252 ** 0.5)
            return float(sharpe)

        except Exception:
            logger.debug("Could not compute Sharpe ratio", exc_info=True)
            return 0.0

    @staticmethod
    def _estimate_annual_return(
        total_return: float, strategy: TradingStrategy, trading_days: int = 252
    ) -> float:
        """Compound-annualise the total return based on bar count."""
        try:
            n_days = len(strategy.data)
            if n_days <= 0:
                return 0.0
            years = n_days / trading_days
            if years <= 0:
                return 0.0
            return (1 + total_return) ** (1 / years) - 1

        except Exception:
            logger.debug("Could not estimate annual return", exc_info=True)
            return 0.0
