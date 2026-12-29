// Golden vectors for Gamma World's encounter rules, from today's JS.
//   node src/config/encounter.vectors.mjs          write the vectors
//   node src/config/encounter.vectors.mjs --check  fail if the committed file differs
// Entry: {fn, args, random, out}. fn is the JS export name, random every
// random() float the call consumed in order (recorded by wrapping the source;
// every call gets one, even the ones that should not roll), out the return
// value (undefined is null at the top level and a dropped key inside objects).
// A null in args means the argument was left out, so the default applies (JSON
// has no undefined).
// Rows are sorted by fn, then in the order written below; object keys sorted.
// Math.random throws while the cases run, so a rule that reaches for it instead
// of its source fails. d20 takes no source and uses Math.random: it is stubbed
// with the recorded source for that call only.
// random is args[2] of rollDice and rollEach and the `random` option of
// rollAttack and rollDamage; args leaves it out.
// Fixtures are named, not inlined (args only; out is the real return value),
// anywhere inside args:
//   {origins: [a, b?], ...more}  a character sheet: the origins.json rows with
//       those `origin` names (primary a, secondary b), mapped as createCharacter
//       does: defense1/2 = defense, defense_ability1/2 = lvl_1, critical1/2 =
//       lvl_2_or_6, novice_/utility_/expert_1/2, and ac/fort/ref/will = 10 +
//       the origins' sum. The keys in `more` are then set on top.
//   {gear: name, ...more}    the sheet gear row for that catalog.json item:
//       name, note = description, armor_type, ac_bonus, equipped: true
//   {weapon: name, ...more}  the sheet weapon row for that catalog.json item:
//       name, category = weapon_category, ability_modifier = WEAPON_TABLE pair,
//       accuracy, dice, range ("" if none), note: "", bonus: 0, equipped: true
//   {origin: name, field}    parsePower / describePower text: that origin's field
// The "constants" row holds the exported tables.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as fns from "./encounter.js";

const FIX = new URL(
  "../../../backend/app/games/gamma_world/fixtures/",
  import.meta.url
);
const OUT = new URL(
  "../../../backend/app/games/gamma_world/domain/tests/encounter_vectors.json",
  import.meta.url
);
const load = (f) =>
  JSON.parse(readFileSync(new URL(f, FIX))).map((r) => r.fields);
const origins = load("origins.json");
const catalog = load("catalog.json");
const named = (list, n, key = "name") => {
  const row = list.find((r) => r[key] === n);
  if (!row) throw new Error(`no fixture row ${n}`);
  return row;
};

// ---- fixture references: the object built -> what the file shows ----
const refs = new Map();
const ref = (built, shown) => (refs.set(built, shown), built);
const shorten = (v) =>
  refs.has(v)
    ? shorten(refs.get(v))
    : Array.isArray(v)
    ? v.map(shorten)
    : v && typeof v === "object"
    ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, shorten(x)]))
    : v;

