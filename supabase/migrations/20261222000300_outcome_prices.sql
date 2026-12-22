-- Daily closing prices from the day a signal became available to its last
-- session, saved once when the signal is measured: [{"date", "close"}].
-- A null close is a market session without a price for the ticker. Signals
-- measured before this migration keep null; nothing is filled in for them.
alter table public.signal_outcomes add column session_prices jsonb;
