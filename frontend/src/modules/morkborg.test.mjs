// Pins the MÖRK BORG store (URLs, auth header, getters, optimistic save) before
// RF-011..RF-014 rewrite it. The API is stubbed at api.defaults.adapter.
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import Vue from "vue";
import Vuex from "vuex";
import axios from "axios";
import MorkBorg from "./morkborg.js";
import api from "../lib/api.js";

Vue.use(Vuex);
Vue.config.productionTip = false;
Vue.config.devtools = false;

const mem = new Map();
globalThis.localStorage = {
  // the logged-in user, kept out of `mem` so key listings stay the same
  getItem: (k) =>
    k === "userKey" ? '{"key":"abc123"}' : mem.has(k) ? mem.get(k) : null,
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

const initial = structuredClone(MorkBorg.state);
// user.js imports the router, so a stub provides getKey
const User = { getters: { getKey: () => ({ key: "abc123" }) } };
let store;
// a getter as plain data (Vue makes state reactive)
const g = (k) => JSON.parse(JSON.stringify(store.getters[k]));
beforeEach(() => {
  calls = [];
  reply = () => ({});
  mem.clear();
  store = new Vuex.Store({
    modules: {
      User,
      MorkBorg: { ...MorkBorg, state: () => structuredClone(initial) },
    },
  });
});

const API = "http://localhost:8000/api/mork-borg";
const AUTH = "token abc123";

test("fetchMbRef fires one GET per reference kind", async () => {
  reply = (c) => [c.url];
  await store.dispatch("fetchMbRef");
  assert.deepEqual(calls.map((c) => [c.method, c.url]).sort(), [
    ["get", `${API}/classes/`],
    ["get", `${API}/items/`],
    ["get", `${API}/scrolls/`],
    ["get", `${API}/tables/`],
  ]);
});

test("fetchMbRef stores classes, items, scrolls and tables under mbRef", async () => {
  reply = (c) => [c.url];
  const ref = await store.dispatch("fetchMbRef");
  assert.deepEqual(g("mbRef"), {
    classes: [`${API}/classes/`],
    items: [`${API}/items/`],
    scrolls: [`${API}/scrolls/`],
    tables: [`${API}/tables/`],
  });
  assert.equal(ref, store.getters.mbRef);
});

test("a second fetchMbRef fires no request", async () => {
  await store.dispatch("fetchMbRef");
  calls = [];
  await store.dispatch("fetchMbRef");
  assert.equal(calls.length, 0);
});

test("reference GETs send no auth header", async () => {
  await store.dispatch("fetchMbRef");
  assert.deepEqual(
    calls.map((c) => c.auth),
    [undefined, undefined, undefined, undefined]
  );
});

test("fetchMbCharacters GETs the list with the token and stores it", async () => {
  reply = () => [{ id: 1 }, { id: 2 }];
  await store.dispatch("fetchMbCharacters");
  assert.deepEqual(calls, [
    { method: "get", url: `${API}/characters/`, data: undefined, auth: AUTH },
  ]);
  assert.deepEqual(g("mbCharacters"), [{ id: 1 }, { id: 2 }]);
});

test("fetchMbCharacter GETs one character with the token and stores it", async () => {
  reply = () => ({ id: 7, name: "Vex" });
  await store.dispatch("fetchMbCharacter", "7");
  assert.deepEqual(calls, [
    { method: "get", url: `${API}/characters/7/`, data: undefined, auth: AUTH },
  ]);
  assert.deepEqual(g("mbCharacter"), { id: 7, name: "Vex" });
});

test("fetching another character clears the old one before the reply", async () => {
  store.commit("setMbCharacter", { id: 1 });
  let seen;
  reply = () => {
    seen = g("mbCharacter");
    return { id: 2 };
  };
  await store.dispatch("fetchMbCharacter", "2");
  assert.equal(seen, null);
});

test("refetching the same character keeps it shown until the reply", async () => {
  store.commit("setMbCharacter", { id: 2, name: "old" });
  let seen;
  reply = () => {
    seen = g("mbCharacter");
    return { id: 2 };
  };
  await store.dispatch("fetchMbCharacter", "2");
  assert.deepEqual(seen, { id: 2, name: "old" });
});

test("createMbCharacter POSTs with the token and returns the server copy", async () => {
  reply = () => ({ id: 9, name: "New" });
  const made = await store.dispatch("createMbCharacter", { name: "New" });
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
  store.commit("setMbCharacter", { id: 3, name: "A", hp: 5 });
  await store.dispatch("saveMbCharacter", { hp: 4 });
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
  store.commit("setMbCharacter", { id: 3, name: "A", hp: 5 });
  let seen;
  reply = () => {
    seen = g("mbCharacter");
    return {};
  };
  await store.dispatch("saveMbCharacter", { hp: 4 });
  assert.deepEqual(seen, { id: 3, name: "A", hp: 4 });
});

test("a successful save keeps the server copy", async () => {
  store.commit("setMbCharacter", { id: 3, name: "A", hp: 5 });
  reply = () => ({ id: 3, name: "A", hp: 4, updated: "now" });
  await store.dispatch("saveMbCharacter", { hp: 4 });
  assert.deepEqual(g("mbCharacter"), {
    id: 3,
    name: "A",
    hp: 4,
    updated: "now",
  });
});

test("a refused save refetches and rejects with the refusal", async () => {
  store.commit("setMbCharacter", { id: 3, name: "A", hp: 5 });
  reply = (c) => {
    if (c.method === "patch")
      throw Object.assign(new Error("400"), {
        response: { status: 400, data: { hp: ["Too high."] } },
      });
    return { id: 3, name: "A", hp: 5 };
  };
  await assert.rejects(
    store.dispatch("saveMbCharacter", { hp: 4 }),
    (e) => e.response.data.hp[0] === "Too high."
  );
  assert.deepEqual(
    calls.map((c) => [c.method, c.url, c.auth]),
    [
      ["patch", `${API}/characters/3/`, AUTH],
      ["get", `${API}/characters/3/`, AUTH],
    ]
  );
  assert.deepEqual(g("mbCharacter"), { id: 3, name: "A", hp: 5 });
});

test("a failed save whose refetch also fails still rejects with the first error", async () => {
  store.commit("setMbCharacter", { id: 3, hp: 5 });
  reply = () => {
    throw new Error("offline");
  };
  await assert.rejects(
    store.dispatch("saveMbCharacter", { hp: 4 }),
    (e) => !e.response && e.message === "offline"
  );
  // pins current behavior: the unsaved edit stays on screen when the refetch fails
  assert.deepEqual(g("mbCharacter"), { id: 3, hp: 4 });
});

test("deleteMbCharacter DELETEs with the token", async () => {
  await store.dispatch("deleteMbCharacter", 4);
  assert.deepEqual(calls, [
    {
      method: "delete",
      url: `${API}/characters/4/`,
      data: undefined,
      auth: AUTH,
    },
  ]);
});

test("deleteMbCharacter removes it from the list", async () => {
  store.commit("setMbCharacters", [{ id: 4 }, { id: 5 }]);
  await store.dispatch("deleteMbCharacter", 4);
  assert.deepEqual(g("mbCharacters"), [{ id: 5 }]);
});

test("deleteMbCharacter removes its roll log mb-log-<id>", async () => {
  localStorage.setItem("mb-log-4", "[]");
  localStorage.setItem("mb-log-5", "[]");
  await store.dispatch("deleteMbCharacter", 4);
  assert.deepEqual([...mem.keys()], ["mb-log-5"]);
});
