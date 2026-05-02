from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from trading.data.base import BaseDataProvider, StockInfo

logger = logging.getLogger(__name__)


class QMTDataProvider(BaseDataProvider):
    """QMT xtdata provider -- requires MiniQMT to be running.

    This is a stub implementation. The real logic will be completed
    once a QMT environment is available for integration testing.

    Usage::

        provider = QMTDataProvider(userdata_path=r"C:\\国金证券QMT\\userdata")
        await provider.connect()
        quote = await provider.get_realtime_quote("600519.SH")
    """

    def __init__(self, userdata_path: str = "") -> None:
        self.userdata_path = userdata_path
        self._connected: bool = False

    async def connect(self) -> None:
        """Establish a connection to MiniQMT.

        Raises RuntimeError when xtquant is not installed.
        """
        try:
            from xtquant import xtdata

            if self.userdata_path:
                xtdata.connect(self.userdata_path)
            self._connected = True
            logger.info("QMTDataProvider connected (path=%s)", self.userdata_path)
        except ImportError:
            raise RuntimeError(
                "xtquant is not installed. Install MiniQMT first and ensure "
                "xtquant is on the Python path."
            )

    def _ensure_connected(self) -> None:
        if not self._connected:
            raise RuntimeError(
                "QMTDataProvider is not connected. Call await provider.connect() first."
            )

    @staticmethod
    def _to_xt_code(stock_code: str) -> str:
        """Convert stock code to xtdata format (XXXXXX.SH/SZ)."""
        return stock_code.upper()

    @staticmethod
    def _period_to_xt(period: str) -> str:
        """Map our period names to xtdata period identifiers."""
        mapping = {
            "1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "60m": "60m",
            "daily": "1d", "weekly": "1w", "monthly": "1M",
        }
        return mapping.get(period, period)

    async def get_realtime_quote(self, stock_code: str) -> dict[str, Any]:
        """Fetch a real-time tick via xtdata.get_full_tick()."""
        self._ensure_connected()
        from xtquant import xtdata

        xt_code = self._to_xt_code(stock_code)

        try:
            tick = xtdata.get_full_tick([xt_code])
            if xt_code not in tick:
                return {"code": stock_code, "error": "stock not found in xtdata"}

            t = tick[xt_code]
            return {
                "code": stock_code,
                "name": "",
                "price": float(t.get("lastPrice", 0)),
                "open": float(t.get("open", 0)),
                "high": float(t.get("high", 0)),
                "low": float(t.get("low", 0)),
                "pre_close": float(t.get("lastClose", 0)),
                "change": 0.0,
                "change_pct": 0.0,
                "volume": float(t.get("volume", 0)),
                "amount": float(t.get("amount", 0)),
                "bid1": float(t.get("bidPrice", [0])[0]) if t.get("bidPrice") else 0.0,
                "ask1": float(t.get("askPrice", [0])[0]) if t.get("askPrice") else 0.0,
            }
        except Exception:
            logger.exception("get_realtime_quote failed for %s", stock_code)
            return {"code": stock_code, "error": "xtdata request failed"}

    async def get_history_data(
        self,
        stock_code: str,
        period: str = "daily",
        start_date: str = "20240101",
        end_date: str = "20241231",
    ) -> pd.DataFrame:
        """Download and fetch historical data via xtdata.

        Calls xtdata.download_history_data() first to ensure the local
        cache is populated, then reads from xtdata.get_market_data_ex().
        """
        self._ensure_connected()
        from xtquant import xtdata

        xt_code = self._to_xt_code(stock_code)
        xt_period = self._period_to_xt(period)

        try:
            xtdata.download_history_data(
                xt_code, period=xt_period, start_time=start_date, end_time=end_date
            )

            data: dict[str, pd.DataFrame] = xtdata.get_market_data_ex(
                field_list=[],
                stock_list=[xt_code],
                period=xt_period,
                start_time=start_date,
                end_time=end_date,
            )

            if xt_code not in data or data[xt_code].empty:
                logger.warning(
                    "No history data for %s (%s-%s)", stock_code, start_date, end_date
                )
                return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

            df = data[xt_code].copy()
            df = df.reset_index()
            time_col = "time" if "time" in df.columns else df.columns[0]
            df["date"] = pd.to_datetime(
                df[time_col],
                unit="ms" if df[time_col].dtype == "int64" else None,
            )
            df = df[["date", "open", "high", "low", "close", "volume"]]
            df = df.sort_values("date").reset_index(drop=True)
            return df

        except Exception:
            logger.exception("get_history_data failed for %s", stock_code)
            return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

    async def get_intraday_data(
        self, stock_code: str, period: str = "5m"
    ) -> pd.DataFrame:
        """Fetch intraday minute bars from xtdata."""
        self._ensure_connected()
        from xtquant import xtdata

        xt_code = self._to_xt_code(stock_code)
        xt_period = self._period_to_xt(period)

        try:
            data: dict[str, pd.DataFrame] = xtdata.get_market_data_ex(
                field_list=[],
                stock_list=[xt_code],
                period=xt_period,
            )

            if xt_code not in data or data[xt_code].empty:
                return pd.DataFrame(
                    columns=["datetime", "open", "high", "low", "close", "volume"]
                )

            df = data[xt_code].copy()
            df = df.reset_index()
            time_col = "time" if "time" in df.columns else df.columns[0]
            df["datetime"] = pd.to_datetime(
                df[time_col],
                unit="ms" if df[time_col].dtype == "int64" else None,
            )
            df = df[["datetime", "open", "high", "low", "close", "volume"]]
            df = df.sort_values("datetime").reset_index(drop=True)
            return df

        except Exception:
            logger.exception("get_intraday_data failed for %s", stock_code)
            return pd.DataFrame(
                columns=["datetime", "open", "high", "low", "close", "volume"]
            )

    async def search_stock(self, keyword: str) -> list[StockInfo]:
        """Search stocks in the local xtdata instrument list."""
        self._ensure_connected()
        from xtquant import xtdata

        try:
            instruments: list[str] = []
            for sector in ["沪深A股"]:
                codes = xtdata.get_stock_list_in_sector(sector)
                instruments.extend(codes)

            results: list[StockInfo] = []
            for code in instruments:
                if keyword.lower() in code.lower():
                    market = "SH" if code.endswith(".SH") else "SZ"
                    results.append(StockInfo(code=code, name="", market=market))
                if len(results) >= 20:
                    break
            return results

        except Exception:
            logger.exception("search_stock failed for keyword=%s", keyword)
            return []
