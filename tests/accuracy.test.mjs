import { test } from "node:test";
import assert from "node:assert/strict";
import { compareAccuracy, shiftDate } from "../app/temperature.js";

const day = (a, b, c, observed) => ({ "24": a, "48": b, "72": c, observed });
const date = "2026-12-30";

test("uses only hours common to all three forecasts and the observation", () => {
  const days = { [date]: day([20, 21, 100, 10], [21, 22, null, 10], [22, 23, 100, 10], [20, 20, 20, null]) };
  const result = compareAccuracy(days, date);
  assert.equal(result.count, 2);
  assert.equal(result.possible, 24);
  assert.deepEqual(result.entries.map(e => e.mean), [0.5, 1.5, 2.5]);
  assert.deepEqual(result.winners, ["24"]);
});

test("weights each common hour equally during the seven days ending on the chosen date", () => {
  const days = {
    "2026-12-23": day([100], [100], [100], [0]),
    "2026-12-24": day([26, 25], [25, 27], [27, 26], [25, 25]),
    [date]: day([20], [21], [22], [20]),
    "2026-12-31": day([100], [100], [100], [0]),
  };
  const result = compareAccuracy(days, date, "week");
  assert.equal(result.start, "2026-12-24");
  assert.equal(result.end, date);
  assert.equal(result.count, 3);
  assert.equal(result.possible, 168);
  assert.deepEqual(result.entries.map(e => e.mean), [0.33, 1, 1.67]);
  assert.deepEqual(result.winners, ["24"]);
  assert.equal(shiftDate("2027-01-03", -6), "2026-12-28");
  assert.equal(shiftDate("2024-03-01", -1), "2024-02-29");
});

test("does not award a winner without a common observation", () => {
  const result = compareAccuracy({}, date, "week");
  assert.equal(result.count, 0);
  assert.deepEqual(result.entries.map(e => e.mean), [null, null, null]);
  assert.deepEqual(result.winners, []);
});

test("recognizes zero values and ties at the displayed precision", () => {
  const result = compareAccuracy({ [date]: day([0.1], [-0.1], [0.104], [0]) }, date);
  assert.deepEqual(result.entries.map(e => e.mean), [0.1, 0.1, 0.1]);
  assert.deepEqual(result.winners, ["24", "48", "72"]);
});
