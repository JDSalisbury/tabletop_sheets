import { maxHP } from "../../config/config.js";

// The server's max HP, which holds an old sheet's out-of-range stats to their
// limits (Q12); a save above it is refused. `gained` counts levels not yet
// saved, +5 each (p.32).
export function sheetMaxHP(char, gained = 0) {
  const max = (char.derived || {}).max_hp;
  return max
    ? max + 5 * gained
    : maxHP({ ...char, lvl: Number(char.lvl) + gained });
}
