import assert from "node:assert/strict";
import { test } from "node:test";
import { isPublicPath } from "../lib/public-paths.ts";

const id = "5a3b1e00-0004-4000-8000-000000000011";

test("only the sample pages, their data and the feed state skip sign-in", () => {
  for (const path of ["/", "/sample", "/api/sample", "/sample/signals/" + id, "/api/sample/signals/" + id, "/sample/performance", "/api/sample/performance",
    "/api/feed-status", "/sign-in", "/api/session", "/unsubscribe", "/api/unsubscribe", "/api/beta", "/api/usage/sample", "/robots.txt", "/sitemap.xml", "/opengraph-image.jpg"]) assert.equal(isPublicPath(path), true, path);
});

test("private pages and lookalike paths still need sign-in", () => {
  for (const path of ["", "//", "/signals", "/portfolio", "/performance", "/api/performance", "/api/performance/trades", "/sample/performance/trades", "/signals/" + id, "/api/signals", "/api/portfolio", "/api/portfolio/orders", "/api/status", "/api/news",
    "/sign-in/", "/unsubscribe/x", "/robotsXtxt", "/api/beta/list", "/api/usage", "/api/account/usage", "/account", "/feedback", "/api/account/feedback", "/alerts", "/api/session/x", "/session", "/api/account/watchlists", "/feed-status", "/api/feed-status/", "/api/feed-status\n", "/api/feed-status/..%2Fstatus",
    "/samples", "/sample/", "/sample/portfolio", "/api/sample/portfolio", "/api/sample/..%2Fportfolio", "/api/sample%2F..%2Fportfolio",
    "/api/sample/signals/..%2F..%2Fportfolio", "/api/sample/signals/" + id + "/history", "/x/sample", "/sample\n/portfolio"]) {
    assert.equal(isPublicPath(path), false, path);
  }
});
