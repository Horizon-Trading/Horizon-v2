import { getJson, getReply } from "./client";
import type { FeedStatus } from "../shell";
// Liveness (process up); used by platform probes.
export const getHealth = (signal?: AbortSignal) => getJson<{status: string}>("/health", signal);
export const getFeedStatus = (signal?: AbortSignal) => getReply<FeedStatus>("/feed-status", signal);
// Readiness (API can reach the database); what the dashboard reports.
export const getReady = (signal?: AbortSignal) => getJson<{status: string; database: string}>("/ready", signal);
