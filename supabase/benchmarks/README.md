# Local query benchmarks

Never run these against production: the data scripts insert synthetic rows.

| File | Purpose |
| --- | --- |
| `representative_data.sql` | 30,000 multi-ticker articles → 60,000 events, snapshots and signals (legacy row shape, `:articles` to scale) |
| `portfolio_data.sql` | a week of per-minute portfolio snapshots with embedded history, 5,000 closed trades |
| `measure.sql` | `pg_temp.measure(label, query)`: buffers, execution time and JSON response size of a warm run |
| `queries_before.sql` | query shapes of the code at the branch base (`9d69efb`) |
| `queries_after.sql` | query shapes of the optimized code |
| `workload.sql` + `workload_before.sql` / `workload_after.sql` | one hour of steady-state worker and dashboard work; reports buffers and WAL |

Reproduce (two empty local databases):

```sh
# before: migrations up to and including 20261107000100_server_role_grants.sql
psql -d bench_before -f representative_data.sql -f portfolio_data.sql -f queries_before.sql
# after: all migrations, then the production backfill steps
psql -d bench_after -f representative_data.sql -f portfolio_data.sql
psql -d bench_after -c "select public.backfill_news_articles(2000)"   # repeat until 0
psql -d bench_after -c "select public.release_event_raw_data(2000)"   # repeat until 0
psql -d bench_after -c "vacuum analyze" -f queries_after.sql
```

Workload (each database after the steps above):

```sh
psql -d bench_before -v workload=workload_before.sql -f workload.sql
psql -d bench_after  -v workload=workload_after.sql  -f workload.sql
```

Results are recorded in `docs/database-performance.md`, sections 80 and 81.
