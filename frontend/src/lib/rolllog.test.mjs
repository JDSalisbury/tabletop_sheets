// The roll log kept by the server play log: latest per section, the 30 cap,
// merge order and the one-time localStorage import. API stubbed at the adapter.
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import rollLog, { add, latest } from "./rolllog.js";
import api from "./api.js";

const mem = new Map();
globalThis.localStorage = {
  getItem: (k) => (mem.has(k) ? mem.get(k) : null),
  setItem: (k, v) => mem.set(k, String(v)),
  removeItem: (k) => mem.delete(k),
};

// a tiny play log: newest first, POST adds one
let server, calls, fail;
api.defaults.adapter = async (config) => {
  const body = config.data && JSON.parse(config.data);
  calls.push([config.method, config.url, body]);
  if (fail(config.method, body)) throw new Error("offline");
  let data = server.slice(0, 30);
  if (config.method === "post") {
    data = { id: server.length + 1, ...body };
    server.unshift(data);
  }
  return { data, status: 200, headers: {}, config };
};

beforeEach(() => {
  mem.clear();
  server = [];
  calls = [];
  fail = () => false;
});

const URL = "/api/arc/characters/7/log/";
const entry = (id, section = "check") => ({
  id,
  section,
  text: `t${id}`,
  kind: "",
});

// the mixin on a bare object, as Vue would run it
function page(...args) {
  const mixin = rollLog(...(args.length ? args : ["arc"]));
  const vm = { $route: { params: { id: "7" } } };
  Object.assign(vm, mixin.data.call(vm));
  for (const [k, f] of Object.entries(mixin.methods)) vm[k] = f.bind(vm);
  vm.latest = () => mixin.computed.latest.call(vm);
  vm.open = () => mixin.created.call(vm);
  return vm;
}
const texts = (list) => list.map((e) => e.text);

test("latest gives the newest entry of each section", () => {
  const log = [entry(4), entry(3, "doom"), entry(2), entry(1, "")];
  assert.deepEqual(latest(log), { check: log[0], doom: log[1] });
});

test("add puts the entry first, keeps 30, never twice", () => {
  let log = [];
  for (let i = 1; i <= 31; i++) log = add(log, entry(i));
  assert.equal(log.length, 30);
  assert.deepEqual([log[0].id, log[29].id], [31, 2]);
  assert.deepEqual(
    add([entry(2), entry(1)], entry(1)).map((e) => e.id),
    [1, 2]
  );
});

test("opening loads the server log", async () => {
  server = [entry(2), entry(1)];
  const vm = page();
  await vm.open();
  assert.deepEqual(calls, [["get", URL, undefined]]);
  assert.deepEqual(texts(vm.log), ["t2", "t1"]);
});

test("a command's entry is merged in first", async () => {
  server = [entry(1)];
  const vm = page();
  await vm.open();
  vm.mergeLog(entry(2, "doom"));
  vm.mergeLog(undefined);
  assert.deepEqual(texts(vm.log), ["t2", "t1"]);
  assert.equal(vm.latest().doom.id, 2);
});

test("a note shows at once and is POSTed in order", async () => {
  const vm = page();
  vm.open();
  vm.note("check", "one", "fail");
  const done = vm.note("health", "two");
  // on screen before the server answers
  assert.deepEqual(texts(vm.log), ["two", "one"]);
  await done;
  assert.deepEqual(calls, [
    ["get", URL, undefined],
    ["post", URL, { section: "check", text: "one", kind: "fail" }],
    ["post", URL, { section: "health", text: "two", kind: "" }],
  ]);
  // and survives the load finishing
  assert.deepEqual(texts(vm.log), ["two", "one"]);
});

test("the local log is imported once, oldest first, then removed", async () => {
  mem.set("arc-log-7", JSON.stringify([entry(0.2), entry(0.1)]));
  const [a, b] = [page(), page()];
  await Promise.all([a.open(), b.open()]);
  assert.deepEqual(
    calls.filter((c) => c[0] === "post").map((c) => c[2].text),
    ["t0.1", "t0.2"]
  );
  assert.equal(mem.has("arc-log-7"), false);
  assert.deepEqual(texts(a.log), ["t0.2", "t0.1"]);
  assert.deepEqual(texts(b.log), ["t0.2", "t0.1"]);
});

test("logKey names the old local log when it differs from the slug", async () => {
  mem.set("mb-log-7", JSON.stringify([entry(0.1)]));
  await page("mork-borg", "mb").open();
  assert.deepEqual(texts(server), ["t0.1"]);
  assert.equal(calls[0][1], "/api/mork-borg/characters/7/log/");
  assert.equal(mem.has("mb-log-7"), false);
});

test("a failed import keeps what wasn't sent, and still shows it", async () => {
  mem.set("arc-log-7", JSON.stringify([entry(0.3), entry(0.2), entry(0.1)]));
  fail = (method, body) => method === "post" && body.text === "t0.2";
  const vm = page();
  await vm.open();
  assert.deepEqual(texts(JSON.parse(mem.get("arc-log-7"))), ["t0.3", "t0.2"]);
  assert.deepEqual(texts(vm.log), ["t0.3", "t0.2", "t0.1"]);
  fail = () => false;
  await page().open();
  assert.deepEqual(texts(server), ["t0.3", "t0.2", "t0.1"]);
  assert.equal(mem.has("arc-log-7"), false);
});

test("offline, the page still opens and notes still show", async () => {
  fail = () => true;
  const vm = page();
  await vm.open();
  await vm.note("check", "one");
  assert.deepEqual(texts(vm.log), ["one"]);
});
