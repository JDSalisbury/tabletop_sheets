import { test } from "node:test";
import assert from "node:assert/strict";
import { deckReady, deckBlocker } from "./deck.js";

// p.66, p.68: 7 cards is a minimum, two copies of a card at most
test("a deck of more than 7 is ready and takes more cards", () => {
  const deck = (n) =>
    Array.from({ length: n }, (_, i) => ({ name: `c${i}`, in_deck: true }));
  assert.equal(deckReady(deck(6)), false);
  assert.equal(deckReady(deck(8)), true);
  assert.equal(deckBlocker(deck(8), "new", 68), "");
  const twice = [...deck(6), { name: "c0", in_deck: true }];
  assert.match(deckBlocker(twice, "c0", 68), /No more than 2/);
});
