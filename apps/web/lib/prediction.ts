import type { Prediction } from "./types/Signal";

export const versionName = (version: unknown) => typeof version === "string" ? version : "Unversioned";
const percent = (value: number | null) => value === null ? "Not forecast" : (value * 100).toFixed(2) + "%";

export function describePrediction(signal: { strategy_version: string | null; predictions?: Prediction[] }): { rows: [string, string][]; note: string } {
  const first = signal.predictions?.[0];
  if (!first) return { rows: [], note: "Unversioned: this signal was scored before original predictions were recorded, so the first one is not known." };
  const inputs = first.inputs && typeof first.inputs === "object" && !Array.isArray(first.inputs) ? first.inputs : {};
  return {
    note: signal.strategy_version === first.strategy_version
      ? "Recorded when this strategy version first scored the news. It never changes."
      : "Recorded when the news was first scored. The current result uses strategy version " + versionName(signal.strategy_version) + ".",
    rows: [
      ["Strategy version", first.strategy_version],
      ["Decided (UTC)", first.decided_at.replace("T", " ").slice(0, 19)],
      ["Score", first.score === null ? "Unavailable" : first.score.toFixed(2)],
      ["Direction", first.direction ?? "Unavailable"],
      ["Expected return", percent(first.expected_return)],
      ["Model probability of profit", percent(first.probability_profit)],
      ["Forecast horizon", first.horizon_days === null ? "Not forecast" : first.horizon_days + " trading days"],
      ["Headline used", typeof inputs.headline === "string" ? inputs.headline : "Unavailable"],
    ],
  };
}