// a level 6 sheet with mixed modifiers: STR +3, CON +4, DEX +2, INT -3,
// WIS +1, CHA -1
const stats = {
  lvl: 6,
  strength: 16,
  constitution: 18,
  dexterity: 15,
  intelligence: 4,
  wisdom: 13,
  charisma: 8,
  speed: 6,
  hp: 55,
};
const plain = { ...stats, ac: 10, fort: 12, ref: 13, will: 12 };
const sheet = (names, more = {}) => {
  const rows = names.map((n) => named(origins, n, "origin"));
  const char = {};
  for (const k of ["ac", "fort", "ref", "will"])
    char[k] = rows.reduce((s, o) => s + o[k], 10);
  rows.forEach((o, i) => {
    const n = i + 1;
    Object.assign(char, {
      [`defense${n}`]: o.defense,
      [`defense_ability${n}`]: o.lvl_1,
      [`critical${n}`]: o.lvl_2_or_6,
      [`novice_${n}`]: o.novice,
      [`utility_${n}`]: o.utility,
      [`expert_${n}`]: o.expert,
    });
  });
  return ref(Object.assign(char, more), { origins: names, ...more });
};
const hero = (names, more) => sheet(names, { ...stats, ...more });
const gear = (name, more = {}) => {
  const c = named(catalog, name);
  return ref(
    {
      name,
      note: c.description,
      armor_type: c.armor_type,
      ac_bonus: c.ac_bonus,
      equipped: true,
      ...more,
    },
    { gear: name, ...more }
  );
};
const weapon = (name, more = {}) => {
  const key = named(catalog, name).weapon_category;
  const row = named(fns.WEAPON_TABLE, key, "key");
  return ref(
    {
      name,
      note: "",
      category: key,
      ability_modifier: row.pair,
      accuracy: row.accuracy,
      dice: row.dice,
      range: row.range || "",
      bonus: 0,
      equipped: true,
      ...more,
    },
    { weapon: name, ...more }
  );
};

// a source that returns these floats in turn
const seq = (...v) => {
  let i = 0;
  return () => v[i++ % v.length];
};
// the float that rolls `face` (1-based) on a die with `sides`
const f = (face, sides) => (face - 0.5) / sides;
const seeded = (a) => () => {
  a = (a + 0x6d2b79f5) | 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const stray = () => {
  throw new Error("stray Math.random");
};
Math.random = stray;

// parameters each export declares: shorter calls are padded with undefined so
// the source never lands in a real (or defaulted) parameter
const ARITY = {
  parseDice: 1,
  d20: 0,
  rollDice: 2,
  rollEach: 2,
  initiativeMod: 1,
  defenses: 2,
  defenseBreakdown: 1,
  parsePower: 1,
  basicAttacks: 1,
  powerNumbers: 2,
  payFor: 3,
  takeDamage: 3,
  heal: 2,
  hpState: 1,
  fillNumbers: 2,
  describePower: 2,
  rollAttack: 1,
  critExtras: 1,
  rollDamage: 2,
  armorOf: 1,
  traits: 1,
  traitRules: 1,
  activeConditional: 2,
  speedOf: 3,
  adjustDamage: 4,
  overchargeBonus: 2,
  attackEffects: 2,
  ongoingTotal: 1,
  carrying: 1,
};
const OPTIONS = ["rollAttack", "rollDamage"];
const GLOBAL = ["d20"];

const entries = [];
// shown replaces args in the file when a string repeats the fixtures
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
    args: shown || shorten(args),
    random,
    out: out === undefined ? null : out,
  });
  return out;
};

// ---- dice (p.17) ----
for (const t of [
  "1d10",
  "2d8",
  "10d12",
  "3 D 6",
  "0d6",
  "deals 1d10 extra, then 2d6",
  "d8",
  "7",
  "",
  undefined,
])
  add("parseDice", [t]);

for (const x of [0, 0.5, 0.999999999]) add("d20", [], seq(x));
for (let s = 1; s <= 5; s++) add("d20", [], seeded(s));

for (const fn of ["rollDice", "rollEach"]) {
  for (const [count, sides] of [
    [1, 4],
    [2, 8],
    [3, 6],
    [1, 20],
  ]) {
    add(fn, [{ count, sides }], seeded(10 * count + sides));
    add(fn, [{ count, sides }, false], seq(0));
    add(fn, [{ count, sides }, false], seq(0.999999999));
    add(fn, [{ count, sides }, true]); // critical: maximum, nothing rolled
  }
  add(fn, [{ count: 0, sides: 6 }]);
}

// ---- characters shared by the rules below ----
const names = origins.map((o) => o.origin);
// every origin once as primary and once as secondary
const pairs = names.map((n, i) => [n, names[(i + 1) % names.length]]);
const bare = ref({ ...plain }, plain);
const duster = gear("Leather duster");
const riot = gear("Riot gear");
const sign = gear("Yield sign with leather straps");
const load1 = [{ name: "Anvil", weight: 161 }]; // over STR 16 x 10
const loadOver = [{ name: "Engine", weight: 321 }]; // over STR 16 x 20

