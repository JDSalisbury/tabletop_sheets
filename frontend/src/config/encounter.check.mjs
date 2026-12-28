// Run: node src/config/encounter.check.mjs
import assert from "node:assert/strict";
import {
  parsePower, payFor, takeDamage, heal, hpState, defenses,
  basicAttacks, powerNumbers, rollDice, initiativeMod,
} from "./encounter.js";

const ellan = {
  lvl: 6, constitution: 18, strength: 16, dexterity: 15, intelligence: 4,
  wisdom: 13, charisma: 8, ac: 10, fort: 12, ref: 13, will: 12, hp: 55, weapons: [],
};

// powers as stored in the database
const singularity = parsePower(
  "SINGULARITY - Enounter Dark Physical Standard Action Area burst 2 within 10 squares TARGET: Each creature in burst. ATTACK: CON + LVL VS Fort. HIT: 2d8 + CON-MOD + LVL physical DMG. EFFECT: You pull the target 2 squares."
);
assert.equal(singularity.name, "SINGULARITY");
assert.equal(singularity.frequency, "encounter");
assert.equal(singularity.action, "standard");
assert.deepEqual(singularity.attack, { ability: "constitution", level: true, accuracy: false, vs: "FORT" });
assert.deepEqual(powerNumbers(ellan, singularity), {
  attackBonus: 4 + 6,
  damage: { dice: { count: 2, sides: 8 }, flat: 4 + 6 },
});

const pulse = parsePower(
  "GRAVITATIONAL PULSE - At-Will Dark Physical Standard Action Ranged 10 TARGET: One creature. ATTACK: CON + LVL VS Fort. HIT: 1d10 + CON-MOD + 2x LVL physical DMG and the target is slowed"
);
assert.equal(pulse.frequency, "at-will");
assert.equal(powerNumbers(ellan, pulse).damage.flat, 4 + 12);

const punch = parsePower(
  "RABBIT PUNCH - At-Will • Bio, Physical, Weapon Standard Action Melee weapon Target: One creature Attack: Strength + your level accuracy vs. AC Hit: 1[W] + Strength modifier + your level physical damage"
);
assert.deepEqual(punch.attack, { ability: "strength", level: true, accuracy: true, vs: "AC" });
// weapon power: STR 3 + level 6 + unarmed accuracy 3 (p.32)
assert.equal(powerNumbers(ellan, punch).attackBonus, 12);
// unarmed: quick 1d4 is the first basic attack, so 1[W] = 1d4
assert.deepEqual(powerNumbers(ellan, punch).damage, { dice: { count: 1, sides: 4 }, flat: 3 + 6 });

assert.equal(parsePower("SIDEWAYS GRAVITY - Encounter Dark Immediate Reaction Personal").action, "immediate");
assert.equal(parsePower("BUNNY HOP - Encounter • Bio Move Action Personal").action, "move");
assert.equal(parsePower("BE G00D - Encounter Dark Psychic Minor Action Ranged 5").action, "minor");
assert.equal(parsePower("SINGULARITY - x").attack, null);

// basic attacks: unarmed when nothing is equipped; better ability of the pair
const [quick, powerful] = basicAttacks(ellan);
assert.equal(quick.attackBonus, 2 + 6 + 3); // DEX 15 (+2) beats INT 4
assert.equal(powerful.attackBonus, 4 + 6 + 2); // CON 18 (+4) beats STR 16
const sword = basicAttacks({ ...ellan, weapons: [{ name: "Rebar", equipped: true, ability_modifier: "Str/Con", accuracy: 2, dice: "1d10", bonus: 1 }] });
assert.equal(sword.length, 1);
assert.deepEqual(sword[0].damage, { dice: { count: 1, sides: 10 }, flat: 4 + 6 + 1 });

// trading down actions (p.18)
assert.equal(payFor("standard", {}), "standard");
assert.equal(payFor("standard", { standard: true }), null);
assert.equal(payFor("move", { move: true }), "standard");
assert.equal(payFor("minor", { minor: true, move: true }), "standard");
assert.equal(payFor("free", {}), null);

