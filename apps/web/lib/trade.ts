import type { Database } from "@/types/database.types";

type Tables = Database["public"]["Tables"];
export type SignalTrade = {
  state: "ordered" | "skipped" | "not_evaluated";
  skip: Pick<Tables["trade_skips"]["Row"], "reason" | "decided_at"> | null;
  orders: (Tables["orders"]["Row"] & {
    events: Pick<Tables["order_events"]["Row"], "status" | "filled_quantity" | "occurred_at">[];
    executions: Pick<Tables["executions"]["Row"], "quantity" | "price" | "source" | "observed_at">[];
  })[];
};

const reasons: Record<string, string> = {
  not_live_news: "The news did not come from the live feed.",
  recovered_news: "The news arrived late, after a feed gap.",
  no_forecast: "There was not enough price history for a forecast.",
  direction_not_long: "The model did not favour buying.",
  invalid_forecast: "The forecast was incomplete.",
  score_too_low: "The score was below the minimum.",
  probability_too_low: "The model's profit probability was below the minimum.",
  no_expected_gain: "The model expected no gain.",
  news_too_old: "The news was too old to trade.",
  price_too_old: "The price was too old to trade.",
  ticker_in_use: "There was already a position or order for this ticker.",
  position_limit: "The limit on open positions was reached.",
  not_tradable: "The broker does not allow trading this ticker.",
  no_fresh_quote: "No recent price was available.",
  budget_too_small: "The budget did not cover one share.",
  trading_disabled: "Paper trading was turned off.",
  market_closed: "The market was closed.",
  entries_paused: "New trades were paused because the account could not be fully checked.",
  lower_ranked: "Other signals ranked higher at the time.",
  check_failed: "A check failed before an order could be placed.",
};

export const describeSkip = (reason: string) => reasons[reason] ?? "Skipped: " + reason.replaceAll("_", " ") + ".";
