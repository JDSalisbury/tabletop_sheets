// Omega Tech decks (Rulebook pp.69-70). A player's own deck must have at
// least seven cards and no more than two of the same name; this app also
// caps it at seven, so a full deck is exactly seven.
export const DECK_SIZE = 7;
export const MAX_COPIES = 2;

export const uid = (random = Math.random) =>
  `${Date.now().toString(36)}${Math.floor(random() * 1e9).toString(36)}`;

export const deckOf = (owned = []) => owned.filter((c) => c.in_deck);
export const collectionOf = (owned = []) => owned.filter((c) => !c.in_deck);
export const deckReady = (owned = []) => deckOf(owned).length === DECK_SIZE;

// Why a card can't go into the deck right now ("" if it can).
export function deckBlocker(owned, name, page = 69) {
  const deck = deckOf(owned);
  if (deck.length >= DECK_SIZE) return `Your deck is full (${DECK_SIZE} cards)`;
  if (deck.filter((c) => c.name === name).length >= MAX_COPIES)
    return `No more than ${MAX_COPIES} copies of ${name} (p.${page})`;
  return "";
}

// A catalog card as one the player owns.
export const ownedFrom = (card, inDeck = false, random = Math.random) => ({
  uid: uid(random),
  card_id: card.id,
  name: card.name,
  origin: card.origin,
  slot: card.slot,
  salvage_level: card.salvage_level,
  in_deck: inDeck,
  drawn: false,
});

// A card placed into the readied area (any number can be readied, p.70).
export const readiedFrom = (card, source, ownedUid = null) => ({
  name: card.name,
  text: "",
  used: false,
  salvaged: false,
  card_id: card.card_id || card.id || null,
  origin: card.origin || "",
  slot: card.slot || "",
  salvage_level: card.salvage_level == null ? null : card.salvage_level,
  source, // "gm" | "deck" | "collection"
  owned_uid: ownedUid,
});

// Omega check when you find a cache (p.70): 10+ lets you draw from your
// own deck (if you have one) or the GM's; otherwise the GM's deck.
export function omegaCheck(random = Math.random) {
  const roll = Math.floor(random() * 20) + 1;
  return { roll, ownDeckAllowed: roll >= 10 };
}

export const drawFromGM = (catalog, random = Math.random) =>
  catalog.length ? catalog[Math.floor(random() * catalog.length)] : null;

// Blind draw: a random deck card that hasn't been drawn since the last rebuild.
export function blindDraw(owned, random = Math.random) {
  const pool = deckOf(owned).filter((c) => !c.drawn);
  return pool.length ? pool[Math.floor(random() * pool.length)] : null;
}

// Rebuilding at an extended rest or session end (p.70): discarded cards
// return to the deck; cards still readied stay out.
export function rebuildDeck(owned, readied = []) {
  const out = new Set(readied.map((r) => r.owned_uid).filter(Boolean));
  return owned.map((c) => ({ ...c, drawn: out.has(c.uid) }));
}

// Salvage (p.70): your level (plus origin bonuses, e.g. Prehistoric +2)
// must reach the card's salvage level; cards without one can't be salvaged.
export function canSalvage(level, card, bonus = 0) {
  if (card.salvage_level == null) return false;
  return Number(level) + bonus >= Number(card.salvage_level);
}
