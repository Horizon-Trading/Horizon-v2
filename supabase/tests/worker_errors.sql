-- Continuing problems count once, and the count restarts after a day.
begin;
do $$
declare
    t0 constant timestamptz := '2026-12-01T00:00:00Z';
    step record; actual int;
begin
    for step in select * from (values
        (1, 'connected', null, 0, 0), (2, 'reconnecting', 'TimeoutError', 1, 1), (3, 'reconnecting', 'TimeoutError', 2, 1),
        (4, 'connected', null, 3, 1), (5, 'reconnecting', 'TimeoutError', 4, 2), (6, 'connected', null, 5, 2),
        (7, 'reconnecting', 'OSError', 30, 1)) as steps(n, status, error, hours, expected) order by n
    loop
        insert into public.worker_status (component, status, error, updated_at)
        values ('test_stream', step.status, step.error, t0 + step.hours * interval '1 hour')
        on conflict (component) do update
        set status = excluded.status, error = excluded.error, updated_at = excluded.updated_at;
        select recent_errors into actual from public.worker_status where component = 'test_stream';
        if actual <> step.expected then
            raise exception 'step %: expected % errors, got %', step.n, step.expected, actual;
        end if;
    end loop;
end $$;
rollback;
