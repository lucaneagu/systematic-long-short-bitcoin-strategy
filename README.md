# Systematic long/short bitcoin strategy

Four signals vote once a day on whether bitcoin goes up or down, and the bot bets on the result. My first go at quant trading.

**Up 20.9% paper trading while bitcoin dropped 35.4%** (12 Nov to 20 Dec 2026).

## How it works

Every day after midnight UTC:

1. Each signal gives a score from -1 (short) to +1 (long).
2. The scores get averaged. If they agree it bets big, if they don't it mostly sits out.
3. If bitcoin's been going crazy lately, it bets smaller. No leverage.
4. It holds that until tomorrow, then does it again.

## The signals

| Signal | What it's thinking | Data from |
|---|---|---|
| **Momentum** | Is the price above or below where it was 30, 90 and 180 days ago? Go with it. | Coinbase |
| **Funding contrarian** | Is everyone piling into the same futures bet? Do the opposite. | Binance |
| **Market filter** | Nasdaq up and dollar down is good for bitcoin. The reverse is bad. | Yahoo Finance |
| **Exchange flows** | Loads of coins moving onto exchanges? Someone's probably about to sell. | Coin Metrics |

## How it's doing

**Paper trading** (live prices, fake $10k, 12 Nov to 20 Dec 2026)

| | Bot | Just holding |
|---|---|---|
| Return | +20.9% | -35.4% |
| Worst drop | -4.4% | -40.3% |

Every trade is in [`paper/ledger.csv`](paper/ledger.csv). A few days are missing because my computer was off, so it just kept its last position.

**Backtest** (Jan 2022 to 11 Nov 2026, fees and funding included)

| | Return | Sharpe | Worst drop |
|---|---|---|---|
| **All four together** | **76.8%** | **0.91** | **-11.8%** |
| Just holding | 60.0% | 0.44 | -67.0% |
| Momentum | 44.8% | 0.40 | -30.7% |
| Funding contrarian | -5.3% | 0.05 | -40.5% |
| Market filter | 120.9% | 0.68 | -31.6% |
| Exchange flows | 76.9% | 0.71 | -18.1% |

The market filter made more by itself, but all four together is a much smoother ride.

## The catch

- Could still be luck. The backtest t-stat is 1.72 and you'd want 2.
- About 80% of the paper profit came from two days in December when bitcoin fell off a cliff.
- It hasn't seen a proper rally yet. In the 2020-21 bull run it made 63.7% while bitcoin did 764.5%, so yeah.

## Run it

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

.venv\Scripts\python.exe five.py             # backtest
.venv\Scripts\python.exe paper.py            # log today's paper trade
.venv\Scripts\python.exe paper.py --report   # see how it's doing
```
