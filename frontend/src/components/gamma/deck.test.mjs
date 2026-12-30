import { test } from "node:test";
import assert from "node:assert/strict";
import {
  deckReady,
  deckBlocker,
  boosterCards,
  boosterChoices,
} from "./deck.js";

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

// p.66: the GM's deck is the core starter plus the chosen boosters
test("boosters are offered once, and core starter cards never", () => {
  const catalog = [
    { id: 1, set: "Core starter" },
    { id: 2, set: "Booster" },
    { id: 3, set: "Promo" },
  ];
  const ids = (cards) => cards.map((c) => c.id);
  assert.deepEqual(ids(boosterChoices(catalog)), [2, 3]);
  assert.deepEqual(ids(boosterChoices(catalog, [2])), [3]);
  assert.deepEqual(ids(boosterCards(catalog, [2, 99])), [2]);
});
