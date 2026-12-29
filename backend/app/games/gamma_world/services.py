"""Gamma World command handlers, creation rolls and the sheet's derived numbers.
Nothing here saves a row; a command handler returns (result, patch, log entry)
to `kernel.commands.run`. Pages are the printed ones."""
import math
from collections import Counter

from django.forms.models import model_to_dict
from rest_framework.exceptions import ValidationError

from games.gamma_world import models
from games.gamma_world.domain import character as rules
from games.gamma_world.domain import decks, encounter, roleplay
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


def derived(c):
    """What the domain says about a sheet; never stored."""
    sheet = model_to_dict(c)
    sheet["lvl"] = _clamp(c.lvl, 1, MAX_LEVEL)
    for a in ABILITIES:
        # unset (0 or missing) is NaN to the domain, so all that uses it is None
        sheet[a] = _clamp(sheet[a], MIN_ABILITY, MAX_ABILITY) if sheet[a] else math.nan
    mods = {a: rules.ability_mod(sheet[a]) for a in ABILITIES}
    for n in (1, 2, 3):
        sheet[f"skill{n}_mod"] = _clamp(sheet[f"skill{n}_mod"], 0, MAX_SKILL_BONUS)
    return {
        "ability_mods": {a: m if m is None else int(m) for a, m in mods.items()},
        "max_hp": rules.max_hp(sheet),
        "bloodied": rules.bloodied(sheet),
        "skills": rules.skill_totals(sheet),
        "powers": rules.unlocked_powers(sheet),
    }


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
    # three failed death saves, or HP down to minus the bloodied value (p.23)
    if character.death_fails >= 3 or (
            character.hp is not None
            and character.hp <= -rules.bloodied(model_to_dict(character))):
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
        return {
            "scores": rules.ability_scores(
                first.ability.strip(), second.ability.strip(), dice=dice),
            "overcharge": rules.over_charge(first.bonus.strip(), second.bonus.strip()),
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


def _ready(character, card):
    return {"omega_tech": _cards(character.omega_tech) + [card]}


def omega_draw(character, dice):
    """A card from the Game Master's deck; it becomes readied (p.69)."""
    if _open_check(character) is None:
        _refuse("Make an Omega check first (p.69).")
    drawn = decks.draw_from_gm(decks.gm_deck(_catalog_of(models.OmegaCard)), dice=dice)
    if not drawn:
        _refuse("The Game Master's deck is empty.")
    card = decks.readied_from(drawn, "gm")
    return {"card": card}, _ready(character, card), _omega_entry(
        f"{card['name']}: readied.", "heal")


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
    """Discarded cards return to your deck; readied ones stay out (p.69). That
    this is an extended rest or session end is the player's word."""
    owned = decks.rebuild_deck(_cards(character.omega_cards), _cards(character.omega_tech))
    patch = {"omega_cards": owned}
    # no "omega" key: a check still waiting for its card stays open
    return patch, patch, {"section": "omega", "text": "Rebuilt your Omega Tech deck."}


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


def _alpha_patch(cards, owned):
    return {"alpha_mutations": cards, "alpha_cards": owned}


def alpha_draw(character, dice, index):
    """Draw into one empty slot: your deck if it can, else the GM's (p.67)."""
    cards = _slots(character)
    if _slot(cards, index).get("name"):
        _refuse("That slot already holds a card.")
    if cards[index].get("discarded"):
        _refuse("A discard opens no new draw; wait for the next refresh (p.67).")
    drew = decks.draw_alpha(
        _owned(character.alpha_cards, 66), _catalog_of(models.AlphaCard), cards, dice=dice)
    if not drew["card"]:
        _refuse("The Game Master's deck is empty.")
    cards[index] = drew["card"]
    return ({"card": drew["card"]}, _alpha_patch(cards, drew["owned"]),
            _alpha_entry(f"Drew {drew['card']['name']}."))


def alpha_fill(character, dice):
    """Draw into every empty slot (p.67, step 1)."""
    cards = _slots(character)
    if all(c.get("name") or c.get("discarded") for c in cards):
        _refuse("No Alpha card slot is waiting for a draw (p.67).")
    filled = decks.fill_alpha(
        cards, _owned(character.alpha_cards, 66), _catalog_of(models.AlphaCard), dice=dice)
    patch = _alpha_patch(filled["cards"], filled["owned"])
    return patch, patch, _alpha_entry(f"Readied: {_names(filled['cards'])}.")


def alpha_flux(character, dice, index):
    """Swap one readied card for a GM draw (p.67, step 5). The natural 1 is
    the player's word; encounter rolls are still made on the page."""
    cards = _slots(character)
    old = _slot(cards, index).get("name")
    if not old:
        _refuse("There is no card in that slot.")
    owned = _cards(character.alpha_cards)  # untouched: the draw is the GM's
    cards = decks.flux_alpha(cards, index, owned, _catalog_of(models.AlphaCard), dice=dice)
    new = cards[index]["name"]
    return {"card": cards[index]}, {"alpha_mutations": cards}, _alpha_entry(
        f"Alpha flux: discarded {old}, drew {new} from the GM's deck.", "flux")


def alpha_refresh(character, dice, rebuild=False, gm_only=False):
    """End of an encounter, or with `rebuild` an extended rest or session end:
    discard the readied cards and draw again (p.67, steps 4 and 6)."""
    level = _level(character)
    sheet = {
        "lvl": level,
        # Uber features are 10th level only, so is keeping a card (p.33)
        "uber_feature": character.uber_feature if level == MAX_LEVEL else None,
        "alpha_mutations": _cards(character.alpha_mutations),
        "alpha_cards": _owned(character.alpha_cards, 66),
    }
    patch = decks.refresh_alpha(
        sheet, _catalog_of(models.AlphaCard), rebuild, gm_only=gm_only, dice=dice)
    return patch, patch, _alpha_entry(
        f"Alpha cards refreshed: {_names(patch['alpha_mutations'])}.")


def alpha_discard(character, dice, index):
    """Empty one readied slot; a deck card stays out until the rebuild. The slot
    stays empty until the next refresh: the book only draws at the start, at an
    encounter's end, or with a flux (p.67, steps 1 and 4-6)."""
    cards = _slots(character)
    old = _slot(cards, index).get("name")
    if not old:
        _refuse("There is no card in that slot.")
    cards[index] = {**decks.blank_alpha(), "discarded": True}
    return ({"alpha_mutations": cards}, {"alpha_mutations": cards},
            _alpha_entry(f"Discarded {old}.", ""))


# ---------------------------------------------------------------- roleplay

def personality_roll(character, dice):
    """Two or three personality answers (p.64). The sheet is not changed."""
    answers = roleplay.random_personality(dice=dice)
    return {"personality": answers}, {}, {
        "section": "roleplay", "kind": "roll",
        "text": f"Personality: {', '.join(answers.values())}."}
