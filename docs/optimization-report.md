# Supabase performance optimization: final report

Branch `fix/database-limits`, from `9d69efb` (November 7, 2026) to December 6,
2026. Detailed notes, queries and measurements are in
[database-performance.md](database-performance.md); section numbers below
refer to it.

**Status:** implemented and verified locally. Not deployed. No production
migration has been applied. Whether the production Disk I/O and memory
problem is resolved is **unconfirmed**. That needs Supabase metrics after
deployment ([migration runbook](migration-runbook.md), step 5).

## Problem

Production reported excessive Disk I/O and memory commitment above the
instance limit. Storage size is not the constraint, so historical rows
were kept: no news, signals, orders, trades or snapshots were deleted, and
no retention jobs were added.

## Root causes (measured locally, sections 1–3, 20)

1. **Recovery scans the whole history every 30 s.** Three recovery queries
   did a sequential scan or hash anti-join over all events and snapshots to
   find almost no work. That was about 15,000 buffers per cycle at 60,000
   events, and the cost grew with history. Under prepared (generic) plans, as
   PostgREST uses, one of these queries read 65,000 buffers per call
   (section 81).
2. **`select *` everywhere.** Feeds, recovery and the trader detoasted
   payload JSON (`raw_data`, `analysis`, `feature_data`) on every poll.
3. **Write amplification.** Rows were rewritten without changes: identical
   replays, unchanged rescoring, heartbeats every cycle, and portfolio
   snapshots carrying a month of history every minute. Each signal was also
   stored twice, once in `signal_history`.
4. **Duplicated article payloads.** Every ticker row repeated the full
   provider payload (50% of `raw_data` at 2 tickers per article).
5. **Aggressive cadences.** Recovery, heartbeats and dashboard polling all
   ran every 30 s, and hidden tabs kept polling.

## Changes

| Area | Change |
| --- | --- |
| Recovery | Trigger-maintained `awaiting_*` flags with partial indexes; bounded retry budgets; adaptive cadence (300 s idle, 30 s while work is due); `recovery_backlog()` for monitoring |
| Reads | Explicit column lists everywhere; feed summaries vs. full signal detail; batched trader lookups; keyset cursors; composite and partial indexes, duplicate indexes dropped |
| Writes | Skip-unchanged triggers on events and signals; history stores superseded revisions only; heartbeat and portfolio throttling; trade statistics from a maintained totals row; fillfactor and autovacuum per table |
| Storage of news | `news_articles` holds each article once; events reference it; throttled backfill releases duplicated payloads (moved, not deleted) |
| Portfolio | Daily `portfolio_history` rows instead of embedded history per snapshot; capture only on change, 300 s open / 3600 s closed |
| API | 10 s response cache with single-flight; stale-if-error with `X-Data-Stale`; liveness `/health` without database access; bounded timeouts |
| Dashboard | 60 s polling, paused in hidden tabs, one refresh on return; no overlapping loads; cancellation; independent sections with freshness labels and a degraded banner |
| Resilience | Per-operation database metrics, throughput logging, degraded mode that stops retries and sheds nonessential work, switches for nonessential workloads, exponential backoff with jitter |
| Operations | Read-only diagnostics (`supabase/diagnostics`), incident runbook, migration runbook, tested rollback, benchmarks |

## Configuration targets

| Operation | Target | Default now | Setting |
| --- | --- | --- | --- |
| Recovery when idle | 300 s | 300 s | `RECOVERY_INTERVAL_SECONDS` |
| Trading cycle | 30 s | 30 s | `TRADING_INTERVAL_SECONDS` |
| Portfolio snapshots, market open | 300 s | 300 s | `PORTFOLIO_OPEN_INTERVAL_SECONDS` |
| Portfolio snapshots, market closed | 3600 s | 3600 s | `PORTFOLIO_CLOSED_INTERVAL_SECONDS` |
| Heartbeats | 300 s | 300 s | `HEARTBEAT_INTERVAL_SECONDS` |
| Frontend polling | 60 s | 60 s | `NEXT_PUBLIC_POLL_INTERVAL_SECONDS` |
| Background polling | disabled | disabled (hidden tabs do not poll) | – |

All values are documented in the `.env.example` files, and tests check that
every setting appears there.

## Results (local, synthetic data, sections 80–81)

| Measure | Before | After |
| --- | ---: | ---: |
| Buffer accesses per steady-state hour | 15.85 M | 23.4 k (≈ 680× fewer) |
| WAL per steady-state hour | 167–469 kB | 10–17 kB |
| Recovery buffers per idle cycle | 15,360 | 167 |
| Recovery logical reads per day | ≈ 338 GiB | ≈ 0.37 GiB |
| `/signals` page response | 120 kB | 15 kB |
| `/news` page response | 57 kB | 11 kB |
| Trader candidate response (every 30 s) | 42 kB | 2.8 kB |
| Trade statistics at 20,000 trades | 433 buffers | 7 buffers, constant |
| Deep feed page (offset 20,000 vs. keyset) | 179 buffers | 5 buffers |
| Rows written per new signal | 2 | 1 |

The data is 60,000 events, a week of per-minute portfolio snapshots and
5,000 trades, on PostgreSQL 18. Production data size, cache size and
traffic differ, so treat these as relative improvements.

## Constraints kept

- News is still processed in real time from the WebSocket. No delay or
  batching was added to ingestion.
- The C++ engine, signal scoring and trading rules are unchanged. The
  trader reads the same qualification fields (section 79).
- Trading safety is unchanged: reconciliation every cycle, entry blocks on
  mismatch or error, exits unaffected by degraded mode, order idempotency.
  This is covered by `test_trading_safety.py`.
- No historical rows were deleted. The task list's old-row deletion items
  were skipped as instructed.
- No paid infrastructure was added and no Supabase upgrade was made.
  Access policies were not weakened: `/ready` and `/status` still require
  the API token.
- API contracts are preserved. Pagination, cursors and stale headers are
  additive. The feed's signal summary drops the full `analysis` JSON,
  which the dashboard did not use.

## Verification

- 131 worker, 26 API and 15 web unit tests pass, plus TypeScript, ESLint,
  the production web build, 12 SQL regression suites and C++ CTest.
- Migrations pass on a clean database and on a populated upgrade with
  unchanged row counts. All 8 integrity checks pass afterwards (section 82).
- The rollback script restores old-code compatibility without deleting data
  (section 84).
- A browser check of the dashboard with an unreachable database confirmed
  that the degraded banner shows and the other sections keep their data.

## Not done / follow-ups

1. **Deploy and measure.** Follow `docs/migration-runbook.md`. Capture a
   baseline first, then compare `supabase/diagnostics/01`, `02` and `07` and
   the Supabase Disk I/O and memory graphs after 24 hours.
2. Run `npx supabase db reset` locally on Supabase's own Postgres 17 before
   deploying. Validation here used a disposable PostgreSQL 18 cluster.
3. After the article backfill finishes, drop the two temporary backfill
   indexes. Review the `*_ticker_idx` indexes with `03_index_usage.sql`
   (section 45).
4. Run Docker builds and `npm audit` again; they were not run on this date.
