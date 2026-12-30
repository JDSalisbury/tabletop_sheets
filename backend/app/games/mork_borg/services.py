"""Mörk Borg command handlers. Nothing here saves a row; a handler returns
(result, patch, log entry) to `kernel.commands.run`. Log text is MorkSheet's."""
import re

from rest_framework.exceptions import ValidationError

from games.mork_borg import models
from games.mork_borg.domain import creation, rules
from kernel.models import PlayLog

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
    patch, text = {"hp": hp}, f"{label}: {r['text']}{line}"
    # p.34: every morning; infection only stops the healing (p.31). The dead get no morning.
    if kind == "night" and hp >= 0:
        n = patch["powers_today"] = rules.daily_powers(s, dice=dice)
        text += f" Presence+d4 → {n} Power use{'' if n == 1 else 's'} today."
    return ({**r, **patch, "broken": broken}, patch,
            _entry("hp", text, "bad" if line else "good"))


def _hp_reply(s, hp, dice):
    """A bare HP change: only Broken or death (p.28-29) is worth a log line."""
    hp, broken, line = _reach(s, hp, dice)
    entry = _entry("hp", line.strip(), "bad") if line else None
    return {"hp": hp, "broken": broken}, {"hp": hp}, entry


def lose_hp(character, dice, amount):
    s = sheet(character)
    _alive(s)
    return _hp_reply(s, max(-999, s["hp"] - amount), dice)


def heal(character, dice, amount):
    s = sheet(character)
    _alive(s)
    # infection only stops healing from rest (p.31), not from elixirs and the like
    return _hp_reply(s, min(s["max_hp"], s["hp"] + amount), dice)


def set_hp(character, dice, hp):
    """A typed edit, so it may also correct a dead character."""
    s = sheet(character)
    return _hp_reply(s, min(hp, s["max_hp"]), dice)


def break_shield(character, dice):
    s = sheet(character)
    _alive(s)
    if not s["shield"]:
        raise ValidationError({"detail": "No shield to break."})
    # p.24: ignore all damage from one attack, but the shield breaks
    return ({"shield": False}, {"shield": False},
            _entry("violence", "The shield breaks, but you ignore all damage from that attack.",
                   "good"))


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


# ---------------------------------------------------------------- getting better, powers

def get_better(character, dice):
    s = sheet(character)
    _alive(s)
    silver = _num(character.silver, 0, 999999)
    r = rules.get_better({**s, "silver": silver}, dice=dice)  # p.33
    patch = r["next"]
    patch["max_hp"] = min(patch["max_hp"], 999)
    if "silver" in patch:
        patch["silver"] = min(patch["silver"], 999999)
    scroll = None
    if r["scroll"]:
        rows = list(models.Scroll.objects.values("name", "kind", "effect"))
        scroll = creation.random_scroll(rows, r["scroll"], dice=dice)  # p.35
        if scroll:
            patch["scrolls"] = [*s["scrolls"], scroll]
    # p.48: Scum roll a second specialty the first time, may reroll from then on
    cls = _cls(character)
    scum = creation.extra_specialty(cls)
    features = _specialties(character)
    reroll = scum and len(features) >= 2
    if scum and not reroll:
        patch["features"] = creation.roll_specialties(cls, features, dice=dice)
        r["changes"].append(f"New specialty: {patch['features'][1].get('name')}")
    entry = _entry("better", f"Getting better: {'; '.join(r['changes'])}.", "good")
    return ({"changes": r["changes"], "scroll": scroll, "can_reroll": reroll}, patch,
            {**entry, "data": {"reroll": reroll}})


def _cls(c):
    return {"rules": c.mb_class.rules, "features": c.mb_class.features} if c.mb_class else None


def _specialties(c):
    return [f for f in _list(c.features) if isinstance(f, dict)][:2]


def reroll_specialties(character, dice, name=None):
    """One by name, or both: once for each time the Scum got better after the first (p.48)."""
    _alive(sheet(character))
    cls = _cls(character)
    last = PlayLog.objects.filter(  # `data` is server-only, so it can't be forged
        game="mork-borg", character_id=character.pk, data__has_key="reroll").first()
    if not (creation.extra_specialty(cls) and last and last.data["reroll"]):
        raise ValidationError({"detail": "No specialty reroll: get better first."})
    features = _specialties(character)
    keep = [] if name is None else [f for f in features if f.get("name") != name]
    if name is not None and len(keep) == len(features):
        raise ValidationError({"name": "No such specialty."})
    features = creation.roll_specialties(cls, keep, dice=dice)
    names = ", ".join(str(f.get("name")) for f in features)
    entry = _entry("better", f"Specialties now: {names}.", "good")
    return {"features": features}, {"features": features}, {**entry, "data": {"reroll": False}}


def read_scroll(character, dice, scroll):
    s = sheet(character)
    _alive(s)
    blocked = rules.can_use_powers(s)  # p.24
    if blocked:
        raise ValidationError({"detail": blocked})
    # p.34: at most Presence + d4 uses a day
    uses = _num(character.powers_today, 0, max(0, s["presence"] + 4))
    if not uses:
        raise ValidationError({"detail": "No Power uses left today."})
    if scroll >= len(s["scrolls"]):
        raise ValidationError({"scroll": "No such scroll."})
    row = _map(s["scrolls"][scroll])
    r = rules.read_scroll(s, dice=dice)
    text = f"{_text(row.get('name'))}: {_describe(s, r)}"
    if r["success"]:
        patch = {"powers_today": uses - 1}
        text += f" → {str(row.get('effect') or '')[:255]}"
    else:  # p.34: no use spent; the HP lost can leave you Broken (p.29)
        hp, broken, line = _reach(s, s["hp"] - r["hpLost"], dice)
        patch = {"powers_today": uses, "hp": hp}
        r = {**r, "hp": hp, "broken": broken}
        text += (f" → it fails, you lose {r['hpLost']} HP and are dizzy for an hour "
                 f"(Powers fail in the worst way).{line}")
    return r, patch, _entry("powers", text, _good(r))


# ---------------------------------------------------------------- creation; nothing is saved or logged

def _roll_name(names, dice):
    if not names:
        raise ValidationError({"name": "Name table not loaded; run load_game_data."})
    return creation.random_name(names, dice=dice)


def roll_draft(dice, kind, mb_class=None, name="", description="", image=""):
    """A new wretch to look at before saving (p.18-28). "class" rolls the d6
    for an optional class first (p.46); "character" takes the class picked;
    "name" rolls only a name (Frontpapers I)."""
    if kind == "name":
        return _roll_name(list(models.TableEntry.objects.filter(table="names").values()), dice)
    classes = list(models.CharacterClass.objects.values())
    if kind == "class":
        number = creation.roll_class(dice=dice)
        cls = next(c for c in classes if c["number"] == number)
    else:
        cls = next((c for c in classes if c["id"] == mb_class), None)
        if cls is None:
            raise ValidationError({"mb_class": "No such class."})
    ref = {"items": list(models.Item.objects.values()),
           "scrolls": list(models.Scroll.objects.values()),
           "tables": list(models.TableEntry.objects.values())}
    draft = creation.create_character(ref, cls, dice=dice)
    # p.19: name your character if you wish; a blank one rolls on the name table
    if not name:
        names = [e for e in ref["tables"] if e["table"] == "names"]
        name = _roll_name(names, dice)["name"]
    draft.update(name=name, description=description, image=image)
    return draft
