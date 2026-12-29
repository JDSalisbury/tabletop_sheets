// ARC: Doom Tabletop RPG rules (page numbers are the book's). The reference
// data (Spells & Techniques, starting items) comes from /api/arc/.

export const APPROACHES = ["creative", "careful", "concerted"]; // p.43

// 18 skills in 5 categories (p.46-50), in the book's order
export const SKILL_GROUPS = {
  knowledge: ["academic", "culture", "observe", "tactics"],
  social: ["charisma", "guile", "impose", "insight"],
  physical: ["acrobatics", "coordination", "physique", "weaponry"],
  pragmatic: ["artistry", "survival", "tinker", "trade"],
  prowess: ["arcana", "focus"],
};
export const SKILLS = Object.values(SKILL_GROUPS).flat();
export const groupOf = (skill) =>
  Object.keys(SKILL_GROUPS).find((g) => SKILL_GROUPS[g].includes(skill));

// what each approach looks like per category (p.68)
export const APPROACH_VERBS = {
  knowledge: [
    "theorize, think laterally",
    "assess, analyze",
    "recall, restore",
  ],
  social: ["charm, incite, inspire", "reason, guide", "intimidate, enforce"],
  physical: ["bedazzle, innovate", "optimize, safeguard", "charge, endure"],
  pragmatic: ["invent, adapt", "soothe, refine, survey", "rush, brute force"],
  prowess: ["explore, create", "sense, attune", "memorize, commit"],
};

// set by the Guide before the roll (p.69)
export const DIFFICULTY = [
  [1, "Easy"],
  [0, "Difficult"],
  [-1, "Very difficult"],
  [-2, "Staggeringly difficult"],
  [-3, "Impossibly difficult"],
];

// Initiative Category, in order (p.77)
export const INITIATIVE = [
  "Stand ground",
  "Non-harmful actions",
  "Attack or harm",
  "Spells & Techniques",
  "Move far (over 2 heights)",
];

// a fallen hero who lives gets one of these, no repeats; all 6 = dead (p.80)
export const FALLEN = [
  "Can't speak or sign, but gains telepathy",
  "Bears a wound that bleeds forever but does no harm",
  "Unnerving presence: children and animals flee",
  "Had a vision of three pale girls clawing out of the soil",
  "Never blinks; must keep wetting their eyes",
  "Can speak to the dead",
];

export const QUESTIONS = [
  ["different", "What makes them different from others?"],
  ["rumors", "Three rumors about them, and who believes each?"],
  ["lesson", "The most painful lesson they had to learn?"],
]; // p.60

export const UPGRADE_COST = 3; // Blood or Guts to upgrade a result (p.72)
export const START_POINTS = 30; // inventory points (p.52)
export const START_DICE = 12; // or roll this many d6 on the lists (p.52)
export const EXTRA_POINTS = 9; // per shortfall, or 3d6 (p.53)
export const MINOR_PER_MAJOR = 4; // a box has four quadrants (p.60)
export const MAX_MINOR = 12; // three boxes
export const MAX_RANK = 3; // approaches and skills run +0 to +3 (p.43, p.50)

export const signed = (n) => (n >= 0 ? `+${n}` : `${n}`);
export const d6 = (random = Math.random) => Math.floor(random() * 6) + 1;
export const nd6 = (n, random = Math.random) => {
  let t = 0;
  for (let i = 0; i < n; i++) t += d6(random);
  return t;
};
const sum = (o) => Object.values(o || {}).reduce((a, b) => a + (b || 0), 0);

// ---------------------------------------------------------------- checks

// TN = skill + approach + difficulty + assisting hero's major bonds (p.70)
export const tn = ({ skill = 0, approach = 0, difficulty = 0, assist = 0 }) =>
  skill + approach + difficulty + assist;

// Roll 1d6 against the TN (p.71): under succeeds, over fails, equal is a
// tie (succeed with Consequence or fail with Opportunity). A 1 on a ranked
// skill rolls again; a second 1 is flawless (success with Opportunity).
export function outcome(roll, target, ranked, second = null) {
  if (roll === 1 && ranked && second === 1) return "flawless";
  if (roll < target) return "success";
  if (roll === target) return "tie";
  return "fail";
}
export function skillCheck(target, ranked, random = Math.random) {
  const roll = d6(random);
  const second = roll === 1 && ranked ? d6(random) : null;
  return {
    roll,
    second,
    target,
    result: outcome(roll, target, ranked, second),
  };
}
export const RESULT_TEXT = {
  flawless: "Flawless: success with Opportunity",
  success: "Success",
  tie: "Tie: succeed with Consequence, or fail with Opportunity",
  fail: "Failure",
};
// spend 3 Blood or Guts to move a result one step up (p.72)
export const upgrade = (result) =>
  ({ tie: "success", fail: "tie" }[result] || result);
// one upgrade per check: a fail goes to a tie, not on to success (p.72)
export const canUpgrade = (check) =>
  !!check && !check.upgraded && ["tie", "fail"].includes(check.result);

