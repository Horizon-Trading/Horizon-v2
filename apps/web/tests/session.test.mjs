import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { cookie, safeNext, sameOrigin } from "../lib/session.ts";
import { clientAddress } from "../lib/server-api.ts";
import { DELETE, POST } from "../app/api/session/route.ts";

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const headers = (values) => new Headers(values);
const request = (method, values, body) => Object.assign(new Request("https://horizon.example/api/session", { method, headers: values, body }),
  { cookies: { get: () => ({ value: "old-token" }) } });
const own = { origin: "https://horizon.example", host: "horizon.example" };

test("after signing in, only a page of this site opens", () => {
  assert.equal(safeNext("/signals/1?ticker=A"), "/signals/1?ticker=A");
  for (const next of [null, "", "https://evil.example", "//evil.example", "/\\evil.example", "javascript:alert(1)", "/api/signals", "/sign-in", "/sign-in?next=/x", "/a\nb"]) assert.equal(safeNext(next), "/signals", String(next));
});

test("other sites cannot use the session", async () => {
  assert.equal(sameOrigin(headers(own)), true);
  assert.equal(sameOrigin(headers({ origin: "https://horizon.example", host: "internal:3000", "x-forwarded-host": "horizon.example" })), true);
  for (const values of [{ host: "horizon.example" }, { origin: "https://evil.example", host: "horizon.example" }, { origin: "null", host: "horizon.example" }]) assert.equal(sameOrigin(headers(values)), false);
  globalThis.fetch = () => { throw new Error("must not reach the API"); };
  for (const handler of [POST, DELETE]) assert.equal((await handler(request(handler === POST ? "POST" : "DELETE", { ...own, origin: "https://evil.example" }))).status, 403);
});

test("the token goes into a protected cookie and not to the page", async () => {
  globalThis.fetch = async () => Response.json({ token: "secret-token", expires_at: "2027-01-01T00:00:00Z", session: { signed_in: true, email: "a@b.c", has_account: true } });
  const response = await POST(request("POST", own, "{}"));
  assert.doesNotMatch(await response.text(), /secret-token/);
  assert.match(response.headers.get("set-cookie"), /^horizon_session=secret-token; Path=\/; HttpOnly; SameSite=Lax; Expires=Fri, 01 Jan 2027/);
  process.env.APP_ENV = "production";
  assert.match(cookie("x", null), /Max-Age=0; Secure$/);
  delete process.env.APP_ENV;
});

test("the API gets the address that the nearest proxy saw", () => {
  assert.equal(clientAddress(headers({ "x-forwarded-for": "1.1.1.1, 203.0.113.9" })), "203.0.113.9");
  assert.equal(clientAddress(headers({})), undefined);
});

test("a refused sign-in never repeats the password", async () => {
  globalThis.fetch = async () => Response.json({ detail: [{ input: "my-password" }] }, { status: 422 });
  const response = await POST(request("POST", own, "{}"));
  assert.equal(response.status, 401);
  assert.doesNotMatch(await response.text(), /my-password/);
  assert.equal(response.headers.get("set-cookie"), null);
});

test("signing out clears the browser even when the API is down", async () => {
  globalThis.fetch = async () => { throw new TypeError("down"); };
  const response = await DELETE(request("DELETE", own));
  assert.match(response.headers.get("set-cookie"), /^horizon_session=; .*Max-Age=0/);
  assert.match(response.headers.get("clear-site-data"), /cache/);
});
