"""Gamma World command handlers, creation rolls and the sheet's derived numbers.
Nothing here saves a row; a command handler returns (result, patch, log entry)
to `kernel.commands.run`. Pages are the printed ones."""
import math
import re
from collections import Counter

from django.forms.models import model_to_dict
from rest_framework.exceptions import ValidationError

from games.gamma_world import models
from games.gamma_world.domain import character as rules
from games.gamma_world.domain import decks, encounter, powers, roleplay
from kernel.models import PlayLog

ABILITIES = ("strength", "constitution", "dexterity", "intelligence", "wisdom", "charisma")
# 3d6 at the least; 20 when both origins share the ability (p.59)
MIN_ABILITY, MAX_ABILITY = 3, 20
MAX_LEVEL = rules.ADVANCEMENT[-1]["level"]  # p.32
MAX_SKILL_BONUS = 12  # +4 three times on one skill (p.60)


# ---------------------------------------------------------------- the sheet
# Every number on it is writable by plain PATCH, so bound it before the domain.

def _clamp(value, low, high):
    return max(low, min(value if type(value) is int else low, high))


def _sheet(c):
    """The sheet as the domain may read it: level and abilities inside the book's
    limits."""
    sheet = model_to_dict(c)
    sheet["lvl"] = _clamp(c.lvl, 1, MAX_LEVEL)
    for a in ABILITIES:
        # unset (0 or missing) is NaN to the domain, so all that uses it is None
        sheet[a] = _clamp(sheet[a], MIN_ABILITY, MAX_ABILITY) if sheet[a] else math.nan
    return sheet


# the fields whose text a PowerCard shows, and the trait text fields
_POWER_FIELDS = ("novice_1", "novice_2", "utility_1", "utility_2", "expert_1", "expert_2",
                 "critical1", "critical2")
_TRAIT_FIELDS = ("defense1", "defense2", "defense_ability1", "defense_ability2")
_MAX_CARDS = 50  # readied card texts described per list; a level gives a handful


def _trait_tag(text):
    """Does the app apply this trait by itself, and does it wait on a situation?"""
    traits = encounter.traits({"defense1": text})
    found = traits["rules"]
    situation = next((encounter.SITUATIONS[c["when"]] for c in found["conditional"]
                      if c["when"] in encounter.SITUATIONS), "")
    applied = bool(
        any(found[k] for k in ("conditional", "noCA", "immune"))
        or set(found) - {"situations", "noCA", "immune", "notes", "conditional"}
        or any(traits[k] for k in ("resist", "vulnerable", "saves", "initiative", "speed"))
        or re.match(r"(AC|Fort|Ref|Will)\b", text, re.IGNORECASE))
    return {"applied": applied, "situation": situation}


def _described(sheet, text):
    """A power's text with the hero's numbers in it, or None where there is none."""
    return powers.describe_power(sheet, text) if isinstance(text, str) and text else None


def _encounter_numbers(c, sheet):
    """Defenses, speed, traits, power text and carrying (pp.31, 72, 77)."""
    text = {f: _described(sheet, sheet[f]) for f in _POWER_FIELDS}
    for field in _CARD_LISTS.values():  # by position, as the commands' `index`
        text[field] = [_described(sheet, card.get("text"))
                       for card in _cards(getattr(c, field))[:_MAX_CARDS]]
    return {
        "defenses": encounter.defenses(sheet),
        "defense_breakdown": encounter.defense_breakdown(sheet),
        "initiative": encounter.initiative_mod(sheet),
        "speed": encounter.speed_of(sheet),
        "armor": encounter.armor_of(sheet),
        "traits": encounter.traits(sheet),
        "trait_tags": {f: _trait_tag(sheet[f]) for f in _TRAIT_FIELDS if sheet[f]},
        "power_text": text,
        "basic_attacks": powers.basic_attacks(sheet),
        "carrying": encounter.carrying(sheet),
    }


def draft_preview(draft):
    """Defenses and initiative for a level 1 sheet not yet saved; the serializer
    has bounded every number."""
    sheet = {**draft, "lvl": 1,
             "gear": [{**g, "equipped": True} for g in draft["gear"]]}
    return {"defenses": encounter.defenses(sheet),
            "initiative": encounter.initiative_mod(sheet)}


def derived(c):
    """What the domain says about a sheet; never stored."""
    sheet = _fighter(c)
    mods = {a: rules.ability_mod(sheet[a]) for a in ABILITIES}
    for n in (1, 2, 3):
        sheet[f"skill{n}_mod"] = _clamp(sheet[f"skill{n}_mod"], 0, MAX_SKILL_BONUS)
    return {
        "ability_mods": {a: m if m is None else int(m) for a, m in mods.items()},
        "max_hp": rules.max_hp(sheet),
        "bloodied": rules.bloodied(sheet),
        "skills": rules.skill_totals(sheet),
        "powers": rules.unlocked_powers(sheet),
        # so the page can show a waiting pick, also after a reload (p.38)
        "alpha_offer": _open_offer(c, _slots(c)) if _doppelganger(c) else None,
        **_encounter_numbers(c, sheet),
    }


def encounter_derived(c, conditions, situations, running, second_wind_active,
                      second_wind_used, heal_penalty):
    """The sheet's numbers under the page's encounter state; saves nothing. The
    page only says what holds, the amounts come from the sheet."""
    sheet = _fighter(c)
    conditions = _conditions(sheet, conditions)  # dying is unconscious (p.23)
    bloodied = rules.bloodied(sheet)
    penalty = encounter.trait_rules(sheet).get("healPenalty", 0) if heal_penalty else 0
    return {
        "conditions": sorted(set(conditions)),
        "defenses": encounter.defenses(
            sheet, second_wind=second_wind_active, conditions=conditions,
            situations=situations, heal_penalty=penalty),
        "speed": encounter.speed_of(sheet, conditions, situations),
        "second_wind": {  # once per encounter; an ally can trigger it (p.22)
            "available": bloodied is not None and not second_wind_used
            and not _is_dead(c, bloodied),
            "heal": bloodied,
        },
        "effects": _effects(sheet, conditions, situations, running),
        "conditional": encounter.active_conditional(
            sheet, conditions=conditions, situations=situations),
    }


def _is_dead(character, bloodied):
    """Three failed death saves, or HP down to minus the bloodied value (p.23)."""
    return character.death_fails >= 3 or (
        bloodied is not None and character.hp is not None and character.hp <= -bloodied)


# ---------------------------------------------------------------- level up

def _refuse(message):
    raise ValidationError({"detail": message})


