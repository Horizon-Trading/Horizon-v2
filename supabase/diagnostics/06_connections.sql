-- Connection use by client. Long "idle in transaction" sessions hold locks
-- and block vacuum.
select usename, application_name, state, wait_event_type, count(*),
       max(now() - state_change) as longest_in_state
from pg_stat_activity
where datname = current_database()
group by 1, 2, 3, 4
order by count(*) desc;

select pid, usename, application_name, now() - xact_start as transaction_age,
       left(regexp_replace(query, '\s+', ' ', 'g'), 120) as query
from pg_stat_activity
where datname = current_database() and state = 'idle in transaction'
order by xact_start
limit 20;
