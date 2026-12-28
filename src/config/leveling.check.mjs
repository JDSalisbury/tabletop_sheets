// Run: node src/config/leveling.check.mjs
import assert from "node:assert/strict";
import { levelUpPatch, pickPatch, POWER_PICKS, advancementFor, maxHP, bloodied, skillTotals, setStartHP } from "./config.js";

const char = {
  lvl: 1, hp: 16, constitution: 18,
  critical1: "crit A", critical2: "crit B",
  utility_1: "util A", utility_2: "util B",
  expert_1: "exp A", expert_2: "exp B",
};
const [crit, util] = POWER_PICKS;

// 1 -> 2: +5 HP and the chosen critical
assert.deepEqual(levelUpPatch(char, "crit B"), { lvl: 2, hp: 35, critical_choice_lvl_2: "crit B" });
// 3 -> 4: nothing to pick
assert.deepEqual(levelUpPatch({ ...char, lvl: 3 }), { lvl: 4, hp: 45 });
// 5 -> 6: the other critical arrives automatically
assert.deepEqual(
  levelUpPatch({ ...char, lvl: 5, critical_choice_lvl_2: "crit B" }),
  { lvl: 6, hp: 55, critical_choice_lvl_2: "crit B", critical_choice_lvl_6: "crit A" }
);
// catching up a missed pick on a level 7 sheet fills both slots
assert.deepEqual(pickPatch(char, util, "util A", 7), {
  utility_choice_lvl_3: "util A",
  utility_choice_lvl_7: "util B",
});
assert.deepEqual(pickPatch(char, crit, "crit A", 3), { critical_choice_lvl_2: "crit A" });
// 6 -> 7 when the level 3 utility pick was never made: the choice fills both
assert.deepEqual(levelUpPatch({ ...char, lvl: 6 }, "util B"), {
  lvl: 7, hp: 60, utility_choice_lvl_3: "util B", utility_choice_lvl_7: "util A",
});
assert.equal(advancementFor("7").xp, 5000);
assert.equal(advancementFor(11), undefined);
// level 10 records the Uber feature
assert.equal(levelUpPatch({ ...char, lvl: 9 }, null, "uber 2").uber_feature, "uber 2");

// HP: 12 + CON score, +5 per level; bloodied is half, rounded down
assert.equal(setStartHP(18), 30);
assert.equal(maxHP({ constitution: 17, lvl: 3 }), 39);
assert.equal(bloodied({ constitution: 17, lvl: 3 }), 19);

// skills: level + key ability mod + stacked bonuses (same skill twice stacks)
const skills = skillTotals({
  lvl: 6, strength: 16, dexterity: 15, wisdom: 13, intelligence: 4, charisma: 8,
  skill1: "athletics", skill1_mod: 4, skill2: "Athletics", skill2_mod: 4, skill3: "", skill3_mod: 0,
});
const by = Object.fromEntries(skills.map((s) => [s.name, s]));
assert.equal(skills.length, 10);
assert.equal(by.athletics.total, 6 + 3 + 8);
assert.equal(by.science.total, 6 - 3);
assert.equal(by.stealth.bonus, 0);

console.log("leveling ok");

import { unlockedPowers } from "./config.js";
{
  const c = { lvl: 7, novice_1: "n1", novice_2: "n2", critical1: "cA", critical2: "cB",
    utility_1: "uA", utility_2: "uB", critical_choice_lvl_2: "cB", utility_choice_lvl_3: "uA" };
  assert.deepEqual(unlockedPowers(c).map((p) => p.text), ["n1", "n2", "cB", "cA", "uA", "uB"]);
  assert.deepEqual(unlockedPowers({ ...c, lvl: 2, utility_choice_lvl_3: null }).map((p) => p.text), ["n1", "n2", "cB"]);
  console.log("unlocked ok");
}

import { discardAlpha, UBER_FEATURES as U } from "./config.js";
{
  const cards = [{ name: "A", used: true, keep: false }, { name: "B", used: true, keep: true }];
  assert.deepEqual(discardAlpha({ lvl: 4, alpha_mutations: cards }).map((c) => c.name), ["", ""]);
  const kept = discardAlpha({ lvl: 8, uber_feature: U[2], alpha_mutations: cards });
  assert.deepEqual(kept.map((c) => [c.name, c.used]), [["B", false], ["", false], ["", false]]);
  console.log("discard ok");
}
