// Pins the ARC store (URLs, auth header, getters, optimistic save) before
// RF-011..RF-014 rewrite it. The API is stubbed at api.defaults.adapter.
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import Vue from "vue";
import Vuex from "vuex";
import axios from "axios";
import Arc from "./arc.js";
import api from "../lib/api.js";

Vue.use(Vuex);
Vue.config.productionTip = false;
Vue.config.devtools = false;

const mem = new Map();
let loggedIn = true;
globalThis.localStorage = {
  // the logged-in user, kept out of `mem` so key listings stay the same
  getItem: (k) =>
    k === "userKey" ? (loggedIn ? '{"key":"abc123"}' : null) : mem.has(k) ? mem.get(k) : null,
  setItem: (k, v) => mem.set(k, String(v)),
  removeItem: (k) => mem.delete(k),
};

// every request lands here; `reply(config)` returns the body or throws
let calls, reply;
api.defaults.adapter = async (config) => {
  calls.push({
    method: config.method,
    url: axios.getUri(config),
    data: config.data ? JSON.parse(config.data) : undefined,
    auth: config.headers.authorization,
  });
  return {
    data: await reply({ ...config, url: axios.getUri(config) }),
    status: 200,
    headers: {},
    config,
  };
};

const initial = structuredClone(Arc.state);
// user.js imports the router, so a stub provides getKey
const User = { getters: { getKey: () => ({ key: "abc123" }) } };
let store;
// a getter as plain data (Vue makes state reactive)
const g = (k) => JSON.parse(JSON.stringify(store.getters[k]));
beforeEach(() => {
  calls = [];
  loggedIn = true;
  reply = () => ({});
  mem.clear();
  store = new Vuex.Store({
    modules: { User, Arc: { ...Arc, state: () => structuredClone(initial) } },
  });
});

const API = "http://localhost:8000/api/arc";
const AUTH = "token abc123";

test("fetchArcRef fires one GET per reference kind", async () => {
  reply = (c) => [c.url];
  await store.dispatch("fetchArcRef");
  assert.deepEqual(calls.map((c) => [c.method, c.url]).sort(), [
    ["get", `${API}/items/`],
    ["get", `${API}/powers/`],
  ]);
});

test("fetchArcRef stores powers and items under arcRef", async () => {
  reply = (c) => [c.url];
  const ref = await store.dispatch("fetchArcRef");
  assert.deepEqual(g("arcRef"), {
    powers: [`${API}/powers/`],
    items: [`${API}/items/`],
  });
  assert.equal(ref, store.getters.arcRef);
});

test("a second fetchArcRef fires no request", async () => {
  await store.dispatch("fetchArcRef");
  calls = [];
  await store.dispatch("fetchArcRef");
  assert.equal(calls.length, 0);
});

test("reference GETs send no auth header", async () => {
  await store.dispatch("fetchArcRef");
  assert.deepEqual(
    calls.map((c) => c.auth),
    [undefined, undefined]
  );
});

test("logged out, an authed call sends no authorization header", async () => {
  loggedIn = false;
  await store.dispatch("fetchArcCharacters");
  assert.equal(calls[0].auth, undefined);
});

test("fetchArcCharacters GETs the list with the token and stores it", async () => {
  reply = () => [{ id: 1 }, { id: 2 }];
  await store.dispatch("fetchArcCharacters");
  assert.deepEqual(calls, [
    { method: "get", url: `${API}/characters/`, data: undefined, auth: AUTH },
  ]);
  assert.deepEqual(g("arcCharacters"), [{ id: 1 }, { id: 2 }]);
});

test("fetchArcCharacter GETs one character with the token and stores it", async () => {
  reply = () => ({ id: 7, name: "Vex" });
  await store.dispatch("fetchArcCharacter", "7");
  assert.deepEqual(calls, [
    { method: "get", url: `${API}/characters/7/`, data: undefined, auth: AUTH },
  ]);
  assert.deepEqual(g("arcCharacter"), { id: 7, name: "Vex" });
});

test("fetching another character clears the old one before the reply", async () => {
  store.commit("setArcCharacter", { id: 1 });
  let seen;
  reply = () => {
    seen = g("arcCharacter");
    return { id: 2 };
  };
  await store.dispatch("fetchArcCharacter", "2");
  assert.equal(seen, null);
});

