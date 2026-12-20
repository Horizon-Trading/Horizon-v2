import assert from "node:assert/strict";
import { test } from "node:test";
import { describeAccountCheck } from "../lib/account.ts";

const check = { cash: 900, holdings: 100, equity: 1000, reported_equity: 1000, difference: 0, stale_marks: 0, missing_marks: 0 };

test("the account check states matches, differences and price problems", () => {
  assert.equal(describeAccountCheck(check), "Cash plus holdings: $1,000.00. This matches the broker's total.");
  assert.match(describeAccountCheck({ ...check, difference: -1.5, stale_marks: 2 }), /differs .* by -\$1\.50\. 2 holding\(s\) used an old price/);
  assert.match(describeAccountCheck({ ...check, equity: null, missing_marks: 1 }), /could not be checked: 1/);
  assert.match(describeAccountCheck(null), /too old/);
});
