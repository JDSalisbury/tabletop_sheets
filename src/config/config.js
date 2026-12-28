export function diceRoll(numOfDice, sidesOnDice, mod) {
  let total = 0;

  for (let i = 1; i <= numOfDice; i++) {
    total += Math.floor(Math.random() * sidesOnDice + 1);
  }
  return total + mod;
}

// Unassigned ability scores: roll 3d6 (Rulebook p.30)
export function statsRoll(random = Math.random) {
  let total = 0;
  for (let i = 0; i < 3; i++) total += Math.floor(random() * 6) + 1;
  return total;
}

export function capString(string) {
  if (string) {
    return string.charAt(0).toUpperCase() + string.slice(1);
  }
}

export function abilityMod(ability) {
  ability = ability - 10;
  ability = Math.floor(ability / 2);
  return ability === 0 ? "0" : ability;
}

// Rulebook p.32: 12 + your Constitution score (not modifier)
export function setStartHP(con) {
  return 12 + Number(con);
}

// Rulebook p.32-33: start HP, +5 per level gained
export function maxHP(char) {
  return setStartHP(char.constitution) + 5 * (Number(char.lvl) - 1);
}

export const bloodied = (char) => Math.floor(maxHP(char) / 2);

// Rulebook p.61, Skill Bonus Table
export const SKILLS = [
  { name: "acrobatics", ability: "dexterity" },
  { name: "athletics", ability: "strength" },
  { name: "conspiracy", ability: "intelligence" },
  { name: "insight", ability: "wisdom" },
  { name: "interaction", ability: "charisma" },
  { name: "mechanics", ability: "intelligence" },
  { name: "nature", ability: "wisdom" },
  { name: "perception", ability: "wisdom" },
  { name: "science", ability: "intelligence" },
  { name: "stealth", ability: "dexterity" },
];

// Skill check bonus = level + key ability modifier + origin/random bonuses
export function skillTotals(char) {
  return SKILLS.map((skill) => {
    const bonus = [1, 2, 3]
      .filter(
        (n) => (char[`skill${n}`] || "").toLowerCase().trim() === skill.name
      )
      .reduce((sum, n) => sum + Number(char[`skill${n}_mod`] || 0), 0);
    const mod = Math.floor((Number(char[skill.ability]) - 10) / 2);
    return { ...skill, bonus, mod, total: Number(char.lvl) + mod + bonus };
  });
}

export function compareTwo(a, b) {
  return a >= b ? a : b;
}

export function addToCompareTwo(a, b, c) {
  return Number(compareTwo(a, b) + c);
}

export function setOverChargeMod(ocOne, ocTwo) {
  return ocOne === "" || ocTwo === "" ? 8 : 4;
}

export function compareThreeSkills(skill1, skill2, skill3) {
  let set = {
    skill1mod: 0,
    skill2mod: 0,
    skill3mod: 0,
    skill1ability: "",
    skill2ability: "",
    skill3ability: "",
  };

  if (skill1 == skill2 && skill1 == skill3) {
    set.skill1mod = 12;
    set.skill1ability = skill1;
  }

  if (skill1 != skill2 && skill1 != skill3 && skill2 != skill3) {
    set.skill1mod = 4;
    set.skill2mod = 4;
    set.skill3mod = 4;
    set.skill1ability = skill1;
    set.skill2ability = skill2;
    set.skill3ability = skill3;
  }

  if (skill1 == skill2 && skill1 != skill3) {
    set.skill1mod = 8;
    set.skill1ability = skill1;
    set.skill3mod = 4;
    set.skill3ability = skill3;
  }

  if (skill1 != skill2 && skill1 == skill3) {
    set.skill1mod = 8;
    set.skill1ability = skill1;
    set.skill2mod = 4;
    set.skill2ability = skill2;
  }

  if (skill1 != skill2 && skill2 == skill3) {
    set.skill2mod = 8;
    set.skill2ability = skill2;
    set.skill1mod = 4;
    set.skill1ability = skill1;
  }

  return set;
}

export function abilityScores(prime, second) {
  let abilities = {
    STR: 0,
    CON: 0,
    DEX: 0,
    INT: 0,
    WIS: 0,
    CHA: 0,
  };

  if (prime.toUpperCase() == second.toUpperCase()) {
    abilities[prime] = 20;
  }

  if (prime.toUpperCase() != second.toUpperCase()) {
    abilities[prime] = 18;
    abilities[second] = 16;
  }
  if (abilities.STR === 0) {
    abilities.STR = statsRoll();
  }

  if (abilities.CON === 0) {
    abilities.CON = statsRoll();
  }

  if (abilities.INT === 0) {
    abilities.INT = statsRoll();
  }

  if (abilities.WIS === 0) {
    abilities.WIS = statsRoll();
  }

  if (abilities.DEX === 0) {
    abilities.DEX = statsRoll();
  }

  if (abilities.CHA === 0) {
    abilities.CHA = statsRoll();
  }

  return abilities;
}

export function overCharge(ob1, ob2) {
  let overChargeBonus = {
    overChargeBonus1: ob1,
    overChargeBonus2: ob2,
  };

  if (ob1 == ob2) {
    overChargeBonus.overChargeBonus2 = "";
  }

  return overChargeBonus;
}
// let addFort = 0;
// let addRef = 0;
// let addWill = 0;

// if (str > con) {
//   addFort = abilityMod(str);
// } else {
//   addFort = abilityMod(con);
// }

