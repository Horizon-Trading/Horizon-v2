import { getJson } from "./client";
import type { Article } from "./news";
import type { Signal, SignalSummary } from "../types/Signal";
// Public sample records hold a subset of the signal fields (PERMITTED in
// apps/api/src/exposure.py); components show a missing value as unavailable.
export type SampleTrade = { signal_id: string; ticker: string; quantity: number; avg_entry_price: number;
  avg_exit_price: number; realized_pnl: number; fees: number; net_pnl: number; opened_at: string; closed_at: string };
export const getSample = (signal?: AbortSignal) => getJson<{ article: Article; signals: SignalSummary[]; trades: SampleTrade[] }>("/sample", signal);
export const getSampleSignal = (id: string, signal?: AbortSignal) =>
  getJson<{ signal: Signal; trades: SampleTrade[] }>("/sample/signals/" + encodeURIComponent(id), signal);
