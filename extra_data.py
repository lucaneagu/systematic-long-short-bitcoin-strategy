"""Download the non-price data the extra signals need, cached to CSV in data/.

Run `python extra_data.py` to refresh everything.

Each loader returns a daily series or frame indexed by UTC date. A value
dated day t is known by the time bitcoin's day-t candle closes (midnight UTC),
except on-chain flows, which are published a couple of hours after; the
on-chain signal lags them by a day to allow for that.
"""

import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

DATA = Path(__file__).parent / "data"
HEADERS = {"User-Agent": "btc-backtest"}


def _get(url: str, params: dict | None = None) -> requests.Response:
    resp = requests.get(url, params=params, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp


def _cached(name: str, download, refresh: bool) -> pd.DataFrame:
    path = DATA / name
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)
    df = download()
    df.index.name = "date"
    DATA.mkdir(exist_ok=True)
    df.to_csv(path)
    return df


def _download_funding() -> pd.DataFrame:
    """Binance BTCUSDT perpetual funding rate (paid every 8 hours), averaged per day."""
    rows, start = [], 1_500_000_000_000  # mid-2017, before the contract existed
    while True:
        batch = _get(
            "https://fapi.binance.com/fapi/v1/fundingRate",
            {"symbol": "BTCUSDT", "limit": 1000, "startTime": start},
        ).json()
        if not batch:
            break
        rows.extend(batch)
        start = batch[-1]["fundingTime"] + 1
        if len(batch) < 1000:
            break
        time.sleep(0.25)
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["fundingTime"], unit="ms").dt.normalize()
    df["funding"] = df["fundingRate"].astype(float)
    daily = df.groupby("date")["funding"].agg(["mean", "count"])
    daily = daily[daily["count"] == 3]  # drop the unfinished current day
    return daily[["mean"]].rename(columns={"mean": "funding"})


def _download_yahoo(symbol: str) -> pd.Series:
    result = _get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        {
            "period1": int(datetime(2014, 1, 1, tzinfo=timezone.utc).timestamp()),
            "period2": int(datetime.now(timezone.utc).timestamp()),
            "interval": "1d",
        },
    ).json()["chart"]["result"][0]
    dates = pd.to_datetime(result["timestamp"], unit="s").normalize()
    return pd.Series(result["indicators"]["quote"][0]["close"], index=dates).dropna()


def _download_market() -> pd.DataFrame:
    """Daily closes of the Nasdaq Composite and the US dollar index (trading days only)."""
    today = pd.Timestamp(datetime.now(timezone.utc).date())
    df = pd.DataFrame(
        {"nasdaq": _download_yahoo("%5EIXIC"), "dollar": _download_yahoo("DX-Y.NYB")}
    )
    df = df[~df.index.duplicated(keep="last")]
    return df[df.index < today]  # drop today's unfinished bar


def _download_onchain() -> pd.DataFrame:
    """Coin Metrics: bitcoin flowing into and out of known exchange wallets each day."""
    rows = []
    url = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
    params = {
        "assets": "btc",
        "metrics": "FlowInExNtv,FlowOutExNtv",
        "frequency": "1d",
        "start_time": "2014-01-01",
        "page_size": 10000,
        "paging_from": "start",
    }
    while url:
        page = _get(url, params).json()
        rows.extend(page["data"])
        url, params = page.get("next_page_url"), None
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df["time"]).dt.tz_localize(None).dt.normalize()
    out = pd.DataFrame(
        {"inflow": df["FlowInExNtv"].astype(float), "outflow": df["FlowOutExNtv"].astype(float)}
    )
    return out.dropna()


def funding(refresh: bool = False) -> pd.Series:
    return _cached("funding_daily.csv", _download_funding, refresh)["funding"]


def market(refresh: bool = False) -> pd.DataFrame:
    return _cached("market_daily.csv", _download_market, refresh)


def onchain(refresh: bool = False) -> pd.DataFrame:
    return _cached("onchain_daily.csv", _download_onchain, refresh)


if __name__ == "__main__":
    for name, loader in [("funding", funding), ("market", market), ("onchain", onchain)]:
        df = loader(refresh=True)
        print(f"{name}: {len(df)} rows, {df.index[0].date()} to {df.index[-1].date()}")
        print(df.tail(3).to_string(), "\n")
