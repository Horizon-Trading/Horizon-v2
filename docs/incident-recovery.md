# Database incident recovery

What to do when Supabase reports Disk I/O budget exhaustion, memory above
the plan limit, or the database stops answering. Every step here is
reversible; none deletes data. Historical news, signals, orders and trades
are kept.

## 1. Recognise the incident

| Signal | Where |
| --- | --- |
| Disk I/O budget or memory warning | Supabase dashboard → Reports → Database |
| `Database degraded=True ... nonessential work paused` | worker logs (`core.db_metrics`) |
| `Database operations requests=... errors=...` with rising errors or `max_ms` | worker logs, once per heartbeat |
| `Recovery cycle ... saturated=snapshots` warnings | worker logs (`core.run`) |
| `/ready` returns 503, dashboard shows "Database unavailable" | API / dashboard |
| `X-Data-Stale: true` on feed responses | API (serving last good data) |

## 2. What the system already does on its own

- **Workers** mark the database degraded after 3 server-side failures
  (5xx, 429, timeouts, connection errors) within 2 minutes. While degraded
  they pause historical feature recovery and portfolio capture, and stop
  retrying writes (one attempt each). News ingestion, snapshot/signal
  recovery, order reconciliation and exits continue. Normal operation
  resumes when failures age out.
- **Scheduled loops** (recovery, trading, portfolio) back off exponentially
  with jitter up to `FAILURE_BACKOFF_MAX_SECONDS` (trading: at most 300 s).
- **Database requests** time out after 15 s (workers) / 10 s (API).
- **API** serves the last good feed/portfolio response for up to 10 minutes,
  marked `X-Data-Stale`, and shares one query between identical requests.
- **Dashboards** poll every 60 s only while visible, never overlap requests,
  keep the last loaded data per section and show its age.

## 3. Find the cause (read-only)

Run in order; each script in `supabase/diagnostics/` is read-only.

1. `07_cache_and_temp.sql` – is the cache hit ratio collapsing or are
   queries spilling to temp files?
2. `01_top_statements.sql` – which statements read the most blocks? Compare
   with the expected per-call costs in `docs/database-performance.md`.
3. `02_table_io.sql` – which tables are scanned sequentially?
4. `04_recovery_queues.sql` – is a backlog building up (and why)?
5. `06_connections.sql` – any `idle in transaction` sessions or pile-ups?
6. `05_vacuum_health.sql` – is autovacuum keeping up?

Reset statistics only after recording a baseline
(`select pg_stat_statements_reset();` needs explicit authorization in
production).

## 4. Reduce load (no deploy needed: change env vars, restart workers)

Apply the least disruptive step that works, then re-check after 15 minutes.

| Step | Setting | Effect |
| --- | --- | --- |
| 1 | `FEATURE_RECOVERY_ENABLED=false` | stop historical feature backfill |
| 2 | `PORTFOLIO_HISTORY_ENABLED=false` | stop broker history refresh writes |
| 3 | `PORTFOLIO_CAPTURE_ENABLED=false` | stop portfolio snapshots (dashboard shows the last one) |
| 4 | `RECOVERY_BATCH_SIZE=5`, `RECOVERY_INTERVAL_SECONDS=900`, `RECOVERY_BUSY_INTERVAL_SECONDS=300` | drain backlogs slowly |
| 5 | `HEARTBEAT_INTERVAL_SECONDS=900` | fewer status writes |
| 6 | API `API_CACHE_SECONDS=30`; web `NEXT_PUBLIC_POLL_INTERVAL_SECONDS=300` (rebuild) | fewer dashboard queries |
| 7 | `PAPER_TRADING_ENABLED=false` | stop new entries; reconciliation continues |

Do **not** disable autovacuum, change global memory settings, delete
history, or turn off order reconciliation.

Stopping the worker process entirely stops ingestion; news published while
it is down is not backfilled. Prefer steps 1–6.

## 5. Recover

1. Wait for `/ready` to return 200 and the `Database degraded=False` log.
2. Check `04_recovery_queues.sql`: events that exhausted their retry budget
   during the outage are in `snapshot_failed` / `signal_failed`. To retry
   them, reset their budget (bounded, one batch at a time):

   ```sql
   update public.news_events
   set snapshot_attempts = 0, next_snapshot_attempt_at = now()
   where id in (select id from public.news_events
                where awaiting_snapshot and snapshot_attempts >= 5
                  and received_at > now() - interval '1 day'
                limit 200);
   ```

   Snapshots captured late reflect the market at capture time, not at
   publication; the signal model treats them like any other snapshot.
3. Re-enable the settings from section 4 in reverse order, one at a time,
   watching the per-heartbeat database metrics between steps.
4. Record what happened, the top statements and the settings used.

## 6. Escalate

If load stays high with every nonessential workload paused, capture
`01_top_statements.sql` and `02_table_io.sql` output and compare with
`docs/database-performance.md`. A plan regression (new sequential scan) is
fixed with a migration; see `docs/migration-runbook.md` for the deployment
sequence. Upgrading the Supabase compute tier is a cost decision for the
project owner, not a substitute for fixing the query.
