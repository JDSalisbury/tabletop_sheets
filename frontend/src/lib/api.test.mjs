import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";

const mem = new Map();
globalThis.localStorage = {
  getItem: (k) => (mem.has(k) ? mem.get(k) : null),
  setItem: (k, v) => mem.set(k, String(v)),
  removeItem: (k) => mem.delete(k),
};
const { default: api } = await import("./api.js");

let seen;
api.defaults.adapter = async (config) => {
  seen = config;
  return { data: {}, status: 200, headers: {}, config };
};
beforeEach(() => mem.clear());

test("baseURL defaults to localhost:8000", () => {
  assert.equal(api.defaults.baseURL, "http://localhost:8000");
});

test("sends the stored token", async () => {
  mem.set("userKey", JSON.stringify({ key: "abc" }));
  await api.get("/x/");
  assert.equal(seen.headers.authorization, "token abc");
});

test("sends no token when logged out", async () => {
  await api.get("/x/");
  assert.equal(seen.headers.authorization, undefined);
});

test("a public request sends no token", async () => {
  mem.set("userKey", JSON.stringify({ key: "abc" }));
  await api.get("/x/", { public: true });
  assert.equal(seen.headers.authorization, undefined);
});
