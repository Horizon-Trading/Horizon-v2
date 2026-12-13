-- Shared helper: run a query under EXPLAIN (ANALYZE, BUFFERS) and report the
-- buffers it touched (shared hits + reads), its execution time and the
-- size of the JSON response. Results
-- are wrapped in json_agg like PostgREST responses, so detoasting and
-- serialization of every selected column are included.
create or replace function pg_temp.measure(label text, query text)
returns table (operation text, buffers bigint, execution_ms numeric, response_bytes bigint)
language plpgsql as $$
declare plan json; bytes bigint;
begin
    execute 'select coalesce(length(json_agg(t)::text), 0) from (' || query || ') t' into bytes;
    execute 'explain (analyze, buffers, format json) select json_agg(t) from (' || query || ') t' into plan;
    -- Warm run measured: steady-state polling hits a warm cache.
    execute 'explain (analyze, buffers, format json) select json_agg(t) from (' || query || ') t' into plan;
    -- Execution buffers only: planning reads catalogs, which stay cached.
    return query select label,
        ((plan->0->'Plan'->>'Shared Hit Blocks')::bigint + (plan->0->'Plan'->>'Shared Read Blocks')::bigint),
        round((plan->0->>'Execution Time')::numeric, 2), bytes;
end $$;
