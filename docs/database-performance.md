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

## 2. Database performance analysis

No production database access was used for this work. Run the read-only
queries below in the Supabase SQL editor during a quiet period. They read
statistics views only; none of them scans application tables. Diagnostic
scripts are collected in `supabase/diagnostics/` (see section 71).

`pg_stat_statements` is enabled on Supabase by default. Statistics are
cumulative since the last reset, so record `stats_reset` with each capture.

Most expensive statements by total time and shared block reads:

```sql
select left(regexp_replace(query, '\s+', ' ', 'g'), 160) as query,
       calls, round(total_exec_time) as total_ms, round(mean_exec_time::numeric, 2) as mean_ms,
       rows, shared_blks_hit, shared_blks_read, temp_blks_written
from pg_stat_statements
where dbid = (select oid from pg_database where datname = current_database())
order by shared_blks_read + temp_blks_written desc
limit 25;
```

Table size, live/dead tuples, scan mix and vacuum freshness:

```sql
select relname,
       pg_size_pretty(pg_total_relation_size(relid)) as total,
       pg_size_pretty(pg_relation_size(relid)) as heap,
       n_live_tup, n_dead_tup, seq_scan, seq_tup_read, idx_scan,
       last_autovacuum, last_autoanalyze
from pg_stat_user_tables
where schemaname = 'public'
order by pg_total_relation_size(relid) desc;
```

Disk reads versus cache hits per table, including TOAST (large JSON):

```sql
select relname, heap_blks_read, heap_blks_hit, idx_blks_read, idx_blks_hit,
       toast_blks_read, toast_blks_hit
from pg_statio_user_tables
where schemaname = 'public'
order by heap_blks_read + coalesce(toast_blks_read, 0) desc;
```

Index utilization:

```sql
select relname, indexrelname, idx_scan, idx_tup_read,
       pg_size_pretty(pg_relation_size(indexrelid)) as size
from pg_stat_user_indexes
where schemaname = 'public'
order by idx_scan, pg_relation_size(indexrelid) desc;
```

Temporary file usage (sorts and hashes spilling to disk):

```sql
select datname, temp_files, pg_size_pretty(temp_bytes) as temp_bytes, stats_reset
from pg_stat_database where datname = current_database();
```

What to look for:

- A recovery RPC with a very high `calls` count and `shared_blks_read` growing
  with table size points to the historical scans described in section 1.
- `seq_tup_read / seq_scan` near `n_live_tup` on `news_events` or
  `market_snapshots` means each scan reads the whole table.
- High `toast_blks_read` on `news_events`, `market_snapshots` or
  `portfolio_snapshots` means JSON payloads are being read by feeds or scans.
- `n_dead_tup` close to `n_live_tup` on `news_events`, `market_snapshots`,
  `orders` or `worker_status` indicates update churn from retry bookkeeping
  and heartbeats.

## 3. Expensive query identification

Plans were captured locally with `explain (analyze, buffers)` on data from
`supabase/benchmarks/representative_data.sql`: 30,000 Alpaca articles, 60,000
ticker events, 59,980 snapshots and 59,970 signals (about 200 MB including
`signal_history`). Do not run `explain analyze` against the overloaded
production database; use plain `explain` there, or a restored copy.

| Query | Plan (before) | Buffers per call | Rows returned |
| --- | --- | --- | --- |
| `pending_snapshot_events(20)` | parallel seq scan of `news_events` + hash anti join on all snapshots + sort | 4,914 | 20 |
| `pending_signal_events(20)` | parallel seq scan of `news_events` + hash anti join on all signals + sort | 4,977 | 10 |
| `recover_features` scan | seq scan of `market_snapshots`, 59,980 rows removed by filter | 5,453 | 0 |
| `/signals` feed (20 rows) | index scan `signals_created_at_idx` + two pkey lookups | 170 | 20 |
| `/news` feed (20 rows) | index scan `news_events_published_at_idx` | 7 | 20 |

Findings:

- The three recovery scans read about 15,300 buffers (about 120 MB of 8 kB
  pages) every 30 s while returning almost nothing. That is about 2,880 cycles
  and 350 GB of logical page reads per day at this size, and the cost grows
  linearly with history. When the working set exceeds the instance cache,
  these become physical disk reads: this matches the Disk I/O symptom.
