import { test } from "node:test";
import assert from "node:assert/strict";
import serialQueue from "./serialQueue.js";

test("jobs run in order and busy holds until the last one ends", async () => {
  const seen = [];
  let busy = false;
  const enqueue = serialQueue((b) => (busy = b));
  const first = enqueue(async () => {
    seen.push("save");
    throw new Error("refused");
  });
  const second = enqueue(async () => seen.push(`command busy=${busy}`));
  assert.equal(busy, true); // at once, before any job starts
  await assert.rejects(first);
  assert.equal(busy, true);
  await second;
  assert.deepEqual(seen, ["save", "command busy=true"]);
  assert.equal(busy, false);
});
