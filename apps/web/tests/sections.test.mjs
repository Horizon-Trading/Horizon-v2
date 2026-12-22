import assert from "node:assert/strict";
import { test } from "node:test";
import { applyReply, applyResult, describeFreshness, emptySection } from "../lib/sections.ts";

test("a failed section keeps its last good value", () => {
  let section = applyResult(emptySection(), { status: "fulfilled", value: [1] }, 100);
  assert.deepEqual(section, { value: [1], error: "", updatedAt: 100 });
  section = applyResult(section, { status: "rejected", reason: new Error("API request failed (503)") }, 200);
  assert.deepEqual(section, { value: [1], error: "API request failed (503)", updatedAt: 100 });
  section = applyResult(section, { status: "fulfilled", value: [2] }, 300);
  assert.deepEqual(section, { value: [2], error: "", updatedAt: 300 });
});

test("cancelled requests are not reported as failures", () => {
  const section = { value: [1], error: "", updatedAt: 100 };
  const aborted = new DOMException("The operation was aborted.", "AbortError");
  assert.equal(applyResult(section, { status: "rejected", reason: aborted }, 200), section);
});

test("allSettled isolates one failing endpoint", async () => {
  const results = await Promise.allSettled([Promise.resolve("signals"), Promise.reject(new Error("news down"))]);
  const [signals, news] = results.map(result => applyResult(emptySection(), result, 1));
  assert.equal(signals.value, "signals");
  assert.equal(news.value, null);
  assert.equal(news.error, "news down");
});

test("freshness reports loading, current, stale and failed data", () => {
  const minute = 60000;
  assert.equal(describeFreshness(emptySection(), 0, minute).state, "loading");
  assert.deepEqual(describeFreshness({ value: null, error: "API request failed (503)", updatedAt: null }, 0, minute),
    { state: "failed", label: "Unavailable: API request failed (503)" });
  const loaded = { value: [1], error: "", updatedAt: 0 };
  assert.deepEqual(describeFreshness(loaded, 30000, minute), { state: "current", label: "Current: updated just now" });
  assert.deepEqual(describeFreshness(loaded, 5 * minute, minute), { state: "stale", label: "Stale: updated 5 min ago" });
  assert.equal(describeFreshness({ ...loaded, error: "offline" }, 3 * 3600000, minute).label,
    "Showing data updated 3 h ago; refresh failed: offline");
});

test("status codes map to readable degraded-state messages", async () => {
  const { describeStatus } = await import("../lib/api/client.ts");
  assert.equal(describeStatus(503), "Data service unavailable (503)");
  assert.equal(describeStatus(504), "API unreachable (504)");
  assert.equal(describeStatus(404), "Not found");
  assert.equal(describeStatus(500), "API request failed (500)");
});

test("a saved copy from the API is stale, even right after a refresh", () => {
  const section = applyReply(emptySection(), { status: "fulfilled", value: { value: [1], nextCursor: null, savedSeconds: 180 } }, 1000);
  assert.deepEqual(describeFreshness(section, 1000, 60000), { state: "stale", label: "Saved copy, 3 min ago: the database is not answering" });
  const live = applyReply(section, { status: "fulfilled", value: { value: [], nextCursor: null, savedSeconds: null } }, 2000);
  assert.equal(describeFreshness(live, 2000, 60000).state, "current");
  assert.deepEqual(applyReply(section, { status: "rejected", reason: new Error("down") }, 2000).value, [1]);
});
