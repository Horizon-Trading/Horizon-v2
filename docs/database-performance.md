# Database performance

Horizon runs on a small Supabase compute tier. Production instability was
reported as excessive Disk I/O and memory commitment above the instance limit
(1.33 GB). Storage size is not the constraint; I/O is. Historical rows are
retained and must not be deleted to save I/O.

This document records the audit, the diagnosis and the changes made. Estimates
below are derived from code paths and local measurement, not production
metrics. Production improvement must be confirmed in Supabase observability.

## 1. Database interaction audit

Baseline before optimization (commit `9d69efb`). "Request" means one PostgREST
HTTP call, which is at least one SQL statement.

### Recurring loops

| Loop | Interval | Requests per cycle (idle) | Notes |
| --- | --- | --- | --- |
| `core.run.recover_pending` | 30 s, hardcoded | 4 | Two recovery RPCs, one feature scan, one heartbeat upsert |
| `trader.trader.run_trader` | 30 s, hardcoded | 3 (+1 insert per 60 s) | Tracked orders, latest portfolio time, heartbeat; portfolio insert at most each 60 s |
| `news.stream.stream_news` | event-driven | 0 idle | Reconnect backoff 1–60 s writes a status row per reconnect |
| Browser dashboard (`/`) | 30 s per open tab | 3 API calls | `/signals`, `/news`, `/health`; continues while the tab is hidden |
| Browser portfolio (`/portfolio`) | 30 s per open tab | 3 API calls, 5 DB requests | `/portfolio` alone issues three database requests |

Idle worker baseline: about 7 requests every 30 s plus one portfolio insert per
minute, which is about 20,000 requests and 1,440 portfolio inserts per day
before any news arrives or any dashboard is open.

### Worker reads, writes and RPCs

| Module | Operation | Kind | Frequency |
| --- | --- | --- | --- |
| `news/repository.save_event` | upsert `news_events` (full `raw_data`) | write | once per article ticker, retried 3x on transport errors |
| `news/repository.record_snapshot_attempt` | update `news_events` attempts | write | before each snapshot attempt and again on failure |
| `news/repository.pending_snapshot_events` | RPC `pending_snapshot_events` | read | every recovery cycle |
| `market_data/repository.save_snapshot` | upsert `market_snapshots`, then select `*` | write + read | once per event |
| `market_data/repository.get_snapshot` | select `*` `market_snapshots` | read | once per processed event, again in recovery/reanalysis |
| `signals/repository.save_signal` | upsert `signals` (trigger inserts `signal_history`) | write | per event, again in feature recovery |
| `signals/repository.pending_signal_events` | RPC `pending_signal_events` | read | every recovery cycle |
| `core/recovery.recover_features` | select `market_snapshots` `*` joined with `news_events(*)` | read | every recovery cycle |
| `core/recovery.recover_features` | 2–4 updates `market_snapshots` per row | write | per eligible snapshot |
| `core/runtime.record_status` | upsert `worker_status` | write | each recovery and trading cycle, every stream state change |
| `core/health.healthy` | select `*` `worker_status` | read | Docker health check, every 60 s |
| `core/reanalyze` | select/update events, snapshots, signals | read + write | manual command only |
| `trader/repository.tracked_orders` | select `*` `orders` (limit 500) | read | every trading cycle |
| `trader/repository.reserve_order` | insert `orders`, select on conflict | write | per qualifying entry or exit |
| `trader/repository.apply_broker_order` | RPC `apply_paper_order_state` | write | per tracked order with a broker record, every trading cycle |
| `trader/repository.record_error` | update `orders` | write | per failed reconciliation |
| `trader/reconcile.send_reserved_order` | update `orders` attempts | write | per submission |
| `trader/trader.trading_cycle` | select `positions`, `orders` per position, `orders` entry per exit, `orders` entries, `signals` per entry intent, joined `signals` | read | each open-market cycle when trading is enabled |
| `trader/portfolio.capture_portfolio` | select latest `portfolio_snapshots.captured_at` | read | every trading cycle |
| `trader/portfolio.capture_portfolio` | insert `portfolio_snapshots` with one month of `history` JSON | write | at most every 60 s, regardless of market state |

### API reads

| Route | Database requests | Payload notes |
| --- | --- | --- |
| `GET /health` | 0 | Liveness only |
| `GET /ready` | 1 | `signals` probe |
| `GET /status` | 1 | `worker_status` |
| `GET /news` | 1 | `select *` including `raw_data`, removed after transfer |
| `GET /signals` | 1 | nests full `news_events(*)` including `raw_data` and full `market_snapshots(*)` including `feature_data` bars |
| `GET /signals/{id}` | 1 | same joined detail |
| `GET /signals/{id}/history` | 2 | full joined signal fetched only to prove existence |
| `GET /portfolio` | 3 | latest snapshot `*` with history JSON, `portfolio_trade_stats()` full scan of `positions`, open `positions` |
| `GET /portfolio/orders` | 1 | offset pagination |
| `GET /portfolio/trades` | 1 | offset pagination |

### Retry mechanisms

- `core.retry.retry_persistence`: 3 attempts, 1 s and 2 s sleeps, no jitter.
  Used only for `save_event`.
- News stream reconnect: exponential 1–60 s, no jitter.
- Snapshot retries: up to 5 attempts, 30 s doubling to 30 min, persisted in
  `news_events`.
- Feature retries: up to 3 attempts, 5/10/15 min, persisted in
  `market_snapshots`.
- Order submission: at most 3 attempts, lookup by client order ID first.
- Recovery and trading loops: fixed 30 s sleep after failure, no backoff.

### Suspected hot spots (to be confirmed with plans)

1. `pending_snapshot_events()`: successful events keep `snapshot_attempts = 1`,
   so every processed event stays inside the partial index predicate
   `snapshot_attempts < 5` with a past `next_snapshot_attempt_at`. Each cycle
   walks all historical events and anti-joins `market_snapshots`.
2. `pending_signal_events()`: no selective predicate. Each cycle scans all
   Alpaca events, probes `market_snapshots` and `signals`, then sorts by
   `received_at`.
3. `recover_features()`: no index on `(feature_attempts, next_feature_attempt_at)`;
   the hot path never marks feature work complete, so each new snapshot is
   scored twice and the scan reads `market_snapshots` every cycle.
4. Portfolio snapshots duplicate one month of broker history every minute,
   including nights and weekends.
5. Feed endpoints transfer and detoast `raw_data` and `feature_data` JSON for
   every row of every poll, for every open tab.
