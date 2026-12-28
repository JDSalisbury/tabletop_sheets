// Encounter rules from the Gamma World Rulebook, chapter 1 (pp. 17-24, 75-76).
import { abilityMod, maxHP, bloodied, unlockedPowers } from "./config.js";

const ABILITIES = {
  str: "strength",
  con: "constitution",
  dex: "dexterity",
  int: "intelligence",
  wis: "wisdom",
  cha: "charisma",
};
const ability = (word) => ABILITIES[(word || "").slice(0, 3).toLowerCase()];
const mod = (char, name) => Number(abilityMod(char[name])) || 0;
const abbr = (name) => name.slice(0, 3).toUpperCase();
const signed = (n) => (n >= 0 ? `+${n}` : `${n}`);

// "1d10", "2d8" -> { count, sides }
export function parseDice(text) {
  const m = /(\d+)\s*d\s*(\d+)/i.exec(text || "");
  return m ? { count: Number(m[1]), sides: Number(m[2]) } : null;
}

export const d20 = () => Math.floor(Math.random() * 20) + 1;

// Rolls { count, sides }; `max` gives the critical-hit maximum instead.
export function rollDice(dice, max = false, random = Math.random) {
  let total = 0;
  for (let i = 0; i < dice.count; i++)
    total += max ? dice.sides : Math.floor(random() * dice.sides) + 1;
  return total;
}

// Dexterity modifier + level + origin bonuses (p.32)
export const initiativeMod = (char) =>
  mod(char, "dexterity") + Number(char.lvl) + traits(char).initiative;

// Same numbers as the sheet's defense chips; second wind adds +2 (p.23).
// Defenses (p.32): AC = 10 + level + armor + shield, plus the better of
// DEX/INT unless wearing heavy armor (p.73). `ac` etc. already hold 10 + the
// origins' defense bonuses. Second wind +2 (p.23), unconscious -5 (p.86).
export function defenses(
  char,
  { secondWind = false, conditions = [], situations = [], healPenalty = 0 } = {}
) {
  const lvl = Number(char.lvl);
  const best = (a, b) => Math.max(mod(char, a), mod(char, b));
  const worn = armorOf(char);
  const bonus =
    (secondWind ? 2 : 0) -
    healPenalty +
    conditions.reduce(
      (sum, c) => sum + ((CONDITIONS[c] || {}).defenses || 0),
      0
    );
  // conditional origin traits, e.g. Telekinetic "+2 AC and Ref while conscious"
  const extra = { AC: 0, FORT: 0, REF: 0, WILL: 0 };
  activeConditional(char, {
    conditions,
    situations,
    armorType: worn.type,
  }).forEach((c) =>
    Object.entries(c.defenses || {}).forEach(([k, v]) => (extra[k] += v))
  );
  return {
    AC:
      Number(char.ac) +
      lvl +
      worn.armor +
      worn.shield +
      (worn.type === "heavy" ? 0 : best("dexterity", "intelligence")) +
      bonus +
      extra.AC,
    FORT:
      Number(char.fort) +
      lvl +
      best("strength", "constitution") +
      bonus +
      extra.FORT,
    REF:
      Number(char.ref) +
      lvl +
      best("dexterity", "intelligence") +
      bonus +
      extra.REF,
    WILL:
      Number(char.will) + lvl + best("wisdom", "charisma") + bonus + extra.WILL,
  };
}

// Reads a power's text, e.g. "SINGULARITY - Encounter Dark Physical Standard
// Action ... ATTACK: CON + LVL VS Fort. HIT: 2d8 + CON-MOD + LVL physical DMG"
export function parsePower(text) {
  const t = text || "";
  const name = t.split(/\s+-\s+/)[0].trim();
  const frequency = /at-?will/i.test(t)
    ? "at-will"
    : /en[c]?ounter/i.test(t)
    ? "encounter"
    : /daily/i.test(t)
    ? "daily"
    : "at-will";
  const act =
    /\b(standard|move|minor|free)\s+action|immediate\s+(reaction|interrupt)|opportunity\s+action/i.exec(
      t
    );
  // the Weapon keyword (before the action type) adds weapon accuracy (p.25)
  const weaponKeyword = /\bweapon\b/i.test(act ? t.slice(0, act.index) : "");
  const action = !act
    ? "standard"
    : act[1]
    ? act[1].toLowerCase()
    : act[2]
    ? "immediate"
    : "opportunity";

  let attack = null;
  const atk = /attack:\s*([a-z]+)[^.]*?vs\.?\s*([a-z]+)/i.exec(t);
  if (atk && ability(atk[1])) {
    const target = atk[2].toLowerCase().slice(0, 3);
    attack = {
      ability: ability(atk[1]),
      level: /attack:[^.]*?(\+\s*(lvl|your level))/i.test(t),
      // weapon powers add the weapon's accuracy (p.32)
      accuracy: weaponKeyword || /attack:[^.]*?accuracy[^.]*?vs/i.test(t),
      vs: { ac: "AC", for: "FORT", ref: "REF", wil: "WILL" }[target] || atk[2],
    };
  }

  let hit = null;
  const h = /hit:\s*(\d+\s*d\s*\d+|\d*\s*\[w\])([^.]*)/i.exec(t);
  if (h) {
    const rest = h[2];
    const abil = /\+\s*([a-z]+)[\s-]*mod/i.exec(rest);
    const lvlMult = /(\d)\s*x\s*(lvl|your level)|twice your level/i.exec(rest);
    hit = {
      dice: /\[w\]/i.test(h[1]) ? "weapon" : parseDice(h[1]),
      weaponTimes: /\[w\]/i.test(h[1]) ? Number(/(\d*)/.exec(h[1])[1]) || 1 : 0,
      ability: abil ? ability(abil[1]) : null,
      levelTimes: lvlMult
        ? Number(lvlMult[1]) || 2
        : /\+\s*(lvl|your level)/i.test(rest)
        ? 1
        : 0,
    };
  }
  // "Miss: Half damage" (e.g. Vicious Streak) still deals damage on a miss
  const missHalf = /miss:\s*half damage/i.test(t);
  return { name, frequency, action, attack, hit, missHalf, text: t };
}

