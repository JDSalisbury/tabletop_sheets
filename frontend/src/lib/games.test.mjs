// Pins today's route -> game mapping (RF-018) before RF-019 moves the URLs.
import { test } from "node:test";
import assert from "node:assert/strict";
import { GAMES, gameFor } from "./games.js";

const cases = {
  "/mork-borg": "mork",
  "/mork-borg/new": "mork",
  "/mork-borg/characters/3": "mork",
  "/arc": "arc",
  "/arc/heroes/1": "arc",
  "/arc/campaigns/1": "arc", // room for the DM panel (F1)
  "/characters": "gamma",
  "/characters/5": "gamma",
  "/create": "gamma",
};

test("gameFor maps each game's paths to it", () => {
  for (const [path, game] of Object.entries(cases))
    assert.equal(gameFor(path, "mork"), game, path);
});

test("shared pages keep the last game", () => {
  for (const path of ["/home", "/about", "/signup"]) {
    assert.equal(gameFor(path, "arc"), "arc", path);
    assert.equal(gameFor(path, ""), "", path);
  }
});

test("looks, storage keys and tabs are unchanged", () => {
  const pick = (f) => Object.fromEntries(GAMES.map((g) => [g.id, f(g)]));
  assert.deepEqual(pick((g) => [g.look, g.lookKey]), {
    mork: ["mork", "mb-theme"],
    arc: ["arc", "arc-theme"],
    gamma: ["gamma", "gw-theme"],
  });
  assert.deepEqual(pick((g) => g.tabs.map((t) => `${t.label} ${t.to}`)), {
    mork: ["Mörk Borg /mork-borg/characters", "Create /mork-borg/new"],
    arc: ["ARC /arc/heroes", "Create /arc/new"],
    gamma: ["Gamma World /characters", "Create /create"],
  });
});
