"""Gamma World Omega Tech (pp.68-69) and Alpha Mutation (pp.66-67) decks, ported
from the frozen JS (omega.js, alpha.js). Pure Python, no Django.

Same conventions as character.py: a `dice: Dice` where the JS takes `random`,
today's behavior kept (including where it differs from the book, see RF-133), and
a key the JS would leave undefined is left out.
"""
import math
import time

from kernel.domain.dice import Dice

from .character import _MISSING, _add, _get, _num, _str, _truthy, discard_alpha

DECK_SIZE = 7  # p.66, 68: the minimum; there is no maximum
MAX_COPIES = 2  # p.66, 68
ALPHA_PAGE = 66

_BASE36 = "0123456789abcdefghijklmnopqrstuvwxyz"


def _base36(n):
    out = ""
    while n:
        n, r = divmod(n, 36)
        out = _BASE36[r] + out
    return out or "0"


def _or(*values):
    """a || b || ...: the last value if none is truthy."""
    return next((v for v in values if _truthy(v)), values[-1])


def _defined(d):
    """The object without its undefined keys."""
    return {k: v for k, v in d.items() if v is not _MISSING}


# ---- shared deck helpers (p.66, 68) ----


def uid(*, dice: Dice):
    """An owned card's id: the time in ms and a random number, both base 36."""
    return _base36(int(time.time() * 1000)) + _base36(math.floor(dice.random() * 1e9))


def deck_of(owned=()):
    return [c for c in owned if _truthy(_get(c, "in_deck"))]


def collection_of(owned=()):
    return [c for c in owned if not _truthy(_get(c, "in_deck"))]


def deck_ready(owned=()):
    """At least seven cards (p.66, 68)."""
    return len(deck_of(owned)) >= DECK_SIZE


def deck_blocker(owned, name, page=68):
    """Why a card can't go into the deck right now, "" if it can (p.66, 68)."""
    deck = deck_of(owned)
    if sum(_get(c, "name") == name for c in deck) >= MAX_COPIES:
        return f"No more than {MAX_COPIES} copies of {_str(name)} (p.{_str(page)})"
    return ""


def rebuild_deck(owned, readied=()):
    """Extended rest or session end: discarded cards return to the deck, readied
    ones stay out (p.67, 69). The shuffle forgets which cards were on the bottom."""
    out = {u for u in (_get(r, "owned_uid") for r in readied) if _truthy(u)}
    return [{**{k: v for k, v in c.items() if k != "bottom"}, "drawn": _get(c, "uid") in out}
            for c in owned]


# ---- Omega Tech (pp.68-69) ----


def owned_from(card, in_deck=False, *, dice: Dice):
    """A catalog card as one the player owns (p.68)."""
    return _defined({
        "uid": uid(dice=dice),
        "card_id": _get(card, "id"),
        "name": _get(card, "name"),
        "origin": _get(card, "origin"),
        "slot": _get(card, "slot"),
        "salvage_level": _get(card, "salvage_level"),
        "in_deck": in_deck,
        "drawn": False,
    })


def readied_from(card, source, owned_uid=None):
    """A card in the readied area; any number can be readied (p.69). `source` is
    "gm", "deck" or "collection"."""
    level = _get(card, "salvage_level")
    return _defined({
        "name": _get(card, "name"),
        "text": "",
        "used": False,
        "salvaged": False,
        "card_id": _or(_get(card, "card_id"), _get(card, "id"), None),
        "origin": _or(_get(card, "origin"), ""),
        "slot": _or(_get(card, "slot"), ""),
        "salvage_level": None if level is _MISSING else level,
        "source": source,
        "owned_uid": owned_uid,
    })


def omega_check(*, dice: Dice):
    """d20 on finding a cache: 10+ may draw from your own deck (p.69)."""
    roll = dice.die(20)
    return {"roll": roll, "ownDeckAllowed": roll >= 10}


