// Alpha Mutation decks (Rulebook pp.67-68). Your own deck follows the same
// rules as Omega Tech (7 cards, no more than 2 of a name), so the deck
// helpers are shared with omega.js.
import { deckOf, deckReady, uid, rebuildDeck } from "./omega.js";
import { discardAlpha } from "./config.js";

export const ALPHA_PAGE = 67;

// The GM's deck is the Alpha cards from the core starter set (p.67).
export const gmDeck = (catalog = []) =>
  catalog.filter((c) => c.set === "Core starter");

export const ownedAlpha = (card, inDeck = false, random = Math.random) => ({
  uid: uid(random),
  card_id: card.id,
  name: card.name,
  energy: card.energy || "",
  keywords: card.keywords || "",
  in_deck: inDeck,
  drawn: false,
});

export const blankAlpha = () => ({
  name: "",
  text: "",
  used: false,
  keep: false,
  overcharged: false,
});

const readied = (card, source, ownedUid = null) => ({
  ...blankAlpha(),
  name: card.name,
  energy: card.energy || "",
  keywords: card.keywords || "",
  card_id: card.card_id || card.id || null,
  source, // "deck" | "gm"
  owned_uid: ownedUid,
});

const pickOne = (list, random) =>
  list.length ? list[Math.floor(random() * list.length)] : null;

// Draw one card: from your own deck when it's a full deck with cards left
// (p.68), otherwise from the GM's deck. GM draws skip cards already readied.
// Returns { card, owned } with the drawn deck card marked.
export function drawAlpha(owned, catalog, readiedNow = [], opts = {}) {
  const random = opts.random || Math.random;
  const pool = deckOf(owned).filter((c) => !c.drawn);
  if (!opts.gmOnly && deckReady(owned) && pool.length) {
    const c = pickOne(pool, random);
    return {
      card: readied(c, "deck", c.uid),
      owned: owned.map((o) => (o.uid === c.uid ? { ...o, drawn: true } : o)),
    };
  }
  const names = new Set(readiedNow.map((r) => r.name));
  const gm = gmDeck(catalog);
  const c = pickOne(
    gm.filter((g) => !names.has(g.name)).length
      ? gm.filter((g) => !names.has(g.name))
      : gm,
    random
  );
  return { card: c ? readied(c, "gm") : null, owned };
}

// Fill every empty readied slot with a draw.
export function fillAlpha(cards, owned, catalog, random = Math.random) {
  let next = owned;
  const out = cards.map((c) => ({ ...c }));
  out.forEach((c, i) => {
    if (c.name) return;
    const drew = drawAlpha(next, catalog, out, { random });
    if (!drew.card) return;
    out[i] = drew.card;
    next = drew.owned;
  });
  return { cards: out, owned: next };
}

// Alpha flux (p.68): discard one readied card and draw its replacement from
// the GM's deck. A discarded deck card stays out until the deck is rebuilt.
export function fluxAlpha(cards, index, owned, catalog, random = Math.random) {
  const rest = cards.filter((_, i) => i !== index);
  const drew = drawAlpha(owned, catalog, rest, { gmOnly: true, random });
  const out = cards.map((c) => ({ ...c }));
  if (drew.card) out[index] = drew.card;
  return out;
}

// End of an encounter or a rest (p.68): discard the readied cards (an Uber
// "keep" card stays) and draw replacements. An extended rest or a new session
// first returns every discarded card to your deck (step 6).
export function refreshAlpha(char, catalog, { rebuild = false } = {}) {
  const kept = discardAlpha(char);
  let owned = char.alpha_cards || [];
  if (rebuild)
    owned = rebuildDeck(
      owned,
      kept.filter((c) => c.name)
    );
  const next = fillAlpha(kept, owned, catalog);
  return { alpha_mutations: next.cards, alpha_cards: next.owned };
}
