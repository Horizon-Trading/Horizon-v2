import { getReply } from "./client";
import type { Database } from "@/types/database.types";
type Tables = Database["public"]["Tables"];
// Null means undefined for these trades, not zero.
export type TradeMetrics = { closed_trades: number; win_rate: number | null; net_pnl: number | null; gross_pnl: number | null;
  profit_factor: number | null; trades_without_fees: number };
export type Portfolio = {
  snapshot: Omit<Tables["portfolio_snapshots"]["Row"], "history"> | null;
  performance: { total_return: number | null; max_drawdown: number | null; period: string; equity_curve: {timestamp:number; equity:number}[] };
  account_check: { cash: number | null; holdings: number | null; equity: number | null; reported_equity: number | null;
    difference: number | null; stale_marks: number; missing_marks: number } | null;
  trades: TradeMetrics; open_realized_pnl: number;
  managed_positions: Tables["positions"]["Row"][];
};
export const getPortfolio = (signal?: AbortSignal) => getReply<Portfolio>("/portfolio", signal);
export const getOrders = (offset=0, signal?: AbortSignal) => getReply<Tables["orders"]["Row"][]>("/portfolio/orders?limit=50&offset="+offset, signal);
export const getTrades = (offset=0, signal?: AbortSignal) => getReply<Tables["positions"]["Row"][]>("/portfolio/trades?limit=50&offset="+offset, signal);
