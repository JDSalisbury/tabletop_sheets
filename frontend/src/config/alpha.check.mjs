// Run: node src/config/alpha.check.mjs
import assert from "node:assert/strict";
import { gmDeck, ownedAlpha, blankAlpha, drawAlpha, fillAlpha, fluxAlpha, refreshAlpha } from "./alpha.js";
import { rebuildDeck, deckBlocker } from "./omega.js";

const cat = [
  { id: 1, name: "Carapace", energy: "Bio", set: "Core starter" },
  { id: 2, name: "Phasing", energy: "Dark", set: "Core starter" },
  { id: 3, name: "Wings", energy: "Bio", set: "Booster" },
];
assert.deepEqual(gmDeck(cat).map((c) => c.id), [1, 2]); // starter only (p.67)
const zero = () => 0;

// no deck of your own: GM draws, never a booster card, skipping readied names
let d = drawAlpha([], cat, [{ name: "Carapace" }], { random: zero });
assert.equal(d.card.name, "Phasing");
assert.equal(d.card.source, "gm");

// a full deck draws from your deck and marks the card drawn
let owned = Array.from({ length: 7 }, (_, i) => ownedAlpha({ id: 10 + i, name: `A${i}` }, true));
d = drawAlpha(owned, cat, [], { random: zero });
assert.equal(d.card.source, "deck");
assert.equal(d.owned.filter((c) => c.drawn).length, 1);
assert.equal(d.card.owned_uid, d.owned.find((c) => c.drawn).uid);

// a short deck (6 cards) can't be used yet
d = drawAlpha(owned.slice(0, 6), cat, [], { random: zero });
assert.equal(d.card.source, "gm");

// fill: only empty slots, and a kept card stays
const kept = { ...blankAlpha(), name: "Kept" };
const f = fillAlpha([kept, blankAlpha(), blankAlpha()], owned, cat, zero);
assert.equal(f.cards[0].name, "Kept");
assert.ok(f.cards[1].name && f.cards[2].name && f.cards[1].name !== f.cards[2].name);
assert.equal(f.owned.filter((c) => c.drawn).length, 2);

// deck runs dry: falls back to the GM's deck
const dry = owned.map((c) => ({ ...c, drawn: true }));
assert.equal(drawAlpha(dry, cat, [], { random: zero }).card.source, "gm");

// flux: replaces only that card, always from the GM's deck
const flux = fluxAlpha(f.cards, 1, f.owned, cat, zero);
assert.equal(flux[0].name, "Kept");
assert.equal(flux[1].source, "gm");
assert.equal(flux[2].name, f.cards[2].name);

// extended rest: everything not still readied goes back
assert.equal(rebuildDeck(f.owned, []).filter((c) => c.drawn).length, 0);
assert.match(deckBlocker([ownedAlpha({ name: "X" }, true), ownedAlpha({ name: "X" }, true)], "X", 67), /p\.67/);
// refresh: level 4 = 2 slots, both redrawn; rebuild returns discarded cards first
const char = { lvl: 4, alpha_mutations: f.cards.slice(0, 2), alpha_cards: dry };
let r = refreshAlpha(char, cat);
assert.equal(r.alpha_mutations.length, 2);
assert.ok(r.alpha_mutations.every((c) => c.source === "gm" && !c.keep)); // deck dry
r = refreshAlpha(char, cat, { rebuild: true });
assert.ok(r.alpha_mutations.every((c) => c.source === "deck"));
assert.equal(r.alpha_cards.filter((c) => c.drawn).length, 2);
console.log("alpha ok");