def _gm_held(readied):
    """Names of the GM deck's readied cards. A player-deck card of the same name is
    another card: the decks are kept apart (p.15). A discharged Omega item was
    discarded (p.69, step 4), so it isn't readied, though the sheet still lists it."""
    return {_get(r, "name") for r in readied
            if isinstance(r, dict) and r.get("source") == "gm"
            and r.get("discharged") is not True}


def draw_from_gm(catalog, readied_now=(), *, gm_discards=None, dice: Dice):
    """A card from the GM's deck (p.68-69). Readied GM cards are skipped, and cards in
    gm_discards["omega"] stay out until the rebuild (p.69). A GM deck that runs out mid-session is reshuffled
    and "omega" comes back empty (p.15).

    Returns the card or None; given gm_discards, {"card", "gm_discards"}."""
    out = (gm_discards or {}).get("omega") or []
    names = _gm_held(readied_now)
    # user ruling 2026-12-29 (Q18): refuse when every GM card is readied (book silent)
    unreadied = [c for c in catalog if _get(c, "name") not in names]
    pool = [c for c in unreadied if _get(c, "id") not in out]
    if not pool and out:
        gm_discards = rebuild_gm_omega(gm_discards)
        pool = unreadied
    card = dice.pick(pool) if len(pool) else None
    return card if gm_discards is None else _with_discards({"card": card}, gm_discards)


def rebuild_gm_omega(gm_discards):
    """Extended rest or session end (p.69, step 5), or the GM's deck running out
    (p.15): the GM's discarded Omega cards return to that deck."""
    return {**(gm_discards or {}), "omega": []}


def blind_draw(owned, *, dice: Dice):
    """A random deck card not drawn since the last rebuild (p.69). A deck of
    fewer than 7 cards is not a deck (p.68). The caller makes the Omega check
    first (omega_check)."""
    if not deck_ready(owned):
        return None
    pool = [c for c in deck_of(owned) if not _truthy(_get(c, "drawn"))]
    return dice.pick(pool) if pool else None


def can_salvage(level, card, bonus=0):
    """Your level plus any origin bonus must reach the card's salvage level; a
    card without one can't be salvaged (p.69)."""
    needed = _get(card, "salvage_level")
    if needed is None or needed is _MISSING:
        return False
    return _num(_add(_num(level), bonus)) >= _num(needed)


# ---- Alpha Mutations (pp.66-67) ----


def gm_deck(catalog=(), boosters=()):
    """The core starter set's cards, plus the booster cards (ids) the GM added
    (p.66)."""
    return [c for c in catalog
            if _get(c, "set") == "Core starter" or _get(c, "id") in (boosters or ())]


def owned_alpha(card, in_deck=False, *, dice: Dice):
    """A catalog card as one the player owns (p.66)."""
    return _defined({
        "uid": uid(dice=dice),
        "card_id": _get(card, "id"),
        "name": _get(card, "name"),
        "energy": _or(_get(card, "energy"), ""),
        "keywords": _or(_get(card, "keywords"), ""),
        "in_deck": in_deck,
        "drawn": False,
    })


def blank_alpha():
    """An empty readied slot (p.67)."""
    return {"name": "", "text": "", "used": False, "keep": False, "overcharged": False}


def _readied(card, source, owned_uid=_MISSING):
    return _defined({
        **blank_alpha(),
        "name": _get(card, "name"),
        "energy": _or(_get(card, "energy"), ""),
        "keywords": _or(_get(card, "keywords"), ""),
        "card_id": _or(_get(card, "card_id"), _get(card, "id"), None),
        "source": source,  # "deck" or "gm"
        "owned_uid": None if owned_uid is _MISSING else owned_uid,
    })


def discard_gm_alpha(gm_discards, cards):
    """gm_discards with the GM-sourced cards among `cards` added to "alpha": they
    stay out of the GM's deck until the rebuild (p.67, steps 4-6)."""
    ids = [_get(c, "card_id") for c in cards if isinstance(c, dict) and c.get("source") == "gm"]
    old = (gm_discards or {}).get("alpha") or []
    return {**(gm_discards or {}), "alpha": list(dict.fromkeys([*old, *filter(_truthy, ids)]))}


