// Pins the Gamma World store (modules/character.js): URLs, token header and
// how each call changes state.character, before RF-011..RF-014 rewrite it.
// The API is stubbed at api.defaults.adapter; setTimeout is mocked.
import { test, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import Vue from "vue";
import Vuex from "vuex";
import axios from "axios";
import Character from "./character.js";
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

const initial = structuredClone(Character.state);
// user.js imports the router, so a stub provides getKey
const User = { getters: { getKey: () => ({ key: "abc123" }) } };
let store;
// a getter as plain data (Vue makes state reactive)
const g = (k) => JSON.parse(JSON.stringify(store.getters[k]));
beforeEach(() => {
  calls = [];
  reply = () => ({});
  mock.timers.enable({ apis: ["setTimeout"] });
  store = new Vuex.Store({
    modules: {
      User,
      Character: { ...Character, state: () => structuredClone(initial) },
    },
  });
});
afterEach(() => mock.timers.reset());

const API = "http://localhost:8000/api/gamma-world";
const AUTH = "token abc123";
const key = "abc123";
const req = (method, url, data) => ({ method, url, data, auth: AUTH });
// a character on the sheet with one of each list
const sheet = () =>
  store.commit("setCharacter", {
    id: 1,
    name: "Zed",
    inventory_items: [{ id: 10, name: "rope" }],
    gear: [{ id: 20, name: "shield", ac_bonus: 1, equipped: true }],
    weapons: [{ id: 30, name: "club" }],
  });

// catalogs: fetched once, no token

for (const [action, path, getter] of [
  ["fetchCatalog", "catalog", "catalog"],
  ["fetchOmegaCatalog", "omega-cards", "omegaCatalog"],
  ["fetchAlphaCatalog", "alpha-cards", "alphaCatalog"],
]) {
  test(`${action} GETs /api/gamma-world/${path}/ without a token and stores it`, async () => {
    reply = () => [{ id: 1 }];
    const got = await store.dispatch(action);
    assert.deepEqual(calls, [
      {
        method: "get",
        url: `${API}/${path}/`,
        data: undefined,
        auth: undefined,
      },
    ]);
    assert.deepEqual(g(getter), [{ id: 1 }]);
    assert.equal(got, store.getters[getter]);
  });

  test(`a second ${action} fires no request`, async () => {
    reply = () => [{ id: 1 }];
    await store.dispatch(action);
    calls = [];
    await store.dispatch(action);
    assert.equal(calls.length, 0);
  });

  test(`an empty ${action} reply is fetched again next time`, async () => {
    reply = () => [];
    await store.dispatch(action);
    await store.dispatch(action);
    // pins current behavior: the cache test is `.length`, so an empty catalog is never cached
    assert.equal(calls.length, 2);
  });
}

// characters

test("fetchCharacters GETs the list with the token and stores it", async () => {
  reply = () => [{ id: 1 }, { id: 2 }];
  await store.dispatch("fetchCharacters", key);
  assert.deepEqual(calls, [req("get", `${API}/characters/`)]);
  assert.deepEqual(g("allCharacters"), [{ id: 1 }, { id: 2 }]);
});

test("character sheet calls send Accept: application/json", async () => {
  let accept;
  reply = (c) => {
    accept = c.headers.get("accept");
    return [];
  };
  await store.dispatch("fetchCharacters", key);
  assert.equal(accept, "application/json");
});

test("fetchCharacter GETs one character with the token and stores it", async () => {
  reply = () => ({ id: 5, gear: [] });
  await store.dispatch("fetchCharacter", { key, id: 5 });
  assert.deepEqual(calls, [req("get", `${API}/characters/5/`)]);
  assert.deepEqual(g("char"), { id: 5, gear: [] });
});

test("fetchCharacter sets gearAc to the equipped gear's AC bonus", async () => {
  reply = () => ({
    id: 5,
    gear: [
      { ac_bonus: 2, equipped: true },
      { ac_bonus: 3, equipped: false },
      { ac_bonus: 1, equipped: true },
    ],
  });
  await store.dispatch("fetchCharacter", { key, id: 5 });
  assert.equal(store.getters.gearAc, 3);
});

test("updateCharacter PUTs the whole sheet with the token", async () => {
  reply = () => ({ id: 5 });
  await store.dispatch("updateCharacter", { key, id: 5, data: { name: "Q" } });
  assert.deepEqual(calls, [req("put", `${API}/characters/5/`, { name: "Q" })]);
});

test("updateCharacter replaces the character with the server copy", async () => {
  sheet();
  reply = () => ({ id: 1, name: "Q" });
  const r = await store.dispatch("updateCharacter", { key, id: 1, data: {} });
  assert.deepEqual(
    [g("char"), r.data],
    [
      { id: 1, name: "Q" },
      { id: 1, name: "Q" },
    ]
  );
});

test("updateCharacter leaves gearAc as it was", async () => {
  store.commit("setGearAC", 4);
  reply = () => ({ id: 1, gear: [] });
  await store.dispatch("updateCharacter", { key, id: 1, data: {} });
  // pins current behavior: only fetchCharacter recomputes gearAc, not a save
  assert.equal(store.getters.gearAc, 4);
});

test("updateCharacter flags success for 2 seconds", async () => {
  reply = () => ({ id: 5 });
  await store.dispatch("updateCharacter", { key, id: 5, data: {} });
  const during = g("editStatus");
  mock.timers.tick(2000);
  assert.deepEqual(
    [during, g("editStatus")],
    [
      { id: 5, status: true },
      { status: false, id: false },
    ]
  );
});

test("a failed updateCharacter rejects and leaves the flag off", async () => {
  sheet();
  reply = () => {
    throw new Error("500");
  };
  await assert.rejects(
    store.dispatch("updateCharacter", { key, id: 1, data: {} })
  );
  assert.deepEqual(g("editStatus"), { status: false, id: false });
});

test("a refused updateCharacter reloads the saved character and rejects with the refusal", async () => {
  sheet();
  store.commit("setCharacter", { ...store.state.Character.character, hp: 999 });
  reply = (c) => {
    if (c.method === "put")
      throw Object.assign(new Error("400"), {
        response: { status: 400, data: { hp: ["Too high."] } },
      });
    return { id: 1, hp: 12, gear: [] };
  };
  // the sheet's id comes from the route, so it is a string
  await assert.rejects(
    store.dispatch("updateCharacter", { key, id: "1", data: { hp: 999 } }),
    (e) => e.response.data.hp[0] === "Too high."
  );
  assert.equal(g("char").hp, 12);
});

test("a refused save of a character no longer shown does not reload it", async () => {
  sheet();
  reply = () => {
    throw new Error("500");
  };
  await assert.rejects(
    store.dispatch("updateCharacter", { key, id: 2, data: {} })
  );
  assert.deepEqual(
    calls.map((c) => c.method),
    ["put"]
  );
});

test("a late reload does not replace the sheet opened meanwhile", async () => {
  sheet();
  reply = (c) => {
    if (c.method === "put") throw new Error("500");
    // sheet 2 lands while sheet 1 is still reloading
    store.commit("setCharacter", { id: 2, gear: [] });
    return { id: 1, gear: [] };
  };
  await assert.rejects(
    store.dispatch("updateCharacter", { key, id: 1, data: {} })
  );
  assert.equal(g("char").id, 2);
});

test("deleteCharacter DELETEs with the token and drops it from the list", async () => {
  store.commit("setCharacters", [{ id: 1 }, { id: 2 }]);
  await store.dispatch("deleteCharacter", { key, id: 1 });
  assert.deepEqual(calls, [req("delete", `${API}/characters/1/`)]);
  assert.deepEqual(g("allCharacters"), [{ id: 2 }]);
});

// inventory, gear and weapons: same shape, different lists

for (const { name, path, list, add, update, del, reset } of [
  {
    name: "inventory",
    path: "inventory-items",
    list: "inventory_items",
    add: "addInventory",
    update: "updateInventory",
    del: "deleteInventory",
    reset: { status: false, id: 0 },
  },
  {
    name: "gear",
    path: "gear",
    list: "gear",
    add: "addGear",
    update: "updateGear",
    del: "deleteGear",
    reset: { status: false, id: 0 },
  },
  {
    name: "weapon",
    path: "weapons",
    list: "weapons",
    add: "addWeapon",
    update: "updateWeapon",
    del: "deleteWeapon",
    reset: null, // weapons don't touch the success flag
  },
]) {
  const oldId = { inventory_items: 10, gear: 20, weapons: 30 }[list];
  // a weapon change refetches the sheet for its basic attacks
  const after = () =>
    name === "weapon" ? [req("get", `${API}/characters/1/`)] : [];

  test(`${add} POSTs with the token and appends the server copy`, async () => {
    sheet();
    reply = () => ({ id: 99, name: "new" });
    const r = await store.dispatch(add, { key, data: { name: "new" } });
    assert.deepEqual(calls, [
      req("post", `${API}/${path}/`, { name: "new" }),
      ...after(),
    ]);
    assert.deepEqual(
      g("char")[list].map((x) => x.id),
      [oldId, 99]
    );
    assert.deepEqual(r.data, { id: 99, name: "new" });
  });

  test(`${update} PUTs with the token and swaps in the server copy`, async () => {
    sheet();
    reply = () => ({ id: oldId, name: "renamed" });
    const r = await store.dispatch(update, {
      key,
      id: oldId,
      data: { name: "renamed" },
    });
    assert.deepEqual(calls, [
      req("put", `${API}/${path}/${oldId}/`, { name: "renamed" }),
      ...after(),
    ]);
    assert.deepEqual(g("char")[list], [{ id: oldId, name: "renamed" }]);
    assert.deepEqual(r.data, { id: oldId, name: "renamed" });
  });

  if (reset) {
    test(`${update} flags success for 2 seconds`, async () => {
      sheet();
      reply = () => ({ id: oldId });
      await store.dispatch(update, { key, id: oldId, data: {} });
      const during = g("editStatus");
      mock.timers.tick(2000);
      assert.deepEqual(
        [during, g("editStatus")],
        [{ id: oldId, status: true }, reset]
      );
    });
  } else {
    test(`${update} leaves the success flag alone`, async () => {
      sheet();
      reply = () => ({ id: oldId });
      await store.dispatch(update, { key, id: oldId, data: {} });
      assert.deepEqual(g("editStatus"), { status: false });
    });
  }

  test(`${del} DELETEs with the token and drops it from the ${name} list`, async () => {
    sheet();
    await store.dispatch(del, { key, id: oldId });
    assert.deepEqual(calls, [
      req("delete", `${API}/${path}/${oldId}/`),
      ...after(),
    ]);
    assert.deepEqual(g("char")[list], []);
  });
}

test("a weapon change takes the new derived and nothing else", async () => {
  sheet();
  reply = (c) =>
    c.method === "get" ? { id: 1, name: "server", derived: { n: 1 } } : "";
  await store.dispatch("deleteWeapon", { id: 30 });
  assert.deepEqual(g("char").derived, { n: 1 });
  assert.notEqual(g("char").name, "server");
});

test("encounterDerived POSTs the encounter state and saves nothing", async () => {
  sheet();
  const before = g("char");
  reply = () => ({ speed: 2 });
  const body = { conditions: ["slowed"] };
  const r = await store.dispatch("encounterDerived", { id: 1, body });
  assert.deepEqual(calls, [
    req("post", `${API}/characters/1/encounter-derived/`, body),
  ]);
  assert.deepEqual(r, { speed: 2 });
  assert.deepEqual(g("char"), before);
});

test("deleting gear leaves gearAc as it was", async () => {
  sheet();
  store.commit("setGearAC", 1);
  await store.dispatch("deleteGear", { key, id: 20 });
  // pins current behavior: gearAc only changes on fetchCharacter
  assert.equal(store.getters.gearAc, 1);
});

test("gammaCommand POSTs the command and swaps in the returned character", async () => {
  sheet();
  reply = () => ({
    result: { roll: 7 },
    dice: [7],
    character: { id: 1, name: "Zed", hp: 9, gear: [] },
    log: { id: 3, section: "omega", text: "Omega check: 7." },
  });
  const r = await store.dispatch("gammaCommand", {
    id: "1",
    command: "omega-checks",
    body: {},
  });
  assert.deepEqual(calls, [
    req("post", `${API}/characters/1/omega-checks/`, {}),
  ]);
  assert.equal(r.ok, true);
  assert.equal(r.log.text, "Omega check: 7.");
  assert.equal(g("char").hp, 9);
});

test("a refused gammaCommand returns the server's reason and reloads", async () => {
  sheet();
  reply = (c) => {
    if (c.method === "get") return { id: 1, name: "Saved", gear: [] };
    const e = new Error("400");
    e.response = { status: 400, data: { detail: "No XP (p.32)." } };
    throw e;
  };
  const r = await store.dispatch("gammaCommand", {
    id: "1",
    command: "level-ups",
    body: { rested: true },
  });
  assert.deepEqual(r, { ok: false, problems: ["No XP (p.32)."] });
  assert.equal(g("char").name, "Saved");
});

// RF-129: the create page rolls before there is a character
test("a gammaCommand without an id returns the roll and changes nothing", async () => {
  sheet();
  reply = () => ({ result: { name: "Wen" }, dice: [11] });
  const r = await store.dispatch("gammaCommand", {
    command: "rolls",
    body: { kind: "name" },
  });
  assert.deepEqual(calls, [
    req("post", `${API}/characters/rolls/`, { kind: "name" }),
  ]);
  assert.deepEqual(r, { ok: true, result: { name: "Wen" }, dice: [11] });
  assert.equal(g("char").id, 1);
});

// RF-160: the item tabs show the refusal; an item the server no longer has
// also leaves the list, and deleting one counts as done
for (const [action, list, id] of [
  ["deleteWeapon", "weapons", 30],
  ["updateWeapon", "weapons", 30],
  ["deleteGear", "gear", 20],
  ["updateGear", "gear", 20],
  ["deleteInventory", "inventory_items", 10],
  ["updateInventory", "inventory_items", 10],
]) {
  for (const [status, left] of [
    [404, 0],
    [400, 1],
  ]) {
    test(`${action} refused with ${status} leaves ${left} item`, async () => {
      sheet();
      reply = () => {
        throw Object.assign(new Error(`${status}`), {
          response: { status, data: { detail: "No." } },
        });
      };
      const sent = store.dispatch(action, { key, id, data: {} });
      if (status === 404 && action.startsWith("delete")) await sent;
      else await assert.rejects(sent);
      assert.equal(g("char")[list].length, left);
    });
  }
}
