// Golden vectors for Gamma World's character and deck rules, from today's JS.
//   node src/config/gamma.vectors.mjs          write the vectors
//   node src/config/gamma.vectors.mjs --check  fail if the committed file differs
// Entry: {fn, args, random, out}. fn is the JS export name, random every
// random() float the call consumed in order (recorded by wrapping the source;
// every call gets one, even the ones that should not roll), out the return
// value (undefined is null at the top level and a dropped key inside objects).
// A null in args means the argument was left out, so the default applies (JSON
// has no undefined).
// Rows are sorted by fn, then in the order written below; object keys sorted.
// Math.random throws while the cases run, so a rule that reaches for it instead
// of its source fails. Three exports take no source and use Math.random
// (abilityScores, createCharacter, refreshAlpha): it is stubbed with the
// recorded source for that call only.
// Date.now is fixed at 0, so every uid is "0" + floor(random() * 1e9) in base36.
// startingGearRolls and drawAlpha take random inside their options object; args
// leaves it out ([] or [..] with only tradeKit / gmOnly).
// randomPersonality shuffles with a random comparator: the floats consumed
// depend on V8's binary insertion sort, which a port has to reproduce.
// Fixtures are named, not inlined (args only; out is the real return value):
//   "$catalog" / "$alpha" / "$omega"  the whole list from
//                                     catalog / alpha_cards / omega_cards.json
//   createCharacter args              origins.json rows, by `origin`
//   readiedFrom, ownedFrom, ownedAlpha, canSalvage   a card, by `name`, when
//                                     the arg is a string
// A fixture row is {id: pk, ...fields}; lists keep fixture file order, which
// the draws index into.
// Left out: capString (formatting), portraitPrompt and sheetPortraitPrompt
// (prompt copy stays in the frontend), MANNERISM_IDEAS (placeholder copy).
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as config from "./config.js";
import * as catalogJs from "./catalog.js";
import * as omega from "./omega.js";
import * as alpha from "./alpha.js";
import * as roleplay from "./roleplay.js";
import * as gwc from "../components/gamma/createGWC.js";

const FIX = new URL(
  "../../../backend/app/games/gamma_world/fixtures/",
  import.meta.url
);
const OUT = new URL(
  "../../../backend/app/games/gamma_world/domain/tests/vectors.json",
  import.meta.url
);
const load = (f) =>
  JSON.parse(readFileSync(new URL(f, FIX))).map((r) => ({
    id: r.pk,
    ...r.fields,
  }));
const origins = load("origins.json");
const catalog = load("catalog.json");
const alphaCards = load("alpha_cards.json");
const omegaCards = load("omega_cards.json");
const named = (list, n, key = "name") => {
  const row = list.find((r) => r[key] === n);
  if (!row) throw new Error(`no fixture row ${n}`);
  return row;
};
const origin = (n) => named(origins, n, "origin");

