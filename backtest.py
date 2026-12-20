"""Turn signals into positions, simulate them on history, and measure the result."""

import numpy as np
import pandas as pd

DAYS_PER_YEAR = 365  # bitcoin trades every day


def volatility_scale(close: pd.Series, target_vol: float = 0.40, window: int = 30) -> pd.Series:
    """Fraction of full size to hold: smaller when recent volatility is above target.

    Capped at 1, so the strategy never uses leverage.
    """
    realized = close.pct_change().rolling(window).std() * np.sqrt(DAYS_PER_YEAR)
    return (target_vol / realized).clip(upper=1.0)


def run(
    close: pd.Series,
    signal: pd.Series,
    scale: pd.Series | None = None,
    fee: float = 0.001,
    funding: pd.Series | None = None,
) -> pd.DataFrame:
    """Simulate holding `signal` (optionally scaled) and return a day-by-day record.

    The position decided at day t's close earns day t+1's return, so the
    strategy never trades on information it would not have had yet.
    `fee` is the cost per unit of position traded (0.001 = 0.10%).
    `funding` is the perpetual-futures funding rate per day. When it is
    positive, longs pay it and shorts receive it; negative, the reverse.
    Leave it out to model holding actual bitcoin, which pays no funding.
    """
    target = signal if scale is None else signal * scale
    position = target.shift(1)  # yesterday's decision is today's holding
    market_return = close.pct_change()
    cost = position.diff().abs() * fee
    funding_cost = position * funding if funding is not None else position * 0.0
    strategy_return = position * market_return - cost - funding_cost

    out = pd.DataFrame(
        {
            "position": position,
            "market_return": market_return,
            "cost": cost,
            "funding_cost": funding_cost,
            "return": strategy_return,
        }
    ).dropna()
    out["equity"] = (1 + out["return"]).cumprod()
    return out


def metrics(returns: pd.Series) -> dict:
    """Summary statistics for a series of daily returns."""
    equity = (1 + returns).cumprod()
    years = len(returns) / DAYS_PER_YEAR
    annual_return = equity.iloc[-1] ** (1 / years) - 1
    annual_vol = returns.std() * np.sqrt(DAYS_PER_YEAR)
    sharpe = returns.mean() / returns.std() * np.sqrt(DAYS_PER_YEAR)
    drawdown = equity / equity.cummax() - 1
    return {
        "total return": equity.iloc[-1] - 1,
        "annual return": annual_return,
        "annual vol": annual_vol,
        "sharpe": sharpe,
        "max drawdown": drawdown.min(),
    }
