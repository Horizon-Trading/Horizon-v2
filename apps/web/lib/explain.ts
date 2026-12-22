import type { Comparable, Signal, SignalOutcome } from "./types/Signal";
import { day, signedPercent } from "./performance.ts";
import { categoryName } from "./signalList.ts";

const money = (value: number) => value.toLocaleString("en-US", { style: "currency", currency: "USD" });
const record = (value: unknown): Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};

export type Explanation = {
  score: number | null;
  parts: { name: string; points: number; of: number; detail: string }[];  // empty when the calculation is not known
  probability: number | null;  // only when a model produced it
  paths: number | null;
  horizonDays: number | null;
  rescored: boolean;  // the first score was not kept, so this is a later one
};

// The score as first recorded, split only where the recorded values add up.
export function explainScore(signal: Signal): Explanation {
  const first = signal.predictions?.[0], analysis = record(signal.analysis), model = record(analysis.model);
  const source = first ?? signal;
  const modeled = first ? first.model_version === "normal-log-returns-v1" : analysis.score_kind === "20pct_news_attention_80pct_model_probability";
  const attention = first ? first.model_version === "baseline-v1" : analysis.score_kind === "keyword_attention";
  const { score, probability_profit: probability } = source;
  const horizon = first ? first.horizon_days : typeof model.horizon_days === "number" ? model.horizon_days : null;
  const result: Explanation = { score, parts: [], probability: null, paths: null, horizonDays: null,
    rescored: !first && !!signal.updated_at && Date.parse(signal.updated_at) > Date.parse(signal.created_at) };
  if (score === null) return result;
  const newsDetail = "Set by the news category. It does not say whether the news is good or bad.";
  if (modeled && probability !== null) {
    const news = score - 80 * probability;
    if (news < -.01 || news > 20.01) return result;  // the recorded numbers do not fit the formula
    result.parts = [{ name: "News category", points: news, of: 20, detail: newsDetail },
      { name: "Model probability of a gain", points: 80 * probability, of: 80, detail: (probability * 100).toFixed(1) + "% of 80 points." }];
    result.probability = probability;
    result.paths = typeof model.paths === "number" ? model.paths : null;
    result.horizonDays = horizon;
  } else if (attention) result.parts = [{ name: "News category", points: score, of: 100, detail: newsDetail + " There was too little price history for a forecast." }];
  return result;
}

export function describeOutcome(outcome: SignalOutcome | null | undefined): string {
  if (!outcome) return "Not measured. Horizon only measures signals from live news that have a recorded strategy version.";
  if (outcome.status === "pending") return "Not known yet. It is measured after trading day " + (outcome.horizon_sessions ?? 5) + ".";
  if (outcome.status === "missing_price" || outcome.reference_price == null || outcome.outcome_price == null || !outcome.reference_date || !outcome.outcome_date) {
    return "Unknown: a price was missing. This does not count as a loss.";
  }
  return "The price moved " + signedPercent(outcome.return_fraction) + ", from " + money(outcome.reference_price) + " at the opening on " + day(outcome.reference_date)
    + " to " + money(outcome.outcome_price) + " at the close on " + day(outcome.outcome_date) + ". Costs are not included.";
}

export const SMALL_SAMPLE = 30;

export function describeComparable({ signals, median, lowest, highest, event_type, direction, horizon_sessions }: Comparable) {
  return {
    group: "Counted: signals with the category “" + categoryName(event_type) + "”, the direction “" + direction + "” and the same strategy version, whose price move over "
      + horizon_sessions + " trading days was known before this signal. Costs are not included.",
    result: signals === 0 ? "" : signals === 1 ? "It moved " + signedPercent(median) + "."
      : "Median move: " + signedPercent(median) + ". Range: " + signedPercent(lowest) + " to " + signedPercent(highest) + ".",
    warning: signals >= SMALL_SAMPLE ? "" : signals === 0 ? "There is nothing to compare with yet." : "Fewer than " + SMALL_SAMPLE + " signals say little about the next one.",
  };
}
