-- Table access: sequential scans over large tables are the usual source of
-- excessive reads. heap_disk_reads counts blocks read from outside the
-- shared buffer cache.
select
    s.relname as table_name,
    s.n_live_tup as live_rows,
    s.seq_scan,
    s.seq_tup_read,
    s.idx_scan,
    io.heap_blks_read as heap_disk_reads,
    io.heap_blks_hit as heap_cache_hits,
    io.idx_blks_read as index_disk_reads,
    io.toast_blks_read as toast_disk_reads,
    s.n_tup_ins as inserts,
    s.n_tup_upd as updates
from pg_stat_user_tables s
join pg_statio_user_tables io using (relid)
where s.schemaname = 'public'
order by io.heap_blks_read + io.idx_blks_read + coalesce(io.toast_blks_read, 0) desc;
