-- Size of each table, its indexes and its TOAST data (large JSON columns).
select
    c.relname as table_name,
    pg_size_pretty(pg_relation_size(c.oid)) as heap,
    pg_size_pretty(pg_indexes_size(c.oid)) as indexes,
    pg_size_pretty(coalesce(pg_total_relation_size(c.reltoastrelid), 0)) as toast,
    pg_size_pretty(pg_total_relation_size(c.oid)) as total
from pg_class c
where c.relnamespace = 'public'::regnamespace and c.relkind = 'r'
order by pg_total_relation_size(c.oid) desc;
