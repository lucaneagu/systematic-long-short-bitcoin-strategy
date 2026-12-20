# Systematic long/short bitcoin strategy

A rules-based strategy that bets on bitcoin rising (long) or falling (short) once a day, using four signals. It has been backtested on historical data and has been paper trading with pretend money since 12 November 2026.

**Paper trading so far: +20.9%, while bitcoin fell 35.4%** (12 November to 20 December 2026).

## How the strategy works

Each day, after bitcoin's daily candle closes at midnight UTC:

1. **Score.** Each signal gives a score from -1 (fully short) to +1 (fully long).
2. **Combine.** The four scores are averaged. When the signals agree the position is large, and when they disagree it shrinks towards zero.
3. **Size for risk.** The position is cut when bitcoin's last 30 days have been volatile, aiming for 40% annual volatility at full size. It never uses leverage.
4. **Hold.** The position is held until the next day's decision.

## Where the signals come from

| Signal | Idea | Data | Source |
|---|---|---|---|
| **Momentum** | Moves tend to continue. Long if the price is above where it was 30, 90 and 180 days ago, short if below, averaged across the three. | Daily BTC-USD prices | Coinbase |
| **Funding contrarian** | Crowded trades tend to unwind. Short when the fee for holding long futures positions is unusually high, long when it is unusually low. | BTCUSDT perpetual funding rate | Binance |
| **Market filter** | Bitcoin tends to follow risk appetite. Long when the Nasdaq is above its 100-day average and the dollar is below its own, short for the reverse, flat otherwise. | Nasdaq Composite, US dollar index | Yahoo Finance |
| **Exchange flows** | Coins sent to exchanges may be about to be sold. Short when net inflows are unusually high, long when they are unusually low. | Bitcoin moving in and out of exchange wallets | Coin Metrics |

"Unusually" means compared with the previous 180 days.

## How it performs

### Paper trading

Live prices, pretend $10,000, 12 November to 20 December 2026:

| | Strategy | Holding bitcoin |
|---|---|---|
| Return | +20.9% | -35.4% |
| Worst drop from a peak | -4.4% | -40.3% |

Every decision is saved in [`paper/ledger.csv`](paper/ledger.csv) and never rewritten. Some days are missing because the computer was off or a run failed. On those days the previous position was held.

### Backtest

1 January 2022 to 11 November 2026, the day before paper trading began:

| | Total return | Per year | Sharpe | Worst drop |
|---|---|---|---|---|
| **All four combined** | **76.8%** | **12.4%** | **0.91** | **-11.8%** |
| Holding bitcoin | 60.0% | 10.1% | 0.44 | -67.0% |
| Momentum only | 44.8% | 7.9% | 0.40 | -30.7% |
| Funding contrarian only | -5.3% | -1.1% | 0.05 | -40.5% |
| Market filter only | 120.9% | 17.7% | 0.68 | -31.6% |
| Exchange flows only | 76.9% | 12.4% | 0.71 | -18.1% |

Sharpe is return relative to how bumpy the ride was, so higher is better. The results include a 0.10% trading fee and futures funding. Each decision only earns the following day's return, so the backtest can't use future prices.

### What these results don't show

- **Luck isn't ruled out.** The combined backtest has a t-stat of 1.72, below the usual bar of 2.
- **The paper result is mostly one bet.** The strategy has been short or flat throughout a crash, and two days in early December made about 80% of the profit. It hasn't been tested in a sustained rally.
- **It lagged badly in the last bull market.** From March 2020 to December 2021 it made 63.7%, while bitcoin rose 764.5%.
- **Real trading would probably do worse.** Slippage and exchange risk aren't modelled.

## Running it

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

.venv\Scripts\python.exe five.py             # run the backtest
.venv\Scripts\python.exe paper.py            # record today's paper trade
.venv\Scripts\python.exe paper.py --report   # show the paper account
```

This is a learning project, not financial advice.
