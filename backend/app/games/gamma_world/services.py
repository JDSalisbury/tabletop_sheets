"""Gamma World command handlers, creation rolls and the sheet's derived numbers.
Nothing here saves a row; a command handler returns (result, patch, log entry)
to `kernel.commands.run`. Pages are the printed ones."""
import math

from django.forms.models import model_to_dict
from rest_framework.exceptions import ValidationError

from games.gamma_world import models
from games.gamma_world.domain import character as rules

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
