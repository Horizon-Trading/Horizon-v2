import assert from "node:assert/strict";
import { test } from "node:test";
import { describeDirection, describeStatus, listQuery } from "../lib/signalList.ts";
import { backTarget, mergeBy } from "../lib/feed.ts";

const mergePage = mergeBy(item => item.created_at);

const row = (id, minute, score = 50) => ({ id, score, created_at: "2026-12-01T10:" + minute + ":00Z" });
const page = (...rows) => ({ rows, nextCursor: "c", newCount: 0 });

test("the same filters always give the same address", () => {
  const query = listQuery(new URLSearchParams("to=2026-12-02&utm=x&ticker=AAA&from=&min_score=60"));
  assert.equal(query, "?ticker=AAA&min_score=60&to=2026-12-02");
  assert.equal(listQuery(new URLSearchParams(query)), query);
  assert.equal(listQuery(new URLSearchParams("?ticker=AAA&cursor=abc"), { cursor: "" }), "?ticker=AAA");
  assert.equal(listQuery(new URLSearchParams("")), "");
});

test("new signals are counted without moving the rows being read", () => {
  const shown = page(row("b", 20), row("a", 10));
  const merged = mergePage(shown, page(row("d", 40), row("c", 20), row("b", 20, 70)));
  assert.deepEqual(merged.rows.map(item => [item.id, item.score]), [["b", 70], ["a", 50]]);
  assert.equal(merged.newCount, 2);
  assert.equal(merged.nextCursor, "c");
  assert.equal(mergePage(merged, page(row("b", 20))).newCount, 0);
});

test("an empty list simply fills", () => {
  const fresh = page(row("a", 10));
  assert.equal(mergePage(page(), fresh), fresh);
});

test("direction and status are words, not only symbols", () => {
  assert.match(describeDirection("long").text, /^Long/);
  assert.match(describeDirection("watch").text, /^Watch/);
  assert.match(describeDirection(null).text, /not recorded/);
  assert.equal(describeStatus({ trade_state: "skipped", outcome: { status: "measured", return_fraction: -.006 } }), "Not traded. Price then moved −0.60%");
  assert.equal(describeStatus({ trade_state: "not_evaluated", outcome: null }), "No trade decision yet");
  assert.match(describeStatus({ trade_state: "traded", outcome: { status: "missing_price", return_fraction: null } }), /no price/);
});

test("back returns to the filtered list, and only to our own lists", () => {
  assert.deepEqual(backTarget("/signals?ticker=AAA&min_score=60", false), { href: "/signals?ticker=AAA&min_score=60", name: "Back to signals" });
  assert.deepEqual(backTarget("/news?cursor=abc", false), { href: "/news?cursor=abc", name: "Back to news" });
  assert.equal(backTarget("/sample?ticker=XMPLA", true).href, "/sample?ticker=XMPLA");
  for (const stored of [null, "", "//evil.example", "https://evil.example", "/portfolio", "/sample", "/?ticker=AAA"]) assert.equal(backTarget(stored, false).href, "/signals", String(stored));
});