def level_up(character, dice, rested, pick=None, choice=None, uber=None):
    """Go up one level (p.32). `rested` is the player's word that the hero took
    the extended rest this needs (p.23); the server does not track rests."""
    lvl, con = character.lvl, character.constitution
    if lvl is None or not 1 <= lvl <= MAX_LEVEL:
        _refuse(f"Level must be 1 to {MAX_LEVEL} (p.32).")
    if lvl == MAX_LEVEL:
        _refuse(f"Level {MAX_LEVEL} is the highest (p.32).")
    row = rules.advancement_for(lvl + 1)
    if (character.xp or 0) < row["xp"]:
        _refuse(f"Level {row['level']} needs {row['xp']} XP (p.32).")
    if con is None or not MIN_ABILITY <= con <= MAX_ABILITY:
        _refuse(f"Constitution must be {MIN_ABILITY} to {MAX_ABILITY} (p.59).")
    if _is_dead(character, rules.bloodied(model_to_dict(character))):
        _refuse("This hero is dead.")
    if not rested:
        _refuse("Take an extended rest before levelling up (p.23).")

    sheet = model_to_dict(character)
    due = rules.level_up_pick(sheet)
    if due and sheet[due["fields"][0]]:
        due = None  # chosen at the earlier level; the other one just arrives
    chosen = None
    if due:
        if pick != due["name"] or choice not in due["options"]:
            _refuse(f"Choose your {due['name'].lower()}: {' or '.join(due['options'])} (p.32).")
        chosen = sheet[choice]
        if not chosen:
            _refuse("That option is blank on your sheet.")
    elif pick or choice:
        _refuse("There is no power to choose at this level (p.32).")
    if (row["level"] == MAX_LEVEL) != bool(uber):
        _refuse(f"Choose an Uber feature at level {MAX_LEVEL}, and only then (p.33).")

    patch = rules.level_up_patch(sheet, chosen, uber)
    patch["death_fails"] = 0  # any rest clears failed death saves (p.23)
    text = f"Level up to {patch['lvl']}: {row['benefit']}. HP {patch['hp']}."
    if due:
        # options are (first origin's, second origin's)
        origin = (character.origin1_first, character.origin2_second)[due["options"].index(choice)]
        text += f" {due['name']} from {origin or choice}."
    if uber:
        text += " Uber feature chosen."
    result = {**patch, "benefit": row["benefit"]}
    return result, patch, {"section": "level", "text": text, "data": {"level_up": result}}


# ---------------------------------------------------------------- creation rolls

def _catalog():
    return [model_to_dict(item) for item in models.CatalogItem.objects.order_by("pk")]


def roll(kind, dice, origins=(), trade_kit=False):
    """A roll that saves nothing (p.30, 59-60, 75, 81)."""
    if kind == "abilities":
        first, second = origins
        scores = rules.ability_scores(
            first.ability.strip(), second.ability.strip(), dice=dice)
        return {
            "scores": scores,
            "overcharge": rules.over_charge(first.bonus.strip(), second.bonus.strip()),
            "hp": rules.set_start_hp(scores["CON"]),
            "ability_mods": {a: int(rules.ability_mod(v)) for a, v in scores.items()},
            # the sheet's base defenses; level and abilities are added later (p.31)
            "defenses": {k: 10 + (getattr(first, k) or 0) + (getattr(second, k) or 0)
                         for k in ("ac", "fort", "ref", "will")},
        }
    if kind == "skill":
        # the random +4, combined with both origins' skills (p.60)
        skill = dice.pick(rules.SKILLS)["name"]
        first, second = (o.skill.lower().strip() for o in origins)
        return {"skill": skill, "skills": rules.compare_three_skills(first, second, skill)}
    if kind == "name":
        return {"name": rules.random_name(dice=dice)}
    if kind == "gear":
        result = rules.starting_gear_rolls(trade_kit, dice=dice)
        return {**result, "items": rules.items_for_rolls(result["results"], _catalog())}
    junk = rules.junk_roll(dice=dice)
    items = rules.items_for_rolls([{"junk": [junk]}], _catalog())
    return {"roll": junk, "item": items[0] if items else None}


# ---------------------------------------------------------------- decks
# The card lists are JSON writable by plain PATCH, so tidy them before the domain.

def _cards(value):
    """A readied list as the domain can read it, every index where it was."""
    out = []
    for card in value if isinstance(value, list) else []:
        card = dict(card) if isinstance(card, dict) else {}
        card["name"] = card["name"][:255] if isinstance(card.get("name"), str) else ""
        for key in ("uid", "owned_uid"):
            if not isinstance(card.get(key), str):
                card.pop(key, None)
        out.append(card)
    return out


def _owned(value, page):
    """The player's cards. A deck with three of a name is refused (p.66, 68)."""
    owned = [c for c in _cards(value) if c["name"]]
    copies = Counter(c["name"] for c in decks.deck_of(owned))
    for name, n in copies.items():
        if n > decks.MAX_COPIES:
            _refuse(f"No more than {decks.MAX_COPIES} copies of {name} in a deck (p.{page}).")
    return owned


def _catalog_of(model):
    """Every card of a catalog; the domain picks out the GM's deck."""
    return [model_to_dict(card) for card in model.objects.order_by("pk")]


def _real_ids(model, ids):
    """The ids among `ids` that are cards of the catalog, each once."""
    ids = [i for i in ids if type(i) is int and 0 < i < 2**31] if isinstance(ids, list) else []
    found = set(model.objects.filter(pk__in=ids).values_list("pk", flat=True))
    return list(dict.fromkeys(i for i in ids if i in found))


def _gm_discards(character):
    """The stored discards as the domain and the serializer accept them."""
    stored = character.gm_discards if isinstance(character.gm_discards, dict) else {}
    return {"alpha": _real_ids(models.AlphaCard, stored.get("alpha")),
            "omega": _real_ids(models.OmegaCard, stored.get("omega"))}


def _boosters(character):
    return _real_ids(models.AlphaCard, character.gm_alpha_boosters)


def _real_cards(value):
    """Readied Alpha cards whose card_id may be copied into gm_discards: a
    PATCHed id that is no card is dropped."""
    cards = _cards(value)
    real = set(_real_ids(models.AlphaCard, [c.get("card_id") for c in cards]))
    for card in cards:
        if type(card.get("card_id")) is not int or card["card_id"] not in real:
            card.pop("card_id", None)
    return cards


def _level(character):
    return _clamp(character.lvl, 1, MAX_LEVEL)


def _names(cards):
    return ", ".join(c["name"] for c in cards if c.get("name"))


