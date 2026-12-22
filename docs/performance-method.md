# How Horizon measures paper results

All trades are simulated in an Alpaca paper account. No real money is used.
Amounts are in US dollars.

## Fills and costs

Horizon stores the quantity and average price the broker reports for each order
(`executions`, source `broker_cumulative_fill_delta`). It never adjusts them.

| Cost | Where it is counted |
| --- | --- |
| Bid-ask spread | In the fill price. Alpaca fills paper buys at the ask and sells at the bid. |
| Slippage from delay, market impact and queue position | Not simulated by the broker, so not included. |
| Regulatory fees | Not simulated by the broker, so not included. |
| Fee per order | Only if `MODELED_FEE_PER_ORDER` is set. It is an assumption, stored with the order when it is created and marked `modeled`. |
| Dividends | Not simulated by the broker, so not included. |

Gross profit is the difference between fill prices. Net profit is gross profit
minus the fee of each order that filled. An order without a fee is unknown, not
free: the trade is marked "fees not recorded" and its net profit is overstated.

`orders.reference_price` is the last trade price seen when the order was decided.
The gap between it and the fill price shows the spread and slippage already
inside the fill. It is never subtracted again.

Source: [Alpaca paper trading](https://docs.alpaca.markets/us/docs/paper-trading)
(checked December 2026).

## Account value

At each account snapshot the worker prices every holding with its latest trade
and stores cash, holdings and how many prices were stale or missing.

- Equity is cash plus holdings, minus the assumed fees so far.
- A price is stale when it is over 15 minutes old during a session, or over four
  days old outside one. The broker's undated price is used, and counted as
  stale, only when no trade can be read.
- If a holding has no price at all, that day has no equity value. It is not
  filled in.
- Deposits, withdrawals and cash journals come from the broker's activity list.
  They change equity but not the trading result. Money moved during a day counts
  as arriving after that day's trading.
- Snapshots from before this check existed use the broker's own total.

## Trade results

Only closed trades count. A trade is closed when its whole quantity has been sold.
Results so far from partly sold positions are shown separately.

| Figure | Definition |
| --- | --- |
| Net P&L | Sum of net profit over closed trades |
| Win rate | Closed trades with net profit above zero, divided by all closed trades |
| Profit factor | Sum of winning trades divided by the sum of losing trades |
| Maximum drawdown | Largest fall from an earlier peak, as a share of that peak |

A breakeven trade counts as a trade, but as neither a win nor a loss. A figure with
no trades behind it, or a profit factor with no losing trades, has no value.

## Signal outcomes

Signal results are separate from trade results. They cover every eligible signal,
including the ones the trader skipped.

- **Eligible:** a signal from live Alpaca news, scored under a recorded strategy
  version. Seed, sample and recovered news is left out, and so are signals from
  before versions were recorded.
- **Reference price:** the opening price of the first session that opens after the
  signal was created. A signal created during a session uses the next one, so
  the move earlier that day is never counted.
- **Outcome:** the closing price of the fifth session, counting the reference
  session as the first. Sessions follow the exchange calendar as shown by SPY.
- **Return:** outcome divided by reference, minus one. Prices are IEX daily bars
  adjusted for splits, without dividends, fees or spread.
- **Pending:** the fifth session has not finished.
- **Missing price:** the ticker has no usable IEX price for either session after
  three daily checks.

Pending signals and missing prices are counted but never treated as losses. The
first prediction is measured; later rescoring does not start a new one.

## Comparison with the market

The benchmark is SPY, a fund that follows the S&P 500. Prices are IEX daily closes
in US dollars.

- **Return basis:** price only. Closes are adjusted for splits but leave out
  dividends, which the paper account does not receive either. A total-return
  figure for SPY would be higher.
- **Dates:** the account's last value of each New York day is compared with that
  day's close. The account may be recorded some time after the close.
- **Matching:** only dates with both values are compared. Weekends and missing
  days are left out, never filled in. Both series start at 100 on the first
  shared date.
- **Coverage:** the page shows how many weekdays matched. A weekday without a
  price is either a market holiday or a gap.
- Deposits and withdrawals do not affect the account's line.

## Earlier signals of the same kind

A signal page compares a signal with measured signals that have the same strategy
version, news category, direction and number of sessions. Only signals whose last
session had closed when the selected signal became available are counted, so the
selected signal and later results are never included.

- It shows the count, the median return and the lowest and highest return.
- Below 30 signals it adds a small-sample warning. 30 is a rule of thumb, not a test
  of significance.
- No comparison is made when the category or direction is missing, or when the
  category is `other`, which groups unrelated news.
- Signals recorded before this feature use the category their news had at the upgrade.
