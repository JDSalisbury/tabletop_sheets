// MÖRK BORG rules (page numbers are the book's). The reference data
// (classes, items, scrolls, random tables) comes from /api/mork-borg/.

export const ABILITIES = ["strength", "agility", "presence", "toughness"];
export const ABILITY_USE = {
  agility: "Defend, balance, swim, flee",
  presence: "Perceive, aim, charm, wield Powers",
  strength: "Crush, lift, strike, grapple",
  toughness: "Resist poison/cold/heat, survive falling",
};
export const DRS = [
  [6, "so simple people laugh at you for failing"],
  [8, "routine but some chance of failure"],
  [10, "pretty simple"],
  [12, "normal"],
  [14, "difficult"],
  [16, "really hard"],
  [18, "should not be possible"],
];
export const OMEN_USES = [
  "Deal maximum damage with one attack",
  "Reroll a die roll (yours or someone else's)",
  "Lower damage dealt to you by d6",
  "Neutralize a Crit or Fumble",
  "Lower one test's DR by 4",
];

export const signed = (n) => (n >= 0 ? `+${n}` : `${n}`);
const die = (sides, random) => Math.floor(random() * sides) + 1;

// "d4", "3d6+2", "2d6x10", "4d6x10", "66+d6" -> a total.
export function roll(expr, random = Math.random) {
  const s = String(expr).replace(/\s/g, "").toLowerCase();
  const flat = s.match(/^(\d+)\+(.+)$/);
  if (flat && !flat[1].includes("d"))
    return Number(flat[1]) + roll(flat[2], random);
  const m = s.match(/^(\d*)d(\d+)(?:x(\d+))?([+-]\d+)?$/);
  if (!m) return Number(s) || 0;
  let total = 0;
  for (let i = 0; i < (Number(m[1]) || 1); i++)
    total += die(Number(m[2]), random);
  return total * (Number(m[3]) || 1) + (Number(m[4]) || 0);
}

// 3d6 score to ability (p.26)
export function abilityFromScore(score) {
  if (score <= 4) return -3;
  if (score <= 6) return -2;
  if (score <= 8) return -1;
  if (score <= 12) return 0;
  if (score <= 14) return 1;
  if (score <= 16) return 2;
  return 3;
}

// one row of a random table, rolled on the table's own die
export function rollTable(entries, table, random = Math.random) {
  const rows = entries.filter((e) => e.table === table);
  if (!rows.length) return null;
  const r = die(Math.max(...rows.map((e) => e.high)), random);
  return rows.find((e) => e.low <= r && r <= e.high);
}