# ---------------------------------------------------------------- Omega Tech (pp.68-69)

def _omega_entry(text, kind, allowed=None, **data):
    """`allowed` is set while a check waits for its card: may it be your own deck?"""
    return {"section": "omega", "kind": kind, "text": text,
            "data": {**data, "omega": {"allowed": allowed}}}


def _open_check(character):
    """The last Omega check still waiting for its card: True or False for
    whether your own deck is allowed, None if there is no such check."""
    row = PlayLog.objects.filter(
        game="gamma-world", character_id=character.pk, data__has_key="omega").first()
    return row.data["omega"]["allowed"] if row else None


def omega_check(character, dice):
    """Found a cache: roll the check, then draw one card for it (p.69)."""
    if _open_check(character) is not None:
        _refuse("Draw the card for your last Omega check first (p.69).")
    result = decks.omega_check(dice=dice)
    return result, {}, _omega_entry(
        f"Omega check: {result['roll']}.", "roll", result["ownDeckAllowed"])


def _refuse_gm_draw(deck):
    """No card came: the deck is empty, or all of it is readied (user ruling Q18)."""
    _refuse("Every GM card is in play; nothing to draw." if deck
            else "The Game Master's deck is empty.")


def _ready(character, card):
    return {"omega_tech": _cards(character.omega_tech) + [card]}


def omega_draw(character, dice):
    """A card from the Game Master's deck; it becomes readied (p.69)."""
    if _open_check(character) is None:
        _refuse("Make an Omega check first (p.69).")
    deck = decks.gm_deck(_catalog_of(models.OmegaCard))
    drew = decks.draw_from_gm(
        deck, _cards(character.omega_tech), gm_discards=_gm_discards(character), dice=dice)
    if not drew["card"]:
        _refuse_gm_draw(deck)
    card = decks.readied_from(drew["card"], "gm")
    patch = {**_ready(character, card), "gm_discards": drew["gm_discards"]}
    return {"card": card}, patch, _omega_entry(f"{card['name']}: readied.", "heal")


def omega_blind_draw(character, dice):
    """A random card from your own deck, on a check of 10 or more (p.69)."""
    allowed = _open_check(character)
    if allowed is None:
        _refuse("Make an Omega check first (p.69).")
    if not allowed:
        _refuse("On 9 or lower you draw from the Game Master's deck (p.69).")
    owned = _owned(character.omega_cards, 68)
    if not decks.deck_ready(owned):
        _refuse(f"Your deck needs at least {decks.DECK_SIZE} cards (p.68).")
    drawn = decks.blind_draw(owned, dice=dice)
    if not drawn:
        _refuse("Every card in your deck has been drawn; rebuild it first (p.69).")
    card = decks.readied_from(drawn, "deck", drawn.get("uid"))
    patch = {**_ready(character, card),
             "omega_cards": [{**c, "drawn": True} if c is drawn else c for c in owned]}
    return {"card": card}, patch, _omega_entry(f"Drew {card['name']} from your deck.", "heal")


def omega_rebuild(character, dice):
    """Discarded cards return to their decks, yours and the GM's; readied ones
    stay out (p.69, step 5). A card that failed its charge check and was not
    salvaged is discarded (step 4), so it leaves the readied area here. That
    this is an extended rest or session end is the player's word."""
    readied = [c for c in _cards(character.omega_tech)
               if c.get("discharged") is not True or c.get("salvaged")]
    owned = decks.rebuild_deck(_cards(character.omega_cards), readied)
    patch = {"omega_cards": owned, "omega_tech": readied,
             "gm_discards": decks.rebuild_gm_omega(_gm_discards(character))}
    # no "omega" key: a check still waiting for its card stays open
    return patch, patch, {"section": "omega", "text": "Rebuilt your Omega Tech deck."}


def omega_charge_check(character, dice, index):
    """At the end of an encounter, a d20 for a used card: 10 or more keeps it and
    untaps it, else it is discharged and discarded; an origin's bonus or penalty
    to Omega Charge checks counts (p.69, step 4). Until the rebuild a discharged
    card stays on the sheet so it can be salvaged (p.69). The encounter's end is
    the player's word; the Uber feature's automatic success is not applied."""
    readied = _cards(character.omega_tech)
    if index >= len(readied) or not readied[index]["name"]:
        _refuse("There is no readied card there.")
    card = readied[index]
    if card.get("salvaged"):
        _refuse("A salvaged item needs no charge check (p.69).")
    if card.get("discharged") is True:
        _refuse("That item is already discharged.")
    if card.get("used") is not True:
        _refuse("Only a used card is checked (p.69).")
    bonus = encounter.trait_rules(model_to_dict(character)).get("omegaCharge", 0)
    die = dice.die(20)
    total, kept = die + bonus, die + bonus >= 10
    readied[index] = {**card, "used": False, "discharged": not kept}
    patch = {"omega_tech": readied}
    if not kept and card.get("source") == "gm":
        discards = _gm_discards(character)
        gone = _real_ids(models.OmegaCard, [*discards["omega"], card.get("card_id")])
        patch["gm_discards"] = {**discards, "omega": gone}
    result = {"card": readied[index], "roll": die, "total": total, "kept": kept}
    detail = f" (d20 {die} {bonus:+})" if bonus else ""
    return result, patch, {
        "section": "omega", "kind": "heal" if kept else "crit",
        "text": f"{card['name']}: charge check {total}{detail}, "
                f"{'it keeps its charge' if kept else 'discharged'}."}


def omega_salvage(character, dice, index, rested):
    """Make a discharged item permanent with a short rest, if your level reaches
    its salvage level (pp.69, 77). The sheet has no rest flag, so `rested` is
    the player's word; a card that failed its charge check is `discharged`."""
    readied = _cards(character.omega_tech)
    if index >= len(readied):
        _refuse("There is no readied card there.")
    card = readied[index]
    if card.get("salvaged"):
        _refuse("That item is already salvaged.")
    if card.get("discharged") is not True:
        _refuse("Only a discharged item can be salvaged (p.69).")
    if not rested:
        _refuse("Take a short rest to salvage it (p.77).")
    # the catalog's salvage level, never the sheet's copy
    pk = card.get("card_id")
    known = type(pk) is int and 0 < pk < 2**31 and models.OmegaCard.objects.filter(pk=pk).first()
    if not known or known.salvage_level is None:
        _refuse("That card can't be salvaged (p.69).")
    bonus = encounter.traits(model_to_dict(character))["rules"].get("salvageLevel", 0)
    if not decks.can_salvage(_level(character), model_to_dict(known), bonus):
        _refuse(f"Salvaging {known.name} needs level {known.salvage_level} (p.69).")
    readied[index] = {**card, "salvaged": True, "discharged": False}
    return ({"card": readied[index]}, {"omega_tech": readied},
            {"section": "omega", "kind": "heal", "text": f"{known.name}: salvaged."})


