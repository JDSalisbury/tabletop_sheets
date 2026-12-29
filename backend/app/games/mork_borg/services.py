"""Mörk Borg command handlers. Nothing here saves a row; a handler returns
(result, patch, log entry) to `kernel.commands.run`. Log text is MorkSheet's."""
import re

from rest_framework.exceptions import ValidationError

from games.mork_borg.domain import rules

# what a weapon may roll: the sheet's JSON is the player's, so the dice are capped
DAMAGE = re.compile(r"([1-9]|10)?d(2|4|6|8|10|12|20|100)([+-]\d{1,2})?", re.ASCII)


# ---------------------------------------------------------------- the sheet
# Written by plain PATCH, so read it defensively and hold it to the book's limits.

def _num(value, low, high):
    return max(low, min(value, high)) if type(value) is int else max(low, 0)


def _map(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, list) else []


def _text(value):
    return value[:80] if isinstance(value, str) else ""


def sheet(c):
    """The saved character as the domain reads it."""
    armor = _map(c.armor)
    max_hp = _num(c.max_hp, 1, 999)
    return {
        **{a: _num(getattr(c, a), -3, 6) for a in rules.ABILITIES},  # p.26
        "max_hp": max_hp,
        "hp": _num(c.hp, -999, max_hp),
        "armor": {k: _num(armor.get(k), 0, 3) for k in ("tier", "current_tier")},  # p.24
        "shield": bool(c.shield),
        "infected": bool(c.infected),
        "weapons": [{**_map(w), "name": _text(_map(w).get("name"))} for w in _list(c.weapons)],
        "equipment": _list(c.equipment),
        "scrolls": _list(c.scrolls),
        "classRules": c.mb_class.rules if c.mb_class else "",
    }


def derived(c):
    """What the domain says about a saved character; never stored."""
    s = sheet(c)
    return {
        "load": rules.load(s),
        "dr_modifiers": {a: rules.dr_modifiers(s, a) for a in rules.ABILITIES},
        "can_use_powers": rules.can_use_powers(s),  # "" or why not
    }


def _omens(c):
    """(omens held, the class die): classless is d2 (p.38)."""
    die = c.mb_class.omens_die if c.mb_class else "d2"
    return _num(c.omens, 0, rules.omens_max(die)), die


# ---------------------------------------------------------------- commands

def _entry(section, text, kind=""):
    return {"section": section, "kind": kind, "text": text}


def _describe(s, r):
    mods = ", ".join(f"{rules.signed(m['dr'])} {m['why']}" for m in r["mods"])
    tag = " CRIT!" if r["crit"] else " FUMBLE!" if r["fumble"] else ""
    return (f"d20 {r['die']} {rules.signed(s[r['ability']])} = {r['total']} vs DR{r['dr']}"
            f"{f' ({mods})' if mods else ''}: {'success' if r['success'] else 'fail'}{tag}")


def _good(r):
    return "good" if r["success"] else "bad"


def test(character, dice, ability, dr):
    s = sheet(character)
    r = rules.test(s, ability, dr, dice=dice)
    return r, {}, _entry("abilities", f"{ability.title()} test, {_describe(s, r)}", _good(r))


def attack(character, dice, weapon):
    s = sheet(character)
    if weapon >= len(s["weapons"]):
        raise ValidationError({"weapon": "No such weapon."})
    w = s["weapons"][weapon]
    damage = w.get("damage") or "d4"
    if not isinstance(damage, str) or not DAMAGE.fullmatch(damage.strip().lower()):
        raise ValidationError({"weapon": "That weapon's damage is not a die, like d6 or 2d4+1."})
    r = rules.attack(s, {**w, "damage": damage.strip().lower()}, dice=dice)
    r["damage"] = max(0, r["damage"])  # a die like d4-99 never goes below nothing
    text = f"{w['name']}: {_describe(s, r)}"
    if r["success"]:
        text += f" → {r['damage']} damage"
        if r["crit"]:
            text += " (doubled; their armor drops a tier)"
    if r["fumble"]:
        text += " → the weapon breaks or is lost"
    return r, {}, _entry("violence", text, _good(r))


def defend(character, dice):
    s = sheet(character)
    r = rules.defend(s, dice=dice)
    text = f"Defence: {_describe(s, r)}"
    if r["crit"]:
        text += " → you get a free attack"
    elif r["fumble"]:
        text += " → you take double damage and your armor drops a tier"
    elif not r["success"]:
        text += " → you're hit; enter the damage and press Take a hit"
    patch = {}
    if r["current_tier"] is not None:
        patch["armor"] = {**character.armor, "current_tier": r["current_tier"]}
    return r, patch, _entry("violence", text, _good(r))


def initiative(character, dice):
    r = rules.initiative(sheet(character), dice=dice)
    first = "PCs go first" if r["pcs_first"] else "enemies go first"
    return r, {}, _entry("violence", f"Initiative: d6 {r['side']} → {first}. "
                                     f"Your own: Agility+d6 = {r['total']}.")


def _alive(s):
    if s["hp"] < 0:  # p.28
        raise ValidationError({"detail": "Below zero HP: dead."})


def _reach(s, hp, dice):
    """(new hp, Broken result, the line that adds to the log)."""
    after = rules.set_hp(s["hp"], hp, dice=dice)
    b = after["broken"]
    if b:
        line = f" Broken (d4 {b['r']}): {b['text']}"
    else:
        line = " Below zero HP: dead." if after["hp"] < 0 else ""
    return after["hp"], b, line


def take_hit(character, dice, damage):
    s = sheet(character)
    _alive(s)
    soak = rules.soak(s, damage, dice=dice)
    hp, broken, line = _reach(s, s["hp"] - soak["taken"], dice)
    shield = ", shield 1" if soak["shield"] else ""
    text = f"Hit for {damage}: armor soaks {soak['armor']}{shield} → {soak['taken']} damage."
    return {**soak, "hp": hp, "broken": broken}, {"hp": hp}, _entry("hp", text + line, "bad")


def rest(character, dice, kind):
    s = sheet(character)
    _alive(s)
    # p.31: the infected get nothing from a breather either. The domain stays JS-identical.
    if kind == "breath" and s["infected"]:
        text = "Infected: resting gives no benefit."
        return ({"hp": s["hp"], "text": text, "broken": None}, {},
                _entry("hp", f"Caught your breath: {text}", "bad"))
    r = rules.rest(s, kind, dice=dice)
    hp, broken, line = _reach(s, r["hp"], dice)
    label = "A night's sleep" if kind == "night" else "Caught your breath"
    return ({**r, "hp": hp, "broken": broken}, {"hp": hp},
            _entry("hp", f"{label}: {r['text']}{line}", "bad" if line else "good"))


def spend_omen(character, dice, use):
    omens, _ = _omens(character)
    if omens < 1:
        raise ValidationError({"detail": "No Omens left."})
    return ({"use": use, "omens": omens - 1}, {"omens": omens - 1},
            _entry("omens", f"Omen spent: {use}.", "good"))


def regain_omens(character, dice):
    omens, die = _omens(character)
    n = rules.regain_omens(omens, die, dice=dice)
    if n is None:
        raise ValidationError({"detail": "Omens are regained only once they are all spent."})
    text = f"Rested six hours: regained {n} Omen{'s' if n > 1 else ''}."
    return {"regained": n, "omens": n}, {"omens": n}, _entry("omens", text, "good")
