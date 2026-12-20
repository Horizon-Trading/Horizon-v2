import type { Portfolio } from "./api/portfolio";

const money = (value: number) => value.toLocaleString("en-US", { style: "currency", currency: "USD" });

// One sentence on whether cash plus holdings agrees with the broker's total.
export function describeAccountCheck(check: Portfolio["account_check"]): string {
  if (!check) return "This account record is too old to check cash plus holdings against the broker's total.";
  if (check.equity === null) return "Equity could not be checked: " + check.missing_marks + " holding(s) had no price.";
  const result = check.difference === null ? "" : Math.abs(check.difference) < 0.01 ? " This matches the broker's total."
    : " This differs from the broker's total by " + money(check.difference) + ".";
  const stale = check.stale_marks ? " " + check.stale_marks + " holding(s) used an old price." : "";
  return "Cash plus holdings: " + money(check.equity) + "." + result + stale;
}