// Basic attack with a weapon (p.76), or unarmed (p.75) if none is equipped.
// Uses the better ability of the weapon's pair for attack and damage.
export function basicAttacks(char) {
  const pairs = {
    str: ["strength", "constitution"],
    dex: ["dexterity", "intelligence"],
  };
  const weapons = (char.weapons || []).filter((w) => w.equipped);
  const list = weapons.length
    ? weapons.map((w) => ({
        name: w.name || "Weapon",
        gun: /gun/.test(w.category || ""),
        range: w.range || "",
        pair: /str|con/i.test(w.ability_modifier || "") ? "str" : "dex",
        accuracy: Number(w.accuracy) || 0,
        dice: parseDice(w.dice) || { count: 1, sides: 8 },
        bonus: Number(w.bonus) || 0,
      }))
    : [
        {
          name: "Quick unarmed attack",
          pair: "dex",
          accuracy: 3,
          dice: { count: 1, sides: 4 },
          bonus: 0,
        },
        {
          name: "Powerful unarmed attack",
          pair: "str",
          accuracy: 2,
          dice: { count: 1, sides: 8 },
          bonus: 0,
        },
      ];
  const lvl = Number(char.lvl);
  return list.map((w) => {
    const [a, b] = pairs[w.pair];
    const abil = mod(char, a) >= mod(char, b) ? a : b;
    return {
      name: `Basic attack: ${w.name}`,
      frequency: "at-will",
      action: "standard",
      basic: true,
      gun: !!w.gun,
      range: w.range || "",
      attackBonus: mod(char, abil) + lvl + w.accuracy,
      accuracy: w.accuracy,
      vs: "AC",
      damage: { dice: w.dice, flat: mod(char, abil) + lvl + w.bonus },
      // better of the pair is used; numbers filled in for this character
      text: `Attack: ${abbr(abil)} ${signed(
        mod(char, abil)
      )} + LVL ${lvl} + accuracy ${w.accuracy} vs. AC. Hit: ${w.dice.count}d${
        w.dice.sides
      } ${signed(mod(char, abil))} + LVL ${lvl}${
        w.bonus ? ` + ${w.bonus}` : ""
      } physical damage (${abbr(a)}/${abbr(b)} weapon).`,
    };
  });
}

// Attack bonus and damage numbers for a parsed power.
export function powerNumbers(char, power) {
  const lvl = Number(char.lvl);
  const out = {};
  if (power.attack)
    out.attackBonus =
      mod(char, power.attack.ability) +
      (power.attack.level ? lvl : 0) +
      (power.attack.accuracy ? basicAttacks(char)[0].accuracy : 0);
  if (power.hit) {
    const weapon = basicAttacks(char)[0];
    const dice =
      power.hit.dice === "weapon"
        ? {
            count: weapon.damage.dice.count * power.hit.weaponTimes,
            sides: weapon.damage.dice.sides,
          }
        : power.hit.dice;
    out.damage = {
      dice,
      flat:
        (power.hit.ability ? mod(char, power.hit.ability) : 0) +
        lvl * power.hit.levelTimes,
    };
  }
  return out;
}

// Spending an action, with trading down (p.18): a move can be paid with a
// standard, a minor with a move or a standard. Returns the slot used or null.
const PAYS_WITH = {
  standard: ["standard"],
  move: ["move", "standard"],
  minor: ["minor", "move", "standard"],
};
// Dazed (p.85): only one of the three actions on your turn.
export function payFor(action, spent, { dazed = false } = {}) {
  if (dazed && Object.values(spent).some(Boolean)) return null;
  return (PAYS_WITH[action] || []).find((slot) => !spent[slot]) || null;
}

// Damage hits temporary HP first (p.23).
export function takeDamage(hp, temp, amount) {
  const fromTemp = Math.min(Number(temp) || 0, amount);
  return {
    hp: Number(hp) - (amount - fromTemp),
    temp: (Number(temp) || 0) - fromTemp,
  };
}

// Healing a dying character starts from 0 (p.24); never above max.
export function heal(char, amount) {
  return Math.min(maxHP(char), Math.max(0, Number(char.hp)) + amount);
}

