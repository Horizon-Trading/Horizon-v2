# Display rights inventory

Every field Horizon stores or serves, where it comes from, and whether we may show
it. **No written permission from any provider is on file**, so every provider value,
and every value calculated from one, is pending owner review. Only the synthetic
sample (`supabase/fixtures/sample.sql`) is cleared for the public.

`apps/api/src/exposure.py` enforces this list: every feed, signal and portfolio response
is cut to the fields permitted for its audience and channel. This records what the code
does. It is not legal advice.

## Status words

| Status | Meaning |
| --- | --- |
| Pending | Provider data, or derived from it. Permission not confirmed. |
| Own | Created by Horizon with no provider content. No provider permission needed. |
| Never | Must not leave the server for this use, whatever the permission. |
| Unused | Not sent there today. Treat as Pending if that changes, unless it is Own. |

The uses are:

- **Dashboard**: the screens behind sign-in. The shared login is published in
  `README.md`, so this audience is effectively the public. Account data is the exception:
  only its owner sees it.
- **Public**: pages that need no login.
- **Alerts**: email messages. Delivery is a sandbox that writes files; no mail is sent. A
  message holds the watchlist name, a link to the signal behind sign-in, and a link to
  stop. Fields marked Pending below are left out.
- **Exports**: file downloads or a customer API. None exist.
- **Logs**: worker and API output, kept as long as the host keeps it.
- **Cache**: API memory. Fresh for up to 10 seconds by default, and reused for up
  to 10 minutes if the database fails. Lost on restart.

## Sources

| Source | Used for | Delay as displayed | Kept | Permission evidence |
| --- | --- | --- | --- | --- |
| Alpaca news WebSocket, and its history API after a gap | Articles and tickers | Seconds; no delay is added | Indefinitely, including the raw payload | None on file |
| Alpaca market data, IEX feed | Latest trade, session volume, daily bars, SPY bars | Seconds for price; prior sessions for bars | Indefinitely | None on file |
| Alpaca paper account API | Balances, positions, orders, fills, performance | Up to 5 minutes when open, 1 hour when closed | Indefinitely | None on file |
| Horizon calculation | Categories, features, scores, simulations | Seconds after the snapshot | Indefinitely | Derived; follows its inputs |
| Horizon records | IDs, retry state, worker status | Immediate | Indefinitely | Own work |

Browsers poll once a minute. Responses are sent with `no-store`, so data stays only
in the open page.

## News

Tables `news_articles`, `news_events` and `news_article_revisions` (text a provider
revision replaced; stored, never served). `article_id`, `created_at` and `received_at`
are Horizon's; the rest come from the provider unless noted.

| Field | Dashboard | Public | Alerts | Exports | Logs | Cache |
| --- | --- | --- | --- | --- | --- | --- |
| `provider` | Own | Own | Own | Own | Unused | Own |
| `provider_event_id`, `provider_article_id` | Pending | Never | Never | Unused | Pending | Pending |
| `ticker`, `symbols` | Pending | Pending | Pending | Unused | Pending | Pending |
| `title` | Pending | Pending | Pending | Unused | Unused | Pending |
| `url` | Pending | Pending | Pending | Unused | Unused | Pending |
| `source` | Pending | Pending | Pending | Unused | Unused | Pending |
| `author` | Pending | Pending | Unused | Unused | Unused | Pending |
| `summary` (provider text, or cut from its content) | Pending | Pending | Pending | Unused | Unused | Pending |
| `event_type` (keyword rule on the title) | Pending | Pending | Pending | Unused | Unused | Pending |
| `published_at`, `provider_updated_at` | Pending | Pending | Pending | Unused | Unused | Pending |
| `ingestion_latency_seconds` (receipt minus publication) | Pending | Pending | Unused | Unused | Unused | Unused |
| `timing`: stage times and delays since publication | Pending | Pending | Unused | Unused | Unused | Unused |
| `raw_data` (whole provider payload) | Never | Never | Never | Never | Never | Never |
| `id`, `article_id`, `created_at`, `received_at`, `updated_at` | Own | Own | Own | Own | Own | Own |
| `recovered` (arrived through backfill) | Own | Own | Own | Own | Unused | Own |
| `snapshot_attempts`, `snapshot_error` | Own | Never | Never | Unused | Own | Own |

## Market snapshots

