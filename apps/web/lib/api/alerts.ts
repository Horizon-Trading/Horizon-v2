import { getJson, sendJson } from "./client";

export type AlertPreferences = {
  enabled: boolean; paused: boolean; watchlist_id: string | null; min_score: number; direction: "long" | "watch" | null;
  quiet_start: string | null; quiet_end: string | null; time_zone: string | null;
};
export const getAlertPreferences = (signal?: AbortSignal) => getJson<AlertPreferences>("/account/alerts", signal);
export const unsubscribe = (token: string) => sendJson<void>("POST", "/unsubscribe", { token });
export const saveAlertPreferences = (values: AlertPreferences) => sendJson<AlertPreferences>("PUT", "/account/alerts", values);
