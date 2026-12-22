import assert from "node:assert/strict";
import { test } from "node:test";
import { closingTime, eventChart, newYorkDay, utc } from "../lib/eventChart.ts";
import { segments } from "../lib/chart.ts";
import { describeStage } from "../lib/timing.ts";

const bars = (...rows) => rows.map(([date, close]) => ({ date, close }));
// The clocks in New York change on Sunday 1 November 2026.
const signal = {
  created_at: "2026-11-02T14:45:00+00:00", news_event: { published_at: "2026-10-30T19:00:00+00:00" },
  market_snapshot: { feature_data: { bars: bars(["2026-10-28", 10], ["2026-10-30", 11]), benchmark_bars: bars(["2026-10-28", 1], ["2026-10-29", 1], ["2026-10-30", 1]) } },
  outcome: { status: "measured", session_prices: bars(["2026-11-02", 12], ["2026-11-03", null], ["2026-11-04", 13]) },
};

test("closes are at 4 pm in New York on both sides of a clock change", () => {
  assert.equal(utc(closingTime("2026-10-30")), "2026-10-30 20:00:00");
  assert.equal(utc(closingTime("2026-11-02")), "2026-11-02 21:00:00");
  assert.equal(utc(closingTime("2027-03-12")), "2027-03-12 21:00:00");
  assert.equal(utc(closingTime("2027-03-15")), "2027-03-15 20:00:00");
});

test("a delayed signal comes after its news, and before that day's close", () => {
  const { events, points, start, end } = eventChart(signal, [{ side: "buy", at: "2026-11-02T14:46:00Z", quantity: 2, price: 11.5 }]);
  assert.deepEqual(events.map(event => event.kind), ["news", "signal", "buy"]);
  assert.ok(events[0].time < events[1].time && events[1].time < points.find(point => point.date === "2026-11-02").time);
  assert.ok(events.every(event => event.time >= start && event.time <= end));
});

test("the axis ends where the last mark is, not at the last price", () => {
  const { end } = eventChart(signal, [{ side: "sell", at: "2026-11-11T01:00:00Z", quantity: 2, price: 11.5 }]);
  assert.equal(newYorkDay(end), "2026-11-10");
});

test("sessions without a price stay as gaps", () => {
  const { points } = eventChart(signal, []);
  assert.deepEqual(points.map(point => point.value), [10, null, 11, 12, null, 13]);
  assert.deepEqual(segments(points), [[0], [2, 3], [5]]);
});

test("an older measurement shows only the last close", () => {
  const outcome = { status: "measured", reference_date: "2026-11-03", outcome_date: "2026-11-09", outcome_price: 14 };
  assert.deepEqual(eventChart({ ...signal, outcome }, []).points.slice(-2).map(point => [point.date, point.value]), [["2026-11-03", null], ["2026-11-09", 14]]);
});

test("times match the timing table", () => {
  for (const at of ["2026-10-30T19:00:00+00:00", "2026-11-02T14:45:00.9+00:00"]) {
    assert.equal(utc(Date.parse(at)), describeStage({ stage: "signal_created", at, seconds_since_published: 0, out_of_order: false }).time);
  }
});

test("prices from before the known market days are left out", () => {
  const feature_data = { ...signal.market_snapshot.feature_data, bars: bars(["2026-09-01", 9], ["2026-10-28", 10]) };
  assert.equal(eventChart({ ...signal, market_snapshot: { feature_data } }, []).points[0].date, "2026-10-28");
});

test("no chart without prices", () => assert.equal(eventChart({ ...signal, market_snapshot: null, outcome: null }, []), null));
