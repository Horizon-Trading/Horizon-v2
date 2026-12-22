import type { Performance } from "./api/performance";

// First New York day of a period that ends today and includes both ends.
export function periodStart(now: Date, days: number): string {
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(now);
  const start = new Date(today + "T00:00:00Z");
  start.setUTCDate(start.getUTCDate() - days + 1);
  return start.toISOString().slice(0, 10);
}

export const day = (value: string) =>
  new Date(value.slice(0, 10) + "T00:00:00Z").toLocaleDateString("en-US", { timeZone: "UTC", month: "short", day: "numeric", year: "numeric" });

export function signedPercent(value: number | null | undefined, digits = 2): string {
  if (value == null) return "Unavailable";
  const text = Math.abs(value * 100).toFixed(digits);
  return (Number(text) === 0 ? "" : value > 0 ? "+" : "−") + text + "%";
}

// Whether the comparison covers the period, in plain words.
export function describeCoverage({ symbol, status, load_failed: failed, matched_days: matched, expected_days: expected, missing_dates: missing }: Performance["benchmark"]): string {
  if (failed) return symbol + " prices could not be loaded, so no comparison is shown.";
  if (status === "unavailable") return "No comparison: fewer than two days have both an account value and a price for " + symbol + ".";
  const covered = symbol + " matches " + matched + " of " + expected + " recorded weekdays.";
  if (status === "complete") return covered;
  return covered + " Not compared: " + missing.slice(0, 5).map(day).join("; ")
    + (missing.length > 5 ? " and " + (missing.length - 5) + " more" : "") + ". These are market holidays or missing prices.";
}

export function describeAccountGaps(account: Performance["account"]): string {
  const parts = [];
  if (account.days_without_value) parts.push(account.days_without_value + " recorded day(s) have no value because a holding had no price.");
  if (account.days_with_old_prices) parts.push(account.days_with_old_prices + " day(s) use an old price for at least one holding.");
  return parts.join(" ") || "Every recorded day has a value with recent prices.";
}
