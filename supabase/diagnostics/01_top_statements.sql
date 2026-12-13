-- Statements by total block reads (shared hits + disk reads). Disk reads
-- drive the Disk I/O budget; hits drive memory pressure. Requires the
-- pg_stat_statements extension (enabled by default on Supabase).
select
    calls,
    round(total_exec_time::numeric, 1) as total_ms,
    round((total_exec_time / nullif(calls, 0))::numeric, 2) as mean_ms,
    shared_blks_read as disk_blocks,
    shared_blks_hit as cache_blocks,
    round((shared_blks_hit + shared_blks_read)::numeric / nullif(calls, 0), 1) as blocks_per_call,
    temp_blks_written,
    left(regexp_replace(query, '\s+', ' ', 'g'), 160) as query
from pg_stat_statements
where dbid = (select oid from pg_database where datname = current_database())
order by shared_blks_read + shared_blks_hit desc
limit 25;
