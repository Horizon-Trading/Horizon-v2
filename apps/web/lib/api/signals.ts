import { getJson, getReply, type Reply } from "./client";
import type { Signal, SignalSummary } from "../types/Signal";
import type { FeedPage } from "../feed";
import type { SignalTrade } from "../trade";
import type { Database } from "@/types/database.types";
const PAGE_SIZE = 20;
// `query` comes from listQuery().
export async function getSignals(query: string, signal?: AbortSignal): Promise<Reply<FeedPage<SignalSummary>>> {
  const reply = await getReply<SignalSummary[]>("/signals?limit=" + PAGE_SIZE + query.replace("?", "&"), signal);
  return { ...reply, value: { rows: reply.value, nextCursor: reply.nextCursor, newCount: 0 } };
}
export const getSignal = (id: string, signal?: AbortSignal) => getJson<Signal>("/signals/" + encodeURIComponent(id), signal);
export const getSignalHistory = (id: string, signal?: AbortSignal) => getJson<Database["public"]["Tables"]["signal_history"]["Row"][]>("/signals/" + encodeURIComponent(id) + "/history", signal);
export const getSignalTrade = (id: string, signal?: AbortSignal) => getJson<SignalTrade>("/signals/" + encodeURIComponent(id) + "/trade", signal);