# ---------------------------------------------------------------- Alpha Mutations (pp.66-67)

def _alpha_entry(text, kind="heal"):
    return {"section": "alpha", "kind": kind, "text": text}


def _slots(character):
    """The readied slots the level gives, filled from the sheet (p.32-33)."""
    n = rules.advancement_for(_level(character))["alpha"]
    cards = _cards(character.alpha_mutations)[:n]
    return cards + [decks.blank_alpha() for _ in range(n - len(cards))]


def _slot(cards, index):
    if index >= len(cards):
        _refuse(f"You have {len(cards)} readied Alpha card slot(s) at this level (p.33).")
    return cards[index]


def _alpha_patch(cards, owned, gm_discards):
    return {"alpha_mutations": cards, "alpha_cards": owned, "gm_discards": gm_discards}


# A Doppelganger draws two and keeps one (p.38). The candidates live in the
# log entry's server-only `data` until alpha-keeps; no other draw or flux starts
# first. A refresh redraws every slot, so it just replaces the offer.

def _doppelganger(character):
    return "Doppelganger" in (character.origin1_first, character.origin2_second)


def _waiting(cards):
    """The first slot waiting for a draw (p.67), or None."""
    return next((i for i, c in enumerate(cards)
                 if not (c.get("name") or c.get("discarded"))), None)


def _open_offer(character, cards):
    """The offer still waiting for its pick; void once its slot holds a card or
    is gone."""
    row = PlayLog.objects.filter(
        game="gamma-world", character_id=character.pk, data__has_key="alpha_offer").first()
    offer = row and row.data["alpha_offer"]
    if offer and offer["slot"] < len(cards) and not cards[offer["slot"]].get("name"):
        return offer
    return None


def _no_open_offer(character, cards):
    if _doppelganger(character) and _open_offer(character, cards):
        _refuse("Keep one of the offered Alpha cards first (p.38).")


def _draw_two(character, dice, cards, slot, owned, gm_discards, *, gm_only=False,
              fill=False):
    """(offer or None, gm_discards). `fill`: alpha-keeps goes on to offer the
    next waiting slot, from the same choice of deck."""
    drew = decks.draw_alpha(
        owned, _catalog_of(models.AlphaCard), cards, gm_only, boosters=_boosters(character),
        gm_discards=gm_discards, two=True, dice=dice)
    offer = {"slot": slot, "cards": drew["cards"], "fill": fill, "gm_only": gm_only}
    return (offer if drew["cards"] else None), drew["gm_discards"]


def _offer_text(offer):
    return f"Choose: {' or '.join(c['name'] for c in offer['cards'])} (p.38)."


def _offered(cards, gm_discards, offer, prefix="", kind="heal"):
    return ({"offer": offer}, {"alpha_mutations": cards, "gm_discards": gm_discards},
            {**_alpha_entry(prefix + _offer_text(offer), kind),
             "data": {"alpha_offer": offer}})


def alpha_keep(character, dice, slot, pick):
    """Ready one of the offered cards; the other goes to the bottom of your
    deck, or back to the GM's (p.38)."""
    cards = _slots(character)
    offer = _open_offer(character, cards)
    if not offer or offer["slot"] != slot:
        _refuse("No Alpha card offer is waiting for that slot (p.38).")
    picks = offer["cards"]
    if pick >= len(picks):
        _refuse("Only one card was offered (p.38).")
    other = picks[1 - pick] if len(picks) == 2 else None
    # before the next draw, or the same card could be offered twice
    kept = decks.keep_alpha(_owned(character.alpha_cards, 66), picks[pick], other)
    cards[slot] = kept["card"]
    patch = {"alpha_mutations": cards, "alpha_cards": kept["owned"]}
    text, following = f"Kept {kept['card']['name']}.", None
    if offer["fill"] and _waiting(cards) is not None:
        following, patch["gm_discards"] = _draw_two(
            character, dice, cards, _waiting(cards), kept["owned"], _gm_discards(character),
            gm_only=offer["gm_only"], fill=True)
        if following:
            text += f" {_offer_text(following)}"
    return ({"card": kept["card"], "offer": following}, patch,
            {**_alpha_entry(text), "data": {"alpha_offer": following or {}}})


def alpha_draw(character, dice, index):
    """Draw into one empty slot: your deck if it can, else the GM's (p.67)."""
    cards = _slots(character)
    _no_open_offer(character, cards)
    if _slot(cards, index).get("name"):
        _refuse("That slot already holds a card.")
    if cards[index].get("discarded"):
        _refuse("A discard opens no new draw; wait for the next refresh (p.67).")
    catalog, boosters = _catalog_of(models.AlphaCard), _boosters(character)
    if _doppelganger(character):
        offer, gm_discards = _draw_two(
            character, dice, cards, index, _owned(character.alpha_cards, 66),
            _gm_discards(character))
        if not offer:
            _refuse_gm_draw(decks.gm_deck(catalog, boosters))
        return _offered(cards, gm_discards, offer)
    drew = decks.draw_alpha(
        _owned(character.alpha_cards, 66), catalog, cards, boosters=boosters,
        gm_discards=_gm_discards(character), dice=dice)
    if not drew["card"]:
        _refuse_gm_draw(decks.gm_deck(catalog, boosters))
    cards[index] = drew["card"]
    return ({"card": drew["card"]},
            _alpha_patch(cards, drew["owned"], drew["gm_discards"]),
            _alpha_entry(f"Drew {drew['card']['name']}."))


def alpha_fill(character, dice):
    """Draw into every empty slot (p.67, step 1)."""
    cards = _slots(character)
    _no_open_offer(character, cards)
    if _waiting(cards) is None:
        _refuse("No Alpha card slot is waiting for a draw (p.67).")
    catalog, boosters = _catalog_of(models.AlphaCard), _boosters(character)
    if _doppelganger(character):
        offer, gm_discards = _draw_two(
            character, dice, cards, _waiting(cards), _owned(character.alpha_cards, 66),
            _gm_discards(character), fill=True)
        if not offer:
            _refuse_gm_draw(decks.gm_deck(catalog, boosters))
        return _offered(cards, gm_discards, offer)
    filled = decks.fill_alpha(
        cards, _owned(character.alpha_cards, 66), catalog, boosters=boosters,
        gm_discards=_gm_discards(character), dice=dice)
    if filled["cards"] == cards:
        _refuse_gm_draw(decks.gm_deck(catalog, boosters))
    patch = _alpha_patch(filled["cards"], filled["owned"], filled["gm_discards"])
    return patch, patch, _alpha_entry(f"Readied: {_names(filled['cards'])}.")


