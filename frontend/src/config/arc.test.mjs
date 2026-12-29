// Sample node:test file: proves `npm test` picks up src/**/*.test.mjs.
import { test } from "node:test";
import assert from "node:assert/strict";
import { d6, signed } from "./arc.js";

// a die that rolls these faces in turn
const faces = (...v) => {
  let i = 0;
  return () => (v[i++ % v.length] - 1) / 6;
};

test("a d6 rolls the face the random source gives", () => {
  assert.deepEqual([d6(faces(1)), d6(faces(6))], [1, 6]);
});

test("bonuses show their sign", () => {
  assert.deepEqual([signed(2), signed(0), signed(-1)], ["+2", "+0", "-1"]);
});