- The partial index `news_events_snapshot_retry_idx` is unusable as a filter:
  processed events keep `snapshot_attempts = 1`, so they remain inside the
  `snapshot_attempts < 5` predicate forever.
- The parallel hash anti joins allocate per-worker hash tables (3.4 MB each at
  this size, growing with history), which contributes to memory pressure on a
  small instance.
- The feed queries are index-driven and cheap in buffers, but PostgREST
  `select *` detoasts `raw_data`, `feature_data` and `analysis` JSON for every
  row on every poll; this is transfer and TOAST I/O rather than plan cost.

## 20. News article duplication audit

Alpaca delivers one article with a `symbols` array. Horizon stores one
`news_events` row per valid ticker, and each row repeats the article-level
title, URL, summary, source, author, classification and the full provider
payload in `raw_data`. Ticker-specific processing (snapshot, features, signal)
is correct per row; the article-level copies are pure duplication.

Measure in production (read-only; reads `raw_data` sizes, so run it once
during a quiet period, or add `tablesample system (10)` after `news_events`):

```sql
select count(*) as events,
       count(distinct (provider, provider_event_id)) as articles,
       round(count(*)::numeric / nullif(count(distinct (provider, provider_event_id)), 0), 2) as events_per_article,
       pg_size_pretty(sum(pg_column_size(raw_data))) as raw_total,
       pg_size_pretty(sum(pg_column_size(raw_data)) filter (where not first)) as raw_duplicated
from (select provider, provider_event_id, raw_data,
             row_number() over (partition by provider, provider_event_id order by id) = 1 as first
      from public.news_events) e;
```

Local representative data (2.0 events per article):

| Measure | Value |
| --- | --- |
| Ticker events | 60,000 |
| Distinct articles | 30,000 |
| Stored `raw_data` (compressed) | 20 MB |
| Duplicated `raw_data` | 10 MB (50%) |
| Repeated article text columns | 6.1 MB |
| `news_events` total | 46 MB |

The duplicated share is `1 - 1 / events_per_article`; widely tagged articles
(ETF or sector news with 5–10 symbols) push it to 80–90%. Duplication also
multiplies I/O beyond storage: every ticker row is written separately, and
the feeds and recovery reads that `select *` from `news_events` detoast the
payload again for each ticker.

## 45. Index audit

Inventory after the recovery migrations, compared with the queries in
section 1 (unique constraints create their own indexes):

| Index | Finding | Action |
| --- | --- | --- |
| `market_snapshots_news_event_id_idx` | duplicate of `market_snapshots_news_event_unique` | dropped |
| `signals_news_event_id_idx` | duplicate of `signals_news_event_unique` | dropped |
| `news_events_snapshot_retry_idx` | predicate matched nearly all history | dropped (section 31) |
| `news_events_ticker_idx`, `market_snapshots_ticker_idx` | no application query filters by ticker | keep until production `idx_scan` confirms zero use; then drop |
| `snapshot_event_ticker_unique` | required by the composite signal → snapshot foreign key | keep |
| `news_events_published_at_idx`, `signals_created_at_idx` | serve the news and signal feeds | keep (feeds tie-break on `id`; see section 46) |
| `orders_created_idx` | serves `/portfolio/orders` | keep |
| `news_events_legacy_raw_idx`, `news_events_unlinked_idx` | temporary, shrink to empty after backfill | drop after backfill completes |
| `portfolio_snapshots_time_idx` | latest snapshot and daily view | keep |
| Missing: `orders.entry_order_id` (all exits of an entry) | only a partial index on active exits exists | added in section 46 |
| Missing: open-exposure orders | reconciliation filters `exposure_closed = false` and sorts by `created_at` | added in section 46 |
| Missing: closed trades | `/portfolio/trades` sorts closed positions by `closed_at` | added in section 46 |

Verify unused indexes in production before removing any further index:

```sql
select indexrelname, idx_scan, pg_size_pretty(pg_relation_size(indexrelid))
from pg_stat_user_indexes
where schemaname = 'public' and indexrelname like '%ticker_idx';
```

