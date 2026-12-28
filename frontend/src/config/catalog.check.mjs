// Run: node src/config/catalog.check.mjs
import assert from "node:assert/strict";
import { startingGearRolls, itemsForRolls, junkRoll } from "./catalog.js";
import { statsRoll } from "./config.js";

const seq = (...v) => { let i = 0; return () => v[i++ % v.length]; };
const d = (n, sides) => (n - 1) / sides + 0.0001; // value that rolls n on a die

// 3d6 for unassigned abilities (p.30): 3..18
assert.equal(statsRoll(() => 0), 3);
assert.equal(statsRoll(() => 0.999), 18);

// 1d4+1 rolls; trading the explorer's kit adds one (p.75)
assert.equal(startingGearRolls({ random: seq(d(1, 4), d(5, 20)) }).rolls, 2);
assert.equal(startingGearRolls({ tradeKit: true, random: seq(d(4, 4), d(5, 20)) }).rolls, 6);

// a 20 rolls twice more; a 1 gives two junk rolls
const r = startingGearRolls({ random: seq(d(1, 4), d(20, 20), d(1, 20), d(3, 10), d(7, 10), d(10, 10), d(10, 10), d(8, 20), d(14, 20)) });
assert.deepEqual(r.results.map((x) => x.d20), [20, 1, 8, 14]);
assert.deepEqual(r.results[1].junk, ["3-7", "10-10"]);
assert.equal(junkRoll(seq(d(8, 10), d(4, 10))), "8-4");

const catalog = [
  { name: "Tent", kind: "gear", starting_roll: 8 },
  { name: "Fuel, 1 gallon", kind: "gear", starting_roll: 14, quantity: 5 },
  { name: "Toy dump truck", kind: "junk", junk_roll: "3-6" },
  { name: "Board game", kind: "junk", junk_roll: "3-7" },
  { name: "Weed whacker", kind: "junk", junk_roll: "10-10" },
];
assert.deepEqual(itemsForRolls(r.results, catalog).map((c) => c.name), ["Board game", "Weed whacker", "Tent", "Fuel, 1 gallon"]);
console.log("catalog ok");

import { carrying, speedOf } from "./encounter.js";
import { randomPersonality, PERSONALITY, portraitPrompt, sheetPortraitPrompt } from "./roleplay.js";
import { randomName } from "../components/createGWC/createGWC.js";
{
  // carrying (p.77): normal load = STR x 10; lift 2x; drag 5x
  const c = { strength: 14, speed: 6, inventory_items: [{ weight: 20, quantity: 3 }, { weight: null, quantity: 9 }], gear: [{ weight: 25 }], weapons: [{ weight: 10 }] };
  assert.deepEqual(carrying(c), { total: 95, normal: 140, lift: 280, drag: 700, status: "ok" });
  assert.equal(speedOf(c), 6);
  const loaded = { ...c, inventory_items: [{ weight: 50, quantity: 3 }] };
  assert.equal(carrying(loaded).status, "heavy");
  assert.equal(speedOf(loaded), 2); // heavy load: slowed
  const giant = { ...loaded, defense_ability1: "You move your speed, even while wearing heavy armor or carrying a heavy load." };
  assert.equal(speedOf(giant), 6);
  assert.equal(carrying({ strength: 10, inventory_items: [{ weight: 250, quantity: 1 }] }).status, "over");

  // roleplay: two or three personality answers drawn from the book's lists
  const p = randomPersonality(seq(0.1, 0.9, 0.3, 0.7, 0.5, 0.2, 0.6, 0.4, 0.8, 0.05));
  const n = Object.keys(p).length;
  assert.ok(n >= 2 && n <= 3);
  Object.entries(p).forEach(([k, v]) => assert.ok(PERSONALITY.find((q) => q.key === k).answers.includes(v)));
  assert.equal(typeof randomName(() => 0), "string");
  // portrait prompt: origins, notes and gear, empty parts left out
  const prompt = portraitPrompt({
    name: "Ellan",
    origins: ["Gravity Controller", "Lagomorph"],
    appearance: " Winged, sandy fur ",
    gear: ["Coveralls", ""],
    carrying: ["Rope (100 ft.)", "Canteen"],
    background: { trade: " Scrap trader ", worst: "" },
  });
  assert.match(prompt, /Ellan, a Gravity Controller Lagomorph/);
  assert.match(prompt, /Appearance: Winged, sandy fur\n/);
  assert.match(prompt, /Wearing and wielding: Coveralls\n/);
  assert.match(prompt, /Also carrying \(show a few of these on them\): Rope \(100 ft\.\), Canteen\n/);
  assert.match(prompt, /when you were young\? Scrap trader\n/);
  assert.doesNotMatch(prompt, /worst event/);
  assert.doesNotMatch(prompt, /Mannerism|Personality/);
  assert.match(portraitPrompt(), /a wasteland hero, a mutant/);
  assert.match(portraitPrompt({ origins: ["Android", "Tauric"] }), /, an Android Tauric/);
  // sheet version: equipped is worn, the rest carried; appearance edits show up
  const sheet = {
    name: "Tobias",
    origin1_first: "Gravity Controller",
    origin2_second: "Lagomorph",
    roleplay: { appearance: "Lost an eye to a badder" },
    gear: [{ name: "Coveralls", equipped: true }],
    weapons: [{ name: "Club", equipped: false }],
    inventory_items: [{ name: "Rope", quantity: 2 }],
  };
  const sp = sheetPortraitPrompt(sheet);
  assert.match(sp, /Appearance: Lost an eye/);
  assert.match(sp, /Wearing and wielding: Coveralls\n/);
  assert.match(sp, /Also carrying \(show a few of these on them\): Club, Rope ×2\n/);
  assert.match(sheetPortraitPrompt(), /a wasteland hero/);
  console.log("carrying + roleplay ok");
}
