// Run: node src/config/morkborg.check.mjs
// Uses the backend's fixtures so the rules run against the real book data.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as mb from "./morkborg.js";

const FIX = new URL(
  "../../../../Python_Code/gamma-char-gen/app/core/fixtures/mork_borg/",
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
  tables: load("tables.json"),
};
const seq = (...v) => {
  let i = 0;
  return () => v[i++ % v.length];
};
const byName = (n) => ref.classes.find((c) => c.name === n);

// dice
assert.equal(
  mb.roll("d4", () => 0.99),
  4
);
assert.equal(
  mb.roll("3d6+2", () => 0),
  5
);
assert.equal(
  mb.roll("2d6x10", () => 0.99),
  120
);
assert.equal(
  mb.roll("66+d6", () => 0),
  67
);
// ability table (p.26)
assert.deepEqual(
  [3, 5, 8, 12, 13, 16, 20].map(mb.abilityFromScore),
  [-3, -2, -1, 0, 1, 2, 3]
);
assert.equal(mb.withPresence("Presence+4 torches", 2), "6 torches");

// every class creates a legal character, many times over
for (const cls of ref.classes) {
  for (let i = 0; i < 300; i++) {
    const c = mb.createCharacter(ref, cls);
    for (const a of mb.ABILITIES)
      assert.ok(c[a] >= -3 && c[a] <= 3, `${cls.name} ${a} ${c[a]}`);
    assert.ok(c.max_hp >= 1 && c.hp === c.max_hp);
    assert.equal(c.features.length, cls.features_count);
    assert.equal(
      new Set(c.features.map((f) => f.name)).size,
      c.features.length
    );
    assert.equal(c.traits.terrible.length, 2);
    assert.ok(c.traits.body && c.traits.habit && c.traits.tale);
    assert.ok(c.weapons[0].damage, `${cls.name} weapon ${c.weapons[0].name}`);
    assert.ok([0, 1, 2, 3].includes(c.armor.tier));
    assert.ok(
      !c.equipment.some((e) => /Presence\+/.test(e.name)),
      "Presence resolved in gear"
    );
    if (cls.name === "Fanged Deserter") {
      assert.equal(c.scrolls.length, 0); // illiterate
      assert.ok(c.weapons.some((w) => w.name === "Bite"));
    }
    if (cls.name === "Esoteric Hermit") assert.ok(c.scrolls.length >= 1);
    if (cls.name === "Wretched Royalty")
      assert.notEqual(c.armor.name, "Heavy armor");
    if (cls.name === "Gutterborn Scum") assert.ok(c.armor.tier <= 1); // d2 armor
    if (cls.name === "Classless" && c.scrolls.length) {
      assert.ok(c.armor.tier <= 1); // d2 with a scroll
      assert.ok(
        [
          "Femur",
          "Staff",
          "Shortsword",
          "Knife",
          "Warhammer",
          "Sword",
        ].includes(c.weapons[0].name)
      );
    }
  }
}

// tests and DR modifiers
const base = {
  strength: 1,
  agility: 0,
  presence: 2,
  toughness: 0,
  hp: 5,
  max_hp: 8,
  equipment: [],
  weapons: [],
  scrolls: [],
  armor: { tier: 0, current_tier: 0 },
};
assert.equal(mb.test(base, "strength", 12, {}, () => 0.5).total, 12); // d20 11 + 1
assert.equal(mb.test(base, "agility", 12, {}, () => 0).fumble, true);
assert.equal(mb.test(base, "agility", 12, {}, () => 0.99).crit, true);
const heavy = { ...base, armor: { tier: 3, current_tier: 1 } };
assert.equal(mb.test(heavy, "agility", 12, {}, () => 0.5).dr, 16);
assert.equal(
  mb.test(heavy, "agility", 12, { defence: true }, () => 0.5).dr,
  14
);
const scum = { ...base, classRules: byName("Gutterborn Scum").rules };
assert.equal(mb.test(scum, "presence", 12, {}, () => 0.5).dr, 10);
const deserter = { ...base, classRules: byName("Fanged Deserter").rules };
assert.equal(mb.test(deserter, "agility", 12, {}, () => 0.5).dr, 14);
assert.equal(
  mb.test(deserter, "agility", 12, { defence: true }, () => 0.5).dr,
  12
);
const loaded = { ...base, equipment: Array(10).fill({ name: "Rock" }) }; // Strength+8 = 9
assert.equal(mb.load(loaded).heavy, true);
assert.equal(mb.test(loaded, "strength", 12, {}, () => 0.5).dr, 14);

