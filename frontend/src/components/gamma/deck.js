// The player's own deck and collection as the sheet edits them (moving cards
// is a plain save). Draws, checks and rebuilds are server commands, and the
// server refuses a deck that breaks these limits when it draws (pp.66, 68):
// at least 7 cards, no maximum, two copies of a card at most.
export const DECK_SIZE = 7;
const MAX_COPIES = 2;

export const deckOf = (owned = []) => owned.filter((c) => c.in_deck);
export const collectionOf = (owned = []) => owned.filter((c) => !c.in_deck);
export const deckReady = (owned = []) => deckOf(owned).length >= DECK_SIZE;

// Why a card can't go into the deck right now ("" if it can).
export function deckBlocker(owned, name, page) {
  const deck = deckOf(owned);
  if (deck.filter((c) => c.name === name).length >= MAX_COPIES)
    return `No more than ${MAX_COPIES} copies of ${name} (p.${page})`;
  return "";
}

// The GM's deck is the core starter cards plus the boosters picked here (p.66):
// the ones in it, and the ones that can still be added.
export const boosterCards = (catalog, ids = []) =>
  catalog.filter((c) => ids.includes(c.id));
export const boosterChoices = (catalog, ids = []) =>
  catalog.filter((c) => c.set !== "Core starter" && !ids.includes(c.id));

const owned = (card, inDeck, facts) => ({
  uid: `${Date.now().toString(36)}${Math.floor(Math.random() * 1e9).toString(
    36
  )}`,
  card_id: card.id,
  name: card.name,
  ...facts,
  in_deck: inDeck,
  drawn: false,
});

// A catalog card as one the player owns.
export const ownedOmega = (card, inDeck) =>
  owned(card, inDeck, {
    origin: card.origin,
    slot: card.slot,
    salvage_level: card.salvage_level,
  });
export const ownedAlpha = (card, inDeck) =>
  owned(card, inDeck, {
    energy: card.energy || "",
    keywords: card.keywords || "",
  });
