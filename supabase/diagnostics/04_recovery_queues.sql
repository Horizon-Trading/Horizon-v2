-- Recovery queue sizes (served by partial indexes; cheap to run often) and
-- terminal failures that left the queues after exhausting retries.
select public.recovery_backlog() as backlog;

select processing_state, count(*)
from (
    select public.processing_state(n) as processing_state
    from public.news_events n
    where n.awaiting_snapshot or n.awaiting_signal
) pending
group by 1 order by 2 desc;

-- Due work per minute of the next hour: a large "now" bucket that does not
-- shrink between runs means recovery is not keeping up.
select date_trunc('minute', greatest(next_snapshot_attempt_at, now())) as due_at, count(*)
from public.news_events
where awaiting_snapshot and snapshot_attempts < 5 and next_snapshot_attempt_at < now() + interval '1 hour'
group by 1 order by 1 limit 60;
