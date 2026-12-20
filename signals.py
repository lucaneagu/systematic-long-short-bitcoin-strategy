"""Trading signals.

Every signal takes the series of daily closing prices and returns a series of
the same length with values between -1 (fully short) and +1 (fully long).
A signal for day t uses only prices up to and including day t's close.
"""

import numpy as np
import pandas as pd


def trend(close: pd.Series, fast: int = 20, slow: int = 100) -> pd.Series:
    """Long when the fast moving average is above the slow one, short when below."""
    diff = close.rolling(fast).mean() - close.rolling(slow).mean()
    return np.sign(diff)


def momentum(close: pd.Series, lookback: int = 30) -> pd.Series:
    """Long when the price is higher than it was `lookback` days ago, short when lower."""
    return np.sign(close.pct_change(lookback))


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index, 0-100. High means recent days were mostly gains."""
    change = close.diff()
    avg_gain = change.clip(lower=0).ewm(alpha=1 / period, min_periods=period).mean()
    avg_loss = (-change.clip(upper=0)).ewm(alpha=1 / period, min_periods=period).mean()
    return 100 - 100 / (1 + avg_gain / avg_loss)


def mean_reversion(close: pd.Series, period: int = 14, low: float = 30, high: float = 70) -> pd.Series:
    """Short when RSI says overbought, long when oversold, flat in between."""
    r = rsi(close, period)
    signal = pd.Series(0.0, index=close.index)
    signal[r > high] = -1.0
    signal[r < low] = 1.0
    signal[r.isna()] = np.nan
    return signal


def multi_momentum(close: pd.Series, lookbacks: tuple[int, ...] = (30, 90, 180)) -> pd.Series:
    """Average of the momentum signal over several lookbacks, so no single one decides."""
    votes = pd.DataFrame({lb: momentum(close, lb) for lb in lookbacks})
    return votes.mean(axis=1, skipna=False)


def _contrarian_zscore(series: pd.Series, window: int) -> pd.Series:
    """Bet against extremes: -1 when `series` is 2+ standard deviations above its
    trailing average, +1 when 2+ below, proportional in between."""
    z = (series - series.rolling(window).mean()) / series.rolling(window).std()
    return -(z / 2).clip(-1, 1)


def funding_contrarian(funding: pd.Series, smooth: int = 7, window: int = 180) -> pd.Series:
    """Short when perpetual-futures funding is unusually high (longs are crowded),
    long when it is unusually low."""
    return _contrarian_zscore(funding.rolling(smooth).mean(), window)


def market_filter(nasdaq: pd.Series, dollar: pd.Series, window: int = 100) -> pd.Series:
    """Long when stocks are in an uptrend and the dollar in a downtrend, short for
    the opposite, flat when they disagree. Inputs are trading-day closes.

    The two markets have different holidays and publish at different times, so
    on a day only one has a close, the other keeps its last known reading."""
    stocks_up = np.sign(nasdaq - nasdaq.rolling(window).mean())
    dollar_up = np.sign(dollar - dollar.rolling(window).mean())
    days = stocks_up.index.union(dollar_up.index)
    return (stocks_up.reindex(days).ffill() - dollar_up.reindex(days).ffill()) / 2


def exchange_flow(inflow: pd.Series, outflow: pd.Series, smooth: int = 7, window: int = 180) -> pd.Series:
    """Short when unusually many coins are moving onto exchanges (possible selling),
    long when unusually many are leaving. Lagged a day for publication delay."""
    net = (inflow - outflow).rolling(smooth).sum()
    return _contrarian_zscore(net, window).shift(1)


# The signals the strategy combines. Add or remove entries here to experiment.
SIGNALS = {
    "trend": trend,
    "momentum": momentum,
    "mean_reversion": mean_reversion,
}
