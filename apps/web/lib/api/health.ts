import { getJson } from "./client";
export const getHealth = (signal?: AbortSignal) => getJson<{status: string}>("/health", signal);
