from __future__ import annotations

import logging

import pandas as pd

from trading.data.base import BaseDataProvider, StockInfo

logger = logging.getLogger(__name__)


class AkshareDataProvider(BaseDataProvider):
    """Data provider backed by the akshare library.

    Akshare is free, requires no API key, and is therefore used as the
    fallback data source when Tushare or QMT requests fail.
    """

    @staticmethod
    def _to_pure_code(stock_code: str) -> str:
        """Strip the .SH / .SZ suffix -- akshare expects bare numbers."""
        return stock_code.split(".")[0]

    @staticmethod
    def _to_market(stock_code: str) -> str:
        """Infer market from the code suffix or leading digit."""
        if "." in stock_code:
            return stock_code.split(".")[1].upper()
        code = stock_code.strip()
        if code.startswith(("6", "5")):
            return "SH"
        return "SZ"

    async def get_realtime_quote(self, stock_code: str) -> dict:
        """Fetch a real-time quote via ak.stock_zh_a_spot_em()."""
        import akshare as ak

        pure_code = self._to_pure_code(stock_code)

        try:
            df = ak.stock_zh_a_spot_em()
            row = df[df["代码"] == pure_code]

            if row.empty:
                return {"code": stock_code, "error": "stock not found"}

            r = row.iloc[0]
            return {
                "code": stock_code,
                "name": str(r.get("名称", "")),
                "price": float(r.get("最新价", 0)),
                "change": float(r.get("涨跌额", 0)),
                "change_pct": float(r.get("涨跌幅", 0)),
                "volume": float(r.get("成交量", 0)),
                "amount": float(r.get("成交额", 0)),
                "open": float(r.get("今开", 0)),
                "high": float(r.get("最高", 0)),
                "low": float(r.get("最低", 0)),
                "pre_close": float(r.get("昨收", 0)),
            }
        except Exception:
            logger.exception("get_realtime_quote failed for %s", stock_code)
            return {"code": stock_code, "error": "akshare request failed"}

    async def get_history_data(
        self,
        stock_code: str,
        period: str = "daily",
        start_date: str = "20240101",
        end_date: str = "20241231",
    ) -> pd.DataFrame:
        """Fetch historical OHLCV data via ak.stock_zh_a_hist()."""
        import akshare as ak

        pure_code = self._to_pure_code(stock_code)
        period_map = {"daily": "daily", "weekly": "weekly", "monthly": "monthly"}
        ak_period = period_map.get(period, "daily")

        try:
            df = ak.stock_zh_a_hist(
                symbol=pure_code,
                period=ak_period,
                start_date=start_date,
                end_date=end_date,
                adjust="qfq",
            )

            if df.empty:
                logger.warning(
                    "No history data for %s (%s-%s)", stock_code, start_date, end_date
                )
                return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

            df = df.rename(
                columns={
                    "日期": "date",
                    "开盘": "open",
                    "最高": "high",
                    "最低": "low",
                    "收盘": "close",
                    "成交量": "volume",
                }
            )
            df = df[["date", "open", "high", "low", "close", "volume"]]
            df["date"] = pd.to_datetime(df["date"])
            df = df.sort_values("date").reset_index(drop=True)
            return df

        except Exception:
            logger.exception("get_history_data failed for %s", stock_code)
            return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

    async def get_intraday_data(
        self, stock_code: str, period: str = "5m"
    ) -> pd.DataFrame:
        """Fetch intraday data via ak.stock_zh_a_hist_min_em()."""
        import akshare as ak

        pure_code = self._to_pure_code(stock_code)
        period_map = {"1m": "1", "5m": "5", "15m": "15", "30m": "30", "60m": "60"}
        ak_period = period_map.get(period, "5")

        try:
            df = ak.stock_zh_a_hist_min_em(
                symbol=pure_code,
                period=ak_period,
                adjust="qfq",
            )

            if df.empty:
                return pd.DataFrame(columns=["datetime", "open", "high", "low", "close", "volume"])

            df = df.rename(
                columns={
                    "时间": "datetime",
                    "开盘": "open",
                    "最高": "high",
                    "最低": "low",
                    "收盘": "close",
                    "成交量": "volume",
                }
            )
            df = df[["datetime", "open", "high", "low", "close", "volume"]]
            df["datetime"] = pd.to_datetime(df["datetime"])
            df = df.sort_values("datetime").reset_index(drop=True)
            return df

        except Exception:
            logger.exception("get_intraday_data failed for %s", stock_code)
            return pd.DataFrame(columns=["datetime", "open", "high", "low", "close", "volume"])

    async def search_stock(self, keyword: str) -> list[StockInfo]:
        """Search A-share stocks via ak.stock_zh_a_spot_em()."""
        import akshare as ak

        try:
            df = ak.stock_zh_a_spot_em()
            mask = df["代码"].str.contains(keyword, case=False, na=False) | df[
                "名称"
            ].str.contains(keyword, case=False, na=False)
            hits = df[mask].head(20)

            results: list[StockInfo] = []
            for _, row in hits.iterrows():
                code = str(row["代码"])
                name = str(row["名称"])
                market = "SH" if code.startswith(("6", "5")) else "SZ"
                full_code = f"{code}.{market}"
                results.append(StockInfo(code=full_code, name=name, market=market))
            return results

        except Exception:
            logger.exception("search_stock failed for keyword=%s", keyword)
            return []