const pick = (list, random) => list[Math.floor(random() * list.length)];
const pickDistinct = (list, count, random) => {
  const pool = [...list];
  const out = [];
  while (out.length < count && pool.length)
    out.push(pool.splice(Math.floor(random() * pool.length), 1)[0]);
  return out;
};
const baseName = (text) => text.replace(/\s*\(.*$/, "").trim();
const isClassless = (cls) => cls.number == null;

// Text like "Presence+4 torches" becomes "6 torches" once Presence is known.
export const withPresence = (text, presence) =>
  text.replace(/Presence\s*\+\s*(\d+)/gi, (_, n) =>
    String(presence + Number(n))
  );

export function randomScroll(scrolls, kind, random = Math.random) {
  const s = pick(
    scrolls.filter((x) => x.kind === kind),
    random
  );
  return s && { name: s.name, kind: s.kind, effect: s.effect };
}

// Create a PC (p.19): equipment, weapon and armor, abilities, HP, then Omens.
// `ref` is { classes, items, scrolls, tables }; `cls` a class row
// (the Classless row for no class).
export function createCharacter(ref, cls, random = Math.random) {
  const illiterate = /illiterate/i.test(cls.rules);
  const scrolls = [];
  const gearTexts = [];

  // 1. starting equipment: container, then a roll on each d12 table
  const container = rollTable(ref.tables, "starting_container", random);
  if (container && container.text !== "Nothing") gearTexts.push(container.text);
  for (const table of ["starting_gear_1", "starting_gear_2"]) {
    let row = rollTable(ref.tables, table, random);
    // illiterate classes reroll scrolls (p.47)
    while (illiterate && /scroll/i.test(row.text))
      row = rollTable(ref.tables, table, random);
    const scroll = row.text.match(/random (sacred|unclean) scroll/i);
    if (scroll)
      scrolls.push(randomScroll(ref.scrolls, scroll[1].toLowerCase(), random));
    else gearTexts.push(row.text);
  }
  if (/plus one random scroll/i.test(cls.rules))
    scrolls.push(
      randomScroll(ref.scrolls, random() < 0.5 ? "sacred" : "unclean", random)
    );

  // 2. weapon and armor; without a class a scroll means d6 / d2 (p.20, 24)
  const scrolled = isClassless(cls) && scrolls.length;
  const weaponRow = (n) =>
    ref.tables
      .filter((e) => e.table === "starting_weapon")
      .find((e) => e.low === n);
  const armorRow = (n) =>
    ref.tables
      .filter((e) => e.table === "starting_armor")
      .find((e) => e.low === n);
  const weaponText = weaponRow(
    roll(scrolled ? "d6" : cls.weapon_die, random)
  ).text;
  let armorText;
  do armorText = armorRow(roll(scrolled ? "d2" : cls.armor_die, random)).text;
  while (
    /reroll if you receive heavy|reroll heavy/i.test(cls.rules) &&
    armorText === "Heavy armor"
  );

  // 3. abilities: 3d6 unless the class says otherwise; classless characters
  // roll 4d6-drop-lowest for two of them (p.26)
  const best = pickDistinct(ABILITIES, isClassless(cls) ? 2 : 0, random);
  const abilities = {};
  for (const a of ABILITIES) {
    let score;
    if (best.includes(a)) {
      const dice = [0, 0, 0, 0].map(() => die(6, random)).sort((x, y) => x - y);
      score = dice[1] + dice[2] + dice[3];
    } else score = roll(cls.abilities[a] || "3d6", random);
    abilities[a] = abilityFromScore(score);
  }

  // 4. HP: Toughness + class die, never below 1 (p.28)
  const max_hp = Math.max(1, abilities.toughness + roll(cls.hp_die, random));

  const item = (name) => ref.items.find((i) => i.name === name) || {};
  const weapon = item(baseName(weaponText));
  const weapons = [
    {
      name: weapon.name || baseName(weaponText),
      damage: weapon.damage || "d4",
      ranged: !!weapon.ranged,
      notes: weapon.notes || "",
    },
  ];
  if (/bite attack/i.test(cls.rules))
    weapons.push({
      name: "Bite",
      damage: "d6",
      ranged: false,
      notes:
        "DR10 to attack, must be close; 1-2 on d6 the enemy gets a free attack",
    });

  const equipment = [
    { name: "Waterskin", notes: "" },
    { name: `${roll("d4", random)} days of food`, notes: "" },
    ...gearTexts.map((t) => ({
      name: withPresence(t, abilities.presence),
      notes: "",
    })),
  ];
  const ammo = weaponText.match(/with (Presence\+\d+ \w+)/i);
  if (ammo)
    equipment.push({
      name: withPresence(ammo[1], abilities.presence),
      notes: "",
    });
  if (/portable laboratory/i.test(cls.rules))
    equipment.push({ name: "Portable laboratory", notes: "" });
  const shield = equipment.some((e) => /^Shield/.test(e.name));

  const armorItem = item(armorText);
  const tier = armorItem.tier || 0;
  const features = pickDistinct(cls.features || [], cls.features_count, random);
  const text = (table) =>
    (rollTable(ref.tables, table, random) || {}).text || "";

  return {
    name: "",
    mb_class: cls.id,
    ...abilities,
    hp: max_hp,
    max_hp,
    omens: roll(cls.omens_die, random),
    silver: roll(cls.silver, random),
    powers_today: null,
    infected: false,
    weapons,
    armor: { name: armorText, tier, current_tier: tier },
    shield,
    equipment: equipment.filter((e) => !/^Shield/.test(e.name)),
    scrolls: scrolls.filter(Boolean),
    features,
    traits: {
      terrible: pickDistinct(
        ref.tables
          .filter((e) => e.table === "terrible_traits")
          .map((e) => e.text),
        2,
        random
      ),
      body: text("broken_bodies"),
      habit: text("bad_habits"),
      tale: text("troubling_tales"),
    },
  };
}

// ---------------------------------------------------------------- play

// Normal-sized items carried; more than Strength+8 is a heavy load (p.27).
export function load(char) {
  const items =
    (char.equipment || []).length +
    (char.weapons || []).filter((w) => w.name !== "Bite").length +
    (char.scrolls || []).length;
  const limit = char.strength + 8;
  return { items, limit, heavy: items > limit, impossible: items > limit * 2 };
}

// How the DR of a test changes for this character (p.24, 27, 47-48).
// Armor penalties use the armor's original tier, even when damaged (p.29).
export function drModifiers(char, ability, { defence = false } = {}) {
  const out = [];
  const tier = (char.armor && char.armor.tier) || 0;
  const rules = (char.classRules || "").toLowerCase();
  if (ability === "agility") {
    if (tier === 2) out.push({ dr: 2, why: "medium armor" });
    if (tier === 3) out.push({ dr: defence ? 2 : 4, why: "heavy armor" });
    if (!defence && /agility tests are dr14/.test(rules))
      out.push({ dr: 2, why: "class" });
  }
  if (
    (ability === "agility" || ability === "presence") &&
    /presence and agility tests are dr -2/.test(rules)
  )
    out.push({ dr: -2, why: "class" });
  if ((ability === "strength" || ability === "agility") && load(char).heavy)
    out.push({ dr: 2, why: "heavy load" });
  return out;
}

// d20 + ability against a DR; 20 is a Crit, 1 a Fumble (p.26, 29)
export function test(char, ability, dr = 12, opts = {}, random = Math.random) {
  const mods = drModifiers(char, ability, opts);
  const target = dr + mods.reduce((s, m) => s + m.dr, 0);
  const d = die(20, random);
  const total = d + (char[ability] || 0);
  return {
    ability,
    die: d,
    total,
    dr: target,
    mods,
    success: d !== 1 && (d === 20 || total >= target),
    crit: d === 20,
    fumble: d === 1,
  };
}

// Attack with a weapon: melee tests Strength, ranged Presence, DR12 (p.29).
// A Crit doubles damage and lowers the target's armor a tier.
export function attack(char, weapon, dr = 12, random = Math.random) {
  const bite = weapon.name === "Bite";
  const result = test(
    char,
    weapon.ranged ? "presence" : "strength",
    bite ? 10 : dr,
    {},
    random
  );
  if (!result.success) return { ...result, damage: 0 };
  const dmg = roll(weapon.damage || "d4", random);
  return { ...result, damage: result.crit ? dmg * 2 : dmg };
}

// Armor soaks damage by its current tier's die; a shield soaks 1 more.
const ARMOR_DIE = [null, "d2", "d4", "d6"];
export function soak(char, damage, random = Math.random) {
  const tier = (char.armor && char.armor.current_tier) || 0;
  const armor = ARMOR_DIE[tier] ? roll(ARMOR_DIE[tier], random) : 0;
  const shield = char.shield ? 1 : 0;
  return { armor, shield, taken: Math.max(0, damage - armor - shield) };
}

// Zero HP: Broken (d4, p.29). Below zero: dead.
export function broken(random = Math.random) {
  const r = die(4, random);
  if (r === 1)
    return {
      r,
      text: `Unconscious for ${roll(
        "d4",
        random
      )} rounds, then awaken with ${roll("d4", random)} HP.`,
    };
  if (r === 2) {
    const limb = die(6, random) <= 5 ? "Broken or severed limb" : "Lost eye";
    return {
      r,
      text: `${limb}. Can't act for ${roll(
        "d4",
        random
      )} rounds, then active with ${roll("d4", random)} HP.`,
    };
  }
  if (r === 3)
    return {
      r,
      text: `Hemorrhage: death in ${roll(
        "d2",
        random
      )} hours unless treated. All tests DR16 the first hour, DR18 the last.`,
    };
  return { r, text: "Dead.", dead: true };
}

// Scrolls fail in medium or heavy armor (priests may wear medium) (p.24, 55)
export function canUsePowers(char) {
  const tier = (char.armor && char.armor.tier) || 0;
  const priest = /powers while wearing medium armor/i.test(
    char.classRules || ""
  );
  if (/illiterate/i.test(char.classRules || ""))
    return "Illiterate: you can't use scrolls";
  if (tier === 3 || (tier === 2 && !priest))
    return "Scrolls won't work in medium or heavy armor";
  if ((char.weapons || []).some((w) => /Zweih/.test(w.name)))
    return "Scrolls won't work while wielding a zweihänder (put it away first)";
  return "";
}

// Each morning: Presence + d4 Power uses for the day (p.34)
export const dailyPowers = (char, random = Math.random) =>
  Math.max(0, char.presence + roll("d4", random));

// Reading a scroll: Presence DR12; failing costs d2 HP and an hour of dizziness
export function readScroll(char, random = Math.random) {
  const result = test(char, "presence", 12, {}, random);
  return result.success ? result : { ...result, hpLost: roll("d2", random) };
}

// Rest (p.31): catch your breath d4, a night's sleep d6, infection loses d6
export function rest(char, kind, random = Math.random) {
  if (kind === "night" && char.infected) {
    const lost = roll("d6", random);
    return {
      hp: char.hp - lost,
      text: `Infected: no healing, lost ${lost} HP.`,
    };
  }
  const healed = roll(kind === "night" ? "d6" : "d4", random);
  return {
    hp: Math.min(char.max_hp, char.hp + healed),
    text: `Healed ${healed} HP.`,
  };
}

// Getting better (p.33): more HP, ability changes, and something in the debris
export function getBetter(char, random = Math.random) {
  const changes = [];
  const next = {};
  const hpRoll = roll("6d10", random);
  next.max_hp = char.max_hp;
  if (hpRoll >= char.max_hp) {
    const gain = roll("d6", random);
    next.max_hp += gain;
    changes.push(`Max HP +${gain} (6d10 rolled ${hpRoll})`);
  } else changes.push(`Max HP unchanged (6d10 rolled ${hpRoll})`);
  for (const a of ABILITIES) {
    const v = char[a];
    const d = die(6, random);
    const up = v <= 1 ? d !== 1 : d >= v;
    next[a] = Math.max(-3, Math.min(6, v + (up ? 1 : -1)));
    if (next[a] !== v)
      changes.push(
        `${a[0].toUpperCase() + a.slice(1)} ${signed(v)} → ${signed(
          next[a]
        )} (d6 ${d})`
      );
  }
  const debris = die(6, random);
  let found = "nothing";
  if (debris === 4) {
    const s = roll("3d10", random);
    next.silver = char.silver + s;
    found = `${s} silver`;
  } else if (debris === 5) found = "an unclean scroll";
  else if (debris === 6) found = "a sacred scroll";
  changes.push(`In the debris: ${found}`);
  return {
    next,
    changes,
    scroll: debris === 5 ? "unclean" : debris === 6 ? "sacred" : null,
  };
}

// Gutterborn Scum (p.48): the first time they get better another specialty
// is rolled; from then on they may reroll one or both of them.
export const extraSpecialty = (cls) =>
  /another specialty/i.test((cls && cls.rules) || "");

// keep these specialties and roll the rest, never doubling one you keep
export function rollSpecialties(cls, keep, count = 2, random = Math.random) {
  const pool = cls.features.filter((f) => !keep.some((k) => k.name === f.name));
  return [...keep, ...pickDistinct(pool, count - keep.length, random)];
}

// A grim name, if the player wants one (the book leaves naming to you)
const FIRST = [
  "Agn",
  "Bru",
  "Dro",
  "Eld",
  "Fel",
  "Grim",
  "Hag",
  "Isk",
  "Jor",
  "Kar",
  "Lus",
  "Mor",
  "Nek",
  "Orm",
  "Pyr",
  "Rot",
  "Sk",
  "Thol",
  "Ulv",
  "Vor",
  "Wer",
  "Yr",
];
const LAST = [
  "a",
  "ek",
  "ga",
  "ild",
  "ka",
  "mar",
  "nus",
  "ok",
  "rik",
  "sa",
  "th",
  "ulf",
  "vig",
  "yx",
];
export const randomName = (random = Math.random) =>
  pick(FIRST, random) + pick(LAST, random);

// Image-AI prompt for the character's picture; it follows the sheet as the
// character changes (a lost eye, new armor, ...).
export function portraitPrompt(char = {}, className = "") {
  const t = char.traits || {};
  const line = (label, v) => (v ? `${label}: ${v}` : "");
  const armor = char.armor && char.armor.tier ? char.armor.name : "";
  return [
    `Character portrait for a MÖRK BORG tabletop game: ${
      char.name || "a nameless wretch"
    }${className && className !== "Classless" ? `, a ${className}` : ""}.`,
    line(
      "Appearance",
      [t.body, (char.description || "").trim()].filter(Boolean).join(" ")
    ),
    line(
      "Personality to show in the expression",
      (t.terrible || []).join(", ")
    ),
    line("Habit to hint at", t.habit),
    line("Their troubling past, for mood", t.tale),
    line(
      "Wearing and wielding",
      [
        armor,
        char.shield && "a battered shield",
        ...(char.weapons || [])
          .filter((w) => w.name !== "Bite")
          .map((w) => w.name),
      ]
        .filter(Boolean)
        .join(", ")
    ),
    line(
      "Also carrying (show a few)",
      (char.equipment || []).map((e) => e.name).join(", ")
    ),
    "Setting: the dying world of MÖRK BORG; a doomed, rotting medieval land of black skies, ruins, gallows and cults, days before the apocalypse.",
    "Style: grim black ink and scratchy woodcut illustration, harsh contrast with acid yellow and hot pink accents, head-and-shoulders portrait, square format, no text or lettering.",
  ]
    .filter(Boolean)
    .join("\n");
}