export function hpState(char) {
  const hp = Number(char.hp);
  if (hp <= -bloodied(char)) return "dead";
  if (hp <= 0) return "dying";
  if (hp <= bloodied(char)) return "bloodied";
  return "ok";
}

const ABILITY_WORD =
  "STR|CON|DEX|INT|WIS|CHA|Strength|Constitution|Dexterity|Intelligence|Wisdom|Charisma";
// Pieces of rules text that stand for one of the character's numbers.
const TOKEN = new RegExp(
  [
    "(\\d)\\s*x\\s*(?:LVL|your level)", // 2x LVL
    "twice your level",
    `(${ABILITY_WORD})(?:[\\s-]*MOD\\b|\\s+modifier)`, // CON-MOD, Strength modifier
    `\\b(${ABILITY_WORD})\\b`, // CON in "ATTACK: CON + LVL" means the modifier (p.27)
    "\\baccuracy\\b", // weapon accuracy (p.32)
    "\\bLVL\\b|your level",
    "(\\d*)\\s*\\[W\\]",
  ].join("|"),
  "gi"
);

// Splits a rules line into plain text and { text, value, label } pieces with
// this character's numbers filled in.
export function fillNumbers(char, line) {
  const lvl = Number(char.lvl);
  const out = [];
  let last = 0;
  for (const m of line.matchAll(TOKEN)) {
    if (m.index > last) out.push({ text: line.slice(last, m.index) });
    const [whole, times, modWord, bareWord, weaponTimes] = m;
    const word = modWord || bareWord;
    let piece;
    if (times || /^twice/i.test(whole)) {
      const n = Number(times) || 2;
      piece = { label: `${n}×LVL`, value: n * lvl };
    } else if (word) {
      const name = ability(word);
      piece = {
        label: name.slice(0, 3).toUpperCase(),
        value: mod(char, name),
        signed: true,
      };
    } else if (/^accuracy$/i.test(whole)) {
      piece = {
        label: "ACC",
        value: basicAttacks(char)[0].accuracy,
        signed: true,
      };
    } else if (/\[w\]/i.test(whole)) {
      const n = Number(weaponTimes) || 1;
      const dice = basicAttacks(char)[0].damage.dice;
      piece = { label: `${n}[W]`, value: `${n * dice.count}d${dice.sides}` };
    } else {
      piece = { label: "LVL", value: lvl };
    }
    out.push({ ...piece, text: whole });
    last = m.index + whole.length;
  }
  if (last < line.length) out.push({ text: line.slice(last) });
  return out;
}

const SECTION =
  /\b(Requirement|Trigger|Target|Attack|Hit|Miss|Effect|Special|Sustain\s+\w+|Aftereffect)s?:/gi;
const NUMBERED = ["attack", "hit", "miss"];

