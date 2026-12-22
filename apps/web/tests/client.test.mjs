import assert from "node:assert/strict";
import { test } from "node:test";
import { getJson, getReply, isAbort } from "../lib/api/client.ts";
import { applyResult, emptySection } from "../lib/sections.ts";

function withFetch(implementation, run) {
  const original = globalThis.fetch;
  globalThis.fetch = implementation;
  return run().finally(() => { globalThis.fetch = original; });
}

test("timeouts and network failures become readable errors", () => withFetch(async (url, options) => {
  if (url.endsWith("/slow")) throw new DOMException("signal timed out", "TimeoutError");
  if (url.endsWith("/offline")) throw new TypeError("fetch failed");
  assert.ok(options.signal, "every request carries a bounded signal");
  return Response.json({ detail: "Data service unavailable" }, { status: 503 });
}, async () => {
  await assert.rejects(getJson("/slow"), { message: "Request timed out" });
  await assert.rejects(getJson("/offline"), { message: "API unreachable" });
  await assert.rejects(getJson("/news"), { message: "Data service unavailable (503)" });
}));

test("cancelling a request rejects with an abort, not an error message", () => withFetch((url, options) =>
  new Promise((resolve, reject) => {
    options.signal.addEventListener("abort", () => reject(options.signal.reason));
  }), async () => {
  const controller = new AbortController();
  const pending = getJson("/signals", controller.signal);
  controller.abort();
  await assert.rejects(pending, error => isAbort(error));
}));

test("one failing feed leaves the other sections updated", () => withFetch(async url => {
  if (url.includes("/news")) return new Response("", { status: 504 });
  return Response.json([{ id: url.includes("/signals") ? "signal" : "ready" }]);
}, async () => {
  const previousNews = { value: [{ id: "old-news" }], error: "", updatedAt: 1 };
  const [signals, news] = await Promise.allSettled([getJson("/signals?limit=20"), getJson("/news?limit=20")]);
  const signalSection = applyResult(emptySection(), signals, 2);
  const newsSection = applyResult(previousNews, news, 2);
  assert.deepEqual(signalSection.value, [{ id: "signal" }]);
  assert.deepEqual(newsSection.value, [{ id: "old-news" }], "news keeps its last good data");
  assert.equal(newsSection.error, "API unreachable (504)");
  assert.equal(newsSection.updatedAt, 1, "its age is not reset by the failed refresh");
}));

test("a reply carries the next page and the age of a saved copy", () => withFetch(async url => Response.json([1], url.endsWith("/saved")
  ? { headers: { "X-Data-Stale": "true", "X-Data-Age-Seconds": "90" } } : { headers: { "X-Next-Cursor": "abc" } }), async () => {
  assert.deepEqual(await getReply("/news"), { value: [1], nextCursor: "abc", savedSeconds: null });
  assert.deepEqual(await getReply("/saved"), { value: [1], nextCursor: null, savedSeconds: 90 });
}));
