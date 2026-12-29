// Golden vectors for the ARC rules, from the frozen arc.js.
//   node src/config/arc.vectors.mjs          write the vectors
//   node src/config/arc.vectors.mjs --check  fail if the committed file differs
// Entry: {fn, args, random, out}. random is every random() float the call
// consumed, recorded by wrapping the source. portraitPrompt is left out
// (prompt copy stays in the frontend).
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as arc from "./arc.js";

const FIX = new URL("../../../backend/app/games/arc/fixtures/", import.meta.url);
const OUT = new URL(
  "../../../backend/app/games/arc/domain/tests/vectors.json",
  import.meta.url
);
const load = (f) =>
  JSON.parse(readFileSync(new URL(f, FIX))).map((r) => ({
    id: r.pk,
    ...r.fields,
  }));
const items = load("items.json");
const powers = load("powers.json");
const list = (n) => items.filter((i) => i.list_no === n);

// a die that rolls these faces in turn
const faces = (...v) => {
  let i = 0;
  return () => (v[i++ % v.length] - 1) / 6;
};
const mulberry32 = (a) => () => {
  a = (a + 0x6d2b79f5) | 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const seeded = (n) => mulberry32(n);

const entries = [];
// src: undefined = the function takes no random; else a random source
const add = (fn, args, src) => {
  const random = [];
  const wrapped =
    src &&
    (() => {
      const x = src();
      random.push(x);
      return x;
    });
  const out = wrapped ? arc[fn](...args, wrapped) : arc[fn](...args);
  entries.push({ fn, args, random, out: out === undefined ? null : out });
};

// dice
for (const n of [1, 2, 3, 4, 5, 6]) add("d6", [], faces(n));
add("nd6", [3], faces(1, 2, 3));
add("nd6", [0], faces(1));
add("nd6", [4], seeded(1));
for (const n of [-1, 0, 2]) add("signed", [n]);

for (const s of ["academic", "focus", "trade", "nope"]) add("groupOf", [s]);

// checks (p.69-72)
add("tn", [{ skill: 2, approach: 1, difficulty: -1, assist: 2 }]);
add("tn", [{}]);
add("tn", [{ skill: 1, difficulty: -3 }]);
for (const a of [
  [2, 4, true],
  [4, 4, true],
  [5, 4, true],
  [1, 4, true, 1],
  [1, 4, false, 1],
  [1, 4, true, 3],
  [1, 1, true],
  [6, 6, false],
])
  add("outcome", a);
add("skillCheck", [4, true], faces(1, 1)); // ranked 1 then 1: flawless
add("skillCheck", [4, true], faces(1, 5)); // ranked 1 then 5: fail
add("skillCheck", [4, true], faces(1, 2)); // ranked 1 then 2: success
add("skillCheck", [4, false], faces(1)); // unranked 1: no second die
add("skillCheck", [3, true], faces(3));
add("skillCheck", [3, true], faces(6));
for (const r of ["tie", "fail", "success", "flawless"]) add("upgrade", [r]);
for (const c of [
  { result: "fail" },
  { result: "tie" },
  { result: "tie", upgraded: true },
  { result: "success" },
  { result: "flawless" },
  null,
])
  add("canUpgrade", [c]);

// attacks (p.74-76)
add("attackTn", [5, 2]);
add("attackTn", [4, 0]);
add("attackDamage", [4, 2]);
add("attackDamage", [3, 0]);
for (const n of [1, 2, 3, 6]) add("concentrationTn", [n]);
const dagger = items.find((i) => i.name === "Dagger and a toga");
const multi = [
  { bonuses: [{ track: "blood", kind: "defense", bonus: 1 }] },
  {
    bonuses: [
      { track: "blood", kind: "defense", bonus: 3 },
      { track: "guts", kind: "damage", bonus: 2 },
    ],
  },
  {},
];
add("bestBonus", [[dagger], "blood", "defense"]);
add("bestBonus", [[dagger], "guts", "damage"]);
add("bestBonus", [multi, "blood", "defense"]);
add("bestBonus", [multi, "guts", "damage"]);
add("bestBonus", [[], "blood", "damage"]);
add("bestBonus", [null, "blood", "damage"]);

// harm (p.80)
add("takeDamage", [2, 5]);
add("takeDamage", [-3, 4]);
add("takeDamage", [0, 2]);
add("takeDamage", [5, 5]);
add("fallen", [{ creative: 0, careful: 0, concerted: 0 }]);
add("fallen", [{ creative: 0, careful: 1, concerted: 0 }]);
add("fallen", [{}]);
add("fallen", [{ creative: -1, careful: 0, concerted: 0 }]);
add("rollConsequence", [[]], faces(3));
add("rollConsequence", [[1, 2]], faces(2, 1, 5)); // repeats reroll
add("rollConsequence", [[1, 2, 3, 4, 5]], faces(1, 5, 6));
add("rollConsequence", [[1, 2, 3, 4, 5, 6]], faces(1)); // all six taken: dead

// rests (p.81)
add("shortRest", [{ blood: 3, blood_max: 8, guts: 7, guts_max: 8 }], faces(6, 4));
add("shortRest", [{ blood: 3, blood_max: 8, guts: 2, guts_max: 8 }], faces(2, 3));
add("shortRest", [{ blood: -2, blood_max: 8, guts: 0, guts_max: 6 }], faces(1, 6));
add("rollHealth", [{ blood_mod: 4, guts_mod: 2 }], faces(3, 3, 1, 2));
add("rollHealth", [{ blood_mod: 0, guts_mod: 6 }], faces(1, 1, 6, 6));
add("rollHealth", [{ blood_mod: 3, guts_mod: 3 }], seeded(7));

// bonds (p.61)
for (const m of [0, 3, 4, 6, 8, 12]) add("majorLevels", [m]);
for (const a of [
  [7, 2, 2],
  [3, 1, 1],
  [4, 1, 1],
  [8, 4, 3],
  [0, 4, 3],
  [12, 4, 3],
  [5, 1, 2],
  [9, 1, 2], // minor already past maxBox * 4: keeps minor
])
  add("gainBond", a);

// XP (p.81)
for (const n of [0, 1, 2]) add("approachCost", [n]);
for (const n of [0, 2, 3]) add("skillCost", [n]);
for (const n of [0, 3, 4]) add("modCost", [n]);

// creation (p.44-53)
for (const a of [
  { creative: 2, careful: 0, concerted: 1 },
  { creative: 2, careful: 2, concerted: 0 },
  { creative: 0, careful: 1, concerted: 2 },
  { creative: 3, careful: 0, concerted: 0 },
])
  add("approachesValid", [a]);
add("rollApproaches", [], faces(1, 1)); // 1 point, creative
add("rollApproaches", [], faces(4, 5, 6)); // 4 points, concerted reaches +3
add("rollApproaches", [], faces(6, 1, 1, 1, 1, 6));
for (const s of [1, 2, 3, 4, 5]) add("rollApproaches", [], seeded(s));
for (const [b, g] of [
  [4, 2],
  [7, -1],
  [0, 6],
  [3, 3],
  [3, 4],
])
  add("modsValid", [b, g]);
add("rollMods", [], faces(2, 5));
add("rollMods", [], seeded(11));
for (const s of [
  { academic: 2, guile: 2, focus: 1, trade: 1, observe: 1 },
  { academic: 2, guile: 2, focus: 1 },
  { academic: 2, guile: 2, focus: 1, trade: 1, observe: 1, tinker: 1 },
  { academic: 1, guile: 1, focus: 1, trade: 1, observe: 1 },
  { academic: 2, guile: 2, focus: 1, trade: 1, observe: 1, arcana: 0 },
])
  add("skillsValid", [s]);
add("rollSkills", [], faces(1, 2, 1, 1, 6, 6)); // 3 points: +2 Academic, +1 Focus
add("rollSkills", [], faces(1, 2, 2, 1, 2, 2)); // +2 Impose, then +1 Insight
add("rollSkills", [], faces(6, 6, 1, 1, 1, 1, 1, 1, 6, 6, 1, 1, 1, 1)); // repeats hit the +3 cap, then 1002 floats run the 500-iteration guard
for (const s of [1, 2, 3, 4, 5, 6, 7, 8]) add("rollSkills", [], seeded(s));

const weak = {
  approaches: { creative: 1, careful: 0, concerted: 0 },
  blood_mod: 1,
  guts_mod: 1,
  skills: { tinker: 1, trade: 1 },
};
const strong = {
  approaches: { creative: 2, careful: 1, concerted: 0 },
  blood_mod: 3,
  guts_mod: 3,
  skills: { a: 2, b: 2, c: 1 },
};
const part = { ...strong, blood_mod: 1, guts_mod: 2 };
for (const d of [weak, strong, part, { ...weak, skills: {} }]) {
  add("extraShares", [d]);
  add("pointBudget", [d]);
  add("diceBudget", [d]);
}
add("extraShares", [{ approaches: {}, blood_mod: 0, guts_mod: 0, skills: {} }]);

// items (p.52-54)
const gutsItem = items.find((i) => (i.bonuses || []).some((b) => b.track === "guts"));
const bloodItem = items.find(
  (i) => i.bonuses.length && i.bonuses.every((b) => b.track === "blood")
);
add("isGutsItem", [gutsItem]);
add("isGutsItem", [bloodItem]);
add("isGutsItem", [{}]);
const list1 = list(1);
add("rollOnList", [list1, 3, []], faces(6, 6, 1)); // 13: Sturdy sword
const crit = list1.find((i) => i.points === 12);
add("rollOnList", [list1, 2, [crit]], faces(6, 6, 6, 1)); // owned Guts item rerolls: 7
add("rollOnList", [list1, 2, []], faces(6, 6)); // 12 unowned
add("rollOnList", [list1, 1, []], faces(3)); // plain 1d6
add("rollOnList", [list(2), 3, []], seeded(21));
add("rollOnList", [list(3), 3, []], seeded(22));
add("rollOnList", [list1, 3, []], faces(6, 6, 6)); // 18 is on the list
add("rollOnList", [list1, 4, []], faces(6)); // 24: never on the list, 50 tries, null
add("rollOnList", [[], 2, []], faces(1)); // empty list: null

// powers (p.57)
const bw = powers.find((p) => p.name === "Bind Weapon");
const dispel = powers.find((p) => p.name === "Dispel");
add("addPower", [[], bw]);
add("addPower", [[{ name: "Bind Weapon", kind: "spell", have: 1, max: 1 }], bw]);
add("addPower", [[{ name: "Bind Weapon", kind: "spell", have: 1, max: 1 }], dispel]);
// rest after an enhanced version (p.86), "now" fixed
add("restingMs", [{ rest_until: 1000 + arc.ENHANCED_REST_MS }, 1000]);
add("restingMs", [{ rest_until: 500 }, 1000]);
add("restingMs", [{}, 1000]);
add("restingMs", [{ rest_until: 1000 }, 1000]);

// Doomsday Clock (p.32-33)
for (const a of [
  [1, 4],
  [1, 2.5],
  [0, 3],
  [2, 5],
  [3, 2],
  [4, 4],
  [7, 4],
])
  add("buildClock", a);
add("blankDoom", []);
const clock = { ...arc.blankDoom(), moments: 9, used: 2 };
add("advanceClock", [clock], faces(2, 5, 5));
add("advanceClock", [clock], faces(1, 1, 1)); // no extras
add("advanceClock", [clock], faces(6, 6, 6));
add(
  "advanceClock",
  [{ ...clock, softer: true, omens: [{ resolved: true }, {}, {}] }],
  faces(6, 6)
); // softer + a resolved Omen rolls no die
add("advanceClock", [{ ...clock, softer: true }], faces(6, 6, 6)); // softer caps extra at 1
add("advanceClock", [{ ...clock, used: 8 }], faces(6, 6, 6)); // can't pass its end
add("advanceClock", [{ ...clock, used: 9 }], faces(1, 1, 1));
add("advanceClock", [{ moments: 3 }], faces(6)); // no omens, no used
add("advanceClock", [{ ...clock, omens: [] }], faces(1));
add("advanceClock", [clock], seeded(31));

// heroes
add("blankHero", []);
add(
  "finishHero",
  [{ ...arc.blankHero(), approaches: { creative: 2, careful: 1, concerted: 0 } }],
  faces(1, 1, 6, 6)
);
add("finishHero", [{ ...arc.blankHero(), xp_total: 4 }], seeded(41));
add(
  "finishHero",
  [{ ...arc.blankHero(), blood_mod: 1, guts_mod: 5, name: "Ana" }],
  faces(3, 4, 5, 6)
);

// every exported table and number
entries.push({
  fn: "constants",
  args: [],
  random: [],
  out: Object.fromEntries(
    Object.entries(arc).filter(([, v]) => typeof v !== "function")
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
      "arc vectors differ from the committed file; re-run: node src/config/arc.vectors.mjs"
    );
    process.exit(1);
  }
  console.log(`arc vectors ok (${sorted.length})`);
} else {
  mkdirSync(new URL(".", OUT), { recursive: true });
  writeFileSync(fileURLToPath(OUT), text);
  const n = {};
  for (const e of sorted) n[e.fn] = (n[e.fn] || 0) + 1;
  console.log(JSON.stringify(n), sorted.length);
}
