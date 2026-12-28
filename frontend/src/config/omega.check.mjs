// Run: node src/config/omega.check.mjs
import assert from "node:assert/strict";
import { DECK_SIZE, deckOf, collectionOf, deckReady, deckBlocker, ownedFrom, readiedFrom, omegaCheck, drawFromGM, blindDraw, rebuildDeck, canSalvage } from "./omega.js";

const card = (id, name, salvage_level = null) => ({ id, name, origin: "Xi", slot: "Head", salvage_level });
const seq = (...v) => { let i = 0; return () => v[i++ % v.length]; };

let owned = [];
for (let i = 0; i < 6; i++) owned.push(ownedFrom(card(i, `Card ${i}`), true));
owned.push(ownedFrom(card(9, "Spare"), false));
assert.equal(deckOf(owned).length, 6);
assert.equal(collectionOf(owned).length, 1);
assert.equal(deckReady(owned), false);
assert.equal(deckBlocker(owned, "Card 0"), "");
owned.push(ownedFrom(card(0, "Card 0"), true));
assert.equal(deckReady(owned), true); // exactly 7
assert.match(deckBlocker(owned, "Anything"), /full/);
// two-copy limit (p.69)
const two = [ownedFrom(card(1, "Tangler"), true), ownedFrom(card(1, "Tangler"), true)];
assert.match(deckBlocker(two, "Tangler"), /No more than 2/);

// Omega check: 10+ may draw from own deck
assert.deepEqual(omegaCheck(() => 0.45), { roll: 10, ownDeckAllowed: true });
assert.deepEqual(omegaCheck(() => 0.4), { roll: 9, ownDeckAllowed: false });
assert.equal(drawFromGM([card(1, "A"), card(2, "B")], () => 0.6).name, "B");
assert.equal(drawFromGM([]), null);

// blind draw skips drawn cards; rebuild returns them unless still readied
const d = blindDraw(owned, () => 0);
assert.ok(d.in_deck && !d.drawn);
const after = owned.map((c) => (c.uid === d.uid ? { ...c, drawn: true } : c));
assert.notEqual(blindDraw(after, () => 0).uid, d.uid);
const all = after.map((c) => ({ ...c, drawn: c.in_deck }));
assert.equal(blindDraw(all), null);
const readied = [readiedFrom(d, "deck", d.uid)];
const rebuilt = rebuildDeck(all, readied);
assert.equal(rebuilt.filter((c) => c.drawn).length, 1);
assert.equal(rebuilt.find((c) => c.drawn).uid, d.uid);

// readied copy keeps catalog facts and its link back to the owned card
assert.deepEqual(readiedFrom(card(5, "Tangler", 4), "gm"), { name: "Tangler", text: "", used: false, salvaged: false, card_id: 5, origin: "Xi", slot: "Head", salvage_level: 4, source: "gm", owned_uid: null });

// salvage level (p.70), with an origin bonus
assert.equal(canSalvage(3, { salvage_level: 4 }), false);
assert.equal(canSalvage(3, { salvage_level: 4 }, 2), true);
assert.equal(canSalvage(10, { salvage_level: null }), false);
assert.equal(DECK_SIZE, 7);
console.log("omega ok");