// A power's text broken into a header and labeled sections for display.
export function describePower(char, text) {
  const power = parsePower(text);
  const t = power.text;
  const marks = [...t.matchAll(SECTION)];
  const head = (marks.length ? t.slice(0, marks[0].index) : t).trim();
  const sections = marks.map((m, i) => {
    const label = m[1].replace(/\s+/g, " ").toLowerCase();
    const body = t
      .slice(
        m.index + m[0].length,
        marks[i + 1] ? marks[i + 1].index : t.length
      )
      .trim()
      .replace(/\.$/, "");
    return {
      label,
      parts: NUMBERED.includes(label)
        ? fillNumbers(char, body)
        : [{ text: body }],
    };
  });

  // header: "NAME - Encounter • Bio, Physical Standard Action Close burst 2"
  const afterName = head.includes(" - ")
    ? head.slice(head.indexOf(" - ") + 3)
    : "";
  const actionMatch =
    /\b(standard|move|minor|free)\s+action|immediate\s+(reaction|interrupt)|opportunity\s+action/i.exec(
      afterName
    );
  const before = actionMatch
    ? afterName.slice(0, actionMatch.index)
    : afterName;
  const keywords = before
    .replace(/at-?will|en[c]?ounter|daily/i, "")
    .replace(/[•,]/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  const range = actionMatch
    ? afterName.slice(actionMatch.index + actionMatch[0].length).trim()
    : "";

  return {
    ...power,
    ...powerNumbers(char, power),
    name: power.name || head,
    actionLabel: actionMatch ? actionMatch[0] : "",
    keywords,
    range,
    sections,
    plain: !marks.length && !afterName, // e.g. a critical benefit sentence
  };
}

// Individual die results, e.g. 2d8 -> [3, 7]; `max` for a critical hit.
export function rollEach(dice, max = false, random = Math.random) {
  return Array.from({ length: dice.count }, () =>
    max ? dice.sides : Math.floor(random() * dice.sides) + 1
  );
}

// Attack roll (p.19): d20 + attack bonus, +2 with combat advantage.
// A natural 20 is a critical hit; a natural 1 causes Alpha flux (p.68).
export function rollAttack(
  item,
  // `modifier` carries condition penalties (prone -2, running -5...)
  { advantage = false, modifier = 0, random = Math.random } = {}
) {
  const die = Math.floor(random() * 20) + 1;
  const bonus = item.attackBonus + (advantage ? 2 : 0) + modifier;
  return {
    die,
    bonus,
    advantage,
    total: die + bonus,
    crit: die === 20,
    fumble: die === 1,
  };
}

// Extra critical damage from the character's critical hit benefits,
// e.g. "the attack deals 1d10 extra DMG" (p.34).
export function critExtras(char) {
  return unlockedPowers(char)
    .filter((p) => p.kind === "Critical")
    .map((p) => ({
      text: p.text,
      dice: parseDice((/(\d+\s*d\s*\d+)\s*extra/i.exec(p.text) || [])[1]),
    }));
}

// Damage roll: on a critical hit the power's dice are maxed and extra dice
// from critical benefits are rolled; "Miss: Half damage" halves, rounding down (p.17).
export function rollDamage(
  char,
  item,
  // `weakened` halves attack damage (p.86), rounding down
  { crit = false, miss = false, weakened = false, random = Math.random } = {}
) {
  const { dice, flat } = item.damage;
  const rolls = rollEach(dice, crit, random);
  const extra = crit
    ? critExtras(char)
        .filter((c) => c.dice)
        .map((c) => ({ ...c, rolls: rollEach(c.dice, false, random) }))
    : [];
  const sum = (list) => list.reduce((a, b) => a + b, 0);
  const full = sum(rolls) + flat + sum(extra.map((e) => sum(e.rolls)));
  return {
    dice,
    rolls,
    flat,
    extra,
    crit,
    halved: miss,
    weakened,
    total: [miss, weakened].reduce(
      (t, halve) => (halve ? Math.floor(t / 2) : t),
      full
    ),
  };
}

// ---------------------------------------------------------------------------
// Gear (Rulebook chapter 3)

// Weapons table (p.74). * = requires ammunition.
export const WEAPON_TABLE = [
  {
    key: "light-melee-1h",
    group: "Light melee",
    name: "One-handed weapon",
    pair: "Dex/Int",
    accuracy: 3,
    dice: "1d8",
  },
  {
    key: "light-melee-2h",
    group: "Light melee",
    name: "Two-handed weapon",
    pair: "Dex/Int",
    accuracy: 3,
    dice: "1d12",
  },
  {
    key: "heavy-melee-1h",
    group: "Heavy melee",
    name: "One-handed weapon",
    pair: "Str/Con",
    accuracy: 2,
    dice: "1d10",
  },
  {
    key: "heavy-melee-2h",
    group: "Heavy melee",
    name: "Two-handed weapon",
    pair: "Str/Con",
    accuracy: 2,
    dice: "2d8",
  },
  {
    key: "light-ranged-1h",
    group: "Light ranged",
    name: "One-handed weapon",
    pair: "Dex/Int",
    accuracy: 3,
    dice: "1d8",
    range: "5 squares",
  },
  {
    key: "light-ranged-1h-gun",
    group: "Light ranged",
    name: "One-handed gun*",
    pair: "Dex/Int",
    accuracy: 4,
    dice: "1d8",
    range: "10 squares",
  },
  {
    key: "light-ranged-2h",
    group: "Light ranged",
    name: "Two-handed weapon",
    pair: "Dex/Int",
    accuracy: 3,
    dice: "1d12",
    range: "10 squares",
  },
  {
    key: "light-ranged-2h-gun",
    group: "Light ranged",
    name: "Two-handed gun*",
    pair: "Dex/Int",
    accuracy: 4,
    dice: "1d12",
    range: "20 squares",
  },
  {
    key: "heavy-ranged-1h",
    group: "Heavy ranged",
    name: "One-handed weapon",
    pair: "Str/Con",
    accuracy: 2,
    dice: "1d10",
    range: "5 squares",
  },
  {
    key: "heavy-ranged-1h-gun",
    group: "Heavy ranged",
    name: "One-handed gun*",
    pair: "Str/Con",
    accuracy: 2,
    dice: "2d6",
    range: "10 squares",
  },
  {
    key: "heavy-ranged-2h",
    group: "Heavy ranged",
    name: "Two-handed weapon",
    pair: "Str/Con",
    accuracy: 2,
    dice: "2d8",
    range: "10 squares",
  },
  {
    key: "heavy-ranged-2h-gun",
    group: "Heavy ranged",
    name: "Two-handed gun*",
    pair: "Str/Con",
    accuracy: 2,
    dice: "2d10",
    range: "20 squares",
  },
];

// Armor bonuses (p.73)
export const ARMOR_TABLE = {
  light: { name: "Light armor", bonus: 3 },
  heavy: { name: "Heavy armor", bonus: 7 },
  shield: { name: "Shield", bonus: 1 },
};

// Only the largest armor bonus and the largest shield bonus count (p.73).
export function armorOf(char) {
  const worn = (char.gear || []).filter(
    (g) => g.equipped && ARMOR_TABLE[g.armor_type]
  );
  const best = (list) =>
    list.reduce(
      (top, g) =>
        Number(g.ac_bonus) > Number((top || {}).ac_bonus || -1) ? g : top,
      null
    );
  const armor = best(worn.filter((g) => g.armor_type !== "shield"));
  const shield = best(worn.filter((g) => g.armor_type === "shield"));
  return {
    type: armor ? armor.armor_type : "",
    armor: armor ? Number(armor.ac_bonus) || 0 : 0,
    shield: shield ? Number(shield.ac_bonus) || 0 : 0,
    name: armor ? armor.name : "",
  };
}

// ---------------------------------------------------------------------------
// Origin traits with numbers in them (pp.35-57), read from the sheet's trait text.

const TRAIT_FIELDS = [
  "defense1",
  "defense2",
  "defense_ability1",
  "defense_ability2",
];
export const DAMAGE_TYPES = [
  "acid",
  "cold",
  "electricity",
  "fire",
  "force",
  "laser",
  "necrotic",
  "physical",
  "poison",
  "psychic",
  "radiation",
  "sonic",
];

export function traits(char) {
  const out = {
    initiative: 0,
    saves: 0,
    speed: [],
    ignoreHeavy: false,
    resist: [],
    vulnerable: [],
    rules: traitRules(char),
  };
  sentencesOf(char).forEach((s) => {
    for (const m of s.matchAll(/\+(\d+) bonus to initiative/gi))
      out.initiative += Number(m[1]);
    // "+2 bonus on saving throws"; not allies' death saves, "to end stunned"
    // or "when you are outdoors" (those are situational rules below)
    if (!/to end|outdoors|death saving/i.test(s))
      for (const m of s.matchAll(/\+(\d+) bonus (?:on|to) saving throws/gi))
        out.saves += Number(m[1]);
    const speed =
      /([+-]\d+)(?: (bonus|penalty))? to speed/i.exec(s) ||
      /reduce your speed by (\d+)/i.exec(s);
    if (speed && !/when you are not wearing heavy armor/i.test(s)) {
      const n = Number(speed[1].replace("+", ""));
      out.speed.push({
        amount:
          speed[2] === "penalty" || /reduce/i.test(speed[0]) ? -Math.abs(n) : n,
        lightOnly: /light armor or no armor/i.test(s),
      });
    }
    if (/even while wearing heavy armor/i.test(s)) out.ignoreHeavy = true;
    const when = /while you're bloodied/i.test(s)
      ? "bloodied"
      : /melee and ra[n]?ged/i.test(s)
      ? "melee or ranged"
      : "";
    for (const m of s.matchAll(/resist (\d+) (?:to )?(all|[a-z]+)/gi)) {
      // "resist 10 to a type you specify at the start of each encounter"
      const type = /type you specify/i.test(s) ? "chosen" : m[2].toLowerCase();
      out.resist.push({ amount: Number(m[1]), type, when });
    }
    for (const m of s.matchAll(/vulnerable (\d+) (?:to )?([a-z]+)/gi))
      out.vulnerable.push({
        amount: Number(m[1]),
        type: m[2].toLowerCase() === "dmg" ? "all" : m[2].toLowerCase(),
        when: /area and close/i.test(s) ? "area or close" : "",
      });
    for (const m of s.matchAll(/take (\d+) extra (\w+) (?:damage|dmg)/gi))
      out.vulnerable.push({
        amount: Number(m[1]),
        type: m[2].toLowerCase(),
        when: "",
      });
  });
  return out;
}

function sentencesOf(char) {
  return TRAIT_FIELDS.map((f) => char[f] || "")
    .join(". ")
    .split(/(?<=\.)\s+|\.\s*$/)
    .filter(Boolean);
}

// Situations a trait can depend on; the encounter shows a toggle for each one
// the character's traits mention.
export const SITUATIONS = {
  flying: "Flying",
  telekinesis: "Attacking with telekinesis",
  outdoors: "Outdoors",
  underwater: "Underwater",
  crowded: "Adjacent to 2+ larger creatures",
};

// Origin traits that only apply in some situations. Each rule reads the
// trait text and returns its effect; `n` is the number in the text.
const TRAIT_RULES = [
  {
    id: "conscious-ac-ref",
    re: /while you're conscious, you gain \+(\d+) AC and Ref/i,
    effect: (n) => ({ defenses: { AC: n, REF: n }, when: "conscious" }),
  },
  {
    id: "flying-attack",
    re: /flying[^.]*-(\d+) penalty to attack|-(\d+) penalty to attack[^.]*flying/i,
    effect: (n) => ({ attack: -n, when: "flying" }),
  },
  {
    id: "telekinesis-attack",
    re: /-(\d+) penalty to attack rolls of attacks you make using this trait/i,
    effect: (n) => ({ attack: -n, when: "telekinesis" }),
  },
  {
    id: "underwater",
    re: /while underwater you gain a \+(\d+) to attack, \+(\d+) Reflex/i,
    effect: (n, m) => ({ attack: n, defenses: { REF: m }, when: "underwater" }),
  },
  {
    id: "outdoors",
    re: /\+(\d+) bonus to stealth, perception, and saving throws when you are outdoors/i,
    effect: (n) => ({
      saves: n,
      skills: { stealth: n, perception: n },
      when: "outdoors",
    }),
  },
  {
    id: "crowded-ac",
    re: /\+(\d+) to AC when you are adjacent to at least two creatures that are larger/i,
    effect: (n) => ({ defenses: { AC: n }, when: "crowded" }),
  },
  {
    id: "no-heavy",
    re: /\+(\d+) to your Reflex, AC, and Speed when you are not wearing heavy armor/i,
    effect: (n) => ({
      defenses: { AC: n, REF: n },
      speed: n,
      when: "not heavy armor",
    }),
  },
  {
    id: "vs-melee-ranged",
    re: /\+(\d+) to your AC and Reflex against melee and ranged attacks/i,
    effect: (n) => ({
      note: `+${n} AC and Reflex against melee and ranged attacks`,
    }),
  },
  {
    id: "opportunity",
    re: /\+(\d+) bonus to opportunity attack/i,
    effect: (n) => ({ opportunity: n }),
  },
  {
    id: "vs-bloodied",
    re: /\+(\d+) bonus to attack rolls against bloodied/i,
    effect: (n) => ({ vsBloodied: n }),
  },
  {
    id: "never-ca",
    re: /never grant combat advantage/i,
    effect: () => ({ noCA: ["always"] }),
  },
  {
    id: "no-ca-dazed",
    re: /don't grant combat advantage while dazed/i,
    effect: () => ({ noCA: ["dazed"] }),
  },
  {
    id: "no-ca-prone",
    re: /do not grant combat advantage while prone/i,
    effect: () => ({ noCA: ["prone"] }),
  },
  {
    id: "stunned-standard",
    re: /one standard action on your turn while stunned/i,
    effect: () => ({ stunnedStandard: true }),
  },
  {
    id: "save-vs",
    re: /\+(\d+) bonus to saving throws to end stunned or dazed/i,
    effect: (n) => ({ saveVs: { stunned: n, dazed: n } }),
  },
  {
    id: "no-prone",
    re: /can't be knocked prone/i,
    effect: () => ({ immune: ["prone"] }),
  },
  // "surpirsed" is how the origin data spells it
  {
    id: "never-surprised",
    re: /never surp\w*sed/i,
    effect: () => ({ immune: ["surprised"] }),
  },
  {
    id: "start-heal-level",
    re: /start your turn and have at least 1 hit point, you regain hit points equal to your LVL/i,
    effect: () => ({ startHeal: "level" }),
  },
  {
    id: "regeneration",
    re: /regeneration (\d+)/i,
    effect: (n) => ({ startHeal: n }),
  },
  {
    id: "heal-penalty",
    re: /whenever you regain hit points, you take a -(\d+) penalty to all defenses/i,
    effect: (n) => ({ healPenalty: n }),
  },
  {
    id: "death-save-heal",
    re: /when you pass a death save, you regain hit points equal to your level/i,
    effect: () => ({ deathSaveHeal: "level" }),
  },
  {
    id: "dying-conscious",
    re: /when you are dying, you don't fall un\w*cious until you have failed one death saving throw/i,
    effect: () => ({ dyingConscious: true }),
  },
  {
    id: "fire-daze",
    re: /whenever you take ([a-z, ]+) damage, make a saving throw\. If you fail, you become dazed/i,
    effect: (types) => ({
      dazeOn: types
        .split(/,\s*(?:or\s+)?|\s+or\s+/)
        .map((t) => t.trim())
        .filter(Boolean),
    }),
  },
  {
    id: "start-ca",
    re: /at the start of each encounter, you gain combat advantage against all targets until the end of your first turn/i,
    effect: () => ({ startCA: true }),
  },
  {
    id: "start-invisible",
    re: /start of each encounter, you are invisible until you attack/i,
    effect: () => ({ startInvisible: true }),
  },
  {
    id: "untargetable",
    re: /if you are not surprised at the beginning of an encounter, you can not be included as the target/i,
    effect: () => ({
      note: "If you're not surprised, you can't be targeted until the start of your next turn",
    }),
  },
  {
    id: "run-speed",
    re: /when you run, add \+(\d+) to speed/i,
    effect: (n) => ({ runSpeed: n }),
  },
  {
    id: "surprise-actions",
    re: /both a Move action and a Standard action on a surprise round/i,
    effect: () => ({ surpriseMove: true }),
  },
  {
    id: "surprise-damage",
    re: /hit an enemy on a surprise round, you deal \+(\d+d\d+) damage/i,
    effect: (dice) => ({ surpriseDice: dice }),
  },
  {
    id: "omega-bonus",
    re: /\+(\d+) bonus to Omega Charge checks/i,
    effect: (n) => ({ omegaCharge: n }),
  },
  {
    id: "omega-penalty",
    re: /-(\d+) penalty to Omega Charge/i,
    effect: (n) => ({ omegaCharge: -n }),
  },
  {
    id: "salvage-level",
    re: /effective leve[l]? is increased by (\w+) for the purposes of salvaging/i,
    effect: (n) => ({
      salvageLevel: { two: 2, one: 1, three: 3 }[n] || Number(n) || 0,
    }),
  },
];

// The matched rules for a character, merged into one object.
export function traitRules(char) {
  const text = TRAIT_FIELDS.map((f) => char[f] || "").join(". ");
  const out = {
    situations: [],
    noCA: [],
    immune: [],
    notes: [],
    conditional: [],
  };
  TRAIT_RULES.forEach((rule) => {
    const m = rule.re.exec(text);
    if (!m) return;
    const args = m
      .slice(1)
      .filter((x) => x !== undefined)
      .map((x) => (/^\d+$/.test(x) ? Number(x) : x));
    const e = rule.effect(...args);
    if (e.when) {
      out.conditional.push({ id: rule.id, ...e });
      if (SITUATIONS[e.when]) out.situations.push(e.when);
    }
    if (e.noCA) out.noCA.push(...e.noCA);
    if (e.immune) out.immune.push(...e.immune);
    if (e.note) out.notes.push(e.note);
    [
      "opportunity",
      "vsBloodied",
      "stunnedStandard",
      "saveVs",
      "startHeal",
      "healPenalty",
      "deathSaveHeal",
      "dyingConscious",
      "dazeOn",
      "startCA",
      "startInvisible",
      "runSpeed",
      "surpriseMove",
      "surpriseDice",
      "omegaCharge",
      "salvageLevel",
    ].forEach((k) => {
      if (e[k] !== undefined)
        out[k] = k === "omegaCharge" ? (out[k] || 0) + e[k] : e[k];
    });
  });
  return out;
}

// Which conditional bonuses hold right now.
// ctx: { conditions, situations: [], conscious, armorType }
export function activeConditional(char, ctx = {}) {
  const {
    conditions = [],
    situations = [],
    armorType = armorOf(char).type,
  } = ctx;
  const conscious = !conditions.includes("unconscious");
  return traits(char).rules.conditional.filter((c) =>
    c.when === "conscious"
      ? conscious
      : c.when === "not heavy armor"
      ? armorType !== "heavy"
      : situations.includes(c.when)
  );
}

// Speed (p.32, 73, 86): base + origin traits, heavy armor -1, slowed caps at 2,
// immobilized/restrained can't move.
export function speedOf(char, conditions = [], situations = []) {
  const worn = armorOf(char);
  const t = traits(char);
  let speed = Number(char.speed) || 6;
  t.speed.forEach((s) => {
    if (!s.lightOnly || worn.type !== "heavy") speed += s.amount;
  });
  activeConditional(char, { conditions, situations }).forEach(
    (c) => (speed += c.speed || 0)
  );
  if (worn.type === "heavy" && !t.ignoreHeavy) speed -= 1;
  // a heavy load slows you (p.77), unless your origin says otherwise (Giant)
  const heavyLoad = carrying(char).status !== "ok" && !t.ignoreHeavy;
  if (conditions.includes("slowed") || heavyLoad) speed = Math.min(speed, 2);
  if (conditions.some((c) => (CONDITIONS[c] || {}).speed === 0)) speed = 0;
  return Math.max(0, speed);
}

// Resistance lowers damage of that type, vulnerability raises it.
// ctx: { bloodied, attackKind: "melee" | "ranged" | "close" | "area", chosen }
export function adjustDamage(char, amount, type, ctx = {}) {
  const { bloodied: isBloodied = false, attackKind = "", chosen = "" } = ctx;
  const t = traits(char);
  const kindOk = (when) =>
    when === "bloodied"
      ? isBloodied
      : when === "melee or ranged"
      ? ["melee", "ranged"].includes(attackKind)
      : when === "area or close"
      ? ["area", "close"].includes(attackKind)
      : !when;
  const applies = (e) =>
    (e.type === type ||
      e.type === "all" ||
      (e.type === "chosen" && chosen && chosen === type)) &&
    kindOk(e.when);
  const resist = Math.max(0, ...t.resist.filter(applies).map((e) => e.amount));
  const vulnerable = Math.max(
    0,
    ...t.vulnerable.filter(applies).map((e) => e.amount)
  );
  return {
    amount: Math.max(0, amount - resist + (amount > 0 ? vulnerable : 0)),
    resist,
    vulnerable,
  };
}

// +2 to overcharge Alpha powers that share the primary origin's power source (p.34).
export function overchargeBonus(char, keywords = []) {
  const source = (char.overcharge_bonus1 || "").toLowerCase();
  return source && keywords.some((k) => k.toLowerCase() === source) ? 2 : 0;
}

// ---------------------------------------------------------------------------
// Conditions (pp.85-86): effects on your own numbers and actions.
export const CONDITIONS = {
  blinded: {
    grantsCA: true,
    text: "You can't see; your targets have total concealment. -10 Perception. Can't flank.",
  },
  dazed: {
    grantsCA: true,
    dazed: true,
    text: "Only one action on your turn (standard, move or minor), plus free actions. No immediate or opportunity actions. Can't flank.",
  },
  deafened: { text: "You can't hear anything. -10 Perception." },
  dominated: {
    grantsCA: true,
    noActions: true,
    text: "You can't take actions; the dominating creature picks one (at-will powers only). Can't flank.",
  },
  helpless: { grantsCA: true, text: "Usually because you're unconscious." },
  immobilized: {
    speed: 0,
    text: "You can't move from your square, but can teleport and be pulled, pushed or slid.",
  },
  prone: {
    attack: -2,
    text: "Grant combat advantage to melee attackers; +2 to all defenses vs ranged attacks from nonadjacent enemies. -2 to attack. Crawl only; standing up is a move action.",
  },
  restrained: {
    grantsCA: true,
    attack: -2,
    speed: 0,
    text: "You can't move (not even forced movement), but can teleport. -2 to attack.",
  },
  slowed: { text: "Your speed becomes 2 if it was higher." },
  stunned: {
    grantsCA: true,
    noActions: true,
    text: "You can't take actions. Can't flank.",
  },
  surprised: {
    grantsCA: true,
    noActions: true,
    text: "You can't take actions. Can't flank.",
  },
  unconscious: {
    grantsCA: true,
    noActions: true,
    defenses: -5,
    text: "Helpless and unaware. -5 to all defenses. You fall prone. Can't flank.",
  },
  weakened: {
    halfDamage: true,
    text: "Your attacks deal half damage (not ongoing damage, or damage without an attack roll).",
  },
};

// What your conditions (and running) do to your attacks this turn.
export function attackEffects(
  conditions = [],
  { running = false, char = null, situations = [] } = {}
) {
  const list = conditions.map((c) => CONDITIONS[c] || {});
  const rules = char ? traits(char).rules : { noCA: [] };
  const traitAttack = char
    ? activeConditional(char, { conditions, situations }).reduce(
        (sum, c) => sum + (c.attack || 0),
        0
      )
    : 0;
  // traits that stop you granting combat advantage (Empath, A.I., Anneloid)
  const caFrom = [
    ...(running ? ["running"] : []),
    ...conditions.filter(
      (c) => (CONDITIONS[c] || {}).grantsCA || c === "prone"
    ),
  ].filter((c) => !rules.noCA.includes(c) && !rules.noCA.includes("always"));
  const noActions = conditions.some(
    (c) =>
      (CONDITIONS[c] || {}).noActions &&
      !(c === "stunned" && rules.stunnedStandard)
  );
  return {
    modifier:
      list.reduce((sum, c) => sum + (c.attack || 0), 0) +
      (running ? -5 : 0) +
      traitAttack,
    halfDamage: list.some((c) => c.halfDamage),
    grantsCA: caFrom.length > 0,
    noActions,
    // A.I. can take one standard action while stunned
    standardOnly: conditions.includes("stunned") && !!rules.stunnedStandard,
    dazed: list.some((c) => c.dazed),
  };
}

// Ongoing damage (p.28) at the start of your turn: identical effects aren't
// cumulative (p.85), so take the highest of each damage type.
export function ongoingTotal(ongoing = []) {
  const byType = {};
  ongoing.forEach(
    (o) =>
      (byType[o.type] = Math.max(byType[o.type] || 0, Number(o.amount) || 0))
  );
  return Object.entries(byType).map(([type, amount]) => ({ type, amount }));
}

// ---------------------------------------------------------------------------
// Carrying, lifting, dragging (Rulebook p.77). The book gives no item
// weights, so only items with a weight filled in count toward the total.
export function carrying(char) {
  const str = Number(char.strength) || 0;
  const normal = str * 10;
  const each = (list, perQuantity) =>
    (list || []).reduce(
      (sum, i) =>
        sum +
        (Number(i.weight) || 0) * (perQuantity ? Number(i.quantity) || 1 : 1),
      0
    );
  const total =
    each(char.inventory_items, true) +
    each(char.gear, false) +
    each(char.weapons, false);
  return {
    total: Math.round(total * 10) / 10,
    normal, // carry normally
    lift: normal * 2, // lift off the ground for a short time; carry as a heavy load
    drag: normal * 5, // drag or push (slowed if more than normal load)
    status: total > normal * 2 ? "over" : total > normal ? "heavy" : "ok",
  };
}

// Where each defense comes from (Rulebook p.32, 73), for the Defenses tab.
// The totals always equal defenses(char) outside an encounter.
export function defenseBreakdown(char) {
  const lvl = Number(char.lvl);
  const worn = armorOf(char);
  const pick = (a, b) => (mod(char, a) >= mod(char, b) ? a : b);
  const conditional = activeConditional(char, { armorType: worn.type });
  const row = (key, base, pair, extra = []) => {
    const best = pick(...pair);
    const parts = [
      { label: "Base", value: 10 },
      { label: "Origins", value: Number(char[base]) - 10 },
      { label: "Level", value: lvl },
      ...extra,
      {
        label: `${abbr(best)} (better of ${abbr(pair[0])}/${abbr(pair[1])})`,
        value: key === "AC" && worn.type === "heavy" ? 0 : mod(char, best),
        note:
          key === "AC" && worn.type === "heavy" ? "not with heavy armor" : "",
      },
      ...conditional
        .filter((c) => (c.defenses || {})[key])
        .map((c) => ({ label: `Trait (${c.when})`, value: c.defenses[key] })),
    ].filter((p) => p.value || p.label === "Base" || p.note);
    return { key, total: parts.reduce((s, p) => s + p.value, 0), parts };
  };
  return [
    row(
      "AC",
      "ac",
      ["dexterity", "intelligence"],
      [
        ...(worn.armor
          ? [{ label: worn.name || "Armor", value: worn.armor }]
          : []),
        ...(worn.shield ? [{ label: "Shield", value: worn.shield }] : []),
      ]
    ),
    row("FORT", "fort", ["strength", "constitution"]),
    row("REF", "ref", ["dexterity", "intelligence"]),
    row("WILL", "will", ["wisdom", "charisma"]),
  ];
}
