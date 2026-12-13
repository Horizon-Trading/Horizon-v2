import assert from "node:assert/strict";
import { test } from "node:test";
import { startPolling } from "../lib/poller.ts";

export function fakeEnv() {
  const env = {
    isVisible: true, listeners: new Set(), timers: new Map(), nextId: 1, time: 0,
    visible: () => env.isVisible,
    onVisibilityChange: listener => { env.listeners.add(listener); return () => env.listeners.delete(listener); },
    setTimer: (callback, ms) => { const id = env.nextId++; env.timers.set(id, { callback, at: env.time + ms }); return id; },
    clearTimer: id => env.timers.delete(id),
    now: () => env.time,
    setVisible(value) { env.isVisible = value; for (const listener of [...env.listeners]) listener(); },
    advance(ms) {
      const until = env.time + ms;
      for (;;) {
        const due = [...env.timers].filter(([, t]) => t.at <= until).sort((a, b) => a[1].at - b[1].at)[0];
        if (!due) break;
        env.timers.delete(due[0]); env.time = due[1].at; due[1].callback();
      }
      env.time = until;
    },
  };
  return env;
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test("polls on the interval only while the page is visible", async () => {
  const env = fakeEnv();
  let calls = 0;
  const stop = startPolling(() => { calls++; }, 60000, env);
  await settle();
  assert.equal(calls, 1);
  env.advance(60000);
  await settle();
  assert.equal(calls, 2);
  env.setVisible(false);
  env.advance(10 * 60000);
  assert.equal(calls, 2, "hidden tabs must not poll");
  assert.equal(env.timers.size, 0);
  stop();
  env.setVisible(true);
  env.advance(10 * 60000);
  assert.equal(calls, 2, "stopped pollers must not resume");
  assert.equal(env.listeners.size, 0);
});

test("tab activation refreshes stale data once and skips fresh data", async () => {
  const env = fakeEnv();
  let calls = 0;
  startPolling(() => { calls++; }, 60000, env);
  await settle();
  env.advance(10000);
  env.setVisible(false);
  env.setVisible(true);
  env.setVisible(false);
  env.setVisible(true);
  env.advance(0);
  await settle();
  assert.equal(calls, 1, "fresh data is not refetched on quick tab switches");
  env.advance(50000);
  await settle();
  assert.equal(calls, 2, "the original schedule is kept");
  env.setVisible(false);
  env.advance(5 * 60000);
  env.setVisible(true);
  env.setVisible(true);
  env.advance(0);
  await settle();
  assert.equal(calls, 3, "stale data refreshes once on activation");
  env.advance(60000);
  await settle();
  assert.equal(calls, 4);
});

test("a page opened in the background waits until it is shown", async () => {
  const env = fakeEnv();
  env.isVisible = false;
  let calls = 0;
  startPolling(() => { calls++; }, 60000, env);
  env.advance(10 * 60000);
  assert.equal(calls, 0);
  env.setVisible(true);
  env.advance(0);
  await settle();
  assert.equal(calls, 1);
});

test("ticks during a slow load do not start overlapping requests", async () => {
  const env = fakeEnv();
  let calls = 0, release;
  startPolling(() => { calls++; return new Promise(resolve => { release = resolve; }); }, 60000, env);
  await settle();
  env.advance(3 * 60000);
  await settle();
  assert.equal(calls, 1, "no request starts while one is in flight");
  release();
  await settle();
  env.advance(60000);
  await settle();
  assert.equal(calls, 2, "polling resumes after the slow request finishes");
});

test("a failed load does not stop polling", async () => {
  const env = fakeEnv();
  let calls = 0;
  startPolling(() => { calls++; throw new Error("offline"); }, 60000, env);
  await settle();
  env.advance(60000);
  await settle();
  assert.equal(calls, 2);
});

test("stopping cancels the request in flight", async () => {
  const env = fakeEnv();
  let received;
  const stop = startPolling(signal => { received = signal; return new Promise(() => {}); }, 60000, env);
  await settle();
  assert.equal(received.aborted, false);
  stop();
  assert.equal(received.aborted, true);
});