const fighters = [
  bare,
  { ...plain, lvl: "1", ac: "10", fort: "12", ref: "13", will: "12" },
  // 10 and 11 give a "0" modifier string
  { ...plain, lvl: 1, strength: 10, dexterity: 11, constitution: 10 },
  // INT beats DEX, CHA beats WIS
  { ...plain, intelligence: 20, charisma: 18 },
  { ...plain, gear: [duster] },
  { ...plain, gear: [duster, sign] },
  { ...plain, gear: [riot, sign] },
  { ...plain, gear: [duster, riot] },
  hero(["Telekinetic", "Yeti"]),
  hero(["Fey", "Hypercognitive"]),
  hero(["Fey", "Temporal"], { gear: [riot] }),
  hero(["Prescient", "Felinoid"], { gear: [duster] }),
  hero(["Miniature", "Sharkoid"]),
  hero(["Invisible", "Telekinetic"], { gear: [riot] }),
];

// ---- initiative (p.32) and defenses (p.23, 32, 73, 86) ----
for (const c of fighters) {
  add("initiativeMod", [c]);
  add("defenses", [c]);
  add("defenseBreakdown", [c]);
}
add("defenses", [bare, {}]);
add("defenses", [bare, { secondWind: true }]);
add("defenses", [bare, { healPenalty: 2 }]);
add("defenses", [bare, { secondWind: true, healPenalty: 2 }]);
for (const c of Object.keys(fns.CONDITIONS))
  add("defenses", [bare, { conditions: [c] }]);
add("defenses", [bare, { conditions: ["unconscious", "prone", "nonsense"] }]);
add("defenses", [
  hero(["Telekinetic", "Yeti"]),
  { conditions: ["unconscious"] },
]);
for (const s of Object.keys(fns.SITUATIONS)) {
  add("defenses", [hero(["Miniature", "Sharkoid"]), { situations: [s] }]);
}
add("defenses", [
  hero(["Fey", "Telekinetic"], { gear: [duster] }),
  { secondWind: true, healPenalty: 1, conditions: ["dazed"] },
]);
// a situational trait with no defense bonus
add("defenses", [
  hero(["Sharkoid", "Weather Witch"]),
  { situations: Object.keys(fns.SITUATIONS) },
]);
// pins current behavior: an armor row with no name is labelled "Armor"
add("defenseBreakdown", [
  { ...plain, gear: [{ armor_type: "light", ac_bonus: 3, equipped: true }] },
]);
// pins current behavior: an origins bonus of 0 leaves the "Origins" part out
add("defenseBreakdown", [{ ...plain, ac: 10, fort: 10, ref: 10, will: 10 }]);

