# Database diagnostics

Read-only queries for investigating Disk I/O and memory pressure. None of
them change data or settings. Run them in the Supabase SQL editor, or:

```sh
psql "$DATABASE_URL" -X -f supabase/diagnostics/01_top_statements.sql
```

| Script | Question it answers |
| --- | --- |
| `01_top_statements.sql` | Which statements read the most blocks from disk and cache? (needs `pg_stat_statements`) |
| `02_table_io.sql` | Which tables are scanned sequentially and read from disk most? |
| `03_index_usage.sql` | Which indexes are unused, and which are largest? |
| `04_recovery_queues.sql` | How large are the recovery queues, and are they draining? |
| `05_vacuum_health.sql` | Dead tuples, HOT updates and last (auto)vacuum per table |
| `06_connections.sql` | Who holds connections, and is anything waiting or idle in a transaction? |
| `07_cache_and_temp.sql` | Buffer cache hit ratio and temporary-file spills |
| `08_storage.sql` | Table, index and TOAST sizes |

Counters in `pg_stat_*` are cumulative since the last statistics reset.
Compare two runs (before/after a deployment) rather than reading one
snapshot. `docs/incident-recovery.md` explains how to act on the results.