def alpha_flux(character, dice, index):
    """Swap one readied card for a GM draw (p.67, step 5). The natural 1 is
    the player's word; encounter rolls are still made on the page."""
    cards = _real_cards(_slots(character))
    _no_open_offer(character, cards)
    old = _slot(cards, index).get("name")
    if not old:
        _refuse("There is no card in that slot.")
    owned = _cards(character.alpha_cards)  # untouched: the draw is the GM's
    catalog, boosters = _catalog_of(models.AlphaCard), _boosters(character)
    deck = decks.gm_deck(catalog, boosters)
    # the card being discarded counts too: with every GM card readied there is
    # nothing new to draw, not even that one (Q18)
    held = {c.get("name") for c in cards if c.get("source") == "gm"}
    if all(g["name"] in held for g in deck):
        _refuse_gm_draw(deck)
    if _doppelganger(character):
        spent = decks.discard_gm_alpha(_gm_discards(character), [cards[index]])
        # "discarded": if the offer is voided, no draw from your deck opens up
        cards[index] = {**decks.blank_alpha(), "discarded": True}
        offer, gm_discards = _draw_two(
            character, dice, cards, index, owned, spent, gm_only=True)
        if not offer:
            _refuse_gm_draw(deck)
        return _offered(cards, gm_discards, offer, f"Alpha flux: discarded {old}. ", "flux")
    drew = decks.flux_alpha(cards, index, owned, catalog, boosters=boosters,
                            gm_discards=_gm_discards(character), dice=dice)
    new = drew["cards"][index]["name"]
    patch = {"alpha_mutations": drew["cards"], "gm_discards": drew["gm_discards"]}
    return {"card": drew["cards"][index]}, patch, _alpha_entry(
        f"Alpha flux: discarded {old}, drew {new} from the GM's deck.", "flux")


def alpha_refresh(character, dice, rebuild=False, gm_only=False):
    """End of an encounter, or with `rebuild` an extended rest or session end:
    discard the readied cards and draw again (p.67, steps 4 and 6)."""
    doppelganger = _doppelganger(character)
    level = _level(character)
    sheet = {
        "lvl": level,
        # Uber features are 10th level only, so is keeping a card (p.33)
        "uber_feature": character.uber_feature if level == MAX_LEVEL else None,
        "alpha_mutations": _real_cards(character.alpha_mutations),
        "alpha_cards": _owned(character.alpha_cards, 66),
        "gm_alpha_boosters": _boosters(character),
        "gm_discards": _gm_discards(character),
    }
    patch = decks.refresh_alpha(
        sheet, _catalog_of(models.AlphaCard), rebuild, gm_only=gm_only,
        fill=not doppelganger, dice=dice)
    if not doppelganger:
        return patch, patch, _alpha_entry(
            f"Alpha cards refreshed: {_names(patch['alpha_mutations'])}.")
    cards, offer = patch["alpha_mutations"], None
    if _waiting(cards) is not None:
        offer, patch["gm_discards"] = _draw_two(
            character, dice, cards, _waiting(cards), patch["alpha_cards"],
            patch["gm_discards"], gm_only=gm_only and not rebuild, fill=True)
    text = "Alpha cards discarded." + (f" {_offer_text(offer)}" if offer else "")
    return ({**patch, "offer": offer}, patch,
            {**_alpha_entry(text), "data": {"alpha_offer": offer or {}}})


def alpha_discard(character, dice, index):
    """Empty one readied slot; a deck card stays out until the rebuild. The slot
    stays empty until the next refresh: the book only draws at the start, at an
    encounter's end, or with a flux (p.67, steps 1 and 4-6)."""
    cards = _real_cards(_slots(character))
    old = _slot(cards, index)
    if not old.get("name"):
        _refuse("There is no card in that slot.")
    # logged again so an offer voided by this slot's name stays void once it's
    # blank; one open on another slot carries over
    offer = _doppelganger(character) and _open_offer(character, cards)
    cards[index] = {**decks.blank_alpha(), "discarded": True}
    patch = {"alpha_mutations": cards,
             "gm_discards": decks.discard_gm_alpha(_gm_discards(character), [old])}
    entry = _alpha_entry(f"Discarded {old['name']}.", "")
    if _doppelganger(character):
        entry["data"] = {"alpha_offer": offer or {}}
    return patch, patch, entry


# ---------------------------------------------------------------- roleplay

def personality_roll(character, dice):
    """Two or three personality answers (p.64). The sheet is not changed."""
    answers = roleplay.random_personality(dice=dice)
    return {"personality": answers}, {}, {
        "section": "roleplay", "kind": "roll",
        "text": f"Personality: {', '.join(answers.values())}."}


# ---------------------------------------------------------------- encounters (pp.17-27, 84-85)
# The encounter itself (conditions, actions spent, second wind used...) lives on
# the page until RF-111, so those are the player's word. Each log line is the
# old dialog's; one command's lines make one entry.

# the Weapons table stops at accuracy 4 (p.74) and armor at +7 (p.72); Omega
# gear may add to them
_MAX_ACCURACY = _MAX_WEAPON_BONUS = _MAX_ARMOR_BONUS = 10
MAX_DEFENSE_BASE = 14  # 10 + at most +2 from each origin (p.31)
MAX_BASE_SPEED = 20  # the book's base is 6 (p.31)
MAX_WEIGHT, _MAX_QUANTITY = 100_000, 9999  # lb; no book limit (p.77)
_MAX_TEMP = 999  # the book sets no limit on temporary hit points (p.22)
_FLUX = ("Natural 1: Alpha flux! After this action, press Alpha flux on one readied "
         "card to swap it for a GM draw (p.67).")


def _line(text, kind=""):
    return {"text": text, "kind": kind}


def _combat_entry(section, lines):
    kinds = [line["kind"] for line in lines]
    return {"section": section, "kind": "flux" if "flux" in kinds else kinds[0],
            "text": " ".join(line["text"] for line in lines), "data": {"lines": lines}}


def _weight(value):
    return max(0, min(value, MAX_WEIGHT)) if value is not None else None  # NaN stays 0


def _rows(related):
    rows = [model_to_dict(row) for row in related.order_by("pk")]
    for row in rows:
        row["weight"] = _weight(row["weight"])
    return rows


