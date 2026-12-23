import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { callbackUrls, siteUrl } from "../lib/site.ts";

test("a staging address gives staging links and callbacks", () => {
  assert.equal(siteUrl("https://staging.horizon.example").href, "https://staging.horizon.example/");
  assert.deepEqual(callbackUrls("https://staging.horizon.example"), ["https://staging.horizon.example/sign-in"]);
  assert.equal(siteUrl(""), null);
  assert.deepEqual(callbackUrls(""), []);
});

test("an address that would break links is refused", () => {
  for (const wrong of ["horizon.example", "http://horizon.example", "https://horizon.example/app", "https://horizon.example?x=1", "https://user@horizon.example", "javascript:alert(1)"])
    assert.throws(() => siteUrl(wrong), /PUBLIC_BASE_URL/, wrong);
  assert.ok(siteUrl("http://localhost:3000"));
});

test("no code or setup guide depends on a personal domain", () => {
  for (const file of ["lib/site.ts", "app/layout.tsx", "../../docs/vercel.md", "../../docs/domain.md", "../../.env.example", "../../docker-compose.yml", "../../vercel.json"])
    assert.doesNotMatch(readFileSync(new URL("../" + file, import.meta.url), "utf8"), /yousef/i, file);
});