// if (dex > int) {
//   addRef = abilityMod(dex);
// } else {
//   addRef = abilityMod(int);
// }

// if (wis > cha) {
//   addWill = abilityMod(wis);
// } else {
//   addWill = abilityMod(cha);
// }

// Gamma World Rulebook p.33, Character Advancement Table.
export const ADVANCEMENT = [
  {
    level: 1,
    xp: 0,
    benefit: "Origin traits, novice power for each origin",
    alpha: 1,
  },
  { level: 2, xp: 500, benefit: "Critical hit benefit", alpha: 1 },
  { level: 3, xp: 1000, benefit: "Origin utility power", alpha: 1 },
  { level: 4, xp: 2000, benefit: "Second Alpha Mutation", alpha: 2 },
  { level: 5, xp: 3000, benefit: "Origin expert power", alpha: 2 },
  { level: 6, xp: 4000, benefit: "Second critical hit benefit", alpha: 2 },
  { level: 7, xp: 5000, benefit: "Second utility power", alpha: 2 },
  { level: 8, xp: 6500, benefit: "Third Alpha Mutation", alpha: 3 },
  { level: 9, xp: 8500, benefit: "Second expert power", alpha: 3 },
  { level: 10, xp: 10000, benefit: "Uber feature", alpha: 3 },
];

export const advancementFor = (level) =>
  ADVANCEMENT.find((a) => a.level === Number(level));

// Rulebook p.34
export const UBER_FEATURES = [
  "Choose one of your origin expert powers. You can use that power one additional time each encounter.",
  "At the end of each encounter, you can automatically succeed on one Omega Charge check.",
  "At the end of each encounter, you can choose one of your readied Alpha Mutation cards. You don't discard that card, and it remains readied for your next encounter.",
];

// Each pair: pick one of your two origins' options at `first` level,
// you get the other one at `second` level (Rulebook p.33-34).
export const POWER_PICKS = [
  {
    name: "Critical hit benefit",
    first: 2,
    second: 6,
    fields: ["critical_choice_lvl_2", "critical_choice_lvl_6"],
    options: ["critical1", "critical2"],
  },
  {
    name: "Utility power",
    first: 3,
    second: 7,
    fields: ["utility_choice_lvl_3", "utility_choice_lvl_7"],
    options: ["utility_1", "utility_2"],
  },
  {
    name: "Expert power",
    first: 5,
    second: 9,
    fields: ["expert_choice_lvl_5", "expert_choice_lvl_9"],
    options: ["expert_1", "expert_2"],
  },
];

// Fields to save when a character at `level` takes `choice` as the first pick:
// the second slot gets the other origin's option once the level allows it.
export function pickPatch(char, pick, choice, level) {
  const patch = { [pick.fields[0]]: choice };
  if (Number(level) >= pick.second) {
    patch[pick.fields[1]] = pick.options
      .map((o) => char[o])
      .find((text) => text !== choice);
  }
  return patch;
}

// The pick involved in going up one level: the first pick at 2/3/5, or the
// automatic second one at 6/7/9 (which needs the first pick if it was skipped).
export function levelUpPick(char) {
  const level = Number(char.lvl) + 1;
  return POWER_PICKS.find((p) => p.first === level || p.second === level);
}

// Everything that changes on the sheet when going up one level. You level
// after an extended rest, which restores all hit points (Rulebook p.22, 33).
export function levelUpPatch(char, choice, uber) {
  const level = Number(char.lvl) + 1;
  const patch = { lvl: level, hp: maxHP({ ...char, lvl: level }) };
  if (level === 10 && uber) patch.uber_feature = uber;
  const pick = levelUpPick(char);
  if (pick) {
    const chosen = char[pick.fields[0]] || choice;
    if (chosen) Object.assign(patch, pickPatch(char, pick, chosen, level));
  }
  return patch;
}

// Power texts the character has at their level: novice powers, then each
// critical/utility/expert pick that's unlocked (the second slot falls back to
// the other origin's option once the first pick is made).
export function unlockedPowers(char) {
  const lvl = Number(char.lvl) || 1;
  const list = [
    { kind: "Novice", text: char.novice_1 },
    { kind: "Novice", text: char.novice_2 },
  ];
  POWER_PICKS.forEach((pick) => {
    const first = char[pick.fields[0]];
    const kind = pick.name.split(" ")[0];
    if (lvl >= pick.first && first)
      list.push({ kind, level: pick.first, text: first });
    if (lvl >= pick.second && first) {
      const second =
        char[pick.fields[1]] ||
        pick.options.map((o) => char[o]).find((t) => t !== first);
      if (second) list.push({ kind, level: pick.second, text: second });
    }
  });
  return list.filter((p) => p.text);
}

const blankCard = () => ({
  name: "",
  text: "",
  used: false,
  keep: false,
  overcharged: false,
});

// End of an encounter (Rulebook p.68): every readied Alpha card is discarded,
// except one marked Keep when the character has the matching Uber feature.
export function discardAlpha(char) {
  const slots = (advancementFor(char.lvl) || advancementFor(1)).alpha;
  const kept =
    char.uber_feature === UBER_FEATURES[2] &&
    (char.alpha_mutations || []).find((c) => c.keep && c.name);
  return Array.from({ length: slots }, (_, i) =>
    kept && i === 0
      ? { ...kept, used: false, keep: false, overcharged: false }
      : blankCard()
  );
}