test("refetching the same character keeps it shown until the reply", async () => {
  store.commit("setArcCharacter", { id: 2, name: "old" });
  let seen;
  reply = () => {
    seen = g("arcCharacter");
    return { id: 2 };
  };
  await store.dispatch("fetchArcCharacter", "2");
  assert.deepEqual(seen, { id: 2, name: "old" });
});

test("createArcCharacter POSTs with the token and returns the server copy", async () => {
  reply = () => ({ id: 9, name: "New" });
  const made = await store.dispatch("createArcCharacter", { name: "New" });
  assert.deepEqual(calls, [
    {
      method: "post",
      url: `${API}/characters/`,
      data: { name: "New" },
      auth: AUTH,
    },
  ]);
  assert.deepEqual(made, { id: 9, name: "New" });
});

test("a save PATCHes only the changed fields with the token", async () => {
  store.commit("setArcCharacter", { id: 3, name: "A", hp: 5 });
  await store.dispatch("saveArcCharacter", { hp: 4 });
  assert.deepEqual(calls, [
    {
      method: "patch",
      url: `${API}/characters/3/`,
      data: { hp: 4 },
      auth: AUTH,
    },
  ]);
});

test("a save patches state before the server answers", async () => {
  store.commit("setArcCharacter", { id: 3, name: "A", hp: 5 });
  let seen;
  reply = () => {
    seen = g("arcCharacter");
    return {};
  };
  await store.dispatch("saveArcCharacter", { hp: 4 });
  assert.deepEqual(seen, { id: 3, name: "A", hp: 4 });
});

test("a successful save keeps the server copy and returns true", async () => {
  store.commit("setArcCharacter", { id: 3, name: "A", hp: 5 });
  reply = () => ({ id: 3, name: "A", hp: 4, updated: "now" });
  const ok = await store.dispatch("saveArcCharacter", { hp: 4 });
  assert.equal(ok, true);
  assert.deepEqual(g("arcCharacter"), {
    id: 3,
    name: "A",
    hp: 4,
    updated: "now",
  });
});

test("a failed save refetches and returns false", async () => {
  store.commit("setArcCharacter", { id: 3, name: "A", hp: 5 });
  reply = (c) => {
    if (c.method === "patch") throw new Error("500");
    return { id: 3, name: "A", hp: 5 };
  };
  const ok = await store.dispatch("saveArcCharacter", { hp: 4 });
  assert.equal(ok, false);
  assert.deepEqual(
    calls.map((c) => [c.method, c.url, c.auth]),
    [
      ["patch", `${API}/characters/3/`, AUTH],
      ["get", `${API}/characters/3/`, AUTH],
    ]
  );
  assert.deepEqual(g("arcCharacter"), { id: 3, name: "A", hp: 5 });
});

test("a failed save whose refetch also fails still returns false", async () => {
  store.commit("setArcCharacter", { id: 3, hp: 5 });
  reply = () => {
    throw new Error("offline");
  };
  const ok = await store.dispatch("saveArcCharacter", { hp: 4 });
  assert.equal(ok, false);
  // pins current behavior: the unsaved edit stays on screen when the refetch fails
  assert.deepEqual(g("arcCharacter"), { id: 3, hp: 4 });
});

test("deleteArcCharacter DELETEs with the token", async () => {
  await store.dispatch("deleteArcCharacter", 4);
  assert.deepEqual(calls, [
    {
      method: "delete",
      url: `${API}/characters/4/`,
      data: undefined,
      auth: AUTH,
    },
  ]);
});

test("deleteArcCharacter removes it from the list", async () => {
  store.commit("setArcCharacters", [{ id: 4 }, { id: 5 }]);
  await store.dispatch("deleteArcCharacter", 4);
  assert.deepEqual(g("arcCharacters"), [{ id: 5 }]);
});

test("deleteArcCharacter removes its roll log arc-log-<id>", async () => {
  localStorage.setItem("arc-log-4", "[]");
  localStorage.setItem("arc-log-5", "[]");
  await store.dispatch("deleteArcCharacter", 4);
  assert.deepEqual([...mem.keys()], ["arc-log-5"]);
});
