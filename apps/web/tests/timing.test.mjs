import assert from "node:assert/strict";
import { test } from "node:test";
import { describeStage, formatSeconds } from "../lib/timing.ts";

test("delays are readable at every scale", () => {
  assert.deepEqual([4, 119, 600, 7200, -3].map(formatSeconds), ["4.0 s", "119.0 s", "10.0 min", "2.0 h", "-3.0 s"]);
});

test("missing times are unknown and out-of-order times are flagged", () => {
  const missing = describeStage({ stage: "snapshot_available", at: null, seconds_since_published: null, out_of_order: false });
  assert.deepEqual([missing.time, missing.delay, missing.warning], ["Unknown", "Unknown", ""]);
  const early = describeStage({ stage: "received", at: "2026-12-01T14:59:57+00:00", seconds_since_published: -3, out_of_order: true });
  assert.equal(early.time, "2026-12-01 14:59:57");
  assert.match(early.warning, /Earlier/);
});
