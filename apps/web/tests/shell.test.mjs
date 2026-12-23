import assert from "node:assert/strict";
import { test } from "node:test";
import { describeFeed, navigation } from "../lib/shell.ts";

const current = path => navigation(path).links.filter(link => link.current).map(link => link.name);

test("navigation marks the current area and names the data", () => {
  assert.deepEqual(current("/signals"), ["Signals"]);
  assert.deepEqual(navigation("/").links.map(link => link.href), ["/sample", "/signals"]);
  assert.deepEqual(current("/signals/abc"), ["Signals"]);
  assert.deepEqual(current("/performance"), ["Performance"]);
  assert.deepEqual(navigation("/sign-in").links, []);
  assert.match(navigation("/news").mode, /^Paper trading/);
});

test("sample pages never offer private links as if they were public", () => {
  for (const path of ["/sample", "/sample/performance", "/sample/signals/abc"]) {
    const { sample, mode, links } = navigation(path);
    assert.ok(sample && links.every(link => link.href.startsWith("/sample")));
    assert.match(mode, /Invented/);
  }
  assert.deepEqual(current("/sample/signals/abc"), ["Sample signals"]);
  assert.equal(navigation("/samples").sample, false);
});

test("feed health has words for every state, a failed check and loading", () => {
  const texts = ["live", "quiet", "delayed", "reconnecting", "stopped", "unknown"].map(state => describeFeed({ state }, "").text);
  assert.equal(new Set(texts).size, 6);
  assert.match(describeFeed({ state: "live" }, "offline").text, /could not be checked/);
  assert.match(describeFeed(null, "").text, /checking/);
});
