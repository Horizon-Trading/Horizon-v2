# Production migration runbook: database performance changes

Applies migrations `20261114000100` through `20261129000100` and deploys
the matching API, web and worker code. Nothing here deletes historical
data. Do not start without the project owner's go-ahead; production
migrations are not applied automatically.

## Compatibility

| Combination | Result |
| --- | --- |
| Old workers + new schema | runs, but identical replays/rescoring make old code log `IndexError` per row (the new skip-unchanged triggers return no row) |
| New workers + old schema | fails: selects columns that do not exist yet |
| Old API + new schema | works (selects `*`) |
| New API + old schema | fails (`recovery_backlog`, `portfolio_history`, trade totals) |

So: stop workers, migrate, deploy API/web, deploy and start workers.

## 0. Before the window

1. Pick a window outside US market hours (weekend preferred): trading is
   idle and news volume is low. News published while workers are stopped
   is recovered on restart, up to `NEWS_GAP_MAX_HOURS`.
2. Confirm a recent backup / point-in-time recovery point exists
   (Supabase dashboard → Database → Backups).
3. Rehearse locally: `npx supabase db reset`, then the steps below against
   local data (`docs/database-performance.md`, section 82).
4. Record a baseline for comparison:
   `supabase/diagnostics/01_top_statements.sql`, `02_table_io.sql`,
   `07_cache_and_temp.sql`, `08_storage.sql`, plus the Disk I/O and memory
   graphs for the previous 7 days.
5. Check what will run: `npx supabase migration list --linked`. Only the
   21 migrations above should be pending.

## 1. Stop writers

1. Stop the worker process (news stream, recovery, trading, portfolio).
2. Confirm no open orders are mid-submission: `select count(*) from
   public.orders where status = 'pending_submit';` should be 0 (if not,
   wait for one trading cycle or reconcile first).

## 2. Apply migrations

```sh
npx supabase db push --linked
```

Each migration runs in its own transaction. Expected durations at
production size: seconds, except `20261114000100_portfolio_history`, whose
backfill scales with snapshots that embed history (≈ 4 s per 10,000 rows
locally). The column additions are metadata-only (constant defaults); the
flag migrations update only the pending tail.

If a migration fails, its transaction rolls back and later ones do not
run. Fix forward or follow `docs/migration-rollback.md`.

## 3. Deploy code

1. API (`apps/api`) and web (`apps/web`) – new env vars are optional and
   default to the targets (`API_CACHE_SECONDS`, `DATABASE_TIMEOUT_SECONDS`,
   `NEXT_PUBLIC_POLL_INTERVAL_SECONDS`).
2. Workers – deploy, then start. Check the first log lines:
   `News stream authenticated`, a `Recovery cycle` line, and after one
   heartbeat interval `Database operations` and `Worker throughput`.

## 4. Backfill shared articles (online, throttled)

Links historical events to `news_articles` and then releases duplicated
event payloads (only where identical to the article's). Runs alongside the
live worker in small batches with pauses:

```sh
cd workers
uv run python -m core.backfill_articles --batch-size 500 --pause 2
uv run python -m core.backfill_articles --release-raw-data --batch-size 500 --pause 2
```

Both are idempotent and can be interrupted and restarted. Watch Disk I/O
while they run; raise `--pause` if it climbs. Afterwards, run `vacuum
(analyze) public.news_events;` (or let autovacuum do it) so the space is
reusable.

## 5. Verify

1. `supabase/diagnostics/09_upgrade_integrity.sql` – every check `ok`.
2. `GET /status` – workers `ok`, `recovery_backlog` small and draining.
3. Dashboard loads; signal detail and history render.
4. Over the next 24 hours compare `01_top_statements.sql`, `02_table_io.sql`
   and the Supabase Disk I/O / memory graphs with the baseline. Do not
   report the resource problem as resolved until these confirm it.

## 6. After a week

The temporary backfill indexes are empty once step 4 finishes; drop them in
a follow-up migration when convenient:
`news_events_unlinked_idx`, `news_events_legacy_raw_idx`. Review
`03_index_usage.sql` for the `*_ticker_idx` indexes (section 45) before
removing anything else.