// ---- power text (p.25, 27) ----
const powers = [
  "SINGULARITY - Enounter Dark Physical Standard Action Area burst 2 within 10 squares TARGET: Each creature in burst. ATTACK: CON + LVL VS Fort. HIT: 2d8 + CON-MOD + LVL physical DMG. EFFECT: You pull the target 2 squares.",
  "GRAVITATIONAL PULSE - At-Will Dark Physical Standard Action Ranged 10 TARGET: One creature. ATTACK: CON + LVL VS Fort. HIT: 1d10 + CON-MOD + 2x LVL physical DMG and the target is slowed",
  "RABBIT PUNCH - At-Will • Bio, Physical, Weapon Standard Action Melee weapon Target: One creature Attack: Strength + your level accuracy vs. AC Hit: 1[W] + Strength modifier + your level physical damage",
  "SLAM - At-Will Bio, Weapon Standard Action Melee weapon Attack: STR + LVL vs. AC Hit: 2[W] + STR-MOD",
  "CLEAVE - At Will Weapon Standard Action Attack: DEX vs AC Hit: [W] + DEXMOD",
  "DOUBLE - Daily Psi Minor Action Ranged 5 Attack: WIS + your level vs. Will Hit: 3d6 + Wisdom modifier + twice your level psychic damage Miss: Half damage.",
  "TRIPLE - Daily Standard Action Attack: CHA + LVL vs Reflex Hit: 1d8 + CHA-MOD + 3 x your level damage.",
  "STREAK - Encounter Standard Action Attack: Intelligence vs. Ref Hit: 2d10 + INT MOD fire damage. MISS: half DAMAGE",
  "NO NUMBERS - Encounter Standard Action Attack: STR vs. AC Hit: 2d6 damage",
  "ODD DEFENSE - Encounter Standard Action Attack: STR + LVL vs. Initiative Hit: 1d6 + LVL",
  "BAD ABILITY - Encounter Standard Action Attack: Luck + LVL vs. AC Hit: 1d6 + LUCK-MOD",
  "NO DICE - Encounter Standard Action Attack: STR vs. AC Hit: The target is dazed.",
  "WEAPON LATE - At-Will Standard Action Melee weapon Attack: STR vs. AC Hit: 1d6",
  "NO ACTION - At-Will Weapon Attack: STR vs. AC Hit: 1d6",
  "REACT - Encounter Dark Immediate Reaction Personal",
  "STOP - Encounter Immediate Interrupt Personal",
  "SWING - At-Will Opportunity Action Melee 1",
  "HOP - Encounter • Bio Move Action Personal Effect: You jump.",
  "BE GOOD - Encounter Dark Psychic Minor Action Ranged 5",
  "SHOUT - At-Will Free Action Personal",
  // pins current behavior: frequency is the first of at-will, encounter, daily
  // found anywhere in the text, keyword or not (encounter.js:95)
  "PLAIN - Standard Action Effect: lasts until the end of the encounter.",
  "DAILY BUT - Daily Standard Action Effect: once this encounter.",
  "NOTHING - Standard Action",
  "SINGULARITY - x",
  "Just a sentence.",
  "",
  undefined,
];
const describeOnly = [
  "When you score a critical hit, the target takes ongoing 10 physical (save ends).",
  "BEAM - Encounter • Bio, Dark Standard Action Close burst 2 Requirement: A free hand. Trigger: you are hit. Target: all. Attack: CON vs. AC Hit: 1d6. Miss: nothing for LVL. Effects: a. Special: b. Sustain Minor: c. Aftereffects: d.",
  "ALL NUMBERS - Daily Standard Action Personal Hit: 1d6 + 2x LVL + 4 x your level + twice your level + STR + Constitution modifier + accuracy + 3 [W]",
  "HEADLESS Attack: STR vs. AC",
];
const parsed = [];
for (const t of powers) parsed.push(add("parsePower", [t]));

const armed = hero(["Yeti", "Canine"], {
  weapons: [weapon("Sledgehammer", { bonus: 2 })],
});
for (const t of [...powers, ...describeOnly]) add("describePower", [bare, t]);
for (const t of powers.slice(0, 4)) add("describePower", [armed, t]);

// every origin's own power texts, on that origin's sheet
for (const o of origins)
  for (const field of ["novice", "utility", "expert", "lvl_2_or_6"]) {
    const by = { origin: o.origin, field };
    add("parsePower", [o[field]], undefined, [by]);
    const c = hero([o.origin]);
    add("describePower", [c, o[field]], undefined, [shorten(c), by]);
  }

for (const c of [bare, armed])
  for (const p of parsed.slice(0, 12)) add("powerNumbers", [c, p]);
add("powerNumbers", [bare, {}]);

