-- Index scans since the last stats reset. Unique/primary indexes enforce
-- constraints even with zero scans; only consider dropping others after a
-- representative period of production traffic.
select
    s.relname as table_name,
    s.indexrelname as index_name,
    s.idx_scan,
    pg_size_pretty(pg_relation_size(s.indexrelid)) as size,
    i.indisunique as is_unique,
    pg_get_indexdef(s.indexrelid) as definition
from pg_stat_user_indexes s
join pg_index i using (indexrelid)
where s.schemaname = 'public'
order by s.idx_scan, pg_relation_size(s.indexrelid) desc;