def _fighter(character):
    """The sheet for the encounter domain, with every number it reads bounded."""
    sheet = _sheet(character)
    for stat in ("ac", "fort", "ref", "will"):
        sheet[stat] = _clamp(sheet[stat] or 0, 0, MAX_DEFENSE_BASE)
    sheet["speed"] = _clamp(sheet["speed"] or 0, 0, MAX_BASE_SPEED)
    weapons = _rows(character.weapons)
    for w in weapons:
        w["accuracy"] = _clamp(w["accuracy"], 0, _MAX_ACCURACY)
        w["bonus"] = _clamp(w["bonus"] or 0, -_MAX_WEAPON_BONUS, _MAX_WEAPON_BONUS)
    sheet["weapons"] = weapons
    sheet["gear"] = _rows(character.gear)
    for g in sheet["gear"]:
        g["ac_bonus"] = _clamp(g["ac_bonus"] or 0, -_MAX_ARMOR_BONUS, _MAX_ARMOR_BONUS)
    sheet["inventory_items"] = _rows(character.inventory_items)
    for item in sheet["inventory_items"]:
        item["quantity"] = _clamp(item["quantity"] or 0, 0, _MAX_QUANTITY)

    top = rules.max_hp(sheet)  # None while Constitution is unset
    hp = sheet["hp"] or 0
    if top is not None:
        hp = max(-top, min(hp, top))  # never above the maximum (p.22)
    sheet["hp"] = hp
    sheet["death_fails"] = _clamp(sheet["death_fails"], 0, 3)
    try:
        sheet["temp"] = max(0, min(int(str(sheet["temp"]).strip()[:9]), _MAX_TEMP))
    except ValueError:
        sheet["temp"] = 0
    return sheet


def _living(character):
    sheet = _fighter(character)
    if _is_dead(character, rules.bloodied(sheet)):
        _refuse("This hero is dead.")
    return sheet


def _max_hp_of(sheet):
    top = rules.max_hp(sheet)
    if top is None:
        _refuse("Set your Constitution first; hit points come from it (p.31).")
    return top


def _conditions(sheet, conditions):
    """Dying is unconscious (pp.23, 84), unless a trait keeps you up until your
    first failed death save."""
    top = rules.max_hp(sheet)
    if top is None or sheet["hp"] > 0:
        return list(conditions)
    awake = (encounter.trait_rules(sheet).get("dyingConscious")
             and not sheet["death_fails"] and encounter.hp_state(sheet) != "dead")
    return list(conditions) if awake else list({*conditions, "unconscious"})


def _effects(sheet, conditions, situations=(), running=False):
    return encounter.attack_effects(
        conditions, running=running, char=sheet, situations=situations)


def _check_can_act(effects, action):
    if action == "free":
        return
    if effects["noActions"]:
        _refuse("You can't take actions (p.84).")
    if effects["standardOnly"] and action != "standard":
        _refuse("Stunned: you can take a standard action only.")
    if effects["dazed"] and action in ("immediate", "opportunity"):
        _refuse("Dazed: no immediate or opportunity actions (p.84).")


# ---- attacks and damage

_CARD_LISTS = {"alpha": "alpha_mutations", "omega": "omega_tech"}


def _from_text(sheet, text):
    power = powers.parse_power(text)
    attack = power["attack"]
    return {**power, **powers.power_numbers(sheet, power),
            "vs": attack["vs"] if attack else None}


def _is_melee(weapon):
    """By its Weapons table row; a hand-made weapon is melee if it has no range."""
    category = weapon["category"] or ""
    return "ranged" not in category and (
        "melee" in category or (weapon["range"] or "").strip().lower() in ("", "melee"))


# a melee or ranged power's own words for more than one target (p.25)
_SEVERAL = re.compile(
    r"targets?\s*:\s*(each|all|one, two,? (?:or|and) three|one or two|up to (?:two|three)"
    r"|two|three)\b|attack against each\b", re.IGNORECASE)


def _most_targets(item):
    """How many targets an attack may roll against (p.25); 12 is "no stated limit"."""
    text = item.get("text", "")
    if (re.search(r"^(close|area)\b", str(item.get("range", "")), re.I)
            or re.search(r"\b(close|area) (burst|blast|wall)", text, re.I)):
        return 12
    found = _SEVERAL.search(text)
    if not found:
        return 1
    words = (found[1] or "").lower()
    return 3 if "three" in words else 2 if "two" in words else 12


def _item(character, sheet, source, index):
    """What is being used, built from the sheet, never from the request."""
    if source == "opportunity":  # a melee basic attack (pp.17, 20)
        armed = [w for w in sheet["weapons"] if w["equipped"] and _is_melee(w)]
        if not armed:
            _refuse("An opportunity attack needs a melee weapon (p.17).")
        melee = powers.basic_attacks({**sheet, "weapons": armed})[0]
        bonus = encounter.trait_rules(sheet).get("opportunity", 0)
        return {**melee, "name": "Opportunity attack", "action": "opportunity",
                "attackBonus": melee["attackBonus"] + bonus, "gun": False, "range": ""}
    if source == "basic":
        found = powers.basic_attacks(sheet)
    elif source == "power":
        found = [p for p in rules.unlocked_powers(sheet) if p["kind"] != "Critical"]
    else:
        found = (_slots(character) if source == "alpha"
                 else _cards(character.omega_tech))
    if index >= len(found):
        _refuse("There is nothing there to use.")
    item = found[index]
    if source == "basic":
        return item
    if source == "power":
        return _from_text(sheet, item["text"])
    if not item.get("name"):
        _refuse("There is no card in that slot.")
    text = item.get("text")
    text = text if isinstance(text, str) and text else item["name"]
    return {**_from_text(sheet, text), "name": item["name"], "used": bool(item.get("used")),
            "discharged": item.get("discharged") is True}


