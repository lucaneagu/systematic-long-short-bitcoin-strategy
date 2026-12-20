"""Download daily BTC-USD candles from Coinbase's public API and cache them to CSV."""

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles"
CACHE = Path(__file__).parent / "data" / "btc_daily.csv"
START = datetime(2015, 8, 1, tzinfo=timezone.utc)
MAX_CANDLES = 300  # Coinbase returns at most 300 candles per request
DAY = timedelta(days=1)


RETRIES = 4  # the API occasionally leaves a day out of a response


def _fetch_chunk(chunk_start: datetime, chunk_end: datetime) -> list:
    """One request's worth of candles, retried until no day in the range is missing."""
    expected = (chunk_end - chunk_start) // DAY + 1
    for attempt in range(RETRIES):
        resp = requests.get(
            URL,
            params={
                "granularity": 86400,
                "start": chunk_start.isoformat(),
                "end": chunk_end.isoformat(),
            },
            headers={"User-Agent": "btc-backtest"},
            timeout=30,
        )
        resp.raise_for_status()
        rows = resp.json()
        if len({r[0] for r in rows}) >= expected:
            return rows
        time.sleep(2 * (attempt + 1))
    return rows  # still short: download() reports exactly which days are missing


def download() -> pd.DataFrame:
    """Fetch every daily candle from START up to yesterday (the last complete day).

    Raises if any day is missing, since a gap would silently shift every
    rolling window (moving averages, momentum lookbacks, volatility).
    """
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = []
    chunk_start = START
    while chunk_start < today:
        chunk_end = min(chunk_start + (MAX_CANDLES - 1) * DAY, today - DAY)
        rows.extend(_fetch_chunk(chunk_start, chunk_end))
        chunk_start = chunk_end + DAY
        time.sleep(0.25)  # stay well under the public rate limit

    df = pd.DataFrame(rows, columns=["time", "low", "high", "open", "close", "volume"])
    df["date"] = pd.to_datetime(df["time"], unit="s")
    df = df.drop(columns="time").drop_duplicates("date").sort_values("date").set_index("date")
    expected = pd.date_range(START.date(), (today - DAY).date(), freq="D")
    missing = expected.difference(df.index)
    if len(missing):
        days = ", ".join(str(d.date()) for d in missing[:10])
        raise RuntimeError(f"Price download is missing {len(missing)} day(s): {days}")
    return df[["open", "high", "low", "close", "volume"]]


def load(refresh: bool = False) -> pd.DataFrame:
    """Return daily candles, downloading them only if there is no cached copy."""
    if CACHE.exists() and not refresh:
        return pd.read_csv(CACHE, index_col="date", parse_dates=True)
    df = download()
    if CACHE.exists():
        report_revisions(pd.read_csv(CACHE, index_col="date", parse_dates=True), df)
    CACHE.parent.mkdir(exist_ok=True)
    df.to_csv(CACHE)
    return df


def report_revisions(old: pd.DataFrame, new: pd.DataFrame) -> None:
    """Print any past candle whose values changed since the previous download.

    Past prices should never change. If they do, every rolling window that
    covers them changes too, so a recorded paper decision can stop matching
    what a backtest of the same day would say.
    """
    common = old.index.intersection(new.index)
    a, b = old.loc[common], new.loc[common, old.columns]
    changed = ((a - b).abs() > 1e-6).any(axis=1)
    if not changed.any():
        return
    print(f"WARNING: price history revised on {int(changed.sum())} past day(s):")
    for day in changed[changed].index[:20]:
        print(f"  {day.date()}  close {a.at[day, 'close']:,.2f} -> {b.at[day, 'close']:,.2f}"
              f"  volume {a.at[day, 'volume']:,.1f} -> {b.at[day, 'volume']:,.1f}")


if __name__ == "__main__":
    prices = load(refresh=True)
    print(f"{len(prices)} days, {prices.index[0].date()} to {prices.index[-1].date()}")
    print(prices.tail())
