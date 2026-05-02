from __future__ import annotations

import logging

from trading.broker.base import AccountInfo, BaseBroker
from trading.broker.paper_broker import PaperBroker
from trading.config.schema import BrokerConfig

logger = logging.getLogger(__name__)


class AccountManager:
    """Manages multiple broker accounts for different strategies.

    Typical setup:
    - ``"trend"`` account for medium/long-term trend-following positions.
    - ``"short"`` account for short-term / swing trades.
    - ``"default"`` fallback account when a strategy has no dedicated mapping.

    In paper mode all accounts are ``PaperBroker`` instances.  In QMT mode
    each account maps to a separate QMT trading session with its own
    ``account_id``.
    """

    def __init__(self, config: BrokerConfig) -> None:
        self._config = config
        self.accounts: dict[str, BaseBroker] = {}
        self._initialize_accounts()

    def _initialize_accounts(self) -> None:
        """Create broker instances based on configuration."""
        mode = self._config.mode
        qmt_cfg = self._config.qmt

        if mode == "paper":
            for name in ("trend", "short"):
                broker = PaperBroker(initial_cash=100_000.0)
                self.accounts[name] = broker
                logger.info("Created PaperBroker for strategy '%s'", name)

            if "default" not in self.accounts:
                self.accounts["default"] = self.accounts["trend"]

        elif mode == "qmt":
            # Lazy import to avoid xtquant dependency at module level
            from trading.broker.qmt_adapter import QMTBroker  # noqa: F811

            for name, acct_cfg in qmt_cfg.accounts.items():
                broker = QMTBroker(
                    userdata_path=qmt_cfg.userdata_path,
                    session_id=qmt_cfg.session_id,
                )
                self.accounts[name] = broker
                logger.info(
                    "Created QMTBroker for strategy '%s' (account_id=%s)",
                    name,
                    acct_cfg.account_id,
                )

            if "default" not in self.accounts:
                first_key = next(iter(self.accounts), None)
                if first_key:
                    self.accounts["default"] = self.accounts[first_key]

        else:
            raise ValueError(
                f"Unknown broker mode: {mode!r}. Use 'paper' or 'qmt'."
            )

    async def get_broker(self, strategy: str) -> BaseBroker:
        """Get the broker instance for a specific strategy.

        Falls back to the ``"default"`` account when no dedicated broker is
        configured for the given strategy name.
        """
        broker = self.accounts.get(strategy) or self.accounts.get("default")
        if broker is None:
            raise RuntimeError(
                f"No broker configured for strategy '{strategy}' "
                "and no default broker available."
            )
        return broker

    async def connect_all(self) -> dict[str, bool]:
        """Connect all managed brokers. Returns a mapping of strategy -> success."""
        results: dict[str, bool] = {}
        for name, broker in self.accounts.items():
            try:
                results[name] = await broker.connect()
            except Exception as exc:
                logger.error("Failed to connect broker '%s': %s", name, exc)
                results[name] = False
        return results

    async def get_all_positions(self) -> dict[str, list[dict]]:
        """Return positions from every managed account.

        Returns
        -------
        dict[str, list[dict]]
            Mapping of strategy name to its position list.
        """
        result: dict[str, list[dict]] = {}
        for name, broker in self.accounts.items():
            try:
                result[name] = await broker.get_positions()
            except Exception as exc:
                logger.error("Failed to get positions for '%s': %s", name, exc)
                result[name] = []
        return result

    async def get_all_accounts(self) -> dict[str, AccountInfo]:
        """Return account info from every managed account."""
        result: dict[str, AccountInfo] = {}
        for name, broker in self.accounts.items():
            try:
                result[name] = await broker.get_account()
            except Exception as exc:
                logger.error("Failed to get account info for '%s': %s", name, exc)
        return result