// attacks: the target's defense lowers the TN; a hit deals the attack's
// TN plus your damage item's bonus (p.74)
export const attackTn = (target, defense = 0) => target - defense;
export const attackDamage = (target, damageBonus = 0) => target + damageBonus;

// holding a Spell or Technique through attacks: TN 6 on the first, 5 on
// the second, and so on (p.76)
export const concentrationTn = (attackNumber) => 7 - attackNumber;

// best bonus of a kind on a track from what you carry, e.g. guts defense
export function bestBonus(inventory, track, kind) {
  let best = 0;
  for (const item of inventory || [])
    for (const b of item.bonuses || [])
      if (b.track === track && b.kind === kind) best = Math.max(best, b.bonus);
  return best;
}

// ---------------------------------------------------------------- harm

// Damage lowers Blood or Guts; once it's at zero or less, further damage
// to it comes off the Approaches instead (p.80). Returns the new value and
// how much the player must take from their Approaches.
export function takeDamage(current, amount) {
  if (current <= 0) return { value: current, toApproaches: amount };
  return { value: current - amount, toApproaches: 0 };
}
export const fallen = (approaches) =>
  APPROACHES.every((a) => (approaches[a] || 0) <= 0);

// a hero who lives through falling rolls a consequence they don't have
// yet; the sixth one kills them (p.80)
export function rollConsequence(have, random = Math.random) {
  if (have.length >= FALLEN.length) return null;
  let n;
  do n = d6(random);
  while (have.includes(n));
  return n;
}

// rests (p.81); Blood & Guts don't go past today's maximum
export function shortRest(c, random = Math.random) {
  const b = d6(random);
  const g = d6(random);
  return {
    rolled: [b, g],
    blood: Math.min(c.blood_max, c.blood + b),
    guts: Math.min(c.guts_max, c.guts + g),
  };
}
// a long rest rolls fresh Blood & Guts for the day...
export function rollHealth(c, random = Math.random) {
  const blood = nd6(2, random) + c.blood_mod;
  const guts = nd6(2, random) + c.guts_mod;
  return { blood, blood_max: blood, guts, guts_max: guts };
}
// ...or heals 7 points split as you like
export const LONG_REST_HEAL = 7;

// ---------------------------------------------------------------- bonds

export const majorLevels = (minor) => Math.floor(minor / MINOR_PER_MAJOR);
// how bonds grow in play (p.61): [label, minor levels, highest box reachable]
export const BOND_GAINS = [
  ["Accept inconvenience for an ally", 1, 1],
  ["Accept harm or serious risk", 2, 2],
  ["Life-changing choice or likely-fatal sacrifice", 4, 3],
];
export const gainBond = (minor, levels, maxBox) =>
  Math.max(minor, Math.min(minor + levels, maxBox * MINOR_PER_MAJOR));

// ---------------------------------------------------------------- XP (p.81)

export const approachCost = (current) => 3 * (current + 1);
export const skillCost = (current) => 2 * (current + 1);
export const modCost = (current) => current + 1;
export const XP_AWARDS =
  "3 XP per real-time hour for 1-3 session games; 12 XP per session in campaigns.";

// ---------------------------------------------------------------- creation

// assign +0, +1 and +2 (p.44)
export const approachesValid = (a) =>
  APPROACHES.map((k) => a[k])
    .sort()
    .join() === "0,1,2";
// or roll 1d6 points and hand them out at random: 1-2 creative, 3-4
// careful, 5-6 concerted; nothing goes past +3
export function rollApproaches(random = Math.random) {
  const out = { creative: 0, careful: 0, concerted: 0 };
  let points = d6(random);
  while (points > 0) {
    const k = APPROACHES[Math.floor((d6(random) - 1) / 2)];
    if (out[k] < MAX_RANK) {
      out[k]++;
      points--;
    }
  }
  return out;
}

// Blood & Guts modifiers add up to 6, none below 0 (p.46); or 1d6 each
export const modsValid = (blood, guts) =>
  blood >= 0 && guts >= 0 && blood + guts === 6;
export const rollMods = (random = Math.random) => ({
  blood_mod: d6(random),
  guts_mod: d6(random),
});

// two skills at +2 and three at +1 (p.50)
export function skillsValid(skills) {
  const v = Object.values(skills).filter((n) => n > 0);
  return (
    v.length === 5 &&
    v.filter((n) => n === 2).length === 2 &&
    v.filter((n) => n === 1).length === 3
  );
}
// or roll 2d6 ranks and spend them on the Random Skills Table (p.51):
// first die 1-3 gives +2 to a column, 4-6 gives +1; the second picks the row.
// A +2 with one point left becomes +1. Ranks stop at +3.
export function rollSkills(random = Math.random) {
  const skills = {};
  let points = nd6(2, random);
  let guard = 0;
  while (points > 0 && guard++ < 500) {
    const first = d6(random);
    const second = d6(random);
    const skill = SKILLS[((first - 1) % 3) * 6 + (second - 1)];
    const add = Math.min(first <= 3 ? 2 : 1, points);
    const room = MAX_RANK - (skills[skill] || 0);
    if (room <= 0) continue;
    const n = Math.min(add, room);
    skills[skill] = (skills[skill] || 0) + n;
    points -= n;
  }
  return skills;
}

