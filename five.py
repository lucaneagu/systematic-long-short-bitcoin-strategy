"""Backtest the five candidate ideas. Run: python five.py

  1. volatility scaling   (hold bitcoin, but smaller when the market is wild)
  2. multi-horizon momentum
  3. funding-rate contrarian
  4. stock-market / dollar filter
  5. on-chain exchange flows

Signals 2-5 are also volatility-scaled, like the original strategy.
Every parameter was fixed before looking at any result; see signals.py.
"""

import pandas as pd

import backtest
import data
import extra_data
import signals
from run import SPLIT
from skill import skill


# Funding history starts in September 2019. Before that, assume the contract's
# standard rate of 0.01% per 8 hours (about 11% a year, paid by longs).
ASSUMED_FUNDING = 0.0001


def build_signals(close: pd.Series) -> pd.DataFrame:
    """One column per signal, on bitcoin's daily calendar."""
    days = close.index
    funding = extra_data.funding()
    market = extra_data.market()
    # Put on-chain data on bitcoin's calendar BEFORE the signal applies its one-day
    # lag. Yesterday's flows are published about two hours after midnight UTC, so
    # early in the day the feed ends a day short; the lag must still reach today.
    onchain = extra_data.onchain().reindex(days)
    # Stock and dollar markets close on weekends: carry Friday's reading forward.
    market_signal = signals.market_filter(market["nasdaq"].dropna(), market["dollar"].dropna())
    return pd.DataFrame(
        {
            "momentum 30/90/180": signals.multi_momentum(close),
            "funding contrarian": signals.funding_contrarian(funding).reindex(days),
            "market filter": market_signal.reindex(days, method="ffill"),
            "exchange flows": signals.exchange_flow(onchain["inflow"], onchain["outflow"]).reindex(days),
        }
    )


def row(record: pd.DataFrame) -> dict:
    m = backtest.metrics(record["return"])
    s = skill(record)
    return {
        "from": record.index[0].date(),
        "total return": f"{m['total return']:.1%}",
        "sharpe": f"{m['sharpe']:.2f}",
        "max drawdown": f"{m['max drawdown']:.1%}",
        "avg position": s["avg position"],
        "funding /yr": f"{-record['funding_cost'].mean() * backtest.DAYS_PER_YEAR:+.1%}",
        "timing /yr": s["timing /yr"],
        "t-stat": s["t-stat"],
    }


def main() -> None:
    close = data.load()["close"]
    scale = backtest.volatility_scale(close)
    sig = build_signals(close)
    always_long = pd.Series(1.0, index=close.index)

    records = {
        "buy and hold": backtest.run(close, always_long),
        "vol-scaled hold": backtest.run(close, always_long, scale),
    }
    # Signals that go short are assumed to trade the perpetual future, which
    # charges funding three times a day. The two "hold" rows own real bitcoin.
    funding = (extra_data.funding() * 3).reindex(close.index)
    funding = funding.fillna(3 * ASSUMED_FUNDING)
    for name in sig:
        records[name] = backtest.run(close, sig[name], scale, funding=funding)
    records["all four combined"] = backtest.run(
        close, sig.mean(axis=1, skipna=False), scale, funding=funding
    )

    common = records["all four combined"].index[0]
    windows = {
        "IN-SAMPLE (each row from its own first day)": lambda r: r[r.index < SPLIT],
        "OUT-OF-SAMPLE": lambda r: r[r.index >= SPLIT],
        f"WHOLE COMMON PERIOD (all rows from {common.date()})": lambda r: r[r.index >= common],
    }
    for title, cut in windows.items():
        table = pd.DataFrame({name: row(cut(r)) for name, r in records.items()}).T
        last = records["buy and hold"].index[-1].date()
        end = min(last, (SPLIT - pd.Timedelta(days=1)).date()) if "IN-SAMPLE" in title else last
        print(f"\n{title}, to {end}")
        print(table.to_string())

    print("\nCorrelation of daily returns (common period):")
    rets = pd.DataFrame({n: records[n]["return"] for n in sig}).loc[common:]
    print(rets.corr().round(2).to_string())


if __name__ == "__main__":
    main()
