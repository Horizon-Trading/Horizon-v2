import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { chooseForSample, count, sampleChoice } from "../lib/usage.ts";

const storage = () => { const kept = new Map(); return { getItem: key => kept.get(key) ?? null, setItem: (key, value) => { kept.set(key, String(value)); }, all: () => [...kept.values()] }; };
let sent, fail;
beforeEach(() => {
  globalThis.localStorage = storage();
  globalThis.sessionStorage = storage();
  sent = []; fail = false;
  globalThis.fetch = async (url, options) => { sent.push({ url, ...JSON.parse(options.body) }); if (fail) throw new TypeError("offline"); return new Response(null, { status: 204 }); };
});

test("the sample asks first and remembers the answer", () => {
  assert.equal(sampleChoice(), null);
  chooseForSample(false);
  assert.equal(sampleChoice(), false);
  chooseForSample(true);
  assert.equal(sampleChoice(), true);
});

test("an event is sent once per subject, without the subject", async () => {
  await count("signal_inspected", "/signals/secret");
  await count("signal_inspected", "/signals/secret");
  await count("signal_inspected", "/signals/other");
  assert.equal(sent.length, 2);
  assert.deepEqual(Object.keys(sent[0]), ["url", "event_id", "kind"]);
  assert.doesNotMatch(JSON.stringify(sent), /secret/);
});

test("a lost answer is retried with the same number", async () => {
  fail = true;
  await count("sample_opened");
  fail = false;
  await count("sample_opened");
  await count("sample_opened");
  assert.equal(sent.length, 2);
  assert.equal(sent[0].event_id, sent[1].event_id);
});