// temp HP absorbs damage first; healing from dying starts at 0
assert.deepEqual(takeDamage(20, 5, 8), { hp: 17, temp: 0 });
assert.deepEqual(takeDamage(20, 10, 8), { hp: 20, temp: 2 });
assert.equal(heal({ ...ellan, hp: -4 }, 10), 10);
assert.equal(heal({ ...ellan, hp: 50 }, 27), 55);
assert.equal(hpState({ ...ellan, hp: 27 }), "bloodied");
assert.equal(hpState({ ...ellan, hp: 0 }), "dying");
assert.equal(hpState({ ...ellan, hp: -27 }), "dead");

// matches the sheet's chips for Ellan: AC 18, FORT 22, REF 22, WILL 19
assert.deepEqual(defenses({ ...ellan, ac: 10, fort: 12, ref: 14, will: 12 }), { AC: 18, FORT: 22, REF: 22, WILL: 19 });
assert.equal(defenses(ellan, { secondWind: true }).AC, defenses(ellan).AC + 2);
assert.equal(initiativeMod(ellan), 8);
assert.equal(rollDice({ count: 2, sides: 8 }, true), 16);
assert.equal(rollDice({ count: 3, sides: 6 }, false, () => 0), 3);
console.log("encounter ok");

import { describePower, fillNumbers } from "./encounter.js";
{
  const label = (parts) => parts.filter((p) => p.label).map((p) => `${p.label}=${p.value}`);
  const pulse = describePower(ellan,
    "GRAVITATIONAL PULSE - At-Will Dark Physical Standard Action Ranged 10 TARGET: One creature. ATTACK: CON + LVL VS Fort. HIT: 1d10 + CON-MOD + 2x LVL physical DMG and the target is slowed until end of your next turn.");
  assert.equal(pulse.name, "GRAVITATIONAL PULSE");
  assert.equal(pulse.frequency, "at-will");
  assert.deepEqual(pulse.keywords, ["Dark", "Physical"]);
  assert.equal(pulse.actionLabel, "Standard Action");
  assert.equal(pulse.range, "Ranged 10");
  assert.deepEqual(pulse.sections.map((s) => s.label), ["target", "attack", "hit"]);
  // CON and CON-MOD are both the Constitution modifier (+4), LVL is 6
  assert.deepEqual(label(pulse.sections[1].parts), ["CON=4", "LVL=6"]);
  assert.deepEqual(label(pulse.sections[2].parts), ["CON=4", "2×LVL=12"]);
  // the text between numbers is kept
  assert.equal(pulse.sections[2].parts.map((p) => p.text).join(""), "1d10 + CON-MOD + 2x LVL physical DMG and the target is slowed until end of your next turn");

  const punch = describePower(ellan,
    "RABBIT PUNCH - At-Will • Bio, Physical, Weapon Standard Action Melee weapon Target: One creature Attack: Strength + your level accuracy vs. AC Hit: 1[W] + Strength modifier + your level physical damage");
  assert.deepEqual(punch.keywords, ["Bio", "Physical", "Weapon"]);
  assert.equal(punch.range, "Melee weapon");
  assert.deepEqual(label(punch.sections[1].parts), ["STR=3", "LVL=6", "ACC=3"]);
  assert.deepEqual(label(punch.sections[2].parts), ["1[W]=1d4", "STR=3", "LVL=6"]);

  const hop = describePower(ellan, "BUNNY HOP - Encounter • Bio Move Action Personal Effect: You jump a number of squares equal to your speed.");
  assert.equal(hop.frequency, "encounter");
  assert.equal(hop.range, "Personal");
  // effect text isn't number-filled ("your speed" stays words)
  assert.deepEqual(hop.sections[0].parts, [{ text: "You jump a number of squares equal to your speed" }]);

  const crit = describePower(ellan, "When you score a critical hit, the target takes ongoing 10 physical (save ends).");
  assert.equal(crit.plain, true);
  assert.equal(label(fillNumbers(ellan, "twice your level")).join(), "2×LVL=12");
  console.log("describe ok");
}
{
  const [quick] = basicAttacks(ellan);
  assert.equal(quick.text, "Attack: DEX +2 + LVL 6 + accuracy 3 vs. AC. Hit: 1d4 +2 + LVL 6 physical damage (DEX/INT weapon).");
  console.log("basic text ok");
}

