import assert from "node:assert/strict";
import { test } from "node:test";
import { describeComparable, describeOutcome, explainScore } from "../lib/explain.ts";

const created = "2026-10-05T14:30:07+00:00";
const analysis = { score_kind: "20pct_news_attention_80pct_model_probability", model: { paths: 10000, horizon_days: 5 } };
const signal = { score: 71.08, probability_profit: .776, created_at: created, updated_at: created, analysis };

test("score parts add up to the score, and the probability stays separate", () => {
  const result = explainScore(signal);
  assert.deepEqual(result.parts.map(part => [Number(part.points.toFixed(2)), part.of]), [[9, 20], [62.08, 80]]);
  assert.deepEqual([result.probability, result.horizonDays, result.paths, result.rescored], [.776, 5, 10000, false]);
});

test("the first prediction is explained, not a later score", () => {
  const first = { model_version: "normal-log-returns-v1", score: 49, probability_profit: .5, horizon_days: 3 };
  const result = explainScore({ ...signal, predictions: [first, { ...first, score: 60 }] });
  assert.deepEqual([result.score, result.probability, result.horizonDays], [49, .5, 3]);
  assert.equal(explainScore({ ...signal, updated_at: "2026-10-06T00:00:00+00:00" }).rescored, true);
});

test("an unexplained score gets no reason and no probability", () => {
  for (const broken of [{ analysis: null }, { analysis: { score_kind: "other" } }, { score: 95 }, { score: 20 }, { score: null }]) {
    const result = explainScore({ ...signal, ...broken });
    assert.deepEqual([result.parts, result.probability, result.horizonDays], [[], null, null], JSON.stringify(broken));
  }
});

test("a news-only score never implies a probability", () => {
  const result = explainScore({ ...signal, score: 45, probability_profit: null, analysis: { score_kind: "keyword_attention" } });
  assert.deepEqual([result.parts.length, result.parts[0].points, result.probability], [1, 45, null]);
});

test("a small group shows its count and a warning", () => {
  const group = { event_type: "merger_acquisition", direction: "long", horizon_sessions: 5, median: .01, lowest: -.02, highest: .04 };
  const few = describeComparable({ ...group, signals: 29 });
  assert.equal(few.result, "Median move: +1.00%. Range: −2.00% to +4.00%.");
  assert.match(few.group, /Merger acquisition.*long.*5 trading days/);
  assert.match(few.warning, /Fewer than 30/);
  assert.equal(describeComparable({ ...group, signals: 30 }).warning, "");
  const none = describeComparable({ ...group, signals: 0, median: null, lowest: null, highest: null });
  assert.deepEqual([none.result, none.warning], ["", "There is nothing to compare with yet."]);
});

test("outcomes say what is known", () => {
  const measured = { status: "measured", return_fraction: .0149, reference_date: "2026-10-06", reference_price: 100.8, outcome_date: "2026-10-12", outcome_price: 102.3 };
  assert.equal(describeOutcome(measured),
    "The price moved +1.49%, from $100.80 at the opening on Oct 6, 2026 to $102.30 at the close on Oct 12, 2026. Costs are not included.");
  assert.match(describeOutcome({ status: "pending", return_fraction: null, horizon_sessions: 5 }), /^Not known yet.*day 5/);
  assert.match(describeOutcome({ status: "missing_price", return_fraction: null }), /not count as a loss/);
  assert.match(describeOutcome(null), /^Not measured/);
});
