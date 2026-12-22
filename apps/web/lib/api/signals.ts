import { getJson, getReply } from "./client";
import type { Signal, SignalSummary } from "../types/Signal";
import type { SignalTrade } from "../trade";
import type { Database } from "@/types/database.types";
export const getSignals = (offset = 0, signal?: AbortSignal) => getReply<SignalSummary[]>("/signals?limit=20&offset=" + offset, signal);
export const getSignal = (id: string, signal?: AbortSignal) => getJson<Signal>("/signals/" + encodeURIComponent(id), signal);
export const getSignalHistory = (id: string, signal?: AbortSignal) => getJson<Database["public"]["Tables"]["signal_history"]["Row"][]>("/signals/" + encodeURIComponent(id) + "/history", signal);
export const getSignalTrade = (id: string, signal?: AbortSignal) => getJson<SignalTrade>("/signals/" + encodeURIComponent(id) + "/trade", signal);