def _with_discards(result, gm_discards):
    """gm_discards rides along only for a caller that passed it in."""
    return result if gm_discards is None else {**result, "gm_discards": gm_discards}


def _depth(card):
    """How far down a card was put: 0 if it never was (p.38)."""
    depth = card.get("bottom")
    return depth if type(depth) is int and depth > 0 else 0


def _top(pool):
    """The cards a draw can turn up: those never put on the bottom, else the one
    put there first (p.38)."""
    return [c for c in pool if not _depth(c)] or [min(pool, key=_depth)]


def draw_alpha(owned, catalog, readied_now=(), gm_only=False, *, boosters=(), gm_discards=None,
               two=False, dice: Dice):
    """One card: from your own deck when it has 7 cards or more and has cards left, else from
    the GM's deck (p.66-67). GM draws skip discarded cards and GM cards already
    readied; when the discards leave nothing, the GM's deck is reshuffled and
    gm_discards["alpha"] comes back empty (p.15). Returns the card and the owned
    list with it marked drawn.

    two=True is a Doppelganger's draw (p.38): {"cards", "owned"}, two candidates
    from the same deck for keep_alpha, neither marked drawn yet. Fewer when that
    deck can't give two (book silent): the last card of yours, or none."""
    pool = [c for c in deck_of(owned) if not _truthy(_get(c, "drawn"))]
    if not gm_only and deck_ready(owned) and pool:
        card = dice.pick(_top(pool))
        if two:
            rest = [c for c in pool if c is not card]
            picks = [card, dice.pick(_top(rest))] if rest else [card]
            return _with_discards({
                "cards": [_readied(c, "deck", _get(c, "uid")) for c in picks],
                "owned": owned,
            }, gm_discards)
        drawn = _get(card, "uid")
        return _with_discards({
            "card": _readied(card, "deck", drawn),
            "owned": [{**o, "drawn": True} if _get(o, "uid") == drawn else o for o in owned],
        }, gm_discards)
    names = _gm_held(readied_now)
    out = (gm_discards or {}).get("alpha") or []
    # user ruling 2026-12-29 (Q18): refuse when every GM card is readied (book silent)
    unreadied = [g for g in gm_deck(catalog, boosters) if _get(g, "name") not in names]
    choices = [g for g in unreadied if _get(g, "id") not in out]
    if not choices and out:
        # the GM's deck ran out mid-session: reshuffle it and play on (p.15)
        gm_discards = {**gm_discards, "alpha": []}
        choices = unreadied
    card = dice.pick(choices) if choices else None
    if not two:
        return _with_discards(
            {"card": _readied(card, "gm") if choices else None, "owned": owned}, gm_discards)
    picks = [card] if choices else []
    if picks:
        rest = [g for g in choices if g is not card]
        if not rest and out:
            # no second card left: reshuffle the GM's deck for it (p.15)
            rest = [g for g in unreadied if g is not card]
            if rest:
                gm_discards = {**gm_discards, "alpha": []}
        if rest:
            picks.append(dice.pick(rest))
    return _with_discards(
        {"cards": [_readied(g, "gm") for g in picks], "owned": owned}, gm_discards)


def keep_alpha(owned, kept, other=None):
    """A Doppelganger's choice between draw_alpha's two candidates (p.38). `kept`
    becomes readied; `other`, if there was one, goes to the bottom of your deck.
    A GM card needs no record: the other just goes back.

    Returns {"card", "owned"}."""
    drawn = kept.get("owned_uid") if kept.get("source") == "deck" else None
    under = other.get("owned_uid") if other and other.get("source") == "deck" else None
    depth = 1 + max((_depth(c) for c in owned), default=0)
    out = []
    for c in owned:
        if drawn and c.get("uid") == drawn:
            c = {**{k: v for k, v in c.items() if k != "bottom"}, "drawn": True}
        elif under and c.get("uid") == under:
            c = {**c, "bottom": depth}
        out.append(c)
    return {"card": kept, "owned": out}