// attacks: crit doubles, ranged uses Presence
const crit = mb.attack(
  base,
  { name: "Sword", damage: "d6" },
  12,
  seq(0.99, 0.99)
);
assert.equal(crit.crit, true);
assert.equal(crit.damage, 12);
assert.equal(
  mb.attack(base, { name: "Bow", damage: "d6", ranged: true }, 12, () => 0.5)
    .ability,
  "presence"
);
assert.equal(
  mb.attack(base, { name: "Sword", damage: "d6" }, 12, () => 0).damage,
  0
);
// armor soaks by current tier; shield 1 more
assert.deepEqual(
  mb.soak({ armor: { current_tier: 3 }, shield: true }, 10, () => 0.99),
  { armor: 6, shield: 1, taken: 3 }
);
assert.equal(mb.soak({ armor: { current_tier: 0 } }, 4).taken, 4);

// powers
assert.match(mb.canUsePowers(heavy), /armor/);
assert.equal(
  mb.canUsePowers({
    ...base,
    armor: { tier: 2 },
    classRules: byName("Heretical Priest").rules,
  }),
  ""
);
assert.match(mb.canUsePowers({ ...base, armor: { tier: 2 } }), /armor/);
assert.match(mb.canUsePowers(deserter), /Illiterate/);
assert.equal(
  mb.dailyPowers(base, () => 0),
  3
);
assert.equal(mb.readScroll(base, () => 0).hpLost, 1);

// rest and infection
assert.equal(mb.rest(base, "night", () => 0.99).hp, 8); // capped at max
assert.equal(mb.rest({ ...base, infected: true }, "night", () => 0).hp, 4);

// getting better (p.33): low abilities rise unless d6 is 1
const better = mb.getBetter(
  {
    ...base,
    strength: 1,
    agility: -3,
    presence: 2,
    toughness: 6,
    max_hp: 5,
    silver: 0,
  },
  seq(0.99, 0.99, 0.99, 0.99, 0.99, 0.99, 0.5, 0.5, 0, 0.5, 0.1, 0.5)
);
assert.ok(better.next.max_hp > 5);
assert.equal(better.next.agility, -3); // d6 1: reduced, never below -3
assert.ok(better.next.toughness <= 6);
assert.match(mb.broken(() => 0.99).text, /Dead/);
// Scum: a second specialty, never the one kept
const gutter = byName("Gutterborn Scum");
assert.ok(mb.extraSpecialty(gutter));
assert.ok(!mb.extraSpecialty(byName("Heretical Priest")));
const two = mb.rollSpecialties(gutter, [gutter.features[0]], 2, () => 0);
assert.equal(two.length, 2);
assert.notEqual(two[1].name, gutter.features[0].name);
assert.equal(mb.rollSpecialties(gutter, [], 2).length, 2);
// portrait prompt tracks the sheet
const sample = mb.createCharacter(ref, byName("Gutterborn Scum"));
const prompt = mb.portraitPrompt(
  { ...sample, name: "Grimrik", description: "Lost an eye to a rat" },
  "Gutterborn Scum"
);
assert.match(prompt, /Grimrik, a Gutterborn Scum/);
assert.match(prompt, /Lost an eye to a rat/);
assert.match(prompt, new RegExp(sample.traits.terrible[0]));
assert.doesNotMatch(mb.portraitPrompt({}, "Classless"), /Classless/);
console.log("mork borg ok");
