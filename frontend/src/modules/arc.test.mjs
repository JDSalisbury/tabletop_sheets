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
    k === "userKey"
      ? loggedIn
        ? '{"key":"abc123"}'
        : null
      : mem.has(k)
      ? mem.get(k)
      : null,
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
    ["get", `${API}/rules/`],
  ]);
});

test("fetchArcRef stores powers and items under arcRef", async () => {
  reply = (c) => [c.url];
  const ref = await store.dispatch("fetchArcRef");
  assert.deepEqual(g("arcRef"), {
    powers: [`${API}/powers/`],
    items: [`${API}/items/`],
    rules: [`${API}/rules/`],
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
    [undefined, undefined, undefined]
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

test("a successful save keeps the server copy", async () => {
  store.commit("setArcCharacter", { id: 3, name: "A", hp: 5 });
  reply = () => ({ id: 3, name: "A", hp: 4, updated: "now" });
  await store.dispatch("saveArcCharacter", { hp: 4 });
  assert.deepEqual(g("arcCharacter"), {
    id: 3,
    name: "A",
    hp: 4,
    updated: "now",
  });
});

test("a refused save refetches and rejects with the refusal", async () => {
  store.commit("setArcCharacter", { id: 3, name: "A", hp: 5 });
  reply = (c) => {
    if (c.method === "patch")
      throw Object.assign(new Error("400"), {
        response: { status: 400, data: { hp: ["Too high."] } },
      });
    return { id: 3, name: "A", hp: 5 };
  };
  await assert.rejects(
    store.dispatch("saveArcCharacter", { hp: 4 }),
    (e) => e.response.data.hp[0] === "Too high."
  );
  assert.deepEqual(
    calls.map((c) => [c.method, c.url, c.auth]),
    [
      ["patch", `${API}/characters/3/`, AUTH],
      ["get", `${API}/characters/3/`, AUTH],
    ]
  );
  assert.deepEqual(g("arcCharacter"), { id: 3, name: "A", hp: 5 });
});

test("a failed save whose refetch also fails still rejects with the first error", async () => {
  store.commit("setArcCharacter", { id: 3, hp: 5 });
  reply = () => {
    throw new Error("offline");
  };
  await assert.rejects(
    store.dispatch("saveArcCharacter", { hp: 4 }),
    (e) => !e.response && e.message === "offline"
  );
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

const reply200 = {
  result: { result: "success" },
  dice: [{ sides: 20, rolls: [4] }],
  character: { id: 3, hp: 4 },
  log: { id: 11, text: "Skill check: success" },
};
const check = { id: 3, command: "checks", body: { skill: "fight" } };

test("arcCommand POSTs the body to the character's command URL", async () => {
  store.commit("setArcCharacter", { id: 3, hp: 5 });
  reply = () => reply200;
  await store.dispatch("arcCommand", check);
  assert.deepEqual(calls, [
    {
      method: "post",
      url: `${API}/characters/3/checks/`,
      data: { skill: "fight" },
      auth: AUTH,
    },
  ]);
});

test("arcCommand replaces the character and returns result, dice, log", async () => {
  // `stale` is not in the server's copy, so it must not survive
  store.commit("setArcCharacter", { id: 3, hp: 5, stale: true });
  reply = () => reply200;
  const out = await store.dispatch("arcCommand", { ...check, id: "3" });
  const { result, dice, log } = reply200;
  assert.deepEqual(out, { ok: true, result, dice, log });
  assert.deepEqual(g("arcCharacter"), { id: 3, hp: 4 });
});

test("a late arcCommand reply doesn't replace another character", async () => {
  store.commit("setArcCharacter", { id: 3 });
  reply = () => {
    store.commit("setArcCharacter", { id: 8 });
    return reply200;
  };
  await store.dispatch("arcCommand", check);
  assert.deepEqual(g("arcCharacter"), { id: 8 });
});

test("a refused arcCommand (400) refetches and returns { ok: false }", async () => {
  store.commit("setArcCharacter", { id: 3, hp: 5 });
  reply = (c) => {
    if (c.method === "post")
      throw Object.assign(new Error("400"), {
        response: { status: 400, data: { problems: ["no Blood left"] } },
      });
    return { id: 3, hp: 2 };
  };
  const out = await store.dispatch("arcCommand", check);
  assert.deepEqual(out, { ok: false, problems: ["no Blood left"] });
  assert.deepEqual(
    calls.map((c) => [c.method, c.url]),
    [
      ["post", `${API}/characters/3/checks/`],
      ["get", `${API}/characters/3/`],
    ]
  );
  assert.deepEqual(g("arcCharacter"), { id: 3, hp: 2 });
});

test("arcCommand with no id posts to the collection and stores nothing", async () => {
  store.commit("setArcCharacter", { id: 3 });
  reply = () => ({ result: 12, dice: [] });
  const out = await store.dispatch("arcCommand", {
    command: "rolls",
    body: { kind: "power" },
  });
  assert.deepEqual(out, { ok: true, result: 12, dice: [] });
  assert.deepEqual(
    calls.map((c) => [c.method, c.url, c.data]),
    [["post", `${API}/characters/rolls/`, { kind: "power" }]]
  );
  assert.deepEqual(g("arcCharacter"), { id: 3 });
});

test("a failed arcCommand with no id returns { ok: false } without a refetch", async () => {
  reply = () => {
    throw new Error("offline");
  };
  const out = await store.dispatch("arcCommand", { command: "drafts" });
  assert.deepEqual(out, { ok: false, problems: [] });
  assert.equal(calls.length, 1);
});

test("arcCommand flattens field errors into problems", async () => {
  reply = () => {
    const data = { skill: ["Required."], approach: ["Not a choice."] };
    throw Object.assign(new Error("400"), { response: { status: 400, data } });
  };
  const out = await store.dispatch("arcCommand", { command: "drafts" });
  assert.deepEqual(out.problems, ["Required.", "Not a choice."]);
});

test("arcCommand rejects a command that isn't a plain path", async () => {
  for (const command of ["../x", "checks?x=1"]) {
    const out = await store.dispatch("arcCommand", { id: 3, command });
    assert.deepEqual(out, { ok: false, problems: ["Unknown command"] });
  }
  assert.deepEqual(calls, []);
});

test("arcCommand gives no problems for a 500 or an HTML 404", async () => {
  for (const response of [
    { status: 500, data: { detail: "boom" } },
    { status: 404, data: "<!doctype html><h1>Not Found</h1>" },
  ]) {
    reply = () => {
      throw Object.assign(new Error("fail"), { response });
    };
    const out = await store.dispatch("arcCommand", { command: "drafts" });
    assert.deepEqual(out, { ok: false, problems: [] });
  }
});
