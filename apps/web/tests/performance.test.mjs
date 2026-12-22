import assert from "node:assert/strict";
import { test } from "node:test";
import { positions, segments, ticks } from "../lib/chart.ts";
import { describeAccountGaps, describeCoverage, periodStart, signedPercent } from "../lib/performance.ts";

const benchmark = { symbol: "SPY", status: "partial", load_failed: false, matched_days: 3, expected_days: 4, missing_dates: ["2026-12-07"],
  account_return: .04, benchmark_return: .02, series: [] };

test("coverage says what was compared and what was not", () => {
  assert.equal(describeCoverage(benchmark),
    "SPY matches 3 of 4 recorded weekdays. Not compared: Dec 7, 2026. These are market holidays or missing prices.");
  assert.equal(describeCoverage({ ...benchmark, status: "complete", matched_days: 4, missing_dates: [] }), "SPY matches 4 of 4 recorded weekdays.");
  assert.match(describeCoverage({ ...benchmark, status: "unavailable" }), /^No comparison/);
  assert.match(describeCoverage({ ...benchmark, status: "unavailable", load_failed: true }), /could not be loaded/);
  assert.match(describeCoverage({ ...benchmark, missing_dates: Array(7).fill("2026-12-07") }), /and 2 more\./);
});

test("account gaps and old prices are disclosed", () => {
  assert.match(describeAccountGaps({ days_without_value: 0, days_with_old_prices: 0 }), /^Every recorded day/);
  assert.match(describeAccountGaps({ days_without_value: 1, days_with_old_prices: 2 }), /^1 recorded day.*2 day/);
});

test("a period ends today in New York and includes both ends", () => {
  assert.equal(periodStart(new Date("2026-12-22T03:00:00Z"), 30), "2026-11-22"); // still 21 December there
  assert.equal(periodStart(new Date("2026-12-22T15:00:00Z"), 1), "2026-12-22");
});

test("changes carry a sign and missing values are not zero", () => {
  assert.deepEqual([.018, -.005, 0, -.000001, null].map(value => signedPercent(value)), ["+1.80%", "−0.50%", "0.00%", "0.00%", "Unavailable"]);
});

test("chart positions follow time, so a weekend is wider than a night", () => {
  assert.deepEqual(positions(["2026-12-04", "2026-12-07", "2026-12-08"]), [0, .75, 1]);
});

test("ticks are round and cover the data", () => {
  assert.deepEqual(ticks([-1.3, 2.1]), [-2, -1, 0, 1, 2, 3]);
  assert.deepEqual(ticks([0, 0]), [0, .5]);
  assert.deepEqual(ticks([-.4, .2]), [-.4, -.2, 0, .2]);
});

test("a line breaks at missing values and unmatched days, not at weekends", () => {
  const points = ["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-09"].map(date => ({ date, value: 1 }));
  assert.deepEqual(segments(points, ["2026-12-08"]), [[0, 1, 2], [3]]);
  points[1].value = null;
  assert.deepEqual(segments(points), [[0], [2, 3]]);
});
