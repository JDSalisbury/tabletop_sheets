// Logout must reach the API (not the frontend origin) with the OLD token.
import { test, mock } from "node:test";
import assert from "node:assert/strict";

const mem = new Map([["userKey", '{"key":"old"}']]);
globalThis.localStorage = {
  getItem: (k) => (mem.has(k) ? mem.get(k) : null),
  setItem: (k, v) => mem.set(k, String(v)),
  removeItem: (k) => mem.delete(k),
};
globalThis.document = { cookie: "" }; // user.js reads the csrf cookie
// the real router pulls in every .vue page
mock.module("../router.js", { defaultExport: { push() {} } });
const { default: User } = await import("./user.js");
const { default: api } = await import("../lib/api.js");
const axios = (await import("axios")).default;

test("logout posts to the backend with the old token", async () => {
  let seen;
  api.defaults.adapter = async (config) => {
    seen = { url: axios.getUri(config), auth: config.headers.authorization };
    return { data: {}, status: 200, headers: {}, config };
  };
  const state = { userKey: { key: "old" } };
  await User.actions.logout({
    commit: (m, v) => User.mutations[m](state, v),
    state,
  });
  assert.deepEqual(seen, {
    url: "http://localhost:8000/rest-auth/logout/",
    auth: "token old",
  });
});
