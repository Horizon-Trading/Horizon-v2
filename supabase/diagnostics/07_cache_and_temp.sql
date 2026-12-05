-- Share of block requests served from shared buffers. Sustained values
-- well below ~99% on a small instance mean the working set does not fit in
-- memory and reads go to disk.
select
    datname,
    blks_hit,
    blks_read,
    round(100.0 * blks_hit / nullif(blks_hit + blks_read, 0), 2) as cache_hit_pct,
    temp_files,
    pg_size_pretty(temp_bytes) as temp_written,
    stats_reset
from pg_stat_database
where datname = current_database();