## 46. Added indexes

| Index | Query | Justification |
| --- | --- | --- |
| `orders_entry_order_idx` (partial, `entry_order_id is not null`) | trading cycle loads entries and exits for open positions | `or(id.in, entry_order_id.in)` otherwise scans all orders |
| `orders_open_exposure_idx` (`created_at, id` where not closed) | reconciliation every trading cycle | index holds only open exposure, not order history |
| `positions_closed_idx` (`closed_at desc, entry_order_id` where closed) | `/portfolio/trades` | ordered read without sort |
| `news_events_feed_idx` (`published_at desc, id`) | `/news` | replaces `news_events_published_at_idx`; no incremental sort, enables keyset pages |
| `signals_feed_idx` (`created_at desc, id`) | `/signals` | replaces `signals_created_at_idx`; same reasons |
| `news_events_awaiting_snapshot_idx`, `news_events_awaiting_signal_idx`, `market_snapshots_awaiting_features_idx` | recovery discovery | sections 28–33 |

`supabase/tests/query_plans.sql` and `supabase/tests/recovery_plans.sql`
fail if these queries stop using their indexes.

## 47. Pagination

Offset pages read and discard every earlier row. On 60,000 local events,
`offset 20000` on the news feed touched 179 buffers (1.7 ms); the equivalent
keyset page touched 5 buffers (0.02 ms). The dashboard reads pages of 20 and
rarely goes deep, so offsets are cheap there; deep paging (scripts, future
history views) should use keysets.

`GET /news` and `GET /signals` keep `limit`/`offset` and accept an opaque
`cursor`. A full page returns an `X-Next-Cursor` header; passing it back
returns the next page using `(time <= t) and (time < t or id > last_id)`,
which `news_events_feed_idx` / `signals_feed_idx` serve as an index range.

## 48. Portfolio statistics

`portfolio_trade_stats()` aggregated the whole `positions` table on every
`/portfolio` request: 433 buffers (5.5 ms) at 20,000 closed positions, and
growing with trade history. `portfolio_trade_totals` now holds the totals
in one row, maintained by an `AFTER` trigger on `positions` that applies
each row's old/new contribution and writes nothing when the contribution
is unchanged. The function reads that row (7 buffers, 0.08 ms, independent of history) and returns the
same JSON, so the API contract is unchanged. `supabase/tests/trade_totals.sql`
checks the totals against a full aggregate through open, partial exit,
close, correction and delete.

## 49. Write amplification

Writes per ticker event after the earlier changes:

| Write | When | Change |
| --- | --- | --- |
| article upsert | once per article | identical/stale replays skipped (section 23) |
| event insert | once per ticker | identical replays now skipped by `news_events_skip_unchanged` |
| snapshot insert, flag update on event | once | unchanged (trigger-maintained flag) |
| signal insert, flag update on event | once | unchanged |
| signal rescore (reanalysis, feature recovery) | per rescore | updates identical apart from `updated_at` are skipped by `signals_skip_unchanged`; no row version, no TOAST copy of `analysis`, no `signal_history` row |
| worker status | per heartbeat | throttled (section 13) |
| portfolio snapshot | per interval | unchanged state skipped (section 15) |
| order error bookkeeping | per reconcile | unchanged error skipped (section 14) |

`skip_unchanged_update()` returns `NULL` from a `BEFORE UPDATE` trigger
when the new row equals the old one (ignoring listed columns). Upserts then
return no row; `save_events`/`save_event` read the skipped rows back by key
with recovery columns, and `save_signal` returns `None`.
`supabase/tests/unchanged_writes.sql` covers both tables.

## 50. Signal history storage

On the representative data set `signal_history` held 59,970 rows / 56 MB
against 41 MB for `signals`: one full copy (analysis JSON included,
816 bytes average) of every signal, written in the same transaction as the
signal insert. Almost no signal is ever rescored, so nearly all of it
duplicated the current row.

