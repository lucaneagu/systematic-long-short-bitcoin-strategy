"""Run the backtest: python run.py"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import backtest
import data
from signals import SIGNALS

OUT = Path(__file__).parent / "results"

# Days before this date are "in-sample": use them to choose and tune signals.
# Days from this date on are "out-of-sample": only look at them to judge a
# strategy you have already settled on. Every time you change something
# because of the out-of-sample numbers, they become a little less trustworthy.
SPLIT = pd.Timestamp("2022-01-01")

# Also report the most recent stretch on its own. It is part of the
# out-of-sample period, and short enough that luck dominates the numbers.
RECENT_MONTHS = 6


def report(title: str, runs: dict[str, pd.Series]) -> None:
    """Print a metrics table for a set of daily-return series."""
    table = pd.DataFrame({name: backtest.metrics(r) for name, r in runs.items()}).T
    for col in ["total return", "annual return", "annual vol", "max drawdown"]:
        table[col] = table[col].map("{:.1%}".format)
    table["sharpe"] = table["sharpe"].map("{:.2f}".format)
    first = next(iter(runs.values()))
    print(f"\n{title}: {first.index[0].date()} to {first.index[-1].date()} ({len(first)} days)")
    print(table.to_string())


def main() -> None:
    close = data.load()["close"]
    signals = pd.DataFrame({name: fn(close) for name, fn in SIGNALS.items()})
    combined = signals.mean(axis=1, skipna=False)  # wait until every signal has a value
    scale = backtest.volatility_scale(close)

    strategy = backtest.run(close, combined, scale)
    start = strategy.index[0]  # compare everything over the same dates

    runs = {"strategy": strategy["return"]}
    for name in SIGNALS:
        runs[f"{name} only"] = backtest.run(close, signals[name], scale)["return"].loc[start:]
    runs["buy and hold"] = close.pct_change().loc[start:]

    print(f"Average position {strategy['position'].mean():+.2f}, "
          f"fees paid {strategy['cost'].sum():.1%} of capital")
    report("IN-SAMPLE", {name: r[r.index < SPLIT] for name, r in runs.items()})
    report("OUT-OF-SAMPLE", {name: r[r.index >= SPLIT] for name, r in runs.items()})
    recent = strategy.index[-1] - pd.DateOffset(months=RECENT_MONTHS)
    report(f"LAST {RECENT_MONTHS} MONTHS", {name: r[r.index > recent] for name, r in runs.items()})

    OUT.mkdir(exist_ok=True)
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(11, 7), sharex=True, height_ratios=[3, 1])
    for name in ["strategy", "buy and hold"]:
        top.plot((1 + runs[name]).cumprod(), label=name)
    top.set_yscale("log")
    top.set_ylabel("Growth of 1 (log scale)")
    top.grid(alpha=0.3)
    bottom.fill_between(strategy.index, strategy["position"], step="post", alpha=0.6)
    bottom.set_ylabel("Position")
    bottom.set_ylim(-1.05, 1.05)
    bottom.grid(alpha=0.3)
    for ax in (top, bottom):
        ax.axvline(SPLIT, color="black", linestyle="--", linewidth=1)
        ax.axvspan(SPLIT, strategy.index[-1], color="grey", alpha=0.12)
    top.plot([], [], color="black", linestyle="--", label="out-of-sample starts")
    top.legend()
    fig.tight_layout()
    fig.savefig(OUT / "equity.png", dpi=130)
    strategy.to_csv(OUT / "strategy_daily.csv")
    print(f"\nSaved chart and daily record to {OUT}")


if __name__ == "__main__":
    main()
