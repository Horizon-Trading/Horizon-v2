import { getJson } from "./client";
import type { TradeMetrics } from "./portfolio";

export type AccountPoint = { date: string; value: number | null; net_flow: number; trading_pnl: number | null; index: number | null;
  drawdown: number | null; stale: boolean; source: "calculated" | "broker" };
type Outcomes = { measured: number; gain_rate: number | null; average_return: number | null };
export type Performance = {
  filters: { from: string; to: string; version: string | null }; as_of: string; versions: string[];
  account: { series: AccountPoint[]; start_date: string | null; end_date: string | null; days: number; weekdays: number;
    days_without_value: number; days_with_old_prices: number; last_recorded_at: string | null; total_return: number | null;
    trading_pnl: number | null; net_flow: number; max_drawdown: number | null };
  benchmark: { symbol: string; status: "complete" | "partial" | "unavailable"; load_failed: boolean; matched_days: number;
    expected_days: number; missing_dates: string[]; account_return: number | null; benchmark_return: number | null;
    series: { date: string; account: number; benchmark: number }[] };
  trades: TradeMetrics;
  signals: { total: number; measured: number; pending: number; missing_price: number; traded: number; not_traded: number;
    long: Outcomes; watch: Outcomes };
};
export type PerformanceTrade = { entry_order_id: string; signal_id: string; ticker: string; opened_at: string; closed_at: string;
  strategy_version: string | null; realized_pnl: number; fees: number; fees_known: boolean; net_pnl: number };
export type PerformanceSignal = { signal_id: string; ticker: string; strategy_version: string | null; direction: string;
  available_at: string; status: "pending" | "measured" | "missing_price"; traded: boolean; reference_date: string | null;
  outcome_date: string | null; return_fraction: number | null };
// Null details could not be loaded; an empty list means there are none.
export type PerformanceView = { report: Performance; trades: PerformanceTrade[] | null; signals: PerformanceSignal[] | null };

// One result for every panel, so all of them always describe the same filters.
export async function getPerformance(from: string, version: string, signal?: AbortSignal): Promise<PerformanceView> {
  const query = "?" + new URLSearchParams({ from, ...(version && { version }) });
  const [report, trades, signals] = await Promise.allSettled([
    getJson<Performance>("/performance" + query, signal),
    getJson<PerformanceTrade[]>("/performance/trades" + query, signal),
    getJson<PerformanceSignal[]>("/performance/signals" + query, signal),
  ]);
  if (report.status === "rejected") throw report.reason;
  return { report: report.value, trades: trades.status === "fulfilled" ? trades.value : null,
    signals: signals.status === "fulfilled" ? signals.value : null };
}
export const getSamplePerformance = (signal?: AbortSignal) => getJson<PerformanceView>("/sample/performance", signal);
