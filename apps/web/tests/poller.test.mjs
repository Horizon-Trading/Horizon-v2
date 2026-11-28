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

test("polls on the interval only while the page is visible", () => {
  const env = fakeEnv();
  let calls = 0;
  const stop = startPolling(() => { calls++; }, 60000, env);
  assert.equal(calls, 1);
  env.advance(60000);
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

test("tab activation refreshes stale data once and skips fresh data", () => {
  const env = fakeEnv();
  let calls = 0;
  startPolling(() => { calls++; }, 60000, env);
  env.advance(10000);
  env.setVisible(false);
  env.setVisible(true);
  env.setVisible(false);
  env.setVisible(true);
  env.advance(0);
  assert.equal(calls, 1, "fresh data is not refetched on quick tab switches");
  env.advance(50000);
  assert.equal(calls, 2, "the original schedule is kept");
  env.setVisible(false);
  env.advance(5 * 60000);
  env.setVisible(true);
  env.setVisible(true);
  env.advance(0);
  assert.equal(calls, 3, "stale data refreshes once on activation");
  env.advance(60000);
  assert.equal(calls, 4);
});

test("a page opened in the background waits until it is shown", () => {
  const env = fakeEnv();
  env.isVisible = false;
  let calls = 0;
  startPolling(() => { calls++; }, 60000, env);
  env.advance(10 * 60000);
  assert.equal(calls, 0);
  env.setVisible(true);
  env.advance(0);
  assert.equal(calls, 1);
});
