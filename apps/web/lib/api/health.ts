import { getJson } from "./client";
// Liveness (process up); used by platform probes.
export const getHealth = (signal?: AbortSignal) => getJson<{status: string}>("/health", signal);
// Readiness (API can reach the database); what the dashboard reports.
export const getReady = (signal?: AbortSignal) => getJson<{status: string; database: string}>("/ready", signal);
