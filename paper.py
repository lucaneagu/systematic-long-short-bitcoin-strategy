"""Paper trading: run the combined strategy forward on live prices with pretend money.

    python paper.py            record today's decision (once per day), then report
    python paper.py --report   just show the report

Run it once a day, shortly after midnight UTC, when bitcoin's daily candle
has closed. Each run:

  1. downloads fresh data,
  2. works out the position the strategy wants, using only completed days,
  3. fetches the live bitcoin price and writes one permanent row to
     paper/ledger.csv with the decision, the price and the pretend account value.

Unlike a backtest, rows are never rewritten. If the data is later revised or
the code changes, the ledger still shows what the strategy actually decided
at the time. If you miss a day, the previous position is simply held.
"""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

import backtest
import data
import extra_data
from five import ASSUMED_FUNDING, build_signals

LEDGER = Path(__file__).parent / "paper" / "ledger.csv"
START_EQUITY = 10_000.0  # pretend dollars
FEE = 0.001  # same trading fee as the backtest
SIGNAL_COLUMNS = ["momentum 30/90/180", "funding contrarian", "market filter", "exchange flows"]


def live_price() -> float:
    resp = requests.get(
        "https://api.exchange.coinbase.com/products/BTC-USD/ticker",
        headers={"User-Agent": "btc-backtest"},
        timeout=30,
    )
    resp.raise_for_status()
    return float(resp.json()["price"])


def targets(refresh: bool) -> tuple[pd.DataFrame, pd.Series]:
    """Signals, scale and target position for every day, plus daily funding rates."""
    close = data.load(refresh=refresh)["close"]
    funding = extra_data.funding(refresh=refresh)
    extra_data.market(refresh=refresh)
    extra_data.onchain(refresh=refresh)
    table = build_signals(close)
    table["scale"] = backtest.volatility_scale(close)
    table["position"] = table[SIGNAL_COLUMNS].mean(axis=1, skipna=False) * table["scale"]
    daily_funding = (funding * 3).reindex(close.index)
    return table, daily_funding


def load_ledger() -> pd.DataFrame:
    if not LEDGER.exists():
        return pd.DataFrame()
    return pd.read_csv(LEDGER, parse_dates=["signal_date"])


def record() -> None:
    now = datetime.now(timezone.utc)
    yesterday = pd.Timestamp(now.date() - timedelta(days=1))
    ledger = load_ledger()
    if len(ledger) and ledger["signal_date"].iloc[-1] >= yesterday:
        print(f"Already recorded the decision for {yesterday.date()}; nothing new to do.")
        return

    table, daily_funding = targets(refresh=True)
    if table.index[-1] != yesterday:
        sys.exit(f"Price data ends {table.index[-1].date()}, expected {yesterday.date()}. Nothing recorded.")
    today_row = table.loc[yesterday]
    if today_row.isna().any():
        missing = ", ".join(today_row[today_row.isna()].index)
        sys.exit(f"No value yet for: {missing}. A data feed is behind; try again later. Nothing recorded.")
    # Check each market separately: one can lag while the other is current.
    oldest_market = extra_data.market().apply(pd.Series.last_valid_index).min()
    market_age = (yesterday - oldest_market).days
    if market_age > 4:
        sys.exit(f"Stock or dollar data is {market_age} days old. Nothing recorded.")

    price = live_price()
    position = float(today_row["position"])
    if len(ledger):
        prev = ledger.iloc[-1]
        days_between = daily_funding[(daily_funding.index > prev["signal_date"]) & (daily_funding.index <= yesterday)]
        funding_paid = prev["position"] * days_between.fillna(3 * ASSUMED_FUNDING).sum()
        growth = 1 + prev["position"] * (price / prev["price"] - 1) - funding_paid
        equity = prev["equity"] * growth
        traded = abs(position - prev["position"])
        hold_equity = prev["hold_equity"] * price / prev["price"]
    else:
        equity, traded, hold_equity = START_EQUITY, abs(position), START_EQUITY
    equity *= 1 - traded * FEE

    row = {
        "recorded_utc": now.strftime("%Y-%m-%d %H:%M"),
        "signal_date": yesterday.date(),
        "price": price,
        "position": round(position, 4),
        **{name: round(float(today_row[name]), 4) for name in SIGNAL_COLUMNS},
        "scale": round(float(today_row["scale"]), 4),
        "equity": round(equity, 2),
        "hold_equity": round(hold_equity, 2),
    }
    LEDGER.parent.mkdir(exist_ok=True)
    pd.DataFrame([row]).to_csv(LEDGER, mode="a", header=not LEDGER.exists(), index=False)

    print(f"Recorded decision for {yesterday.date()} at live price ${price:,.2f}")
    for name in SIGNAL_COLUMNS:
        print(f"  {name:20s} {today_row[name]:+.2f}")
    print(f"  {'volatility scale':20s} {today_row['scale']:.2f}")
    side = "long" if position > 0 else "short" if position < 0 else "flat"
    print(f"  => target position {position:+.2f} ({side}, {abs(position):.0%} of the account)")


def report() -> None:
    ledger = load_ledger()
    if ledger.empty:
        print("No paper trades recorded yet.")
        return
    first, last = ledger.iloc[0], ledger.iloc[-1]
    days = (last["signal_date"] - first["signal_date"]).days
    print(f"\nPaper trading since {first['signal_date'].date()}: {len(ledger)} decisions over {days} days")
    print(f"  strategy account   ${last['equity']:>10,.2f}  ({last['equity'] / START_EQUITY - 1:+.2%})")
    print(f"  just holding BTC   ${last['hold_equity']:>10,.2f}  ({last['hold_equity'] / START_EQUITY - 1:+.2%})")
    print(f"  current position   {last['position']:+.2f}")
    try:
        price = live_price()
        mark = last["equity"] * (1 + last["position"] * (price / last["price"] - 1))
        hold = last["hold_equity"] * price / last["price"]
        print(f"  at live price ${price:,.2f}: strategy ${mark:,.2f} ({mark / START_EQUITY - 1:+.2%}), "
              f"holding ${hold:,.2f} ({hold / START_EQUITY - 1:+.2%}) [estimate, excludes funding]")
    except requests.RequestException:
        print("  live price unavailable")

    # Would today's data and code have made the same decisions? Large gaps mean
    # the data was revised after the fact, which a backtest would never reveal.
    table, _ = targets(refresh=False)
    replay = table["position"].reindex(ledger["signal_date"]).to_numpy()
    gap = pd.Series(replay - ledger["position"].to_numpy()).abs()
    print(f"  backtest replay differs from recorded position by {gap.max():.3f} at most")
    if days < 90:
        print("  Too early to judge: a few months of results are needed before this means anything.")


if __name__ == "__main__":
    # The scheduled task runs this with pythonw.exe, which has no console window
    # (so nothing can be closed mid-run) and no stdout. Send output to the log.
    if sys.stdout is None:
        log = open(LEDGER.parent / "log.txt", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log
        print(f"--- run at {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC ---")
    if "--report" not in sys.argv:
        record()
    report()