def attack(character, dice, source, index=0, targets=1, advantage=False,
           invisible=False, target_bloodied=False, running=False,
           conditions=(), situations=()):
    """d20 per target (pp.18, 25). Using a readied card marks it used (p.69)."""
    sheet = _living(character)
    item = _item(character, sheet, source, index)
    conditions = _conditions(sheet, conditions)
    effects = _effects(sheet, conditions, situations, running)
    _check_can_act(effects, item["action"])
    if "attackBonus" not in item:
        _refuse("That has no attack roll.")
    if item.get("discharged"):
        _refuse("That item is discharged (p.69).")
    if item.get("used"):
        _refuse("That card was already used this encounter (p.69).")
    if item.get("gun") and not character.has_ammo:
        _refuse("Out of ammo (p.74).")
    # one attack roll per target (p.25)
    if targets > _most_targets(item):
        _refuse("That can't attack so many targets (p.25).")

    modifier = effects["modifier"]
    if target_bloodied:
        modifier += encounter.trait_rules(sheet).get("vsBloodied", 0)
    advantage = advantage or invisible
    attacks = [encounter.roll_attack(item, advantage=advantage, modifier=modifier, dice=dice)
               for _ in range(targets)]

    crit = any(a["crit"] for a in attacks)
    totals = ", ".join(f"{a['total']}{' (crit!)' if a['crit'] else ''}" for a in attacks)
    lines = []
    if invisible:
        lines.append(_line("You attacked: no longer invisible."))
    lines.append(_line(
        f"{item['name']}: {totals} vs {item['vs'] or 'AC'}"
        f"{' with combat advantage' if advantage else ''}", "crit" if crit else "roll"))
    if any(a["fumble"] for a in attacks):
        lines.append(_line(_FLUX, "flux"))

    patch = {}
    if source in _CARD_LISTS:
        field = _CARD_LISTS[source]
        cards = _cards(getattr(character, field))
        cards += [decks.blank_alpha() for _ in range(index + 1 - len(cards))]
        cards[index] = {**cards[index], "used": True}
        patch = {field: cards}
    result = {"name": item["name"], "action": item["action"], "vs": item["vs"] or "AC",
              "attacks": attacks, "crit": crit, "lines": lines}
    return result, patch, _combat_entry("actions", lines)


def damage(character, dice, source, index=0, crit=False, surprise_round=False,
           conditions=()):
    """One damage roll for every target (p.25): on a hit, on a critical if one
    was scored (pp.18, 34), and on a miss if the power has one (p.27)."""
    sheet = _living(character)
    item = _item(character, sheet, source, index)
    if not item.get("damage"):
        _refuse("That deals no damage.")
    weakened = _effects(sheet, _conditions(sheet, conditions))["halfDamage"]  # p.85
    bonus_dice = (encounter.trait_rules(sheet).get("surpriseDice", "")
                  if surprise_round else "")

    def rolled(critical):
        result = encounter.roll_damage(
            sheet, item, crit=critical, weakened=weakened, dice=dice)
        return encounter.add_bonus_dice(result, bonus_dice, dice=dice)

    hit = rolled(False)
    critical = rolled(True) if crit else None
    miss = None
    if item.get("missHalf"):
        full = sum(hit["rolls"]) + hit["flat"]
        miss = {"total": encounter.halve(full, True, weakened)}

    text = f"{item['name']} damage: {hit['total']} on a hit"
    if critical:
        text += f", {critical['total']} on the critical"
    if miss:
        text += f", {miss['total']} on a miss"
    lines = [_line(text, "hit")]
    result = {"name": item["name"], "hit": hit, "crit": critical, "miss": miss,
              "lines": lines}
    return result, {}, _combat_entry("actions", lines)


# ---- hit points

def _save_bonus(sheet, situations):
    return encounter.traits(sheet)["saves"] + sum(
        c.get("saves", 0)
        for c in encounter.active_conditional(sheet, situations=situations))


def _saving_throw(dice, sheet, situations, what, extra=0):
    """10 or higher ends it (p.17)."""
    bonus = _save_bonus(sheet, situations) + extra
    die = encounter.d20(dice=dice)
    total, ok = die + bonus, die + bonus >= 10
    detail = f" (d20 {die} +{bonus})" if bonus else ""
    lines = [_line(f"Saving throw vs {what}: {total}{detail}, "
                   f"{'it ends' if ok else 'it continues'}.", "heal" if ok else "roll")]
    if die == 1:
        lines.append(_line(_FLUX, "flux"))
    return ok, lines


def _hurt(dice, sheet, amount, kind, source="", attack_kind="", chosen="", situations=()):
    """Apply one lot of damage to `sheet`: resistances, then temporary hit points
    (p.22). Returns its log lines and any condition it gave you."""
    trait_rules = encounter.trait_rules(sheet)
    adjusted = encounter.adjust_damage(
        sheet, amount, kind, attack_kind=attack_kind, chosen=chosen,
        bloodied=encounter.hp_state(sheet) in ("bloodied", "dying"))
    left = encounter.take_damage(sheet["hp"], sheet["temp"], adjusted["amount"])
    half = rules.bloodied(sheet)
    # nothing below dead matters; this only bounds what is stored
    sheet["hp"], sheet["temp"] = max(left["hp"], -2 * rules.max_hp(sheet)), left["temp"]
    notes = [f"{word} {adjusted[word]}" for word in ("resist", "vulnerable") if adjusted[word]]
    lines = [_line(
        f"Took {adjusted['amount']}{f' {kind}' if kind else ''}"
        f"{f' {source}' if source else ''} damage"
        f"{f' ({amount}, ' + ', '.join(notes) + ')' if notes else ''}: {sheet['hp']} HP left.",
        "crit")]
    if sheet["hp"] <= -half:  # p.23
        lines.append(_line("Your character dies.", "crit"))
    condition = None
    if adjusted["amount"] and kind in trait_rules.get("dazeOn", []):
        ok, saved = _saving_throw(dice, sheet, situations, f"being dazed by {kind}")
        lines += saved
        if not ok:
            if "dazed" in trait_rules["immune"]:
                lines.append(_line("Your origin makes you immune: you can't be dazed.", "heal"))
            else:
                condition = "dazed"
                lines.append(_line("dazed (until end of my next turn): "
                                   f"{encounter.CONDITIONS['dazed']['text']}"))
    return lines, condition


def _mend(sheet, amount, reason=""):
    """Heal `sheet`: from 0 if dying, never above the maximum (pp.22-23)."""
    sheet["hp"] = encounter.heal(sheet, amount)
    lines = [_line(f"Healed {amount}{f' ({reason})' if reason else ''}: {sheet['hp']} HP.",
                   "heal")]
    penalty = encounter.trait_rules(sheet).get("healPenalty", 0)
    if penalty:
        lines.append(_line(f"Your origin: -{penalty} to all defenses until the end of "
                           "your next turn.", "crit"))
    return lines, penalty


def _hp_patch(sheet):
    return {"hp": sheet["hp"], "temp": str(sheet["temp"]) if sheet["temp"] else ""}


def take_damage(character, dice, amount, type="", attack_kind="", chosen="", situations=()):
    sheet = _living(character)
    _max_hp_of(sheet)
    lines, condition = _hurt(
        dice, sheet, amount, type, attack_kind=attack_kind, chosen=chosen,
        situations=situations)
    patch = _hp_patch(sheet)
    result = {**patch, "state": encounter.hp_state(sheet), "add_condition": condition,
              "lines": lines}
    return result, patch, _combat_entry("hp", lines)