History now records superseded revisions only: on a real change the
`AFTER UPDATE` trigger stores the old row, timestamped with its own
`updated_at`. Inserts write once instead of twice. Existing rows are kept;
the trigger does not re-store a revision that a legacy row already holds,
and `GET /signals/{id}/history` puts the current revision first (`id` 0)
and drops legacy copies of it, so the response is unchanged.
Tests: `supabase/tests/signal_history_revisions.sql`, `signal_history.sql`
and `apps/api/tests/test_signals.py`.

## 51. PostgreSQL maintenance

Reviewed with `pg_stat_user_tables` (`n_dead_tup`, `n_mod_since_analyze`,
`last_autovacuum`, `n_tup_hot_upd`) on the representative data set.
Autovacuum and global memory settings are left as Supabase configures them.

| Table | Write pattern | Setting |
| --- | --- | --- |
| `worker_status` | a few rows rewritten every heartbeat | `fillfactor = 70` so updates stay HOT |
| `portfolio_trade_totals` | one row, updated per fill | `fillfactor = 50` |
| `news_events`, `market_snapshots` | append, then one or two flag/attempt updates per row | vacuum/analyze at 2% instead of 20% |
| `signals` | append-mostly | insert-triggered vacuum at 5% to keep the visibility map current |

Flag updates on `news_events` cannot be HOT because the flags are in the
partial index predicates; that is the cost of index-only recovery
discovery (sections 28–33) and is far smaller than the scans it replaced.

Check after deployment:

```sql
select relname, n_live_tup, n_dead_tup, n_tup_upd, n_tup_hot_upd,
       last_autovacuum, last_autoanalyze
from pg_stat_user_tables where schemaname = 'public' order by n_dead_tup desc;
```

## 52. Connection utilization

Horizon reaches Postgres only through PostgREST (HTTPS); Postgres
connections are pooled by Supabase's PostgREST/Supavisor and are not held
by the API or workers.

| Process | Supabase clients | Notes |
| --- | --- | --- |
| API | 1 (`src/db.py`) | shared by all routes |
| Workers | 2 → 1 | `market_data.repository` created a second client and HTTP pool; it now imports the shared client from `news.repository`, as `signals.repository` already did |

Concurrency is bounded by the workers' structure: one news stream, one
recovery loop, one trading loop and one portfolio loop, each guarded by
`run_exclusive` so a slow cycle cannot pile up concurrent requests.

Check connection use in production (read-only):

```sql
select usename, application_name, state, count(*)
from pg_stat_activity group by 1, 2, 3 order by 4 desc;
```

## 79. Trading safety verification

The optimizations change how often and how much the trader reads, not what
it decides. Verified by `workers/tests/test_trading_safety.py`,
`test_trading.py` and `test_schedule.py`:

| Safety property | Status |
| --- | --- |
| Reconciliation runs every trading cycle, including when trading is disabled with open orders | unchanged (`DisabledTradingTests`) |
| Disabled trading with no tracked orders rechecks hourly instead of every 30 s | new, no orders can exist to manage |
| Entries are blocked on broker/local position mismatch, a possibly truncated open-order list, or any exit-processing error | unchanged, re-tested against the batched lookups |
| Exits and reconciliation ignore the degraded-database heuristic | tested; only reporting and feature backfill shed load |
| Stale live entries are cancelled | unchanged, now with one batched signal lookup |
| Broker submissions are never retried by persistence retries; the trader never reads API-cached data | tested |
| Order idempotency (client order ids, one entry per signal, one active exit per entry) | unchanged database constraints |
| Signal scoring and qualification rules | unchanged; the trader reads `analysis->>direction` instead of the whole JSON and rebuilds the same shape |

## 80. Query benchmarks before and after

Same synthetic data (60,000 events, 7 days of per-minute portfolio
snapshots, 5,000 closed trades) on PostgreSQL 18, warm cache.
"Before": migrations up to the branch base and the branch-base query
shapes. "After": all migrations, articles backfilled and event payloads
released, optimized query shapes. Reproduce with `supabase/benchmarks/`.