import { rollAttack, rollDamage, critExtras } from "./encounter.js";
{
  const seq = (...values) => { let i = 0; return () => values[i++ % values.length]; };
  const pulse = { attackBonus: 10, damage: { dice: { count: 1, sides: 10 }, flat: 16 } };

  // random 0.5 -> d20 11; combat advantage adds 2
  assert.deepEqual(rollAttack(pulse, { random: () => 0.5 }), { die: 11, bonus: 10, advantage: false, total: 21, crit: false, fumble: false });
  assert.equal(rollAttack(pulse, { advantage: true, random: () => 0.5 }).total, 23);
  assert.equal(rollAttack(pulse, { random: () => 0.99 }).crit, true);
  assert.equal(rollAttack(pulse, { random: () => 0 }).fumble, true);

  // normal hit: 1d10 (random 0.2 -> 3) + 16
  assert.equal(rollDamage(ellan, pulse, { random: () => 0.2 }).total, 19);

  // critical: max 10 + 16, plus each critical benefit's extra dice rolled normally
  const crit = { ...ellan, critical_choice_lvl_2: "When you score a critical hit the attack deals 1d10 extra DMG and one creature is immobilized.", critical_choice_lvl_6: "When you score a critical hit, the target takes ongoing 10 physical (save ends).", critical1: "a", critical2: "b" };
  assert.equal(critExtras(crit).length, 2);
  const c = rollDamage(crit, pulse, { crit: true, random: seq(0.5) });
  assert.deepEqual(c.rolls, [10]);
  assert.deepEqual(c.extra.map((e) => e.rolls), [[6]]);
  assert.equal(c.total, 10 + 16 + 6);

  // "Miss: Half damage", rounded down
  const streak = { attackBonus: 9, damage: { dice: { count: 2, sides: 10 }, flat: 9 } };
  const half = rollDamage(ellan, streak, { miss: true, random: seq(0.2, 0.3) }); // 3 + 4 + 9 = 16
  assert.equal(half.total, 8);
  assert.equal(parsePower("X - Encounter Standard Action Attack: Strength + your level vs. Reflex Hit: 2d10 + Strength modifier + your level physical damage Miss: Half damage.").missHalf, true);
  console.log("rolls ok");
}

