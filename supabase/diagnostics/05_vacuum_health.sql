-- Dead tuples and vacuum recency. A high dead ratio on a hot table means
-- autovacuum is behind; low HOT ratios on update-heavy tables mean updates
-- also write every index.
select
    relname as table_name,
    n_live_tup,
    n_dead_tup,
    round(100.0 * n_dead_tup / nullif(n_live_tup + n_dead_tup, 0), 1) as dead_pct,
    n_tup_upd,
    round(100.0 * n_tup_hot_upd / nullif(n_tup_upd, 0), 1) as hot_update_pct,
    last_autovacuum,
    last_autoanalyze,
    autovacuum_count
from pg_stat_user_tables
where schemaname = 'public'
order by n_dead_tup desc;

select relname, reloptions
from pg_class
where relnamespace = 'public'::regnamespace and reloptions is not null;