| Operation | Buffers before | Buffers after | ms before | ms after | Response bytes before | after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| recovery: pending snapshots | 4,916 | 73 | 13.65 | 0.18 | 57,010 | 6,576 |
| recovery: pending signals | 4,991 | 93 | 12.99 | 0.18 | 28,508 | 3,298 |
| recovery: features | 5,453 | 1 | 9.15 | 0.01 | 0 | 0 |
| `GET /news` page 1 | 7 | 20 | 0.11 | 0.06 | 57,010 | 10,576 |
| `GET /signals` page 1 | 146 | 165 | 0.72 | 0.16 | 120,418 | 14,698 |
| `GET /portfolio` snapshot | 3 | 3 | 0.02 | 0.01 | 1,577 | 479 |
| `GET /portfolio` trade stats | 57 | 41 | 0.56 | 0.01 | 120 | 120 |
| trader: entry candidates | 52 | 60 | 0.26 | 0.05 | 42,145 | 2,791 |

Cadence matters as much as cost per call. Recovery ran all three scans
every 30 s: 15,360 buffers × 2,880 cycles ≈ 44.2 M buffers (≈ 338 GiB of
logical reads) per day at this size, growing with history. Idle recovery
now runs every 300 s at 167 buffers ≈ 48 k buffers (≈ 0.37 GiB) per day and
no longer grows with history; when work is pending it runs every 30 s on
the same index-only paths.

Notes:

- Trade stats now read a one-row totals table; the remaining 41 buffers
  are function-call overhead and stay constant, while the old aggregate
  grows with every trade (433 buffers at 20,000 trades, section 48).
- `/news` and `/signals` read slightly more buffers after the one-time
  backfill because linking articles and releasing payloads rewrote every
  event row, scattering the newest rows across pages. New events are
  inserted contiguously, so this fades as news arrives; responses are
  5–8× smaller and the API shares one read per 10 s across all viewers.
- Entry-candidate buffers are equal within noise; the response shrinks
  15× because the analysis JSON is no longer transferred every 30 s.
- A first version of this benchmark used a subquery for the entry cutoff,
  which the planner cannot estimate, and showed a sequential scan. The
  trader (through PostgREST) sends the cutoff as a literal, which uses
  `signals_feed_idx`; the benchmark now does the same.

## 81. Workload benchmark

`supabase/benchmarks/workload.sql` replays one hour of steady-state work
(no new news; ingestion is unchanged) and reads the database's own
counters (`pg_stat_database` block accesses, WAL position). Same data as
section 80; two runs each, warm cache.

| Workload (per hour) | Before | After |
| --- | ---: | ---: |
| Buffers touched | 15,852,945 / 15,852,427 | 23,421 / 23,431 |
| WAL written | 469 kB / 167 kB | 17 kB / 10 kB |
| Recovery scans | 120 × 3 | 12 × 3 (idle) |
| Trading cycles | 120 | 120 |
| Heartbeat writes | 240 | 24 |
| Portfolio snapshots | 60, each with a month of history | 12, without history |
| Dashboard polls (one visible tab) | 120 | 60 |

Steady-state buffer accesses fall by a factor of about 680.

The hour is much worse than 120 × the single-query costs of section 80
predict: run repeatedly, the old `pending_snapshot_events` read 65,692
buffers per call instead of 4,916. Repeated calls get a generic plan, in
which the parameterised `limit` is unknown, so the old anti-join plans for
the full result. PostgREST also uses prepared statements, so production
likely paid this higher cost. The new recovery queries use partial-index
predicates that are constants and stay index-driven under generic plans
(78–205 buffers per call in the same loop).

These are local measurements on synthetic data. Production effect must be
confirmed with Supabase's Disk I/O and memory reports after deployment.

## 82. Local migration validation

Two paths, on a disposable PostgreSQL 18 cluster (the project's Supabase
config targets 17; no 18-only features are used). `npx supabase db reset`
was not run because it discards the local Supabase database; run it before
deploying.

**Clean database:** all migrations, `seed.sql` and the 12 files in
`supabase/tests/` pass.

**Upgrade of a populated database:** the branch-base schema with the
benchmark data (60,000 events, 59,980 snapshots, 59,970 signals, 10,200
portfolio snapshots with embedded history, 5,000 trades), then every new
migration in order:

