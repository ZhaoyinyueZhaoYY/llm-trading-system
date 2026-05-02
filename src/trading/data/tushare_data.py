from __future__ import annotations

import logging
from datetime import datetime

import pandas as pd

from trading.data.base import BaseDataProvider, StockInfo

logger = logging.getLogger(__name__)


class TushareDataProvider(BaseDataProvider):
    """Data provider backed by the Tushare Pro API.

    Requires a valid Tushare Pro token with sufficient privilege level for
    the endpoints used (``daily``, ``stk_basic``, etc.).
    """

    _PERIOD_MAP: dict[str, str] = {
        "daily": "D",
        "weekly": "W",
        "monthly": "M",
    }

    def __init__(self, token: str) -> None:
        import tushare as ts

        self.pro = ts.pro_api(token)
        logger.info("TushareDataProvider initialised (token prefix: %s...)", token[:6])

    @staticmethod
    def _normalise_code(stock_code: str) -> str:
        """Ensure stock_code is in XXXXXX.SH/SZ format."""
        if "." in stock_code:
            return stock_code.upper()
        code = stock_code.strip()
        if code.startswith(("6", "5")):
            return f"{code}.SH"
        return f"{code}.SZ"

    async def get_realtime_quote(self, stock_code: str) -> dict:
        """Fetch a snapshot quote via pro.daily() for the latest bar.

        Note: Tushare does not provide true tick-level real-time data.
        For genuine real-time quotes, use QMTDataProvider instead.
        """
        ts_code = self._normalise_code(stock_code)
        today = datetime.now().strftime("%Y%m%d")

        try:
            df = self.pro.daily(ts_code=ts_code, trade_date=today)
            if df.empty:
                df = self.pro.daily(ts_code=ts_code, end_date=today, limit=1)

            if df.empty:
                return {"code": ts_code, "error": "no data available"}

            row = df.iloc[0]
            return {
                "code": ts_code,
                "name": "",
                "price": float(row["close"]),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "pre_close": float(row.get("pre_close", 0)),
                "change": float(row.get("change", 0)),
                "change_pct": float(row.get("pct_chg", 0)),
                "volume": float(row.get("vol", 0)),
                "amount": float(row.get("amount", 0)),
            }
        except Exception:
            logger.exception("get_realtime_quote failed for %s", ts_code)
            return {"code": ts_code, "error": "tushare request failed"}

    async def get_history_data(
        self,
        stock_code: str,
        period: str = "daily",
        start_date: str = "20240101",
        end_date: str = "20241231",
    ) -> pd.DataFrame:
        """Fetch historical OHLCV data from Tushare pro.daily()."""
        ts_code = self._normalise_code(stock_code)

        try:
            df = self.pro.daily(
                ts_code=ts_code,
                start_date=start_date,
                end_date=end_date,
            )

            if df.empty:
                logger.warning("No history data for %s (%s-%s)", ts_code, start_date, end_date)
                return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

            df = df.rename(columns={"trade_date": "date", "vol": "volume"})
            df = df[["date", "open", "high", "low", "close", "volume"]]
            df["date"] = pd.to_datetime(df["date"])
            df = df.sort_values("date").reset_index(drop=True)
            return df

        except Exception:
            logger.exception("get_history_data failed for %s", ts_code)
            return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

    async def get_intraday_data(
        self, stock_code: str, period: str = "5m"
    ) -> pd.DataFrame:
        """Fetch intraday minute bars via pro.stk_mins().

        Requires a higher-privilege Tushare token.
        """
        ts_code = self._normalise_code(stock_code)
        freq_map = {"1m": "1min", "5m": "5min", "15m": "15min", "30m": "30min", "60m": "60min"}
        freq = freq_map.get(period, "5min")

        try:
            df = self.pro.stk_mins(ts_code=ts_code, freq=freq)

            if df.empty:
                return pd.DataFrame(columns=["datetime", "open", "high", "low", "close", "volume"])

            df = df.rename(columns={"vol": "volume"})
            df = df[["datetime", "open", "high", "low", "close", "volume"]]
            df["datetime"] = pd.to_datetime(df["datetime"])
            df = df.sort_values("datetime").reset_index(drop=True)
            return df

        except Exception:
            logger.exception("get_intraday_data failed for %s", ts_code)
            return pd.DataFrame(columns=["datetime", "open", "high", "low", "close", "volume"])

    async def search_stock(self, keyword: str) -> list[StockInfo]:
        """Search the Tushare stock basic table for a code or name match."""
        try:
            df = self.pro.stock_basic(exchange="", list_status="L")
            if df.empty:
                return []

            mask = df["ts_code"].str.contains(keyword, case=False, na=False) | df[
                "name"
            ].str.contains(keyword, case=False, na=False)
            hits = df[mask].head(20)

            results: list[StockInfo] = []
            for _, row in hits.iterrows():
                ts_code: str = row["ts_code"]
                market = ts_code.split(".")[1] if "." in ts_code else ""
                results.append(
                    StockInfo(code=ts_code, name=row["name"], market=market)
                )
            return results

        except Exception:
            logger.exception("search_stock failed for keyword=%s", keyword)
            return []
