import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { describeSkip } from "../lib/trade.ts";

test("every reason the trader can record has an explanation", () => {
  const root = new URL("../../../workers/trader/", import.meta.url);
  const source = ["trader.py", "decisions.py"].map(name => readFileSync(new URL(name, root), "utf8")).join("\n");
  const reasons = [...source.matchAll(/(?:skips\[signal\["id"\]\] = |record_bulk_skips\()"(\w+)"/g)].map(match => match[1]);
  const decisions = source.slice(source.indexOf("def skip_reason"), source.indexOf("def qualifies"));
  reasons.push(...[...decisions.matchAll(/return "(\w+)"/g)].map(match => match[1]));
  assert.ok(reasons.length >= 20);
  for (const reason of reasons) assert.doesNotMatch(describeSkip(reason), /^Skipped:/, reason);
  assert.equal(describeSkip("new_reason"), "Skipped: new reason.");
});
