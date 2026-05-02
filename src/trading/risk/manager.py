from __future__ import annotations

import logging

from trading.config.schema import RiskConfig
from trading.risk.rules import RiskRule
from trading.strategy.base import TradeAction

logger = logging.getLogger(__name__)


class RiskManager:
    """Validates proposed trade actions against portfolio-level risk rules.

    Rules enforced:
    - Max total position: 80 % of total asset (configurable).
    - Max single position: 30 % of total asset (configurable).
    - Max daily loss: 3 % of total asset (configurable).
    - Max drawdown: 10 % (configurable).
    - Min cash reserve: 10 % (configurable).
    - Stop-loss monitoring for all open positions.
    """

    def __init__(self, config: RiskConfig) -> None:
        self._cfg = config
        self._daily_pnl: float = 0.0
        self._peak_asset: float = 0.0
        self._rules: list[RiskRule] = self._build_rules()

    # -- public interface -----------------------------------------------------

    def check_order(
        self,
        action: TradeAction,
        positions: list[dict],
        total_asset: float,
        cash: float,
    ) -> tuple[bool, str]:
        """Check whether a proposed order passes all risk rules.

        Parameters
        ----------
        action:
            The ``TradeAction`` produced by a strategy.
        positions:
            Current portfolio positions.
        total_asset:
            Total portfolio value (cash + market value).
        cash:
            Available cash balance.

        Returns
        -------
        tuple[bool, str]
            ``(passed, reason)`` -- *reason* is empty when *passed* is True.
        """
        self._peak_asset = max(self._peak_asset, total_asset)

        # Only enforce position rules on buy-type actions
        if action.action in ("buy", "t_buy"):
            # -- Max total position check ------------------------------------
            total_position_value = sum(
                p.get("market_value", 0.0) for p in positions
            )
            max_total = total_asset * self._cfg.max_total_position_pct
            if total_position_value >= max_total:
                return False, (
                    f"Max total position breached: "
                    f"{total_position_value:.2f} >= {max_total:.2f} "
                    f"({self._cfg.max_total_position_pct:.0%} of asset)"
                )

            # -- Min cash reserve check --------------------------------------
            min_cash = total_asset * self._cfg.min_cash_reserve_pct
            if cash <= min_cash:
                return False, (
                    f"Min cash reserve breached: "
                    f"cash {cash:.2f} <= {min_cash:.2f} "
                    f"({self._cfg.min_cash_reserve_pct:.0%} of asset)"
                )

            # -- Max single position check -----------------------------------
            stock_position = self._find_position_value(
                action.stock_code, positions
            )
            max_single = total_asset * self._cfg.max_single_position_pct
            new_position_value = stock_position + action.quantity * (
                action.price or 0.0
            )
            if new_position_value > max_single:
                return False, (
                    f"Max single position would be breached: "
                    f"{new_position_value:.2f} > {max_single:.2f} "
                    f"({self._cfg.max_single_position_pct:.0%} of asset)"
                )

        # -- Max daily loss check ---------------------------------------------
        max_daily_loss = total_asset * self._cfg.max_daily_loss_pct
        if self._daily_pnl < 0 and abs(self._daily_pnl) >= max_daily_loss:
            return False, (
                f"Max daily loss breached: "
                f"loss {abs(self._daily_pnl):.2f} >= {max_daily_loss:.2f} "
                f"({self._cfg.max_daily_loss_pct:.0%} of asset)"
            )

        # -- Max drawdown check -----------------------------------------------
        if self._peak_asset > 0:
            drawdown = (self._peak_asset - total_asset) / self._peak_asset
            if drawdown >= self._cfg.max_drawdown_pct:
                return False, (
                    f"Max drawdown breached: "
                    f"{drawdown:.2%} >= {self._cfg.max_drawdown_pct:.0%}"
                )

        return True, ""

    def check_stop_loss(
        self,
        positions: list[dict],
        current_prices: dict[str, float],
    ) -> list[TradeAction]:
        """Generate stop-loss sell actions for positions that have dropped too far.

        Parameters
        ----------
        positions:
            Current portfolio positions.  Each dict must contain at least
            ``stock_code``, ``avg_price``, ``available_qty``.
        current_prices:
            Mapping of ``stock_code`` -> latest price.

        Returns
        -------
        list[TradeAction]
            Sell actions for positions whose loss exceeds the stop-loss
            threshold (``max_daily_loss_pct`` used as per-position stop).
        """
        actions: list[TradeAction] = []
        stop_loss_pct = self._cfg.max_daily_loss_pct  # per-position stop

        for pos in positions:
            code = pos.get("stock_code", "")
            avg_price = pos.get("avg_price", 0.0)
            available = pos.get("available_qty", 0)

            if available <= 0 or avg_price <= 0:
                continue

            price = current_prices.get(code)
            if price is None:
                continue

            loss_pct = (avg_price - price) / avg_price
            if loss_pct >= stop_loss_pct:
                actions.append(
                    TradeAction(
                        stock_code=code,
                        action="sell",
                        quantity=available,
                        price=None,
                        strategy=pos.get("strategy", "unknown"),
                        reason=(
                            f"Stop-loss triggered: avg_price={avg_price:.2f}, "
                            f"current={price:.2f}, loss={loss_pct:.2%} "
                            f">= {stop_loss_pct:.0%}"
                        ),
                        confidence=1.0,
                    )
                )

        return actions

    def record_daily_pnl(self, pnl: float) -> None:
        """Update the running daily P&L figure."""
        self._daily_pnl = pnl

    def reset_daily(self) -> None:
        """Reset daily counters (call at start of each trading day)."""
        self._daily_pnl = 0.0

    # -- private helpers ------------------------------------------------------

    def _build_rules(self) -> list[RiskRule]:
        """Construct the list of risk rules from config."""
        return [
            RiskRule(
                name="max_total_position",
                check=lambda ctx: ctx.get("total_position", 0)
                <= ctx.get("total_asset", 0) * self._cfg.max_total_position_pct,
                threshold=self._cfg.max_total_position_pct,
                message="Max total position exceeded",
            ),
            RiskRule(
                name="max_single_position",
                check=lambda ctx: ctx.get("single_position", 0)
                <= ctx.get("total_asset", 0) * self._cfg.max_single_position_pct,
                threshold=self._cfg.max_single_position_pct,
                message="Max single position exceeded",
            ),
            RiskRule(
                name="max_daily_loss",
                check=lambda ctx: abs(ctx.get("daily_pnl", 0))
                <= ctx.get("total_asset", 0) * self._cfg.max_daily_loss_pct,
                threshold=self._cfg.max_daily_loss_pct,
                message="Max daily loss exceeded",
            ),
            RiskRule(
                name="max_drawdown",
                check=lambda ctx: ctx.get("drawdown", 0)
                <= self._cfg.max_drawdown_pct,
                threshold=self._cfg.max_drawdown_pct,
                message="Max drawdown exceeded",
            ),
            RiskRule(
                name="min_cash_reserve",
                check=lambda ctx: ctx.get("cash", 0)
                >= ctx.get("total_asset", 0) * self._cfg.min_cash_reserve_pct,
                threshold=self._cfg.min_cash_reserve_pct,
                message="Min cash reserve breached",
            ),
        ]

    @staticmethod
    def _find_position_value(
        stock_code: str, positions: list[dict]
    ) -> float:
        for pos in positions:
            if pos.get("stock_code") == stock_code:
                return pos.get("market_value", 0.0)
        return 0.0