| Migration | Time |
| --- | ---: |
| `20261114000100_portfolio_history` (backfills daily rows from embedded snapshot history) | 4,276 ms |
| `20261115000700_pending_signal_flag` (marks the pending tail) | 156 ms |
| `20261115000400_backfill_news_articles` (function and partial index) | 185 ms |
| each of the remaining 18 migrations | 34–80 ms |
| `backfill_news_articles` + `release_event_raw_data` (run after, in batches) | 13,230 ms |

- Row counts of events, snapshots, signals, signal history, portfolio
  snapshots, positions and orders are identical before and after.
- `supabase/diagnostics/09_upgrade_integrity.sql` reports all 8 checks ok:
  flags match snapshot/signal existence, every event is linked to its
  article, released payloads remain on the article, trade totals equal a
  full aggregate, and portfolio history covers the embedded history.

The portfolio history backfill time scales with the number of snapshots
that embed history (one month of per-minute snapshots is roughly 43,000
rows). It reads `portfolio_snapshots` with an ordinary shared lock, so the
worker's inserts are not blocked.

## 84. Rollback verification

`supabase/rollback/performance_code_rollback.sql` was applied to the
upgraded benchmark database (section 82). Afterwards, identical event
replays and unchanged rescoring return a row again (as the old code
expects), new signals get an insert-time history row, the recovery RPCs and
`portfolio_trade_stats()` keep their shapes, and the optional payload
restore statement in `docs/migration-rollback.md` runs. No rows were deleted.

## 85. Performance page queries

Local PostgreSQL with synthetic data: 40,000 account snapshots, 20,000 signals (half
with a version) and 2,000 closed trades. Measured December 2026; not measured on the
hosted database.

| Query | Period | Buffers | Time |
| --- | --- | --- | --- |
| `performance_summary` | 30 days | 2,228 | 21 ms |
| `performance_summary` | 90 days | 2,601 | 54 ms |
| `performance_summary` | 365 days | 3,294 | 82 ms |
| Pending signal outcomes, first 100 | | 4 | under 1 ms |

The summary finds each day's last snapshot with one index lookup. The API keeps a
result for 60 seconds. The worker looks for finished signals once an hour
(`OUTCOME_INTERVAL_SECONDS`) and asks for SPY prices once a day.

## 86. Signal list queries

Local PostgreSQL with synthetic data: 40,000 signals over 500 tickers, about 5 KB of
analysis each. Measured December 2026; not measured on the hosted database.

| `signal_feed`, 20 rows | Time |
| --- | --- |
| No filter | 4.8 ms |
| One ticker | 4.5 ms |
| Direction `long` | 4.1 ms |
| Direction `long`, score 75 or more | 4.3 ms |
| A score no signal reaches (reads every signal) | 6.9 ms |
| Last seven days | 4.4 ms |

`news_feed` reads 20 of 40,000 articles with their tickers in 1.4 ms, and 0.6 ms for a
later page.

`comparable_outcomes` compares one signal with 9,761 earlier ones, out of 40,000, in
4.3 ms. It runs once when a signal page opens. The four migrations
took about a second in total on that database and left existing records unchanged.

## 87. Watchlists and alerts

Same method as section 86.

| Operation | Time |
| --- | --- |
| `signal_feed` for 3 or 100 symbols, 51 rows of 40,000 | 1.8 ms |
| Check one new signal against the rules of 10 matching accounts out of 200 | about 0.3 ms added to the insert |
| `claim_alerts` with nothing due, next to 40,000 finished alerts | 2.2 ms, first call |

The worker looks for due alerts every 30 seconds (`ALERT_INTERVAL_SECONDS`) and only
when `ALERT_DELIVERY_ENABLED` is true. A partial index holds just the waiting ones.
The API reads the session on private requests, at most once every five seconds per
session. The six migrations took under a second on 40,000 signals and left existing
records unchanged.

## 88. Beta tables

Same method as section 86, with 200 accounts, 100,000 usage events and 5,000 beta
requests.

| Operation | Time |
| --- | --- |
| `usage_summary` for 15 days | 10 ms |
| `record_usage`, one event | 1.9 ms, first call |
| `request_beta`, one request | 0.4 ms |

A browser tab sends each event once. Nothing here runs on a schedule. The three
migrations took under a second on 40,000 signals and left existing records unchanged.
