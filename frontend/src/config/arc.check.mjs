// Run: node src/config/arc.check.mjs
// Uses the backend's fixtures so the rules run against the real book data.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as arc from "./arc.js";

const FIX = new URL("../../../backend/app/games/arc/fixtures/", import.meta.url);
const load = (f) =>
  JSON.parse(readFileSync(new URL(f, FIX))).map((r) => ({
    id: r.pk,
    ...r.fields,
  }));
const powers = load("powers.json");
const items = load("items.json");
// a die that rolls these faces in turn
const faces = (...v) => {
  let i = 0;
  return () => (v[i++ % v.length] - 1) / 6;
};

// book data: 18 skills; 20 Spells and 20 Techniques (p.58-59); 18 per item list
assert.equal(arc.SKILLS.length, 18);
assert.equal(powers.filter((p) => p.kind === "spell").length, 20);
assert.equal(powers.filter((p) => p.kind === "technique").length, 20);
for (const l of [1, 2, 3])
  assert.equal(items.filter((i) => i.list_no === l).length, 18);
assert.ok(powers.every((p) => p.complexity >= 1 && p.complexity <= 4));
// enhanced-only powers have no base effect, and Dispel no enhanced one
assert.equal(powers.find((p) => p.name === "True Miracle").effect, "");
assert.equal(powers.find((p) => p.name === "Dispel").enhanced, "");

// TN and outcomes (p.69-71)
assert.equal(arc.tn({ skill: 2, approach: 1, difficulty: -1, assist: 2 }), 4);
assert.equal(arc.outcome(2, 4, true), "success");
assert.equal(arc.outcome(4, 4, true), "tie");
assert.equal(arc.outcome(5, 4, true), "fail");
assert.equal(arc.outcome(1, 4, true, 1), "flawless");
assert.equal(arc.outcome(1, 4, false, 1), "success"); // unranked: no flawless
// a 1 on a ranked skill rolls a second die
assert.deepEqual(arc.skillCheck(4, true, faces(1, 1)), {
  roll: 1,
  second: 1,
  target: 4,
  result: "flawless",
});
assert.equal(arc.skillCheck(4, false, faces(1)).second, null);
assert.equal(arc.upgrade("tie"), "success");
assert.equal(arc.upgrade("fail"), "tie");
assert.ok(arc.canUpgrade({ result: "fail" }));
assert.ok(!arc.canUpgrade({ result: "tie", upgraded: true }));
assert.ok(!arc.canUpgrade({ result: "success" }) && !arc.canUpgrade(null));

// attacks: a TN 4 hit with a +2 weapon deals 6; armor lowers the TN (p.74)
assert.equal(arc.attackDamage(4, 2), 6);
assert.equal(arc.attackTn(5, 2), 3);
assert.equal(arc.concentrationTn(1), 6);
assert.equal(arc.concentrationTn(3), 4);
const dagger = items.find((i) => i.name === "Dagger and a toga");
assert.equal(arc.bestBonus([dagger], "blood", "defense"), 1);
assert.equal(arc.bestBonus([dagger], "guts", "damage"), 0);

// harm: a hit can take Blood below zero; the next one goes to Approaches (p.80)
assert.deepEqual(arc.takeDamage(2, 5), { value: -3, toApproaches: 0 });
assert.deepEqual(arc.takeDamage(-3, 4), { value: -3, toApproaches: 4 });
assert.ok(arc.fallen({ creative: 0, careful: 0, concerted: 0 }));
assert.ok(!arc.fallen({ creative: 0, careful: 1, concerted: 0 }));
assert.equal(arc.rollConsequence([1, 2], faces(2, 1, 5)), 5); // repeats reroll
assert.equal(arc.rollConsequence([1, 2, 3, 4, 5, 6]), null);

// rests (p.81): short rest caps at today's max; long rest rolls 2d6 + mod
const hurt = { blood: 3, blood_max: 8, guts: 7, guts_max: 8 };
assert.deepEqual(arc.shortRest(hurt, faces(6, 4)), {
  rolled: [6, 4],
  blood: 8,
  guts: 8,
});
assert.deepEqual(
  arc.rollHealth({ blood_mod: 4, guts_mod: 2 }, faces(3, 3, 1, 2)),
  {
    blood: 10,
    blood_max: 10,
    guts: 5,
    guts_max: 5,
  }
);

// bonds: 4 minor levels to a major; harm can't fill past box 2 (p.61)
assert.equal(arc.majorLevels(6), 1);
assert.equal(arc.majorLevels(12), 3);
assert.equal(arc.gainBond(7, 2, 2), 8);
assert.equal(arc.gainBond(3, 1, 1), 4);
assert.equal(arc.gainBond(4, 1, 1), 4); // inconvenience only fills box 1
assert.equal(arc.gainBond(8, 4, 3), 12);

// XP (p.81): approach to +2 costs 6, skill to +3 costs 6, mod 4 -> 5 costs 5
assert.equal(arc.approachCost(1), 6);
assert.equal(arc.skillCost(2), 6);
assert.equal(arc.modCost(4), 5);

