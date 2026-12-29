// Pins the route table, old -> new redirects and gameFor() (RF-018, RF-019).
import { test } from "node:test";
import assert from "node:assert/strict";
import { GAMES, ROUTES, REDIRECTS, gameFor, tabExact } from "./games.js";

const cases = {
  "/mork-borg": "mork",
  "/mork-borg/characters": "mork",
  "/mork-borg/characters/new": "mork",
  "/mork-borg/characters/3": "mork",
  "/arc": "arc",
  "/arc/characters/1": "arc",
  "/arc/campaigns/1": "arc", // room for the DM panel (F1)
  "/gamma-world": "gamma",
  "/gamma-world/characters": "gamma",
  "/gamma-world/characters/new": "gamma",
  "/gamma-world/characters/5": "gamma",
  "/gamma-world/campaigns/1": "gamma",
};

test("gameFor maps each game's paths to it", () => {
  for (const [path, game] of Object.entries(cases))
    assert.equal(gameFor(path, "mork"), game, path);
});

test("gameFor matches whole path segments", () => {
  for (const path of ["/archive", "/arcade/1", "/mork-borgs", "/gamma-worlds"])
    assert.equal(gameFor(path, "x"), "x", path);
});

test("shared pages keep the last game", () => {
  for (const path of ["/home", "/about", "/signup"]) {
    assert.equal(gameFor(path, "arc"), "arc", path);
    assert.equal(gameFor(path, ""), "", path);
  }
});

test("looks and storage keys are unchanged", () => {
  assert.deepEqual(
    Object.fromEntries(GAMES.map((g) => [g.id, [g.look, g.lookKey]])),
    {
      mork: ["mork", "mb-theme"],
      arc: ["arc", "arc-theme"],
      gamma: ["gamma", "gw-theme"],
    }
  );
});

test("tabs", () => {
  assert.deepEqual(
    Object.fromEntries(
      GAMES.map((g) => [g.id, g.tabs.map((t) => `${t.label} ${t.to}`)])
    ),
    {
      mork: [
        "Mörk Borg /mork-borg/characters",
        "Create /mork-borg/characters/new",
      ],
      arc: ["ARC /arc/characters", "Create /arc/characters/new"],
      gamma: [
        "Gamma World /gamma-world/characters",
        "Create /gamma-world/characters/new",
      ],
    }
  );
});

test("routes: list, new before :id, per game", () => {
  const paths = ROUTES.map((r) => r.path);
  for (const slug of ["gamma-world", "mork-borg", "arc"]) {
    const p = `/${slug}/characters`;
    assert.deepEqual(
      paths.filter((x) => x.startsWith(p)),
      [p, `${p}/new`, `${p}/:id`]
    );
  }
  assert.equal(paths.length, 9);
  assert.equal(new Set(ROUTES.map((r) => r.name)).size, 9);
});

test("every old URL redirects to its new URL", () => {
  assert.deepEqual(
    REDIRECTS.map((r) => [r.from, r.to]),
    [
      ["/mork-borg", "/mork-borg/characters"],
      ["/mork-borg/new", "/mork-borg/characters/new"],
      ["/arc", "/arc/characters"],
      ["/arc/heroes", "/arc/characters"],
      ["/arc/heroes/:id", "/arc/characters/:id"],
      ["/arc/new", "/arc/characters/new"],
      ["/gamma-world", "/gamma-world/characters"],
      ["/characters", "/gamma-world/characters"],
      ["/characters/:id", "/gamma-world/characters/:id"],
      ["/create", "/gamma-world/characters/new"],
      ["/play/:id", "/gamma-world/characters/:id"],
    ]
  );
});

test("a redirect always lands on a real route", () => {
  const live = new Set(ROUTES.map((r) => r.path));
  for (const r of REDIRECTS) assert.ok(live.has(r.to), r.to);
});

// vue-router's link match: exact = same path, else path or a parent of it
const lit = (g, path) =>
  g.tabs
    .filter((t) =>
      tabExact(g, t, path)
        ? path === t.to
        : path === t.to || path.startsWith(t.to + "/")
    )
    .map((t) => t.label);

test("only the right tab lights on list, new and sheet pages", () => {
  for (const g of GAMES) {
    const [list, create] = g.tabs;
    assert.deepEqual(lit(g, list.to), [list.label], list.to);
    assert.deepEqual(lit(g, create.to), [create.label], create.to);
    assert.deepEqual(lit(g, `${list.to}/7`), [list.label], "sheet");
  }
});
