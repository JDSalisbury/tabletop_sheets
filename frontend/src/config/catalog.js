// Starting gear (Rulebook p.75) and Ancient junk (p.81) rolls.

const die = (sides, random) => Math.floor(random() * sides) + 1;

// Ancient Junk: two d10s read as "first-second" (p.81).
export const junkRoll = (random = Math.random) =>
  `${die(10, random)}-${die(10, random)}`;

// 1d4 + 1 rolls on the Starting Gear table, +1 if you trade in the
// explorer's kit (p.75). A 1 means two Ancient Junk rolls; a 20 means
// roll twice more (capped so a run of 20s can't loop forever).
export function startingGearRolls({
  tradeKit = false,
  random = Math.random,
} = {}) {
  const rolls = die(4, random) + 1 + (tradeKit ? 1 : 0);
  const results = [];
  let pending = rolls;
  let guard = 0;
  while (pending > 0 && guard++ < 20) {
    pending -= 1;
    const d20 = die(20, random);
    if (d20 === 20) {
      results.push({ d20, rollTwice: true });
      pending += 2;
    } else if (d20 === 1) {
      results.push({ d20, junk: [junkRoll(random), junkRoll(random)] });
    } else {
      results.push({ d20 });
    }
  }
  return { rolls, results };
}

// Turns roll results into catalog items to add to inventory.
export function itemsForRolls(results, catalog) {
  const byStart = (n) => catalog.find((c) => c.starting_roll === n);
  const byJunk = (r) =>
    catalog.find((c) => c.kind === "junk" && c.junk_roll === r);
  return results.flatMap((r) => {
    if (r.rollTwice) return [];
    if (r.junk) return r.junk.map(byJunk).filter(Boolean);
    const item = byStart(r.d20);
    return item ? [item] : [];
  });
}

// Weapons table rows that are melee vs ranged, for the creation pickers.
export const isMelee = (item) => /melee/.test(item.weapon_category || "");
export const isRanged = (item) => /ranged/.test(item.weapon_category || "");
