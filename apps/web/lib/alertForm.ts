import type { AlertPreferences } from "./api/alerts";

// Reads the alert form. Returns a sentence for the visitor when it cannot be saved.
export function readAlertForm(form: FormData): AlertPreferences | string {
  const text = (name: string) => String(form.get(name) ?? "").trim(), start = text("quiet_start"), end = text("quiet_end");
  const score = Number(text("min_score")), direction = text("direction");
  if (!text("min_score") || !(score >= 0 && score <= 100)) return "The lowest score must be between 0 and 100.";
  if (!start !== !end) return "Quiet hours need both a start and an end.";
  if (start && start === end) return "Quiet hours must start and end at different times.";
  if (form.has("enabled") && !text("watchlist_id")) return "Choose a watchlist to turn alerts on.";
  return { enabled: form.has("enabled"), paused: form.has("paused"), watchlist_id: text("watchlist_id") || null, min_score: score,
    direction: direction === "long" || direction === "watch" ? direction : null, quiet_start: start || null, quiet_end: end || null, time_zone: text("time_zone") };
}

// What the saved settings do, in one sentence.
export function describeAlerts(saved: AlertPreferences, watchlist?: string): string {
  if (!saved.enabled) return "Alerts are off.";
  if (saved.paused) return "Alerts are paused.";
  return "Alerts are on for " + (watchlist ?? "your watchlist") + ": " + (saved.direction ?? "long and watch") + " signals with a score of at least " + saved.min_score + ".";
}
