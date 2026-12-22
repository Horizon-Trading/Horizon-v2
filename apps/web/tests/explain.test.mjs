import assert from "node:assert/strict";
import { test } from "node:test";
import { describeOutcome, explainScore } from "../lib/explain.ts";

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

test("outcomes say what is known", () => {
  const measured = { status: "measured", return_fraction: .0149, reference_date: "2026-10-06", reference_price: 100.8, outcome_date: "2026-10-12", outcome_price: 102.3 };
  assert.equal(describeOutcome(measured),
    "The price moved +1.49%, from $100.80 at the opening on Oct 6, 2026 to $102.30 at the close on Oct 12, 2026. Costs are not included.");
  assert.match(describeOutcome({ status: "pending", return_fraction: null, horizon_sessions: 5 }), /^Not known yet.*day 5/);
  assert.match(describeOutcome({ status: "missing_price", return_fraction: null }), /not count as a loss/);
  assert.match(describeOutcome(null), /^Not measured/);
});