// a source that returns these floats in turn
const seq = (...v) => {
  let i = 0;
  return () => v[i++ % v.length];
};
// the float that rolls `face` (1-based) on a die with `sides`
const f = (face, sides) => (face - 0.5) / sides;
// a source that rolls these [sides, face] dice in turn
const dice = (...v) => seq(...v.map(([s, n]) => f(n, s)));
const seeded = (a) => () => {
  a = (a + 0x6d2b79f5) | 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const rep = (n, d) => Array(n).fill(d);

const stray = () => {
  throw new Error("stray Math.random");
};
Math.random = stray;
Date.now = () => 0;

const fns = {
  ...config,
  ...catalogJs,
  ...omega,
  ...alpha,
  ...roleplay,
  ...gwc,
};
const LEFT_OUT = ["capString", "portraitPrompt", "sheetPortraitPrompt"];
// parameters each export declares: shorter calls are padded with undefined so
// the source never lands in a real (or defaulted) parameter
const ARITY = {
  statsRoll: 0,
  abilityMod: 1,
  setStartHP: 1,
  maxHP: 1,
  bloodied: 1,
  skillTotals: 1,
  compareTwo: 2,
  addToCompareTwo: 3,
  setOverChargeMod: 2,
  compareThreeSkills: 3,
  abilityScores: 2,
  overCharge: 2,
  advancementFor: 1,
  pickPatch: 4,
  levelUpPick: 1,
  levelUpPatch: 3,
  unlockedPowers: 1,
  discardAlpha: 1,
  junkRoll: 0,
  startingGearRolls: 0,
  itemsForRolls: 2,
  isMelee: 1,
  isRanged: 1,
  uid: 0,
  deckOf: 1,
  collectionOf: 1,
  deckReady: 1,
  deckBlocker: 3,
  ownedFrom: 2,
  readiedFrom: 3,
  omegaCheck: 0,
  drawFromGM: 1,
  blindDraw: 1,
  rebuildDeck: 2,
  canSalvage: 3,
  gmDeck: 1,
  ownedAlpha: 2,
  blankAlpha: 0,
  drawAlpha: 3,
  fillAlpha: 3,
  fluxAlpha: 4,
  refreshAlpha: 3,
  randomPersonality: 0,
  randomName: 0,
  createCharacter: 2,
};
const OPTIONS = ["startingGearRolls", "drawAlpha"];
const GLOBAL = ["abilityScores", "createCharacter", "refreshAlpha"];

const entries = [];
// shown replaces args in the file when they would repeat the fixtures
const add = (fn, args, src = seq(0.5), shown) => {
  const random = [];
  const wrapped = () => {
    const x = src();
    random.push(x);
    return x;
  };
  const call = [...args];
  const arity = ARITY[fn];
  if (!(call.length <= arity + (OPTIONS.includes(fn) ? 1 : 0)))
    throw new Error(`bad arity for ${fn}`);
  while (call.length < arity) call.push(undefined);
  if (OPTIONS.includes(fn)) call[arity] = { ...call[arity], random: wrapped };
  else if (!GLOBAL.includes(fn)) call.push(wrapped);
  if (GLOBAL.includes(fn)) Math.random = wrapped;
  let out;
  try {
    out = fns[fn](...call);
  } finally {
    Math.random = stray;
  }
  entries.push({
    fn,
    args: shown || args,
    random,
    out: out === undefined ? null : out,
  });
  return out;
};

// ---- config.js: abilities, HP, skills, overcharge (p.30-33, 61) ----
for (const n of [1, 6]) add("statsRoll", [], dice(...rep(3, [6, n])));
for (let s = 1; s <= 8; s++) add("statsRoll", [], seeded(s));

for (let n = 3; n <= 20; n++) add("abilityMod", [n]);
add("abilityMod", ["15"]);
for (const c of [3, 18, "14"]) add("setStartHP", [c]);
for (const c of [
  { constitution: 17, lvl: 1 },
  { constitution: 17, lvl: 3 },
  { constitution: "18", lvl: "10" },
  { constitution: 12, lvl: 2 },
]) {
  add("maxHP", [c]);
  add("bloodied", [c]);
}

const stats = {
  strength: 16,
  dexterity: 15,
  wisdom: 13,
  intelligence: 4,
  charisma: 8,
};
for (const c of [
  { ...stats, lvl: 1 },
  {
    ...stats,
    lvl: 6,
    skill1: "athletics",
    skill1_mod: 4,
    skill2: " Athletics ",
    skill2_mod: 4,
    skill3: "",
    skill3_mod: 0,
  },
  {
    ...stats,
    lvl: "3",
    skill1: "CONspiracy",
    skill1_mod: "4",
    skill2: "Choice",
    skill2_mod: 4,
    skill3: "Stealth",
    skill3_mod: null,
  },
])
  add("skillTotals", [c]);

for (const [a, b] of [
  [3, 1],
  [1, 3],
  [2, 2],
]) {
  add("compareTwo", [a, b]);
  add("addToCompareTwo", [a, b, 4]);
}
// pins current behavior: the string is concatenated before Number(), so 31 not 4
add("addToCompareTwo", [2, "3", 1]);
for (const p of [
  ["", "Bio"],
  ["Bio", ""],
  ["", ""],
  ["Bio", "Dark"],
])
  add("setOverChargeMod", p);
// every equal / different pattern
for (const s of [
  ["nature", "nature", "nature"],
  ["nature", "science", "stealth"],
  ["nature", "nature", "stealth"],
  ["nature", "stealth", "nature"],
  ["stealth", "nature", "nature"],
])
  add("compareThreeSkills", s);

const ABILITIES = ["STR", "CON", "DEX", "INT", "WIS", "CHA"];
ABILITIES.forEach((a, i) =>
  ABILITIES.forEach((b, j) =>
    add("abilityScores", [a, b], seeded(100 + i * 6 + j))
  )
);
// pins current behavior: names are compared upper-cased but used as written, so
// lower case adds extra keys and the matching capital ability is just rolled
add("abilityScores", ["str", "STR"], seeded(201));
add("abilityScores", ["Str", "con"], seeded(202));

add("overCharge", ["Bio", "Dark"]);
add("overCharge", ["Psi", "Psi"]);

// ---- config.js: levels and powers (p.22, 32-34, 68) ----
for (const l of [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, "7", 0, 11])
  add("advancementFor", [l]);

const hero = {
  lvl: 1,
  constitution: 18,
  novice_1: "novice A",
  novice_2: "novice B",
  critical1: "crit A",
  critical2: "crit B",
  utility_1: "util A",
  utility_2: "util B",
  expert_1: "exp A",
  expert_2: "exp B",
};
const picked = {
  ...hero,
  critical_choice_lvl_2: "crit B",
  utility_choice_lvl_3: "util A",
  expert_choice_lvl_5: "exp B",
};
for (const pick of config.POWER_PICKS) {
  const [a, b] = pick.options.map((o) => hero[o]);
  for (const choice of [a, b])
    for (const level of [pick.first, pick.second - 1, pick.second, "10"])
      add("pickPatch", [hero, pick, choice, level]);
}
// both origins give the same text: there is no "other" one, the key drops
add("pickPatch", [
  { critical1: "same", critical2: "same" },
  config.POWER_PICKS[0],
  "same",
  6,
]);
for (let l = 1; l <= 10; l++) {
  add("levelUpPick", [{ lvl: l }]);
  const c = { ...hero, lvl: l };
  add("levelUpPatch", [c]);
  add("levelUpPatch", [c, "util B"]);
  add("levelUpPatch", [{ ...picked, lvl: l }]);
}
add("levelUpPatch", [{ ...hero, lvl: "1" }, "crit A"]);
add("levelUpPatch", [{ ...hero, lvl: 9 }, null, "uber 2"]);
add("levelUpPatch", [{ ...hero, lvl: 8 }, null, "uber 2"]); // not level 10
add("levelUpPatch", [{ ...picked, lvl: 5 }, "crit A"]); // saved pick wins

for (const c of [hero, picked])
  for (const l of [undefined, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    add("unlockedPowers", [{ ...c, lvl: l }]);
add("unlockedPowers", [{ ...picked, lvl: 9, critical_choice_lvl_6: "saved" }]);
add("unlockedPowers", [{ lvl: 9, critical_choice_lvl_2: "crit A" }]); // no texts

const cards = [
  { name: "A", text: "t", used: true, keep: false, overcharged: true },
  { name: "B", text: "u", used: true, keep: true, overcharged: true },
];
const uber = config.UBER_FEATURES[2];
for (const c of [
  { lvl: 1, alpha_mutations: cards },
  { lvl: 4, alpha_mutations: cards },
  { lvl: 8, alpha_mutations: cards },
  { lvl: 10, uber_feature: uber, alpha_mutations: cards },
  { lvl: 10, uber_feature: config.UBER_FEATURES[0], alpha_mutations: cards },
  { lvl: 10, uber_feature: uber, alpha_mutations: [{ name: "", keep: true }] },
  { lvl: 10, uber_feature: uber },
  { lvl: 99 },
])
  add("discardAlpha", [c]);

// ---- catalog.js: junk and starting gear (p.75, 81) ----
for (const [a, b] of [
  [1, 1],
  [8, 4],
  [10, 10],
])
  add("junkRoll", [], dice([10, a], [10, b]));
for (let s = 1; s <= 6; s++) add("junkRoll", [], seeded(s));

add("startingGearRolls", [], dice([4, 1], [20, 5], [20, 19]));
add("startingGearRolls", [{}], dice([4, 4], [20, 2]));
add("startingGearRolls", [{ tradeKit: true }], dice([4, 4], [20, 5]));
add("startingGearRolls", [{ tradeKit: false }], dice([4, 2], [20, 10]));
// a 20 rolls twice more, a 1 gives two junk rolls
add(
  "startingGearRolls",
  [],
  dice(
    [4, 1],
    [20, 20],
    [20, 1],
    [10, 3],
    [10, 7],
    [10, 10],
    [10, 10],
    [20, 8],
    [20, 14]
  )
);
add("startingGearRolls", [], seq(f(1, 4), ...rep(25, f(20, 20)))); // stops at 20
for (let s = 1; s <= 30; s++)
  add("startingGearRolls", [{ tradeKit: s % 2 === 0 }], seeded(s));

const onCatalog = (results) =>
  add("itemsForRolls", [results, catalog], undefined, [results, "$catalog"]);
onCatalog(Array.from({ length: 20 }, (_, i) => ({ d20: i + 1 })));
onCatalog(
  Array.from({ length: 10 }, (_, a) => ({
    d20: 1,
    junk: Array.from({ length: 10 }, (_, b) => `${a + 1}-${b + 1}`),
  }))
);
onCatalog([
  { d20: 20, rollTwice: true },
  { d20: 1, junk: ["0-0", "1-1"] },
]);
onCatalog([]);
add("itemsForRolls", [[{ d20: 8 }], []]);

const categories = new Set(catalog.map((c) => c.weapon_category));
for (const weapon_category of [...categories].sort()) {
  add("isMelee", [{ weapon_category }]);
  add("isRanged", [{ weapon_category }]);
}
add("isMelee", [{}]);
add("isRanged", [{}]);

// ---- omega.js: Omega Tech decks (p.69-70) ----
for (const x of [0, 0.5, 0.999999999]) add("uid", [], seq(x));

const oc = omegaCards;
const own = (i, inDeck, extra) => ({
  ...omega.ownedFrom(oc[i], inDeck, seq(i / 100)),
  ...extra,
});
const seven = [0, 1, 2, 3, 4, 5, 6].map((i) => own(i, true));
const six = seven.slice(0, 6);
const mixed = [...six, own(9, false), own(10, false)];
const eight = [...seven, own(7, true)];
const twins = [own(1, true), own(1, true, { uid: "twin" }), own(2, false)];
for (const list of [[], six, seven, eight, mixed, twins]) {
  add("deckOf", [list]);
  add("collectionOf", [list]);
  add("deckReady", [list]);
}
add("deckOf", []);
add("collectionOf", []);
add("deckReady", []);

add("deckBlocker", [mixed, oc[0].name]); // room
add("deckBlocker", [seven, oc[9].name]); // full
add("deckBlocker", [twins, oc[1].name]); // two copies, p.69 by default
add("deckBlocker", [twins, oc[1].name, 67]);
add("deckBlocker", [twins, oc[2].name]); // the copy outside the deck is free
add("deckBlocker", [undefined, "anything"]);

const salvageable = oc.find((c) => c.salvage_level === 4).name;
const unsalvageable = oc.find((c) => c.salvage_level == null).name;
for (const n of [salvageable, unsalvageable]) {
  add("ownedFrom", [named(oc, n)], seq(0.25), [n]);
  add("ownedFrom", [named(oc, n), true], seq(0.75), [n, true]);
  add("readiedFrom", [named(oc, n), "gm"], undefined, [n, "gm"]);
  add("readiedFrom", [named(oc, n), "deck", "u1"], undefined, [
    n,
    "deck",
    "u1",
  ]);
}
add("readiedFrom", [own(3, true), "collection", "u2"]); // an owned card: card_id
add("readiedFrom", [{ name: "bare" }, "gm"]);

for (let n = 1; n <= 20; n++) add("omegaCheck", [], dice([20, n]));

const onOmega = (src) => add("drawFromGM", [omegaCards], src, ["$omega"]);
for (const x of [0, 0.5, 0.999999]) onOmega(seq(x));
for (let s = 1; s <= 6; s++) onOmega(seeded(s));
add("drawFromGM", [[]]);

const someDrawn = mixed.map((c, i) => (i % 2 ? { ...c, drawn: true } : c));
const allDrawn = mixed.map((c) => ({ ...c, drawn: true }));
for (const list of [mixed, someDrawn])
  for (const x of [0, 0.5, 0.999]) add("blindDraw", [list], seq(x));
add("blindDraw", [allDrawn]);
add("blindDraw", [[]]);

add("rebuildDeck", [allDrawn]);
add("rebuildDeck", [allDrawn, []]);
add("rebuildDeck", [
  allDrawn,
  [{ owned_uid: allDrawn[2].uid }, { owned_uid: null }],
]);
add("rebuildDeck", [mixed, [{ owned_uid: mixed[0].uid }]]);

for (const [level, salvage_level, bonus] of [
  [3, 4],
  [4, 4],
  [3, 4, 2],
  [1, 4, 2],
  ["5", "4"],
  [10, null],
  [10, undefined],
])
  add("canSalvage", [level, { salvage_level }, ...(bonus ? [bonus] : [])]);
add("canSalvage", [4, named(oc, salvageable)], undefined, [4, salvageable]);

// ---- alpha.js: Alpha Mutation decks (p.67-68) ----
const onAlpha = (a) => a.map((x) => (x === alphaCards ? "$alpha" : x));
const addA = (fn, args, src) => add(fn, args, src, onAlpha(args));
const starter = alphaCards.filter((c) => c.set === "Core starter");
const booster = alphaCards.find((c) => c.set !== "Core starter");

addA("gmDeck", [alphaCards]);
add("gmDeck", []);
for (const c of [starter[0], booster]) {
  add("ownedAlpha", [c], seq(0.25), [c.name]);
  add("ownedAlpha", [c, true], seq(0.75), [c.name, true]);
}
add("ownedAlpha", [{ id: 1, name: "bare" }]);
add("blankAlpha", []);

const mine = (i, extra) => ({
  ...alpha.ownedAlpha(starter[i], true, seq(i / 100)),
  ...extra,
});
const deck = [0, 1, 2, 3, 4, 5, 6].map((i) => mine(i));
const dry = deck.map((c) => ({ ...c, drawn: true }));
const oneLeft = deck.map((c, i) => ({ ...c, drawn: i !== 3 }));
const short = deck.slice(0, 6);
const reading = [{ name: starter[0].name }, { name: starter[1].name }];
const allReading = starter.map((c) => ({ name: c.name }));
for (const owned of [[], short, deck, oneLeft, dry])
  for (const x of [0, 0.5, 0.999])
    addA("drawAlpha", [owned, alphaCards], seq(x));
addA("drawAlpha", [deck, alphaCards, reading, { gmOnly: true }], seq(0));
addA("drawAlpha", [[], alphaCards, reading], seq(0));
addA("drawAlpha", [[], alphaCards, allReading], seq(0)); // all readied: repeats
addA("drawAlpha", [[], [booster]], seq(0)); // no starter cards: no card
addA("drawAlpha", [deck, []], seq(0.5)); // own deck needs no catalog
addA("drawAlpha", [[], [{ name: "bare", set: "Core starter" }]], seq(0)); // no keywords or id

const kept = { ...alpha.blankAlpha(), name: starter[0].name };
const blanks = (n) => Array.from({ length: n }, () => alpha.blankAlpha());
for (const owned of [[], deck, oneLeft, dry])
  for (let s = 1; s <= 3; s++)
    addA("fillAlpha", [[kept, ...blanks(2)], owned, alphaCards], seeded(s));
addA("fillAlpha", [[kept], deck, alphaCards]); // nothing empty
addA("fillAlpha", [[], deck, alphaCards]);
addA("fillAlpha", [blanks(2), [], []]); // nothing to draw

const hand = [0, 1, 2].map((i) => ({
  ...alpha.blankAlpha(),
  name: starter[i].name,
  used: true,
  source: "deck",
  owned_uid: deck[i].uid,
}));
for (const index of [0, 1, 2])
  for (let s = 1; s <= 3; s++)
    addA("fluxAlpha", [hand, index, deck, alphaCards], seeded(10 * index + s));
addA("fluxAlpha", [hand, 1, deck, []]); // nothing to draw: unchanged

const readied = hand.map((c, i) => ({ ...c, keep: i === 1 }));
let s = 300;
for (const lvl of [1, 4, 8])
  for (const uber_feature of [undefined, uber])
    for (const alpha_cards of [undefined, deck, dry])
      for (const opts of [[], [{ rebuild: false }], [{ rebuild: true }]]) {
        const char = {
          lvl,
          uber_feature,
          alpha_mutations: readied,
          alpha_cards,
        };
        addA("refreshAlpha", [char, alphaCards, ...opts], seeded(s++));
      }

// ---- roleplay.js and createGWC.js (p.65-66) ----
for (const x of [0, 0.5, 0.999999]) add("randomPersonality", [], seq(x));
for (let n = 1; n <= 30; n++) add("randomPersonality", [], seeded(n));

// NAMES is not exported: 40 names, one call each
for (let i = 0; i < 40; i++) add("randomName", [], seq((i + 0.5) / 40));

const make = (a, b, src) =>
  add("createCharacter", [origin(a), origin(b)], src, [a, b]);
// every origin once as primary and once as secondary
// pins current behavior: an origin whose skill is "Choice" (A.I.) saves the
// skill "choice", which no sheet skill counts
origins.forEach((o, i) =>
  make(o.origin, origins[(i + 1) % origins.length].origin, seeded(1000 + i))
);
// the random skill (second float) hits every entry, then both origins' skill
const athletes = origins.filter((o) => o.skill === "Athletics");
const [a1, a2] = athletes.map((o) => o.origin);
for (let i = 0; i < 10; i++)
  make(a1, a2, seq(0.5, (i + 0.5) / 10, ...rep(18, 0.5)));
// same ability twice: 20 in it
const con = origins.filter((o) => o.ability === "CON");
make(con[0].origin, con[1].origin, seeded(2000));
// same overcharge bonus and same origin twice
make(a1, a1, seeded(2001));

// every exported function has a case (tables are in the constants row)
const seen = new Set(entries.map((e) => e.fn));
for (const [name, v] of Object.entries(fns))
  if (typeof v === "function" && !LEFT_OUT.includes(name) && !seen.has(name))
    throw new Error(`no vector for ${name}`);

entries.push({
  fn: "constants",
  args: [],
  random: [],
  out: Object.fromEntries(
    Object.entries(fns).filter(
      ([k, v]) => typeof v !== "function" && k !== "MANNERISM_IDEAS"
    )
  ),
});

const sortKeys = (v) =>
  Array.isArray(v)
    ? v.map(sortKeys)
    : v && typeof v === "object"
    ? Object.fromEntries(
        Object.keys(v)
          .sort()
          .map((k) => [k, sortKeys(v[k])])
      )
    : v;
// stable sort by fn keeps each rule's cases in the order written
const sorted = entries.sort((a, b) => (a.fn < b.fn ? -1 : a.fn > b.fn ? 1 : 0));
const text = JSON.stringify(sortKeys(sorted), null, 2) + "\n";

if (process.argv.includes("--check")) {
  let have = "";
  try {
    have = readFileSync(OUT, "utf8");
  } catch (e) {
    // missing file: differs
  }
  if (have !== text) {
    console.error(
      "gamma world vectors differ from the committed file; re-run: node src/config/gamma.vectors.mjs"
    );
    process.exit(1);
  }
  console.log(`gamma world vectors ok (${sorted.length})`);
} else {
  mkdirSync(new URL(".", OUT), { recursive: true });
  writeFileSync(fileURLToPath(OUT), text);
  const n = {};
  for (const e of sorted) n[e.fn] = (n[e.fn] || 0) + 1;
  console.log(JSON.stringify(n), sorted.length);
}
