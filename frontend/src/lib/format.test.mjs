import { test } from "node:test";
import assert from "node:assert/strict";
import { signed } from "./format.js";

test("signed puts a plus on zero and up", () => {
  assert.deepEqual([signed(2), signed(0), signed(-1)], ["+2", "+0", "-1"]);
});