for (const line of [
  "STR CON DEX INT WIS CHA",
  "strength, Constitution, dexterity, intelligence, Wisdom and charisma",
  "CON-MOD CONMOD con mod Strength modifier INT-modifier",
  "LVL, Your Level, 2x LVL, 2 x your level, 0x LVL, TWICE your level",
  "Accuracy [W] 1[W] 2 [w] 0[W]",
  // pins current behavior: the ordinary word "con" reads as the CON modifier
  "a long con by the constitutional Dexter",
  "1d10 + CON-MOD + LVL",
  "no numbers here",
  "",
])
  for (const c of [bare, armed]) add("fillNumbers", [c, line]);

// ---- basic attacks (p.74-76) ----
const weaponNames = fns.WEAPON_TABLE.map(
  (w) => catalog.find((c) => c.weapon_category === w.key).name
);
for (const c of [
  bare,
  { ...plain, weapons: [] },
  { ...plain, weapons: [weapon("Glock", { equipped: false })] },
  // ties go to STR and DEX
  { ...plain, constitution: 16, intelligence: 15 },
  // the other ability of each pair is better
  { ...plain, strength: 8, intelligence: 20 },
  ...weaponNames.map((n) => ({ ...plain, weapons: [weapon(n)] })),
  {
    ...plain,
    weapons: [
      weapon("Machete", { bonus: "2", accuracy: "3" }),
      weapon("Glock", { equipped: false }),
      weapon("Shotgun"),
    ],
  },
  // blank form rows: 1d8, the DEX pair, no accuracy
  { ...plain, weapons: [{ equipped: true }] },
  {
    ...plain,
    weapons: [
      {
        equipped: true,
        name: "",
        ability_modifier: "CON",
        dice: "?",
        bonus: -1,
      },
    ],
  },
  { ...plain, strength: 6, constitution: 6, weapons: [weapon("Sledgehammer")] },
])
  add("basicAttacks", [c]);

// ---- actions (p.18, 85) ----
const spends = [
  {},
  { standard: true },
  { move: true },
  { minor: true },
  { standard: true, move: true },
  { standard: true, minor: true },
  { move: true, minor: true },
  { standard: true, move: true, minor: true },
  { standard: false },
];
for (const action of ["standard", "move", "minor"])
  for (const spent of spends) {
    add("payFor", [action, spent]);
    add("payFor", [action, spent, { dazed: true }]);
  }
for (const action of ["free", "immediate", "opportunity"])
  add("payFor", [action, {}]);
add("payFor", ["minor", {}, {}]);

// ---- hit points (p.23-24, 85-86) ----
for (const [hp, temp, n] of [
  [20, 0, 8],
  [20, 5, 8],
  [20, 10, 8],
  [20, 8, 8],
  [3, 0, 8],
  ["20", "5", 8],
  [20, "", 8],
  [20, undefined, 8],
  [20, 5, 0],
])
  add("takeDamage", [hp, temp, n]);
// max HP 55, bloodied 27
for (const [hp, n] of [
  [-4, 10],
  [0, 5],
  [20, 7],
  [50, 27],
  [55, 1],
  ["-4", 10],
  ["20", 7],
  [20, 0],
  // pins current behavior: hp already above max is cut down to max
  [60, 0],
])
  add("heal", [{ ...plain, hp }, n]);
for (const hp of [55, 28, 27, 1, 0, -26, -27, -40, "27", "", "-27"])
  add("hpState", [{ ...plain, hp }]);

// ---- attacks (p.19) ----
const strike = {
  attackBonus: 10,
  damage: { dice: { count: 1, sides: 10 }, flat: 16 },
};
for (const x of [0, 0.049, 0.05, 0.5, 0.95, 0.999999999]) {
  add("rollAttack", [strike], seq(x));
  add("rollAttack", [strike, { advantage: true }], seq(x));
}
add("rollAttack", [strike, {}]);
add("rollAttack", [strike, { modifier: -2 }]);
add("rollAttack", [strike, { advantage: true, modifier: -5 }]);
add("rollAttack", [strike, { advantage: false, modifier: 1 }]);