def fill_alpha(cards, owned, catalog, *, gm_only=False, boosters=(), gm_discards=None,
               dice: Dice):
    """Draw into every empty readied slot (p.67, step 1)."""
    out = [dict(c) if isinstance(c, dict) else {} for c in cards]
    for i in range(len(out)):
        # a slot emptied by a discard waits for the next refresh (p.67)
        if _truthy(_get(out[i], "name")) or _truthy(_get(out[i], "discarded")):
            continue
        drew = draw_alpha(owned, catalog, out, gm_only, boosters=boosters,
                          gm_discards=gm_discards, dice=dice)
        gm_discards = drew.get("gm_discards")  # emptied by a reshuffle (p.15)
        if not drew["card"]:
            continue
        out[i] = drew["card"]
        owned = drew["owned"]
    return _with_discards({"cards": out, "owned": owned}, gm_discards)


def flux_alpha(cards, index, owned, catalog, *, boosters=(), gm_discards=None, dice: Dice):
    """Alpha flux: swap one readied card for a draw from the GM's deck (p.67,
    step 5). A discarded card stays out until the decks are rebuilt.

    Returns the readied list; given gm_discards, {"cards", "gm_discards"}."""
    rest = [c for i, c in enumerate(cards) if i != index]
    old = [cards[index]] if 0 <= index < len(cards) else []
    spent = None if gm_discards is None else discard_gm_alpha(gm_discards, old)
    drew = draw_alpha(owned, catalog, rest, gm_only=True, boosters=boosters,
                      gm_discards=spent, dice=dice)
    out = [dict(c) if isinstance(c, dict) else {} for c in cards]
    if drew["card"] and index >= 0:  # past the end, JS grows the list with holes
        out += [None] * (index + 1 - len(out))
        out[index] = drew["card"]
        spent = drew.get("gm_discards")  # emptied by a reshuffle (p.15)
    else:
        spent = gm_discards  # nothing was swapped, so nothing was discarded
    return out if gm_discards is None else {"cards": out, "gm_discards": spent}


def refresh_alpha(char, catalog, rebuild=False, *, gm_only=False, fill=True, dice: Dice):
    """End of an encounter or a rest: discard the readied cards (bar an Uber Keep
    card, p.33) and draw again (p.67, step 4). An extended rest or new session
    first returns discarded cards to your deck (step 6).

    At the end of an encounter you may take the new cards from the GM's deck
    instead of yours (step 4): `gm_only`. After a rest they are drawn as in
    step 1, from your own deck.

    fill=False only discards: a Doppelganger picks each new card (p.38).

    Reads char's gm_alpha_boosters and gm_discards; the latter comes back only
    if char has it."""
    kept = discard_alpha(char)
    discards = _get(char, "gm_discards")
    discards = None if discards is _MISSING else discards or {}
    owned = _or(_get(char, "alpha_cards"), [])
    if rebuild:
        owned = rebuild_deck(owned, [c for c in kept if _truthy(_get(c, "name"))])
        if discards is not None:
            discards = {**discards, "alpha": []}  # p.67, step 6
    elif discards is not None:
        gone = list(_or(_get(char, "alpha_mutations"), []))
        if _truthy(_get(kept[0], "name")):  # the Keep card is not discarded (p.33)
            gone.remove(next(c for c in gone
                             if _truthy(_get(c, "keep")) and _truthy(_get(c, "name"))))
        discards = discard_gm_alpha(discards, gone)
    boosters = _get(char, "gm_alpha_boosters")
    if fill:
        filled = fill_alpha(
            kept, owned, catalog, gm_only=_truthy(gm_only) and not _truthy(rebuild),
            boosters=() if boosters is _MISSING else boosters, gm_discards=discards, dice=dice
        )
    else:
        filled = _with_discards({"cards": kept, "owned": owned}, discards)
    return _with_discards(
        {"alpha_mutations": filled["cards"], "alpha_cards": filled["owned"]},
        filled.get("gm_discards"))