Table `market_snapshots`.

| Field | Dashboard | Public | Alerts | Exports | Logs | Cache |
| --- | --- | --- | --- | --- | --- | --- |
| `price`, `price_observed_at` | Pending | Pending | Pending | Unused | Unused | Pending |
| `volume` | Pending | Pending | Unused | Unused | Unused | Pending |
| `price_change`, `market_adjusted_return` | Pending | Pending | Unused | Unused | Unused | Unused |
| `relative_volume` | Pending | Pending | Unused | Unused | Unused | Pending |
| `volatility` | Pending | Pending | Unused | Unused | Unused | Unused |
| `feature_data`: stock and SPY daily bars, daily returns, status | Pending | Pending | Unused | Unused | Unused | Unused |
| `market_cap`, `float_shares` (always empty; no source) | Pending | Never | Unused | Unused | Unused | Unused |
| `news_event_id`, `captured_at`, `available_at` | Own | Own | Own | Own | Unused | Own |

## Signals

Tables `signals`, `signal_history` and `signal_predictions`. Calculated by Horizon from news and prices.

| Field | Dashboard | Public | Alerts | Exports | Logs | Cache |
| --- | --- | --- | --- | --- | --- | --- |
| `score`, `confidence` | Pending | Pending | Pending | Unused | Unused | Pending |
| `expected_return`, `probability_profit` | Pending | Pending | Pending | Unused | Unused | Pending |
| `outcome`: `return_fraction`, `reference_price`, `outcome_price`, `session_prices` (IEX bars) | Pending | Never | Unused | Unused | Unused | Pending |
| `comparable`: `median`, `lowest`, `highest` (derived from IEX bars) | Pending | Never | Unused | Unused | Unused | Unused |
| `comparable`: the group and `signals` | Own | Never | Unused | Unused | Unused | Unused |
| `trade_state`, `outcome`: `status`, `horizon_sessions`, `reference_date`, `outcome_date` | Own | Never | Unused | Unused | Unused | Own |
| `analysis`: direction, category, simulation output | Pending | Pending | Pending | Unused | Unused | Unused |
| `inputs`: headline, prices and returns the prediction used; `direction` | Pending | Pending | Unused | Unused | Unused | Unused |
| `strategy_version`, `decided_at`, `horizon_days`, `assumptions` | Own | Unused | Unused | Own | Unused | Unused |
| `model_version`, `market_snapshot_id`, `signal_id`, `recorded_at` | Own | Own | Own | Own | Unused | Own |

## Paper account and trades

Tables `orders`, `order_events`, `executions`, `trade_skips`, `positions`, `portfolio_snapshots`,
`portfolio_history`, `account_cash_flows` and `portfolio_trade_totals`. This is private account data, so
real values are never public even if the provider allows display.

| Field | Dashboard | Public | Alerts | Exports | Logs | Cache |
| --- | --- | --- | --- | --- | --- | --- |
| `equity`, `cash`, `buying_power` | Pending | Never | Never | Unused | Unused | Pending |
| `holdings`, `account_check` | Pending | Never | Never | Unused | Unused | Pending |
| `stale_marks`, `missing_marks` | Own | Never | Never | Unused | Unused | Own |
| `broker_positions` | Pending | Never | Never | Unused | Unused | Pending |
| `performance`: `total_return`, `max_drawdown`, `equity_curve`, `period` | Pending | Never | Never | Unused | Unused | Pending |
| `observed_at`, `profit_loss`, `profit_loss_pct`, `base_value` | Pending | Never | Never | Unused | Unused | Unused |
| `filled_quantity`, `filled_avg_price`, `avg_entry_price`, `status` | Pending | Never | Never | Unused | Unused | Pending |
| `broker_order_id`, `client_order_id`, `broker_updated_at` | Pending | Never | Never | Never | Unused | Pending |
| `fee`, `fee_source`, `fees`, `fees_known` (our assumptions) | Own | Never | Never | Unused | Unused | Own |
| `reference_price`, `net_pnl` | Pending | Never | Never | Unused | Unused | Pending |
| `realized_pnl`, `open_realized_pnl`, `trades`: `win_rate`, `closed_trades`, `profit_factor`, `gross_pnl` | Pending | Never | Never | Unused | Unused | Pending |
| `price`, `source`, `occurred_at` (fills and order states) | Pending | Never | Never | Unused | Unused | Unused |
| `skip`: `reason`, `decided_at`; `state` | Own | Never | Never | Unused | Unused | Unused |
| `side`, `purpose`, `quantity`, `limit_price`, `reason` | Pending | Never | Never | Unused | Unused | Pending |
| `entry_order_id`, `opened_at`, `closed_at`, `exposure_closed`, `trading_enabled` | Own | Never | Never | Unused | Own | Own |
| `error`, `submission_attempts`, `history_error` | Own | Never | Never | Never | Own | Own |

