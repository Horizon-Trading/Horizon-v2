import assert from "node:assert/strict";
import { test } from "node:test";
import { describePrediction, versionName } from "../lib/prediction.ts";

const original = { strategy_version: "v1", decided_at: "2026-12-01T15:00:04+00:00", model_version: "m", direction: "long", score: 70, expected_return: 0.01,
  probability_profit: 0.6, horizon_days: 5, inputs: { headline: "First headline" }, assumptions: {} };

test("signals without a recorded version are labelled, not guessed", () => {
  assert.match(describePrediction({ strategy_version: null, predictions: [] }).note, /^Unversioned/);
  assert.equal(versionName(null), "Unversioned");
  assert.equal(versionName("v1"), "v1");
});

test("the original stays visible after a new version", () => {
  const later = { ...original, strategy_version: "v2", score: 10, inputs: { headline: "Corrected" } };
  const { rows, note } = describePrediction({ strategy_version: "v2", predictions: [original, later] });
  const values = Object.fromEntries(rows);
  assert.deepEqual([values["Strategy version"], values.Score, values["Headline used"]], ["v1", "70.00", "First headline"]);
  assert.match(note, /version v2/);
  assert.match(describePrediction({ strategy_version: "v1", predictions: [original] }).note, /never changes/);
});
