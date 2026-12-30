// Golden vectors for the Mörk Borg rules, from the frozen morkborg.js.
//   node src/config/morkborg.vectors.mjs          write the vectors
//   node src/config/morkborg.vectors.mjs --check  fail if the committed file differs
// Entry: {fn, args, random, out}. random is every random() float the call
// consumed, recorded by wrapping the source (every call gets one, even the
// ones that should not roll). Math.random throws while the cases run, so a
// rule that reaches for it instead of its source fails. portraitPrompt is
// left out (prompt copy stays in the frontend).
// Reference data is not repeated in args: "$ref" is {classes, items, scrolls,
// tables} from the backend fixtures, "$tables" / "$scrolls" the lists, and a
// class is its fixture name (e.g. "Classless"). The port loads the fixtures.
// Each ref row is {id: pk, ...fields}; lists keep fixture file order, which
// pick / pickDistinct index into.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as mb from "./morkborg.js";

const FIX = new URL(
  "../../../backend/app/games/mork_borg/fixtures/",
  import.meta.url
);
const OUT = new URL(
  "../../../backend/app/games/mork_borg/domain/tests/vectors.json",
  import.meta.url
);
const load = (f) =>
  JSON.parse(readFileSync(new URL(f, FIX))).map((r) => ({
    id: r.pk,
    ...r.fields,
  }));
const ref = {
  classes: load("classes.json"),
  items: load("items.json"),
  scrolls: load("scrolls.json"),
  // "names" is the server's alone (RF-144): the frozen JS never rolls it
  tables: load("tables.json").filter((t) => t.table !== "names"),
};
const cls = (n) => ref.classes.find((c) => c.name === n);

