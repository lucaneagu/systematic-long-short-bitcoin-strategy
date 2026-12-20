# Bitcoin signal backtester

A learning project: a strategy that goes long or short bitcoin based on a few daily signals, tested on historical prices and then paper traded with pretend money.

## The signals

Each signal gives a score from -1 (bet on the price falling) to +1 (bet on it rising).

| Signal | What it looks at | What it does |
|---|---|---|
| **Momentum** | Whether the price is higher or lower than 30, 90 and 180 days ago | Follows the move: long if the price is up, short if it's down. The three lookbacks are averaged. |
| **Funding contrarian** | The fee traders pay to hold bitcoin perpetual futures, averaged over 7 days and compared with the last 180 | Bets against the crowd: short when the fee is unusually high (too many people long), long when it's unusually low. |
| **Market filter** | The Nasdaq and the US dollar index, each against its 100-day average | Long when stocks are rising and the dollar is falling, short for the opposite, flat when they disagree. |
| **Exchange flows** | Bitcoin moving on and off exchanges over 7 days, compared with the last 180 | Short when unusually many coins arrive (possible selling), long when unusually many leave. |

## From signals to a position

1. The four scores are averaged, so the position is large when they agree and small when they don't.
2. The result is scaled down when bitcoin has been volatile over the last 30 days. It never uses leverage.
3. A decision only earns the next day's return, so the backtest can't see the future. Trading fees and futures funding are charged.

## Tried first

The first version used a 20/100-day moving average **trend** signal, a single 30-day **momentum** signal and an RSI **mean reversion** signal. Trend showed no detectable skill after 2022, and mean reversion lost money in every period tested. They're still in `signals.py` and can be run with `run.py`.

## Running it

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

.venv\Scripts\python.exe five.py             # backtest the four signals
.venv\Scripts\python.exe run.py              # backtest the original three
.venv\Scripts\python.exe skill.py            # timing skill, or just holding bitcoin?
.venv\Scripts\python.exe paper.py            # record today's paper trade
.venv\Scripts\python.exe paper.py --report   # show the paper account
```

Prices come from Coinbase, funding rates from Binance, the Nasdaq and dollar index from Yahoo Finance, and exchange flows from Coin Metrics.

## Caveats

The backtest results aren't strong enough to rule out luck, and paper trading only began in November 2026. This is an experiment, not financial advice.
