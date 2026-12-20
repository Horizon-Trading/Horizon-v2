-- Keep what each strategy version first predicted. `signals` holds the current
-- result and may be rescored; a prediction is written once and never changes.

-- Null means the signal was scored before versions were recorded.
alter table public.signals add column strategy_version text;

create table public.signal_predictions (
    id bigint generated always as identity primary key,
    signal_id uuid not null references public.signals(id) on delete cascade,
    strategy_version text not null,
    decided_at timestamptz not null,
    model_version text not null,
    direction text,
    score double precision,
    expected_return double precision,
    probability_profit double precision,
    horizon_days integer,       -- null when no return was forecast
    inputs jsonb not null,      -- the text and prices the score used
    assumptions jsonb not null, -- strategy settings and model assumptions
    unique (signal_id, strategy_version)
);
alter table public.signal_predictions enable row level security;
revoke all on public.signal_predictions from anon, authenticated, service_role;
grant select, insert on public.signal_predictions to service_role;
grant usage, select on sequence public.signal_predictions_id_seq to service_role;

create function public.reject_prediction_update() returns trigger
language plpgsql set search_path = public as $$
begin
    raise exception 'signal predictions cannot be changed';
end $$;
revoke execute on function public.reject_prediction_update() from public, anon, authenticated;
create trigger signal_predictions_immutable before update on public.signal_predictions
for each row execute function public.reject_prediction_update();

create function public.record_signal_prediction() returns trigger
language plpgsql set search_path = public as $$
begin
    insert into public.signal_predictions(signal_id, strategy_version, decided_at, model_version, direction, score,
                                          expected_return, probability_profit, horizon_days, inputs, assumptions)
    values (new.id, new.strategy_version, new.updated_at, new.model_version, new.analysis->>'direction', new.score,
            new.expected_return, new.probability_profit, (new.analysis->'model'->>'horizon_days')::integer,
            coalesce(new.analysis->'inputs', '{}'),
            jsonb_build_object('strategy', new.analysis->'strategy', 'model', new.analysis->'model'->'assumptions'))
    on conflict (signal_id, strategy_version) do nothing;
    return null;
end $$;
revoke execute on function public.record_signal_prediction() from public, anon, authenticated;
create trigger signals_record_prediction after insert or update on public.signals
for each row when (new.strategy_version is not null) execute function public.record_signal_prediction();