import { armorOf, traits, speedOf, adjustDamage, overchargeBonus, attackEffects, ongoingTotal, CONDITIONS, WEAPON_TABLE } from "./encounter.js";
{
  // armor (p.73): best armor + best shield; heavy drops DEX/INT and -1 speed
  const light = { name: "Duster", armor_type: "light", ac_bonus: 3, equipped: true };
  const heavy = { name: "Riot gear", armor_type: "heavy", ac_bonus: 7, equipped: true };
  const shield = { name: "Yield sign", armor_type: "shield", ac_bonus: 1, equipped: true };
  const base = defenses(ellan).AC; // 10 + 6 + DEX 2 = 18
  assert.equal(defenses({ ...ellan, gear: [light] }).AC, base + 3);
  assert.equal(defenses({ ...ellan, gear: [heavy, shield] }).AC, base - 2 + 7 + 1);
  assert.equal(defenses({ ...ellan, gear: [light, heavy] }).AC, base - 2 + 7); // largest only
  assert.equal(defenses({ ...ellan, gear: [{ ...heavy, equipped: false }] }).AC, base);
  assert.equal(armorOf({ gear: [{ name: "Rope", ac_bonus: 0, equipped: true }] }).armor, 0);
  assert.equal(speedOf({ ...ellan, speed: 6, gear: [heavy] }), 5);
  assert.equal(defenses(ellan, { conditions: ["unconscious"] }).WILL, defenses(ellan).WILL - 5);

  // origin traits as stored on sheets
  const t = traits({ defense1: "Ref +2", defense_ability1: "Gain +8 bonus to initiative checks.", defense2: "You gain a +2 bonus on saving throws.", defense_ability2: "Gain resist 10 electricity." });
  assert.equal(t.initiative, 8);
  assert.equal(t.saves, 2);
  assert.deepEqual(t.resist, [{ amount: 10, type: "electricity", when: "" }]);
  assert.equal(traits({ defense_ability1: "Allies adjacent to you gain a +5 bonus to death saving throws." }).saves, 0);
  const speedster = { lvl: 1, dexterity: 10, speed: 6, defense1: "Ref +2", defense_ability1: "Gain a +2 Bonus to speed while wearing light armor or no armor." };
  assert.equal(speedOf(speedster), 8);
  assert.equal(speedOf({ ...speedster, gear: [heavy] }), 5); // no bonus in heavy, and -1
  assert.equal(speedOf({ speed: 6, defense_ability2: "Take a -1 penalty to speed." }), 5);
  assert.equal(speedOf({ speed: 6, defense_ability2: "Reduce your speed by 1." }), 5);
  assert.equal(speedOf({ speed: 6, defense_ability1: "You move your speed, even while wearing heavy armor or carrying a heavy load.", gear: [heavy] }), 6);
  assert.equal(speedOf({ speed: 6 }, ["slowed"]), 2);
  assert.equal(speedOf({ speed: 6 }, ["immobilized"]), 0);

  // resist / vulnerable
  const plant = { defense_ability1: "Whenever you take fire damage, you take 5 extra fire damage." };
  assert.equal(adjustDamage(plant, 8, "fire").amount, 13);
  assert.equal(adjustDamage({ defense_ability1: "Gain resist 10 electricity." }, 8, "electricity").amount, 0);
  const ecto = { defense_ability1: "While you're bloodied, you gain resist 5 to all DMG." };
  assert.equal(adjustDamage(ecto, 8, "fire").amount, 8);
  assert.equal(adjustDamage(ecto, 8, "fire", { bloodied: true }).amount, 3);

  // overcharge: +2 only for the primary origin's source (p.34)
  assert.equal(overchargeBonus({ overcharge_bonus1: "Dark", overcharge_bonus2: "Bio" }, ["Dark", "Psychic"]), 2);
  assert.equal(overchargeBonus({ overcharge_bonus1: "Dark", overcharge_bonus2: "Bio" }, ["Bio"]), 0);

  // conditions and action economy
  // prone grants combat advantage to melee attackers (p.86)
  assert.deepEqual(attackEffects(["prone", "weakened"]), { modifier: -2, halfDamage: true, grantsCA: true, noActions: false, standardOnly: false, dazed: false });
  assert.equal(attackEffects([], { running: true }).modifier, -5);
  assert.equal(attackEffects(["stunned"]).noActions, true);
  assert.equal(payFor("minor", { move: true }, { dazed: true }), null);
  assert.equal(payFor("minor", {}, { dazed: true }), "minor");
  assert.equal(Object.keys(CONDITIONS).length, 13);

  // weakened halves (round down)
  const weak = rollDamage(ellan, { damage: { dice: { count: 1, sides: 10 }, flat: 9 } }, { weakened: true, random: () => 0.2 });
  assert.equal(weak.total, 6); // (3 + 9) / 2
  assert.equal(rollAttack({ attackBonus: 10 }, { modifier: -2, random: () => 0.5 }).total, 19);

  // ongoing: highest per type, types add up
  assert.deepEqual(ongoingTotal([{ amount: 5, type: "fire" }, { amount: 10, type: "fire" }, { amount: 5, type: "poison" }]), [{ type: "fire", amount: 10 }, { type: "poison", amount: 5 }]);

  // weapon keyword adds accuracy even without the word "accuracy" (p.25)
  assert.equal(parsePower("SLAM - At-Will Bio, Weapon Standard Action Melee weapon Attack: STR + LVL vs. AC Hit: 1[W] + STR-MOD").attack.accuracy, true);
  assert.equal(WEAPON_TABLE.length, 12);
  const gunner = basicAttacks({ ...ellan, weapons: [{ name: "Glock", equipped: true, ability_modifier: "Dex/Int", accuracy: 4, dice: "1d8", category: "light-ranged-1h-gun", range: "10 squares" }] });
  assert.equal(gunner[0].gun, true);
  assert.equal(gunner[0].attackBonus, 2 + 6 + 4);
  console.log("rules ok");
}