// ---- critical hits and damage (p.17, 34, 86) ----
const crits = (names, lvl) => {
  const c = sheet(names, {
    ...stats,
    lvl,
    critical_choice_lvl_2: named(origins, names[0], "origin").lvl_2_or_6,
  });
  // the choice repeats the fixture text, so show it by name
  refs.get(c).critical_choice_lvl_2 = { origin: names[0], field: "lvl_2_or_6" };
  return c;
};
for (const p of pairs) add("critExtras", [crits(p, 6)]);
for (const lvl of [1, 2, 5]) add("critExtras", [crits(["A.I.", "Yeti"], lvl)]);
add("critExtras", [bare]);

const big = {
  attackBonus: 9,
  damage: { dice: { count: 2, sides: 10 }, flat: 9 },
};
const flags = [
  [],
  [{}],
  [{ crit: true }],
  [{ miss: true }],
  [{ weakened: true }],
  [{ miss: true, weakened: true }],
  [{ crit: true, weakened: true }],
  [{ crit: true, miss: true, weakened: true }],
];
let s = 100;
for (const c of [
  bare, // no critical benefit
  crits(["A.I.", "Yeti"], 2), // one extra die
  crits(["A.I.", "Shadoweaver"], 6), // two
  crits(["Vampire", "Demonic"], 6), // benefits with no extra dice
])
  for (const item of [strike, big])
    for (const o of flags) add("rollDamage", [c, item, ...o], seeded(s++));
add(
  "rollDamage",
  [
    bare,
    { damage: { dice: { count: 1, sides: 4 }, flat: -6 } },
    { miss: true },
  ],
  seq(0)
); // pins current behavior: a negative total stays negative and halves downward

// ---- armor (p.73) ----
const custom = (armor_type, ac_bonus, name, equipped = true) => ({
  name,
  armor_type,
  ac_bonus,
  equipped,
});
const armorNames = catalog.filter((c) => c.armor_type).map((c) => c.name);
for (const list of [
  undefined,
  [],
  ...armorNames.map((n) => [gear(n)]),
  [duster, riot, sign],
  [riot, duster],
  [gear("Riot gear", { equipped: false }), duster],
  [custom("light", 3, "first"), custom("light", 3, "second")],
  [custom("shield", 1, "a"), custom("shield", "2", "b")],
  [custom("light", "9", "string bonus"), riot],
  // pins current behavior: among +0 pieces the last one wins
  [custom("light", 0, "first"), custom("heavy", 0, "second")],
  [custom("light", null, "no bonus")],
  [custom("shield", 0, "lid")],
  [custom("light", -1, "cursed")],
  [custom("", 5, "rope"), custom("cape", 5, "cape")],
])
  add("armorOf", [{ gear: list }]);

// ---- origin traits (pp.35-57) ----
const traitChars = [
  {},
  ...pairs.map((p) => sheet(p)),
  sheet(["Extraterrestrial", "Prehistoric"]), // two Omega Charge modifiers add up
  sheet(["Rat Swarm", "Ectoplasmic"]),
  ...[
    "You take 5 extra cold dmg.",
    "You have vulnerable 5 to dmg.",
    "Gain resist 3 fire against melee and ranged attacks",
    "Reduce your speed by 2. You take a -1 penalty to speed.",
    "You have a +2 to speed.",
    "Your effective level is increased by one for the purposes of salvaging.",
    "Your effective level is increased by three for the purposes of salvaging.",
    "Your effective level is increased by 4 for the purposes of salvaging.",
    "Your effective level is increased by many for the purposes of salvaging.",
    "You gain a +3 bonus to saving throws. You gain a +1 bonus on saving throws.",
    // pins current behavior: the same rule in two traits counts once
    "You have regeneration 2. You have regeneration 5.",
  ].map((defense_ability1) => ({ defense_ability1 })),
];
// pins current behavior: Hemokinetic's "fast healing 3" matches no rule, so it
// never heals at the start of a turn (only "regeneration N" does)
traitChars.push(sheet(["Hemokinetic"]));
for (const c of traitChars) {
  add("traits", [c]);
  add("traitRules", [c]);
}

