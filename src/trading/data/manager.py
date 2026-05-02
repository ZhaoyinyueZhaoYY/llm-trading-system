from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from trading.data.base import BaseDataProvider, StockInfo

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DataConfig:
    """Configuration for the DataManager.

    Only the fields relevant to the providers you actually use need to be
    set.  The rest default to empty strings and will be skipped.
    """

    tushare_token: str = ""
    qmt_userdata_path: str = ""
    primary_history: str = "tushare"       # "tushare" | "akshare" | "qmt"
    primary_realtime: str = "qmt"          # "qmt" | "tushare" | "akshare"
    enable_fallback: bool = True


class DataManager:
    """Unified data access layer with automatic provider fallback.

    Typical usage::

        config = DataConfig(tushare_token="xxx", primary_history="tushare")
        mgr = DataManager(config)
        df = await mgr.get_history_data("600519.SH")
    """

    # Ordered list of provider names to try when the primary fails.
    _FALLBACK_ORDER: list[str] = ["tushare", "qmt", "akshare"]

    def __init__(self, config: DataConfig) -> None:
        self._config = config
        self.providers: dict[str, BaseDataProvider] = {}
        self._init_providers()

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def _init_providers(self) -> None:
        """Lazily build the provider registry from config values."""
        cfg = self._config

        # Tushare
        if cfg.tushare_token:
            try:
                from trading.data.tushare_data import TushareDataProvider

                self.providers["tushare"] = TushareDataProvider(cfg.tushare_token)
                logger.info("Registered provider: tushare")
            except Exception:
                logger.warning("Failed to initialise TushareDataProvider", exc_info=True)

        # QMT (xtdata)
        if cfg.qmt_userdata_path:
            try:
                from trading.data.qmt_data import QMTDataProvider

                self.providers["qmt"] = QMTDataProvider(cfg.qmt_userdata_path)
                logger.info("Registered provider: qmt")
            except Exception:
                logger.warning("Failed to initialise QMTDataProvider", exc_info=True)

        # Akshare (always available as fallback)
        try:
            from trading.data.akshare_data import AkshareDataProvider

            self.providers["akshare"] = AkshareDataProvider()
            logger.info("Registered provider: akshare")
        except Exception:
            logger.warning("Failed to initialise AkshareDataProvider", exc_info=True)

        if not self.providers:
            raise RuntimeError(
                "No data providers could be initialised. Check your config."
            )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _provider_for(self, role: str, method: str) -> list[BaseDataProvider]:
        """Return an ordered list of providers to try for *role*.

        *role* is ``"history"`` or ``"realtime"``; *method* is the name of
        the method being called (for logging).
        """
        primary_name = (
            self._config.primary_history if role == "history" else self._config.primary_realtime
        )

        # Build the ordered candidate list: primary first, then fallbacks.
        candidates: list[str] = [primary_name]
        if self._config.enable_fallback:
            for name in self._FALLBACK_ORDER:
                if name not in candidates and name in self.providers:
                    candidates.append(name)

        result: list[BaseDataProvider] = []
        for name in candidates:
            provider = self.providers.get(name)
            if provider is not None:
                result.append(provider)
            else:
                logger.debug("Provider '%s' not registered -- skipping for %s", name, method)

        if not result:
            raise RuntimeError(f"No providers available for {method} (role={role})")

        return result

    async def _try_providers(
        self,
        providers: list[BaseDataProvider],
        method_name: str,
        **kwargs: Any,
    ) -> Any:
        """Call *method_name* on each provider in order until one succeeds."""
        last_exc: Exception | None = None

        for provider in providers:
            try:
                fn = getattr(provider, method_name)
                result = await fn(**kwargs)

                # Treat empty DataFrames as failures so we fall back.
                if isinstance(result, pd.DataFrame) and result.empty:
                    logger.warning(
                        "%s.%s returned empty data -- trying next provider",
                        type(provider).__name__,
                        method_name,
                    )
                    continue

                return result

            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "%s.%s failed: %s -- trying next provider",
                    type(provider).__name__,
                    method_name,
                    exc,
                )

        raise RuntimeError(
            f"All providers failed for {method_name}"
        ) from last_exc

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def get_history_data(
        self,
        stock_code: str,
        period: str = "daily",
        start_date: str = "20240101",
        end_date: str = "20241231",
    ) -> pd.DataFrame:
        """Fetch historical OHLCV data with automatic fallback.

        Tries the configured primary history provider first, then falls
        back through the registered providers in priority order.
        """
        providers = self._provider_for("history", "get_history_data")
        return await self._try_providers(
            providers,
            "get_history_data",
            stock_code=stock_code,
            period=period,
            start_date=start_date,
            end_date=end_date,
        )

    async def get_realtime_quote(self, stock_code: str) -> dict:
        """Fetch a real-time quote with automatic fallback."""
        providers = self._provider_for("realtime", "get_realtime_quote")
        return await self._try_providers(
            providers,
            "get_realtime_quote",
            stock_code=stock_code,
        )

    async def get_intraday_data(
        self, stock_code: str, period: str = "5m"
    ) -> pd.DataFrame:
        """Fetch intraday data with automatic fallback."""
        providers = self._provider_for("history", "get_intraday_data")
        return await self._try_providers(
            providers,
            "get_intraday_data",
            stock_code=stock_code,
            period=period,
        )

    async def search_stock(self, keyword: str) -> list[StockInfo]:
        """Search for stocks using the first available provider."""
        providers = self._provider_for("history", "search_stock")
        return await self._try_providers(
            providers,
            "search_stock",
            keyword=keyword,
        )

    # ------------------------------------------------------------------
    # Convenience
    # ------------------------------------------------------------------

    def list_providers(self) -> list[str]:
        """Return the names of all registered providers."""
        return list(self.providers.keys())