## Performance

`GET /performance`, `/performance/trades` and `/performance/signals`, from the paper account,
`signal_outcomes` and `benchmark_prices`. Trade fields follow the table above.
`GET /sample/performance` is public and holds invented figures only.

| Field | Dashboard | Public | Alerts | Exports | Logs | Cache |
| --- | --- | --- | --- | --- | --- | --- |
| `account`: `index`, `drawdown`, `trading_pnl`, `net_flow`, `net_pnl` totals | Pending | Never | Never | Unused | Unused | Pending |
| `benchmark`: SPY closes rebased to 100, `benchmark_return` | Pending | Never | Unused | Unused | Unused | Pending |
| `reference_price`, `outcome_price`, `return_fraction` and averages (derived from IEX bars) | Pending | Never | Unused | Unused | Unused | Pending |
| `status`, `traded`, `available_at`, `reference_date`, `outcome_date`, `versions`, counts and coverage | Own | Never | Unused | Unused | Unused | Own |

## Accounts

Tables `user_sessions`, `watchlists`, `watchlist_tickers` and `alert_preferences`. Typed by the user or created by Horizon, and sent only to that
user. The session token is stored as a hash and never sent to a page.

| Field | Dashboard | Public | Alerts | Exports | Logs | Cache |
| --- | --- | --- | --- | --- | --- | --- |
| `email`, `user_id`, `signed_in`, `has_account` | Own | Never | Never | Never | Never | Own |
| `enabled`, `paused`, `watchlist_id`, `min_score`, `direction`, `quiet_start`, `quiet_end`, `time_zone` (alert preferences) | Own | Never | Unused | Unused | Never | Unused |
| `did_next`, `would_miss`, `may_contact` (feedback, typed by the user) | Own | Never | Never | Unused | Never | Unused |
| `allowed` (usage consent) | Own | Never | Never | Unused | Never | Unused |
| `name`, `ticker` in a watchlist (chosen by the user) | Own | Never | Own | Unused | Never | Unused |

Beta requests (`beta_requests`) are typed by visitors and never sent to a page: `email`,
`workflow`, `contact_preference`. The page shows only whether the beta is `open` and the
support `contact`.

Usage events (`usage_events`) hold a kind, a day and an account, only with consent, and
are never sent to a page.

## Operations

`GET /status`, `GET /feed-status`, `GET /ready` and `GET /health`.

| Field | Dashboard | Public | Alerts | Exports | Logs | Cache |
| --- | --- | --- | --- | --- | --- | --- |
| `feed`: `state`, `checked_at`, `last_ingested_at` | Own | Own | Never | Own | Own | Own |
| `heartbeat_at`, `open_gaps`, `recent_errors`, `errors_since` | Own | Never | Never | Never | Own | Own |
| `component`, `status`, `updated_at`, `error` | Own | Never | Never | Never | Own | Own |
| `feed_gaps`: `started_at`, `ended_at`, `articles_checked`, `attempts`, `resolved_at` | Own | Never | Never | Never | Own | Own |
| `recovery_backlog` | Own | Never | Never | Never | Own | Own |

Logs hold tickers, provider event IDs, Horizon IDs, counts and error type names. They
never hold article text, prices, balances, response bodies or credentials.

## Questions for the owner

Get written answers from Alpaca, and from the news publisher and exchange if Alpaca
refers you to them. Record the date, scope and link here.

1. May we show headlines, summaries and links to people other than the account
   holder? With what credit? Does it differ for free and paying users?
2. May we show IEX prices, volumes and daily bars to them? Must they be delayed?
3. May we show scores and statistics calculated from this data?
4. May we send any of it by email?
5. How long may we keep article text, raw payloads and prices?
6. May paper account results be published?
7. What does each use cost?
