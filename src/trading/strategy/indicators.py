from __future__ import annotations

import numpy as np
import pandas as pd


def calc_vwap(df: pd.DataFrame) -> pd.Series:
    """Volume Weighted Average Price (intraday).

    Expects columns: high, low, close, volume.
    Resets each trading day if a 'date' column is present;
    otherwise treats the entire frame as one session.
    """
    typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
    cum_tp_vol = (typical_price * df["volume"]).cumsum()
    cum_vol = df["volume"].cumsum()
    vwap = cum_tp_vol / cum_vol.replace(0, np.nan)

    if "date" in df.columns:
        # Reset cumulative sums per trading day
        date_groups = df["date"].ne(df["date"].shift()).cumsum()
        cum_tp_vol = (typical_price * df["volume"]).groupby(date_groups).cumsum()
        cum_vol = df["volume"].groupby(date_groups).cumsum()
        vwap = cum_tp_vol / cum_vol.replace(0, np.nan)

    return vwap.rename("vwap")


def calc_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range.

    Expects columns: high, low, close.
    """
    high = df["high"]
    low = df["low"]
    prev_close = df["close"].shift(1)

    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    atr = true_range.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    return atr.rename("atr")


def calc_rsi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Relative Strength Index.

    Expects column: close.
    Returns values in [0, 100].
    """
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)

    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.rename("rsi")


def calc_macd(
    df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """MACD (Moving Average Convergence Divergence).

    Expects column: close.
    Returns (macd_line, signal_line, histogram).
    """
    close = df["close"]
    ema_fast = close.ewm(span=fast, min_periods=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, min_periods=slow, adjust=False).mean()

    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, min_periods=signal, adjust=False).mean()
    histogram = macd_line - signal_line

    return (
        macd_line.rename("macd"),
        signal_line.rename("macd_signal"),
        histogram.rename("macd_hist"),
    )


def calc_bollinger(
    df: pd.DataFrame, period: int = 20, std_dev: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Bollinger Bands.

    Expects column: close.
    Returns (upper_band, middle_band, lower_band).
    """
    close = df["close"]
    middle = close.rolling(window=period, min_periods=period).mean()
    rolling_std = close.rolling(window=period, min_periods=period).std()

    upper = middle + std_dev * rolling_std
    lower = middle - std_dev * rolling_std

    return (
        upper.rename("bb_upper"),
        middle.rename("bb_middle"),
        lower.rename("bb_lower"),
    )


def calc_volume_ratio(df: pd.DataFrame, period: int = 5) -> pd.Series:
    """Volume ratio compared to recent average.

    Expects column: volume.
    Returns current_volume / average_volume over *period* bars.
    """
    avg_vol = df["volume"].rolling(window=period, min_periods=period).mean()
    ratio = df["volume"] / avg_vol.replace(0, np.nan)
    return ratio.rename("volume_ratio")
