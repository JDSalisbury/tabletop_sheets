import { test } from "node:test";
import assert from "node:assert/strict";
import { budgetOf, failedCheck } from "./check.js";

const passed = { valid: true, problems: [], point_budget: 9, dice_budget: 4 };

test("a checked hero shows the server's budget for the mode", () => {
  assert.equal(budgetOf(passed, "points"), 9);
  assert.equal(budgetOf(passed, "dice"), 4);
});

test("no check, or a failed one, has no budget", () => {
  assert.equal(budgetOf(null, "points"), null);
  assert.equal(budgetOf(failedCheck([]), "points"), null);
  assert.equal(budgetOf(failedCheck(["nope"]), "dice"), null);
});

test("a failed check always has a problem, which blocks Create", () => {
  assert.deepEqual(failedCheck(["nope"]).problems, ["nope"]);
  assert.equal(failedCheck([]).problems.length, 1);
});
