-- Replays one hour of steady-state database work and reports the buffers
-- touched and WAL written, from pg_stat_database and the WAL position.
-- Usage: psql -d <db> -v workload=workload_before.sql -f workload.sql
-- Local benchmark databases only: the workload writes status and snapshot rows.
select pg_stat_force_next_flush();
select pg_stat_clear_snapshot();
select blks_hit + blks_read as blocks_start, pg_current_wal_lsn() as wal_start
from pg_stat_database where datname = current_database() \gset
\ir :workload
select pg_stat_force_next_flush();
\c
select :'workload' as workload,
       blks_hit + blks_read - :blocks_start as buffers_per_hour,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), :'wal_start')) as wal_per_hour
from pg_stat_database where datname = current_database();