// a source that returns these floats in turn
const seq = (...v) => {
  let i = 0;
  return () => v[i++ % v.length];
};
// a source that rolls these [sides, face] dice in turn (face is 1-based)
const dice = (...v) => seq(...v.map(([s, f]) => (f - 0.5) / s));
const mulberry32 = (a) => () => {
  a = (a + 0x6d2b79f5) | 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const seeded = (n) => mulberry32(n);
const rep = (n, d) => Array(n).fill(d);

// any rule that calls Math.random instead of its source fails the run
Math.random = () => {
  throw new Error("stray Math.random");
};

const entries = [];
// where each rule takes its random source; shorter calls are padded with
// undefined so the source never lands in a defaulted parameter
const RIDX = { test: 4, attack: 3, rollSpecialties: 3, drModifiers: 3 };
// shown replaces args in the file when they would repeat the fixtures
const add = (fn, args, src, shown) => {
  const random = [];
  const wrapped = () => {
    const x = src();
    random.push(x);
    return x;
  };
  const at = RIDX[fn] ?? args.length;
  const call = [...args];
  while (call.length < at) call.push(undefined);
  const out = mb[fn](...call.slice(0, at), wrapped);
  entries.push({
    fn,
    args: shown || args,
    random,
    out: out === undefined ? null : out,
  });
};

// dice: every expression in the fixtures, plus the odd forms
const exprs = new Set(["d4", "d2", "d6", "6d10", "3d10", "d20", "66+d6", "3d6+2", "3d6-1", "2d6x10", "4d6x10", "3d6", "", "12", "x", "2D6 + 1"]);
for (const c of ref.classes) {
  for (const k of ["silver", "omens_die", "hp_die", "weapon_die", "armor_die"])
    exprs.add(c[k]);
  for (const v of Object.values(c.abilities)) exprs.add(v);
}
for (const e of [...exprs].sort()) {
  add("roll", [e], dice([6, 1]));
  add("roll", [e], seq(0.999));
  add("roll", [e], seeded(e.length + 1));
}
for (let s = 3; s <= 18; s++) add("roll", ["3d6"], seeded(s));
// a number (not a string) is its own total
add("roll", [5], seq(0.5));

for (const n of [1, 3, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16, 17, 18, 20])
  add("abilityFromScore", [n], seq(0.5));
add("signed", [-2], seq(0.5));
add("signed", [0], seq(0.5));
add("signed", [3], seq(0.5));

// random tables: every row, rolled at its low and its high
const tables = [...new Set(ref.tables.map((t) => t.table))];
for (const t of tables) {
  const rows = ref.tables.filter((r) => r.table === t);
  const top = Math.max(...rows.map((r) => r.high));
  for (const r of rows)
    for (const f of new Set([r.low, r.high]))
      add("rollTable", [ref.tables, t], dice([top, f]), ["$tables", t]);
}
add("rollTable", [ref.tables, "no_such_table"], seq(0.5), ["$tables", "no_such_table"]);
add("rollTable", [[], "starting_gear_1"], seq(0.5));

for (const kind of ["sacred", "unclean"])
  for (const f of [0, 0.5, 0.999])
    add("randomScroll", [ref.scrolls, kind], seq(f), ["$scrolls", kind]);
add("randomScroll", [ref.scrolls, "nope"], seq(0.3), ["$scrolls", "nope"]);
add("randomScroll", [[], "sacred"], seq(0.3));

// create (p.19-28): every class, seeded and by hand
const makers = [];
for (const c of ref.classes) {
  for (let s = 1; s <= 12; s++) makers.push([c.name, seeded(100 * c.id + s)]);
}
// by hand: container Nothing / a real one, then both gear rows, weapon, armor,
// abilities, hp, food, features, traits, omens, silver
const plain = (extra = []) => [
  [6, 1], // container: Nothing
  [12, 1], [12, 1], // gear 1, gear 2
  ...extra,
];
makers.push(
  ["Classless", dice([6, 3], [12, 2], [12, 3], [6, 1], [4, 1], [6, 1], [6, 2], ...rep(16, [6, 6]))],
  // classless with a scroll: weapon d6, armor d2, two best abilities
  ["Classless", dice([6, 3], [12, 5], [12, 2], [6, 4], [2, 2], [6, 1], [6, 2], ...rep(40, [6, 6]))],
  // illiterate Fanged Deserter rerolls scroll rows (gear 1 row 5 = unclean scroll, gear 2 row 2 = sacred)
  ["Fanged Deserter", dice([6, 1], [12, 5], [12, 7], [12, 2], [12, 4], [10, 7], [4, 3], ...rep(30, [6, 2]))],
  // Esoteric Hermit: extra scroll, both kinds (random() < 0.5)
  ["Esoteric Hermit", seq(0.1, 0.2, 0.3, 0.1, 0.2, 0.3, 0.1, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)],
  ["Esoteric Hermit", seq(0.1, 0.2, 0.3, 0.9, 0.2, 0.3, 0.1, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)],
  // Wretched Royalty rerolls Heavy armor: d4 4 then 2
  ["Wretched Royalty", dice([6, 4], [12, 3], [12, 3], [8, 1], [4, 4], [4, 2], ...rep(30, [6, 3]))],
  // bow and crossbow bring ammo
  ["Heretical Priest", dice([6, 4], [12, 3], [12, 3], [8, 7], [4, 1], ...rep(30, [6, 3]))],
  ["Heretical Priest", dice([6, 4], [12, 3], [12, 3], [8, 9], [4, 3], ...rep(30, [6, 3]))],
  // Gutterborn Scum: Shield from gear 2 row 9
  ["Gutterborn Scum", dice([6, 4], [12, 3], [12, 9], [6, 1], [2, 1], ...rep(30, [6, 3]))],
  ["Occult Herbmaster", dice([6, 4], [12, 3], [12, 3], [6, 2], [2, 2], ...rep(30, [6, 1]))],
  ["Occult Herbmaster", seeded(777)]
);
// weapon 10 is the Zweihänder; classless d10 weapon die
makers.push(["Classless", dice([6, 4], [12, 3], [12, 3], [10, 10], [4, 4], ...rep(30, [6, 4]))]);
// d12 gear row 12 / row 11
makers.push(["Fanged Deserter", dice([6, 4], [12, 12], [12, 11], [10, 9], [4, 2], ...rep(30, [6, 5]))]);
for (const [name, src] of makers)
  add("createCharacter", [ref, cls(name)], src, ["$ref", name]);

// load (p.27)
const gear = (n) => Array.from({ length: n }, (_, i) => ({ name: `item ${i}` }));
for (const c of [
  { strength: 0, equipment: gear(8), weapons: [], scrolls: [] },
  { strength: 0, equipment: gear(9), weapons: [], scrolls: [] },
  { strength: 0, equipment: gear(16), weapons: [], scrolls: [] },
  { strength: 0, equipment: gear(17), weapons: [], scrolls: [] },
  { strength: -3, equipment: gear(3), weapons: [{ name: "Bite" }, { name: "Sword" }], scrolls: [{}, {}, {}] },
  { strength: 2, equipment: gear(2), weapons: [{ name: "Bite" }], scrolls: [] },
  { strength: 1 },
])
  add("load", [c], seq(0.5));

// DR modifiers (p.24, 27, 47-48)
const armor = (tier) => ({ armor: { tier, current_tier: 0 } });
const lightLoad = { strength: 0, equipment: [], weapons: [], scrolls: [] };
const heavyLoad = { strength: 0, equipment: gear(9), weapons: [], scrolls: [] };
const ruleSets = [
  "",
  "Normal Agility tests are DR14 (not defence).",
  "Presence and Agility tests are DR -2 (normal tests DR10).",
  "NORMAL AGILITY TESTS ARE DR14 and presence and agility tests are DR -2",
];
for (const ability of ["strength", "agility", "presence", "toughness"])
  for (const tier of [0, 1, 2, 3])
    for (const classRules of ruleSets)
      for (const load of [lightLoad, heavyLoad])
        for (const defence of [false, true])
          add(
            "drModifiers",
            [{ ...load, ...armor(tier), classRules }, ability, { defence }],
            seq(0.5)
          );
add("drModifiers", [{ strength: 0 }, "agility"], seq(0.5));
add("drModifiers", [{ ...heavyLoad, armor: null }, "strength"], seq(0.5));
add("drModifiers", [{ ...heavyLoad, ...armor(3) }, "agility", undefined], seq(0.5), [{ ...heavyLoad, ...armor(3) }, "agility", null]);

// tests (p.26, 29)
const hero = { strength: 2, agility: -1, presence: 1, toughness: 0, ...lightLoad, ...armor(0) };
for (const [d, ability, dr] of [
  [20, "strength", 12],
  [1, "strength", 12],
  [1, "strength", 2],
  [10, "strength", 12],
  [11, "strength", 12],
  [12, "strength", 12],
  [11, "agility", 12],
  [12, "agility", 12],
  [2, "toughness", 12],
  [13, "toughness", 12],
  [19, "presence", 20],
  [20, "presence", 25],
  [10, "unknown", 10],
])
  add("test", [hero, ability, dr, {}], dice([20, d]));
add("test", [hero, "strength"], dice([20, 12])); // default DR12
add("test", [{ ...hero, ...armor(3), classRules: "x" }, "agility", 12, { defence: true }], dice([20, 10]));
add("test", [{ ...hero, ...armor(2), ...heavyLoad }, "agility", 12, {}], dice([20, 13]));
add("test", [{ ...hero, ...armor(3), classRules: "Normal Agility tests are DR14" }, "agility", 12, {}], dice([20, 18]));
add("test", [{ ...hero, classRules: "Presence and Agility tests are DR -2" }, "presence", 12, {}], dice([20, 11]));

// attacks (p.29)
const sword = { name: "Sword", damage: "d8", ranged: false };
const bow = { name: "Bow", damage: "d6", ranged: true };
const bite = { name: "Bite", damage: "d6", ranged: false };
add("attack", [hero, sword], dice([20, 12], [8, 5]));
add("attack", [hero, sword, 14], dice([20, 12], [8, 5])); // 14 total vs DR14: hits
add("attack", [hero, sword, 16], dice([20, 12], [8, 5])); // misses, no damage roll
add("attack", [hero, sword], dice([20, 20], [8, 5])); // crit doubles
add("attack", [hero, sword], dice([20, 1], [8, 5])); // fumble
add("attack", [hero, bow], dice([20, 11], [6, 4])); // ranged tests presence
add("attack", [hero, bow, 20], dice([20, 5], [6, 4]));
add("attack", [hero, bite], dice([20, 8], [6, 3])); // Bite DR10: 8+2 hits
add("attack", [hero, bite, 20], dice([20, 7], [6, 3])); // Bite ignores dr: 7+2 = 9 misses
add("attack", [hero, bite], dice([20, 20], [6, 6])); // Bite crit
add("attack", [hero, { name: "Fists", ranged: false }], dice([20, 15], [4, 3])); // no damage: d4
add("attack", [hero, sword], seeded(51));

// soak (p.29)
for (const tier of [0, 1, 2, 3])
  for (const shield of [false, true])
    for (const [dmg, f] of [[0, 1], [1, 1], [4, 6], [8, 6]])
      add(
        "soak",
        [{ armor: { tier: 3, current_tier: tier }, shield }, dmg],
        seq((f - 0.5) / 6)
      );
add("soak", [{}, 5], seq(0.5));
add("soak", [{ armor: { current_tier: 9 } }, 5], seq(0.5));

// broken (p.29)
add("broken", [], dice([4, 1], [4, 3], [4, 2]));
add("broken", [], dice([4, 2], [6, 5], [4, 4], [4, 1]));
add("broken", [], dice([4, 2], [6, 6], [4, 1], [4, 4]));
add("broken", [], dice([4, 3], [2, 2]));
add("broken", [], dice([4, 3], [2, 1]));
add("broken", [], dice([4, 4]));
for (const s of [1, 2, 3, 4]) add("broken", [], seeded(s));

// scrolls (p.24, 55)
for (const c of [
  { armor: { tier: 0 }, classRules: "", weapons: [] },
  { armor: { tier: 1 } },
  { armor: { tier: 2 }, classRules: "", weapons: [] },
  { armor: { tier: 2 }, classRules: "May use Powers while wearing medium armor." },
  { armor: { tier: 3 }, classRules: "May use Powers while wearing medium armor." },
  { armor: { tier: 0 }, classRules: "Illiterate: can't use scrolls." },
  { armor: { tier: 3 }, classRules: "Illiterate" },
  { armor: { tier: 0 }, weapons: [{ name: "Zweihänder" }] },
  { armor: { tier: 0 }, weapons: [{ name: "Sword" }] },
  { armor: { tier: 2 }, classRules: "powers while wearing medium armor", weapons: [{ name: "Zweihänder" }] },
  {},
])
  add("canUsePowers", [c], seq(0.5));
for (const [p, f] of [[2, 1], [2, 4], [0, 1], [-3, 2], [-3, 4], [3, 3]])
  add("dailyPowers", [{ presence: p }], dice([4, f]));
add("readScroll", [hero], dice([20, 12])); // 1 + 12 = 13 ok
add("readScroll", [hero], dice([20, 10], [2, 2])); // fails: loses d2
add("readScroll", [hero], dice([20, 1], [2, 1])); // fumble
add("readScroll", [hero], dice([20, 20]));
add("readScroll", [{ ...hero, ...armor(3), classRules: "" }],dice([20, 11], [2, 1]));

// rest (p.31)
for (const [kind, hp, max, infected, f] of [
  ["breath", 3, 10, false, 4],
  ["breath", 8, 10, false, 4],
  ["breath", 3, 10, true, 2],
  ["night", 3, 10, false, 6],
  ["night", 8, 10, false, 6],
  ["night", 3, 10, true, 5],
  ["night", 1, 10, true, 6],
  ["night", 10, 10, false, 1],
  ["other", 3, 10, false, 3],
])
  add("rest", [{ hp, max_hp: max, infected }, kind], dice([kind === "night" && infected ? 6 : kind === "night" ? 6 : 4, f]));
add("rest", [{ hp: 4, max_hp: 9 }, "night"], seeded(61));

// getting better (p.33)
const mk = (o = {}) => ({ max_hp: 8, strength: 0, agility: 0, presence: 0, toughness: 0, silver: 50, ...o });
const six = (f) => [6, f];
const tens = (...f) => f.map((x) => [10, x]);
// 6d10 low: no HP; high: HP +d6
add("getBetter", [mk()], dice(...rep(6, [10, 1]), six(3), six(3), six(3), six(3), six(1)));
add("getBetter", [mk()], dice(...tens(10, 10, 10, 10, 10, 10), [6, 4], six(3), six(3), six(3), six(3), six(2)));
// debris 4, 5, 6
add("getBetter", [mk()], dice(...tens(1, 1, 1, 1, 1, 1), six(3), six(3), six(3), six(3), six(4), ...rep(3, [10, 7])));
add("getBetter", [mk()], dice(...tens(1, 1, 1, 1, 1, 1), six(3), six(3), six(3), six(3), six(5)));
add("getBetter", [mk()], dice(...tens(1, 1, 1, 1, 1, 1), six(3), six(3), six(3), six(3), six(6)));
add("getBetter", [mk()], dice(...tens(1, 1, 1, 1, 1, 1), six(3), six(3), six(3), six(3), six(3)));
// ability up/down, with the -3 / +6 caps and the v <= 1 rule
for (const v of [-3, -2, 0, 1, 2, 3, 5, 6])
  for (const f of [1, 2, 3, 6])
    add("getBetter", [mk({ strength: v, agility: v, presence: v, toughness: v })], dice(...tens(1, 1, 1, 1, 1, 1), six(f), six(f), six(f), six(f), six(1)));
// ability: d6 equals v (>= v goes up), just under goes down
add("getBetter", [mk({ strength: 4, agility: 4, presence: 5, toughness: 5 })], dice(...tens(1, 1, 1, 1, 1, 1), six(4), six(3), six(5), six(4), six(1)));
add("getBetter", [mk({ max_hp: 60 })], dice(...tens(10, 10, 10, 10, 10, 10), six(6), six(1), six(1), six(1), six(1), six(1))); // 60 >= 60
add("getBetter", [mk({ max_hp: 61 })], dice(...tens(10, 10, 10, 10, 10, 10), six(6), six(1), six(1), six(1), six(1), six(1))); // 60 < 61
for (const s of [71, 72, 73, 74, 75, 76]) add("getBetter", [mk({ strength: 1, agility: -1 })], seeded(s));

// Gutterborn Scum (p.48)
for (const n of ["Gutterborn Scum", "Classless", "Fanged Deserter"])
  add("extraSpecialty", [cls(n)], seq(0.5), [n]);
add("extraSpecialty", [{ rules: "ANOTHER SPECIALTY" }], seq(0.5));
add("extraSpecialty", [null], seq(0.5));
add("extraSpecialty", [{}], seq(0.5));
const feats = (n) => cls(n).features;
for (const n of ["Fanged Deserter", "Wretched Royalty", "Occult Herbmaster"]) {
  const f = feats(n);
  add("rollSpecialties", [cls(n), []], seeded(81), [n, []]);
  add("rollSpecialties", [cls(n), [f[0]]], seeded(82), [n, [f[0]]]);
  add("rollSpecialties", [cls(n), [f[1], f[2]]], seeded(83), [n, [f[1], f[2]]]);
  add("rollSpecialties", [cls(n), [], 3], seeded(84), [n, [], 3]);
  add("rollSpecialties", [cls(n), [{ name: "Not on the list" }]], seeded(85), [n, [{ name: "Not on the list" }]]);
}
add("rollSpecialties", [cls("Fanged Deserter"), [feats("Fanged Deserter")[0]], 1], seq(0.5), ["Fanged Deserter", [feats("Fanged Deserter")[0]], 1]);

// names
for (const f of [0, 0.5, 0.999]) add("randomName", [], seq(f));
add("randomName", [], seq(0, 0.999));
for (let s = 1; s <= 8; s++) add("randomName", [], seeded(s));

for (const [t, p] of [
  ["Presence+4 torches", 2],
  ["presence + 10 arrows", 0],
  ["Lantern with oil for Presence+6 hours", -2],
  ["Presence+1 and PRESENCE+2", 3],
  ["Rope 30 feet", 5],
  ["", 1],
])
  add("withPresence", [t, p], seq(0.5));

// every exported table and number
entries.push({
  fn: "constants",
  args: [],
  random: [],
  out: Object.fromEntries(
    Object.entries(mb).filter(([, v]) => typeof v !== "function")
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
const sorted = entries
  .map((e, i) => [e, i])
  .sort(([a, i], [b, j]) => (a.fn < b.fn ? -1 : a.fn > b.fn ? 1 : i - j))
  .map(([e]) => e);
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
      "mork borg vectors differ from the committed file; re-run: node src/config/morkborg.vectors.mjs"
    );
    process.exit(1);
  }
  console.log(`mork borg vectors ok (${sorted.length})`);
} else {
  mkdirSync(new URL(".", OUT), { recursive: true });
  writeFileSync(fileURLToPath(OUT), text);
  const n = {};
  for (const e of sorted) n[e.fn] = (n[e.fn] || 0) + 1;
  console.log(JSON.stringify(n), sorted.length);
}
