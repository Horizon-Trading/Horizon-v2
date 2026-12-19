import assert from "node:assert/strict";
import { test } from "node:test";
import { isPublicPath } from "../lib/public-paths.ts";

const id = "5a3b1e00-0004-4000-8000-000000000011";

test("only the sample pages and their data skip sign-in", () => {
  for (const path of ["/sample", "/api/sample", "/sample/signals/" + id, "/api/sample/signals/" + id]) assert.equal(isPublicPath(path), true, path);
});

test("private pages and lookalike paths still need sign-in", () => {
  for (const path of ["/", "/portfolio", "/signals/" + id, "/api/signals", "/api/portfolio", "/api/portfolio/orders", "/api/status", "/api/news",
    "/samples", "/sample/", "/sample/portfolio", "/api/sample/portfolio", "/api/sample/..%2Fportfolio", "/api/sample%2F..%2Fportfolio",
    "/api/sample/signals/..%2F..%2Fportfolio", "/api/sample/signals/" + id + "/history", "/x/sample", "/sample\n/portfolio"]) {
    assert.equal(isPublicPath(path), false, path);
  }
});