import { traitRules, activeConditional } from "./encounter.js";
{
  // trait text exactly as stored in core_origin
  const tk = { ...ellan, defense1: "While you're Conscious, you gain +2 AC and Ref.", defense_ability1: "You take a -2 penalty to attack rolls of attacks you make using this trait." };
  assert.equal(defenses(tk).AC, defenses(ellan).AC + 2);
  assert.equal(defenses(tk, { conditions: ["unconscious"] }).AC, defenses(ellan).AC - 5);
  assert.equal(attackEffects([], { char: tk, situations: ["telekinesis"] }).modifier, -2);
  assert.deepEqual(traitRules(tk).situations, ["telekinesis"]);

  const hawk = { defense_ability1: "You have a fly speed equal to your speed. While flying you take a -2 penalty to attack rolls." };
  const angel = { defense1: "You gain a flight speed equal to your move speed. You take a -2 penalty to attacks while flying." };
  assert.equal(attackEffects([], { char: hawk, situations: ["flying"] }).modifier, -2);
  assert.equal(attackEffects([], { char: angel, situations: ["flying"] }).modifier, -2);
  assert.equal(attackEffects([], { char: angel }).modifier, 0);

  const fey = { ...ellan, speed: 6, defense1: "You gain a +1 to your Reflex, AC, and Speed when you are not wearing heavy armor." };
  assert.equal(defenses(fey).REF, defenses(ellan).REF + 1);
  assert.equal(speedOf(fey), 7);
  assert.equal(speedOf({ ...fey, gear: [{ armor_type: "heavy", ac_bonus: 7, equipped: true }] }), 5);

  // combat advantage exceptions and A.I. while stunned
  const empath = { defense1: "You and each ally adjacent to you never grant combat advantage." };
  assert.equal(attackEffects(["stunned"], { char: empath }).grantsCA, false);
  const ai = { defense_ability1: "You don't grant combat advantage while dazed. You can take one standard action on your turn while stunned." };
  assert.equal(attackEffects(["dazed"], { char: ai }).grantsCA, false);
  assert.deepEqual([attackEffects(["stunned"], { char: ai }).noActions, attackEffects(["stunned"], { char: ai }).standardOnly], [false, true]);

  // saving throw bonuses: global vs situational vs condition-specific
  const twoHead = { defense1: "You gain a +5 bonus to saving throws to end stunned or dazed." };
  assert.equal(traits(twoHead).saves, 0);
  assert.deepEqual(traits(twoHead).rules.saveVs, { stunned: 5, dazed: 5 });
  const witch = { defense_ability1: "You gain a +2 bonus to stealth, perception, and saving throws when you are outdoors." };
  assert.equal(traits(witch).saves, 0);
  assert.equal(activeConditional(witch, { situations: ["outdoors"] })[0].saves, 2);
  assert.equal(traits(ellan_lag()).saves, 2);

  // speed without the word "bonus" (homebrew origins)
  assert.equal(speedOf({ speed: 6, defense_ability1: "You gain a +1 to Speed." }), 7);
  assert.equal(speedOf({ speed: 6, defense_ability1: "You have a -1 to speed." }), 5);

  // Rat Swarm: resist melee/ranged, vulnerable area/close
  const rats = { defense1: "Gain resist 5 to all DMG against melee and raged attacks, and vulnerable 5 to DMG from area and close attacks.", defense_ability1: "You can't be knocked prone." };
  assert.equal(adjustDamage(rats, 10, "physical", { attackKind: "melee" }).amount, 5);
  assert.equal(adjustDamage(rats, 10, "physical", { attackKind: "area" }).amount, 15);
  assert.equal(adjustDamage(rats, 10, "physical").amount, 10);
  assert.deepEqual(traitRules(rats).immune, ["prone"]);

  // Lepidoptoid picks its resistance at the start of the encounter
  const lep = { defense1: "You gain resist 10 to a type you specify at the start of each encounter." };
  assert.equal(adjustDamage(lep, 12, "fire", { chosen: "fire" }).amount, 2);
  assert.equal(adjustDamage(lep, 12, "cold", { chosen: "fire" }).amount, 12);

  // one-off rules
  const r = (t) => traitRules({ defense_ability1: t });
  assert.equal(r("At the start of each encounter, you gain combat advantage against all targets until the end of your first turn.").startCA, true);
  assert.equal(r("You have regeneration 1.").startHeal, 1);
  assert.equal(r("You are immune to disease, and whenever you start your turn and have at least 1 hit point, you regain hit points equal to your LVL.").startHeal, "level");
  assert.equal(r("Gain resist 15 necrotic. In addition, whenever you regain hit points, you take a -2 penalty to all defenses until the end of your next turn.").healPenalty, 2);
  assert.deepEqual(r("Whenever you take fire, radiation, or radiant damage, make a saving throw. If you fail, you become dazed until the end of your next turn.").dazeOn, ["fire", "radiation", "radiant"]);
  assert.equal(r("Gain a +2 bonus to opportunity attack rolls and a +4 bonus to initiative checks.").opportunity, 2);
  assert.equal(r("You gain a +1 bonus to attack rolls against bloodied opponents").vsBloodied, 1);
  assert.equal(r("You gain a +1 bonus to speed. When you run, add +3 to speed instead of +2.").runSpeed, 3);
  assert.equal(r("You gain a +2 bonus to Omega Charge checks.").omegaCharge, 2);
  assert.equal(r("You take a -2 penalty to Omega Charge rolls, but your effective leve is increased by two for the purposes of salvaging Omega Tech.").omegaCharge, -2);
  assert.equal(r("You may take both a Move action and a Standard action on a surprise round in which you are able to act. When you hit an enemy on a surprise round, you deal +1d12 damage for that attack.").surpriseDice, "1d12");
  assert.deepEqual(r("You are never surpirsed").immune, ["surprised"]);
  assert.equal(r("When you are dying, you don't fall uncounscious until you have failed one death saving throw.").dyingConscious, true);
  assert.equal(r("They want to make you un-undead. When you pass a death save, you regain hit points equal to your level.").deathSaveHeal, "level");
  console.log("conditional traits ok");
}
function ellan_lag() { return { defense1: "You gain a +2 bonus on saving throws." }; }

import { defenseBreakdown } from "./encounter.js";
{
  // breakdown totals match defenses() with armor, shields, heavy armor and traits
  const cases = [
    ellan,
    { ...ellan, gear: [{ name: "Duster", armor_type: "light", ac_bonus: 3, equipped: true }, { name: "Sign", armor_type: "shield", ac_bonus: 1, equipped: true }] },
    { ...ellan, gear: [{ name: "Riot gear", armor_type: "heavy", ac_bonus: 7, equipped: true }] },
    { ...ellan, defense1: "While you're Conscious, you gain +2 AC and Ref." },
    { ...ellan, defense1: "You gain a +1 to your Reflex, AC, and Speed when you are not wearing heavy armor." },
  ];
  cases.forEach((c) => {
    const d = defenses(c);
    defenseBreakdown(c).forEach((row) => assert.equal(row.total, d[row.key], row.key));
  });
  const heavy = defenseBreakdown(cases[2])[0];
  assert.ok(heavy.parts.some((p) => p.note === "not with heavy armor"));
  console.log("defense breakdown ok");
}
