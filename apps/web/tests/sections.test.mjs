import assert from "node:assert/strict";
import { test } from "node:test";
import { applyResult, emptySection } from "../lib/sections.ts";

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
