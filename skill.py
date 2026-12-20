"""Does a signal have timing skill, or is it just holding bitcoin? Run: python skill.py

For each signal we compare two things over the same days:
  - the signal's actual returns (position changes day to day, fees paid)
  - a "no timing" benchmark that holds the signal's AVERAGE position every day

The benchmark has the same average exposure to bitcoin but never times
anything. Whatever the signal earns beyond it is what the timing added.

The t-stat says how confident we can be that the timing gain is not luck:
roughly, above 2 is convincing, below 1 is indistinguishable from noise.
"""

import numpy as np
import pandas as pd

import backtest
import data
from run import SPLIT
from signals import SIGNALS


def skill(record: pd.DataFrame) -> dict:
    """Split a backtest record's performance into exposure and timing."""
    avg_position = record["position"].mean()
    benchmark = avg_position * record["market_return"]
    timing = record["return"] - benchmark
    year = backtest.DAYS_PER_YEAR
    return {
        "avg position": f"{avg_position:+.2f}",
        "signal /yr": f"{record['return'].mean() * year:.1%}",
        "no-timing /yr": f"{benchmark.mean() * year:.1%}",
        "timing /yr": f"{timing.mean() * year:+.1%}",
        "t-stat": f"{timing.mean() / timing.std() * np.sqrt(len(timing)):+.2f}" if timing.std() > 0 else "n/a",
        "signal sharpe": f"{backtest.metrics(record['return'])['sharpe']:.2f}",
        "no-timing sharpe": f"{backtest.metrics(benchmark)['sharpe']:.2f}",
    }


def main() -> None:
    close = data.load()["close"]
    scale = backtest.volatility_scale(close)
    signals = pd.DataFrame({name: fn(close) for name, fn in SIGNALS.items()})
    start = signals.dropna().index[0]

    records = {name: backtest.run(close, signals[name], scale).loc[start:] for name in SIGNALS}
    windows = {
        "IN-SAMPLE": lambda r: r[r.index < SPLIT],
        "OUT-OF-SAMPLE": lambda r: r[r.index >= SPLIT],
        "WHOLE PERIOD": lambda r: r,
    }
    for title, cut in windows.items():
        table = pd.DataFrame({name: skill(cut(r)) for name, r in records.items()}).T
        first = cut(next(iter(records.values())))
        print(f"\n{title}: {first.index[0].date()} to {first.index[-1].date()}")
        print(table.to_string())
    print("\n'/yr' figures are average daily returns times 365 (not compounded).")


if __name__ == "__main__":
    main()