// creation by assignment (p.44-50)
assert.ok(arc.approachesValid({ creative: 2, careful: 0, concerted: 1 }));
assert.ok(!arc.approachesValid({ creative: 2, careful: 2, concerted: 0 }));
assert.ok(arc.modsValid(4, 2));
assert.ok(!arc.modsValid(7, -1));
assert.ok(
  arc.skillsValid({ academic: 2, guile: 2, focus: 1, trade: 1, observe: 1 })
);
assert.ok(!arc.skillsValid({ academic: 2, guile: 2, focus: 1 }));

// creation by dice
for (let i = 0; i < 200; i++) {
  const a = arc.rollApproaches();
  const pts = Object.values(a).reduce((x, y) => x + y, 0);
  assert.ok(pts >= 1 && pts <= 6);
  assert.ok(Object.values(a).every((v) => v <= 3));
  const s = arc.rollSkills();
  const ranks = Object.values(s).reduce((x, y) => x + y, 0);
  assert.ok(ranks >= 2 && ranks <= 12, `ranks ${ranks}`);
  assert.ok(Object.values(s).every((v) => v <= 3));
}
// Random Skills Table (p.51): 2d6 = 3 points; (1,1) +2 Academic, (6,6) +1 Focus
assert.deepEqual(arc.rollSkills(faces(1, 2, 1, 1, 6, 6)), {
  academic: 2,
  focus: 1,
});
// 3 points: (2,1) +2 Impose, then (2,2) +2 Insight with one point left is +1
assert.deepEqual(arc.rollSkills(faces(1, 2, 2, 1, 2, 2)), {
  impose: 2,
  insight: 1,
});

// a weak hero gets extra inventory (p.53)
const weak = {
  approaches: { creative: 1, careful: 0, concerted: 0 },
  blood_mod: 1,
  guts_mod: 1,
  skills: { tinker: 1, trade: 1 },
};
assert.equal(arc.extraShares(weak), 3);
assert.equal(arc.pointBudget(weak), 57);
assert.equal(arc.diceBudget(weak), 21);
assert.equal(
  arc.pointBudget({
    ...weak,
    approaches: { creative: 2, careful: 1, concerted: 0 },
    blood_mod: 3,
    guts_mod: 3,
    skills: { a: 2, b: 2, c: 1 },
  }),
  30
);

// rolling on lists: 3d6 of 13 on List 1 is the sturdy sword; 21+ can't be rolled
const list1 = items.filter((i) => i.list_no === 1);
assert.equal(arc.rollOnList(list1, 3, [], faces(6, 6, 1)).name, "Sturdy sword");
// a repeat Guts item rerolls: owned Critical thinking (12) -> next roll 7
const crit = list1.find((i) => i.points === 12);
assert.equal(arc.rollOnList(list1, 2, [crit], faces(6, 6, 6, 1)).points, 7);

// instances of the same power stack (p.57)
const bw = powers.find((p) => p.name === "Bind Weapon");
const two = arc.addPower(arc.addPower([], bw), bw);
assert.deepEqual(two, [
  { name: "Bind Weapon", kind: "spell", have: 2, max: 2 },
]);

// finishing a hero rolls the first day's health and keeps healthy approaches
const done = arc.finishHero(
  { ...arc.blankHero(), approaches: { creative: 2, careful: 1, concerted: 0 } },
  faces(1, 1, 6, 6)
);
assert.equal(done.blood, 5);
assert.equal(done.guts, 15);
assert.deepEqual(done.healthy_approaches, {
  creative: 2,
  careful: 1,
  concerted: 0,
});

// the Doomsday Clock (p.32-33)
assert.deepEqual(arc.buildClock(1, 4), { moments: 12, every: "30 minutes" });
assert.equal(arc.buildClock(1, 2.5).moments, 8); // fractional hours round up
assert.deepEqual(arc.buildClock(2, 5), { moments: 15, every: "hour" });
assert.deepEqual(arc.buildClock(7, 4), { moments: 11, every: "session" });
// 3 Omens open, rolls 2 5 5: one moment plus two more
const clock = { ...arc.blankDoom(), moments: 9, used: 2 };
assert.deepEqual(arc.advanceClock(clock, faces(2, 5, 5)), {
  used: 5,
  dice: [2, 5, 5],
  extra: 2,
  doomed: false,
});
// softer risks: at most one extra; resolved Omens roll no die
const soft = {
  ...clock,
  softer: true,
  omens: [{ resolved: true }, {}, {}],
};
assert.equal(arc.advanceClock(soft, faces(6, 6)).used, 4);
assert.equal(arc.advanceClock(soft, faces(6, 6)).dice.length, 2);
// it can't run past its end
assert.equal(
  arc.advanceClock({ ...clock, used: 8 }, faces(6, 6, 6)).doomed,
  true
);
assert.equal(arc.advanceClock({ ...clock, used: 8 }, faces(6, 6, 6)).used, 9);

// a power rests 15 minutes after its enhanced version (p.86)
assert.equal(
  arc.restingMs({ rest_until: 1000 + arc.ENHANCED_REST_MS }, 1000),
  900000
);
assert.equal(arc.restingMs({ rest_until: 500 }, 1000), 0);
assert.equal(arc.restingMs({}, 1000), 0);

console.log("arc rules ok");
