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
