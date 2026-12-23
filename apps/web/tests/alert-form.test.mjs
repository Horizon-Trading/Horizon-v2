import assert from "node:assert/strict";
import { test } from "node:test";
import { describeAlerts, readAlertForm } from "../lib/alertForm.ts";

const read = values => {
  const form = new FormData();
  for (const [name, value] of Object.entries({ min_score: "60", direction: "", watchlist_id: "w", quiet_start: "", quiet_end: "", time_zone: "UTC", ...values })) form.set(name, value);
  return readAlertForm(form);
};

test("a valid form is read as saved settings", () => {
  assert.deepEqual(read({ enabled: "on", direction: "long", quiet_start: "22:00", quiet_end: "07:00" }), { enabled: true, paused: false, watchlist_id: "w",
    min_score: 60, direction: "long", quiet_start: "22:00", quiet_end: "07:00", time_zone: "UTC" });
  assert.equal(read({ min_score: "0" }).min_score, 0);
});

test("invalid settings are explained", () => {
  for (const values of [{ min_score: "" }, { min_score: "101" }, { min_score: "-1" }, { quiet_start: "22:00" }, { quiet_end: "22:00" }, { quiet_start: "22:00", quiet_end: "22:00" }, { enabled: "on", watchlist_id: "" }]) assert.equal(typeof read(values), "string", JSON.stringify(values));
});

test("the state is described in words", () => {
  const saved = read({ enabled: "on" });
  assert.equal(describeAlerts({ ...saved, enabled: false }), "Alerts are off.");
  assert.equal(describeAlerts({ ...saved, paused: true }), "Alerts are paused.");
  assert.equal(describeAlerts(saved, "Tech"), "Alerts are on for Tech: long and watch signals with a score of at least 60.");
});
