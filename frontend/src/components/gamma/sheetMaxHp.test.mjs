import { test } from "node:test";
import assert from "node:assert/strict";
import { sheetMaxHP } from "./sheetMaxHp.js";

test("the server's max HP wins, +5 per level not yet saved", () => {
  const old = { constitution: 25, lvl: 2, derived: { max_hp: 37 } };
  assert.equal(sheetMaxHP(old), 37);
  assert.equal(sheetMaxHP(old, 1), 42);
  assert.equal(sheetMaxHP({ constitution: 14, lvl: 2 }, 1), 36);
});