def heal(character, dice, amount=None, temporary=False, second_wind=False,
         second_wind_used=False, by_ally=False, conditions=()):
    """Healing, temporary hit points (they stack) or your
    second wind: your bloodied value, once per encounter. An ally can trigger it
    when you can't take actions (p.22)."""
    sheet = _living(character)
    _max_hp_of(sheet)
    penalty = 0
    if temporary:
        # user ruling 2026-12-29: temp HP stacks (book silent, p.22)
        sheet["temp"] = min(sheet["temp"] + amount, _MAX_TEMP)
        lines = [_line(f"Temporary hit points: {sheet['temp']}.", "heal")]
        patch = {"temp": str(sheet["temp"])}
    else:
        reason = ""
        if second_wind:
            if second_wind_used:
                _refuse("You already used your second wind this encounter (p.22).")
            effects = _effects(sheet, _conditions(sheet, conditions))
            if not by_ally:
                _check_can_act(effects, "minor")
            elif not effects["noActions"]:
                _refuse("An ally triggers it only when you can't take actions (p.22).")
            amount, reason = rules.bloodied(sheet), "second wind, +2 to all defenses"
        lines, penalty = _mend(sheet, amount, reason)
        patch = {"hp": sheet["hp"]}
    result = {**patch, "state": encounter.hp_state(sheet), "heal_penalty": penalty,
              "lines": lines}
    return result, patch, _combat_entry("hp", lines)


def start_turn(character, dice, ongoing=(), chosen="", situations=()):
    """The start of your turn: ongoing damage, the highest of each type (pp.17,
    27, 84), then any healing your traits give while you have 1 HP or more."""
    sheet = _living(character)
    _max_hp_of(sheet)
    lines = [_line("Your turn: standard, move and minor actions ready.")]
    condition, penalty = None, 0
    for effect in encounter.ongoing_total(ongoing):
        hurt, gave = _hurt(dice, sheet, effect["amount"], effect["type"], source="ongoing",
                           chosen=chosen, situations=situations)
        lines += hurt
        condition = gave or condition
    amount = encounter.start_heal(encounter.trait_rules(sheet), sheet["lvl"])
    if amount and sheet["hp"] >= 1:
        mended, penalty = _mend(sheet, amount, "start of turn")
        lines += mended
    patch = _hp_patch(sheet)
    result = {**patch, "state": encounter.hp_state(sheet), "add_condition": condition,
              "heal_penalty": penalty, "lines": lines}
    return result, patch, _combat_entry("turn", lines)


def end_turn_saves(character, dice, effects, situations=()):
    """One saving throw per "save ends" effect at the end of your turn (pp.17, 27)."""
    sheet = _living(character)
    save_vs = encounter.trait_rules(sheet).get("saveVs", {})
    ended, lines = [], []
    for what in effects:
        ok, saved = _saving_throw(
            dice, sheet, situations, what, extra=save_vs.get(what.strip().lower(), 0))
        ended.append(ok)
        lines += saved
    result = {"effects": [{"name": n, "ends": ok} for n, ok in zip(effects, ended)],
              "lines": lines}
    return result, {}, _combat_entry("turn", lines)


def death_save(character, dice, situations=()):
    """The dying hero's save at the end of their turn: 10 or higher changes
    nothing, the third failure before a rest is death (p.23)."""
    sheet = _living(character)
    _max_hp_of(sheet)
    if sheet["hp"] > 0:
        _refuse("Only a dying hero makes death saves (p.23).")
    die = encounter.d20(dice=dice)
    total = die + _save_bonus(sheet, situations)
    passed = total >= 10
    patch, penalty, healed = {}, 0, []
    if passed:
        outcome = "No change."
        if encounter.trait_rules(sheet).get("deathSaveHeal"):  # "level"
            healed, penalty = _mend(sheet, sheet["lvl"], "passed death save")
            patch = {"hp": sheet["hp"]}
    else:
        sheet["death_fails"] += 1
        patch = {"death_fails": sheet["death_fails"]}
        outcome = ("Third failure: your character dies." if sheet["death_fails"] >= 3
                   else f"Failed ({sheet['death_fails']}/3).")
    lines = [_line(f"Death saving throw: {total}. {outcome}", "" if passed else "crit")]
    if die == 1:  # any d20 in an encounter (p.67)
        lines.append(_line(_FLUX, "flux"))
    lines += healed
    result = {"passed": passed, "total": total, "death_fails": sheet["death_fails"],
              "hp": sheet["hp"], "state": "dead" if sheet["death_fails"] >= 3
              else encounter.hp_state(sheet), "heal_penalty": penalty, "lines": lines}
    return result, patch, _combat_entry("turn", lines)


# ---- actions

def pay(character, dice, action, spent, conditions=(), my_turn=True,
        immediate_used=False, opportunity_used=False, name="", run=False):
    """Which action pays for this: trade down if need be (p.17); dazed gets only
    one (p.84)."""
    sheet = _living(character)
    effects = _effects(sheet, _conditions(sheet, conditions))
    _check_can_act(effects, action)
    spent = dict(spent)
    slot, lines = None, []
    if action in ("standard", "move", "minor"):
        if not my_turn:
            _refuse("That is for your own turn (p.17).")
        slot = encounter.pay_for(action, spent, dazed=effects["dazed"])
        if not slot:
            _refuse("No action left this turn (p.17).")
        if effects["dazed"]:
            spent = dict.fromkeys(spent, True)
        else:
            spent[slot] = True
            if slot != action:
                lines.append(_line(f"Used your {slot} action as a {action} action."))
    elif action in ("immediate", "opportunity"):
        if my_turn:
            _refuse("Not on your turn (p.17).")
        if action == "immediate":
            if immediate_used:
                _refuse("One immediate action per round (p.17).")
            immediate_used = True
        else:  # one per turn, so one on each enemy's turn (pp.17, 20)
            if opportunity_used:
                _refuse("One opportunity action per turn (p.17).")
            opportunity_used = True
    if run:
        lines.append(_line("Running: -5 to attack rolls and you grant combat advantage "
                           "until your next turn."))
    elif name:
        lines.append(_line(f"{name}."))
    result = {"slot": slot, "spent": spent, "immediate_used": immediate_used,
              "opportunity_used": opportunity_used, "lines": lines}
    # as the old dialog: a payment with nothing to say isn't logged
    return result, {}, _combat_entry("actions", lines) if lines else None
