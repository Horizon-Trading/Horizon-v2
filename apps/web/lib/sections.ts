import type { Reply } from "./api/client";

// One independently loaded part of a page. A failed refresh keeps the last
// good value and records the error, so one failing endpoint does not blank
// the whole page.
// `savedSeconds` is set when the API answered with a saved copy of that age.
export type Section<T> = { value: T | null; error: string; updatedAt: number | null; savedSeconds?: number | null };

export const emptySection = <T,>(): Section<T> => ({ value: null, error: "", updatedAt: null });

export function applyResult<T>(previous: Section<T>, result: PromiseSettledResult<T>, now: number): Section<T> {
  if (result.status === "fulfilled") return { value: result.value, error: "", updatedAt: now };
  // Cancelled requests (page change, unmount) are not failures.
  if (result.reason instanceof DOMException && result.reason.name === "AbortError") return previous;
  return { ...previous, error: result.reason instanceof Error ? result.reason.message : "Request failed" };
}

export function applyReply<T>(previous: Section<T>, result: PromiseSettledResult<Reply<T>>, now: number): Section<T> {
  if (result.status === "rejected") return applyResult(previous, result, now);
  return { value: result.value.value, error: "", updatedAt: now, savedSeconds: result.value.savedSeconds };
}

export type Freshness = { state: "loading" | "current" | "stale" | "failed"; label: string };

export function age(ms: number): string {
  const minutes = Math.floor(ms / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return minutes + " min ago";
  const hours = Math.floor(minutes / 60);
  return hours < 48 ? hours + " h ago" : Math.floor(hours / 24) + " days ago";
}

// Status line for a section: "now" is when the page last attempted a refresh.
// Data older than two intervals counts as stale even without an error
// (e.g. a tab that was hidden or offline).
export function describeFreshness(section: Section<unknown>, now: number, intervalMs: number): Freshness {
  if (section.updatedAt === null) {
    return section.error ? { state: "failed", label: "Unavailable: " + section.error } : { state: "loading", label: "Loading…" };
  }
  const updated = "updated " + age(now - section.updatedAt);
  if (section.error) return { state: "failed", label: "Showing data " + updated + "; refresh failed: " + section.error };
  if (section.savedSeconds != null) return { state: "stale", label: "Saved copy, " + age(now - section.updatedAt + section.savedSeconds * 1000) + ": the database is not answering" };
  if (now - section.updatedAt > 2 * intervalMs) return { state: "stale", label: "Stale: " + updated };
  return { state: "current", label: "Current: " + updated };
}