// each shortfall adds 9 points (or 3d6) to the inventory budget (p.53)
export function extraShares({ approaches, blood_mod, guts_mod, skills }) {
  return (
    (sum(approaches) === 1 ? 1 : 0) +
    (blood_mod + guts_mod <= 3 ? 1 : 0) +
    (sum(skills) <= 4 ? 1 : 0)
  );
}
export const pointBudget = (draft) =>
  START_POINTS + EXTRA_POINTS * extraShares(draft);
export const diceBudget = (draft) => START_DICE + 3 * extraShares(draft);

// Guts Damage and Guts Defense items are one of each, at most (p.54)
export const isGutsItem = (item) =>
  (item.bonuses || []).some((b) => b.track === "guts");

// roll Nd6 (1-3) on a list and take the item with that number. Spells and
// Techniques at 21 and 24 can only be bought with points.
export function rollOnList(entries, dice, owned = [], random = Math.random) {
  for (let tries = 0; tries < 50; tries++) {
    const n = nd6(dice, random);
    const item = entries.find((e) => e.points === n);
    if (!item) continue;
    // a repeated Guts item is rerolled
    if (isGutsItem(item) && owned.some((o) => o.name === item.name)) continue;
    return item;
  }
  return null;
}

// what a fresh hero's Spells & Techniques look like: one entry per power,
// counting instances (p.57)
export function addPower(powers, power) {
  const have = powers.find((p) => p.name === power.name);
  if (have)
    return powers.map((p) =>
      p === have ? { ...p, have: p.have + 1, max: p.max + 1 } : p
    );
  return [...powers, { name: power.name, kind: power.kind, have: 1, max: 1 }];
}

// after an enhanced version, that Spell or Technique rests for 15
// real-time minutes, base version too (p.86). Stored as an epoch-ms time.
export const ENHANCED_REST_MS = 15 * 60 * 1000;
export const restingMs = (power, now = Date.now()) =>
  Math.max(0, (power.rest_until || 0) - now);

// ---- the Doomsday Clock (p.32-33) and Omens (p.30-31)
export const START_OMENS = 3; // 2 for games under 3 hours (p.31)
// moments and how often the clock advances, from the play plan (p.32)
export function buildClock(sessions, hoursEach) {
  if (sessions <= 1)
    return { moments: Math.ceil(3 * hoursEach), every: "30 minutes" };
  if (sessions <= 3)
    return { moments: Math.ceil(1.5 * sessions * hoursEach), every: "hour" };
  return { moments: Math.ceil(1.5 * sessions), every: "session" };
}
// an advance consumes a moment, then a d6 per Omen still in play eats one
// more on each 5 or 6; softer risks cap the extra at one (p.33)
export function advanceClock(doom, random = Math.random) {
  const open = (doom.omens || []).filter((o) => !o.resolved).length;
  const dice = Array.from({ length: open }, () => d6(random));
  let extra = dice.filter((d) => d >= 5).length;
  if (doom.softer) extra = Math.min(extra, 1);
  const used = Math.min(doom.moments, (doom.used || 0) + 1 + extra);
  return { used, dice, extra, doomed: used >= doom.moments };
}
export const blankDoom = () => ({
  moments: 0,
  used: 0,
  every: "",
  softer: false,
  omens: Array.from({ length: START_OMENS }, () => ({
    text: "",
    resolved: false,
  })),
});

// a blank hero
export function blankHero() {
  return {
    name: "",
    pronouns: "",
    approaches: { creative: 0, careful: 0, concerted: 0 },
    blood_mod: 3,
    guts_mod: 3,
    skills: {},
    inventory: [],
    powers: [],
    bonds: [],
    answers: { different: "", rumors: "", lesson: "" },
    notes: "",
    image: "",
  };
}

// finish a draft for saving: roll the first day's Blood & Guts (p.45) and
// remember the healthy Approaches for revival (p.80)
export function finishHero(draft, random = Math.random) {
  return {
    ...draft,
    ...rollHealth(draft, random),
    healthy_approaches: { ...draft.approaches },
    xp_total: draft.xp_total || 0,
    xp_unspent: draft.xp_total || 0,
  };
}

export function portraitPrompt(c = {}) {
  const best = APPROACHES.reduce(
    (a, b) => ((c.approaches || {})[b] > (c.approaches || {})[a] ? b : a),
    APPROACHES[0]
  );
  const gear = (c.inventory || []).map((i) => i.name).slice(0, 4);
  return [
    `Character portrait for ARC, a tabletop RPG about heroes racing a doomsday clock: ${
      c.name || "a nameless hero"
    }${
      c.pronouns ? ` (${c.pronouns})` : ""
    }, who solves problems in a ${best} way.`,
    (c.answers || {}).different
      ? `What sets them apart: ${c.answers.different}`
      : "",
    gear.length ? `Carrying: ${gear.join(", ")}.` : "",
    "Painterly, moody teal and ember light, folkloric Southeast Asian-inspired fantasy.",
  ]
    .filter(Boolean)
    .join("\n");
}