const conditional = [
  hero(["Telekinetic", "Fey"]),
  hero(["Hawkoid", "Angelic"]),
  hero(["Sharkoid", "Weather Witch"]),
  hero(["Miniature", "Invisible"]),
  hero(["Fey", "Yeti"], { gear: [riot] }),
];
const everywhere = Object.keys(fns.SITUATIONS);
for (const c of conditional) {
  add("activeConditional", [c]);
  add("activeConditional", [c, {}]);
  add("activeConditional", [c, { situations: everywhere }]);
  add("activeConditional", [c, { conditions: ["unconscious"] }]);
  add("activeConditional", [c, { armorType: "heavy" }]);
  add("activeConditional", [c, { armorType: "" }]);
}

// ---- speed (p.32, 73, 77, 86) ----
for (const c of [
  bare,
  { ...plain, speed: undefined },
  { ...plain, speed: "7" },
  // pins current behavior: a speed of 0 reads as the default 6
  { ...plain, speed: 0 },
  { ...plain, gear: [riot] },
  { ...plain, inventory_items: load1 },
  { ...plain, inventory_items: loadOver },
  { ...plain, speed: 1, gear: [riot] },
  hero(["Speedster", "Simian"]),
  hero(["Speedster", "Simian"], { gear: [riot] }),
  hero(["Felinoid", "Wheeled"], { gear: [duster] }),
  hero(["Reanimated", "Seismic"]),
  hero(["Chelonian", "Hoofed"]),
  hero(["Giant", "Yeti"], { gear: [riot] }),
  hero(["Giant", "Yeti"], { inventory_items: loadOver }),
  hero(["Fey", "Yeti"]),
  hero(["Fey", "Yeti"], { gear: [riot] }),
  hero(["Reanimated", "Seismic"], { speed: 1, gear: [riot] }), // never below 0
])
  add("speedOf", [c]);
for (const c of Object.keys(fns.CONDITIONS)) add("speedOf", [bare, [c]]);
add("speedOf", [bare, ["slowed", "immobilized"]]);
add("speedOf", [{ ...plain, speed: 1 }, ["slowed"]]);
add("speedOf", [hero(["Fey", "Yeti"]), ["unconscious"], ["flying"]]);

add("speedOf", [hero(["Sharkoid", "Weather Witch"]), [], ["outdoors"]]);
add("speedOf", [bare, ["nonsense"]]);

// ---- resistance and vulnerability ----
const hides = [
  bare,
  hero(["Plant", "Yeti"]),
  hero(["Animated", "Seismic"]),
  hero(["Ectoplasmic", "Entropic"]),
  hero(["Rat Swarm", "Chelonian"]),
  hero(["Lepidoptoid", "Radioactive"]),
];
for (const c of hides)
  for (const type of ["physical", "fire", "acid", "cold", "necrotic"])
    add("adjustDamage", [c, 12, type]);
for (const c of hides)
  for (const attackKind of ["melee", "ranged", "close", "area"])
    add("adjustDamage", [c, 12, "physical", { attackKind }]);
for (const c of hides) {
  add("adjustDamage", [c, 12, "necrotic", { bloodied: true }]);
  add("adjustDamage", [c, 12, "fire", { chosen: "fire" }]);
  add("adjustDamage", [c, 12, "cold", { chosen: "fire" }]);
  add("adjustDamage", [c, 3, "cold"]); // resistance never goes below 0
  add("adjustDamage", [c, 0, "fire"]); // no damage: vulnerability adds nothing
  add("adjustDamage", [c, 12]);
}

