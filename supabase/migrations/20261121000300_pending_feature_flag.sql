-- recover_features() scanned all of market_snapshots every cycle, and every
-- snapshot captured with complete features was still selected once (its
-- feature_attempts started at 0) and re-scored. Track feature work explicitly.
alter table public.market_snapshots add column awaiting_features boolean not null default false;

-- Historical snapshots still needing work (one scan, few rows updated).
update public.market_snapshots set awaiting_features = true
where feature_attempts < 3
  and coalesce(feature_data->>'status', '') not in ('complete', 'insufficient_history');

create index market_snapshots_awaiting_features_idx on public.market_snapshots(next_feature_attempt_at, id)
    where awaiting_features and feature_attempts < 3;