// ---- overcharge (p.34) ----
for (const [source, keywords] of [
  ["Dark", ["Dark", "Psychic"]],
  ["Dark", ["dARK"]],
  ["Dark", ["Bio"]],
  ["Dark", []],
  ["Dark", undefined],
  ["", [""]],
  [undefined, ["Bio"]],
])
  add("overchargeBonus", [{ overcharge_bonus1: source }, keywords]);
add("overchargeBonus", [
  { overcharge_bonus1: "Dark", overcharge_bonus2: "Bio" },
  ["Bio"],
]);

// ---- conditions on attacks (pp.85-86) ----
add("attackEffects", []);
add("attackEffects", [[]]);
add("attackEffects", [[], { running: true }]);
for (const c of [...Object.keys(fns.CONDITIONS), "nonsense"]) {
  add("attackEffects", [[c]]);
  add("attackEffects", [[c], { running: true }]);
}
add("attackEffects", [["prone", "restrained", "weakened"], { running: true }]);
const tricky = [
  hero(["Empath", "Yeti"]),
  hero(["A.I.", "Yeti"]),
  hero(["Anneloid", "Yeti"]),
];
for (const char of tricky)
  for (const c of ["dazed", "prone", "stunned", "unconscious"]) {
    add("attackEffects", [[c], { char }]);
    add("attackEffects", [[c, "surprised"], { char, running: true }]);
  }
for (const char of conditional) {
  add("attackEffects", [[], { char }]);
  add("attackEffects", [[], { char, situations: everywhere }]);
}

// ---- ongoing damage (p.28, 85) ----
for (const list of [
  undefined,
  [],
  [{ type: "fire", amount: 5 }],
  [
    { type: "poison", amount: 5 },
    { type: "fire", amount: 10 },
    { type: "fire", amount: 5 },
    { type: "poison", amount: "10" },
  ],
  [
    { type: "fire", amount: "x" },
    { type: "", amount: 5 },
  ],
])
  add("ongoingTotal", [list]);

// ---- carrying (p.77) ----
const stuff = (weight, quantity) => ({ name: "crate", weight, quantity });
for (const c of [
  {},
  { strength: 16 },
  { strength: "16", inventory_items: [stuff(160)] }, // exactly normal
  { strength: 16, inventory_items: [stuff(160.1)] },
  { strength: 16, inventory_items: [stuff(320)] }, // exactly the heavy limit
  { strength: 16, inventory_items: [stuff(320.1)] },
  {
    strength: 16,
    inventory_items: [stuff(10, 3), stuff("2.5", "2"), stuff(4, 0), stuff("")],
    // gear and weapons ignore quantity
    gear: [stuff(5, 9)],
    weapons: [stuff(7, 9)],
  },
  { strength: 16, inventory_items: [stuff(0.1), stuff(0.2)] },
  // shown to 1 decimal, but the unrounded total decides the status
  { strength: 16, inventory_items: [stuff(160.04)] },
  { inventory_items: [stuff(1)] },
])
  add("carrying", [c]);

// every exported function has a case (tables are in the constants row)
const seen = new Set(entries.map((e) => e.fn));
for (const [name, v] of Object.entries(fns))
  if (typeof v === "function" && !seen.has(name))
    throw new Error(`no vector for ${name}`);

entries.push({
  fn: "constants",
  args: [],
  random: [],
  out: Object.fromEntries(
    Object.entries(fns).filter(([, v]) => typeof v !== "function")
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
      "gamma encounter vectors differ from the committed file; re-run: node src/config/encounter.vectors.mjs"
    );
    process.exit(1);
  }
  console.log(`gamma encounter vectors ok (${sorted.length})`);
} else {
  mkdirSync(new URL(".", OUT), { recursive: true });
  writeFileSync(fileURLToPath(OUT), text);
  const n = {};
  for (const e of sorted) n[e.fn] = (n[e.fn] || 0) + 1;
  console.log(JSON.stringify(n), sorted.length);
}
