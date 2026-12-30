"""MÖRK BORG character creation, first ported from the old browser morkborg.js.

Pure Python, no Django. Page numbers are the book's. Reference data is plain
lists/dicts (what /api/mork-borg/ serves): `ref` = {classes, items, scrolls,
tables}, a class is one row of `classes`. A missing key reads as None, which
is JS `undefined` (the JS tests a missing `rules` as the text "undefined",
which no pattern here matches, so None and "" behave the same). One gap: a scroll
row without `effect` gives "effect": None where JS drops the key; fixtures can't
hit it (the column is NOT NULL).
"""
import math
import re

from kernel.domain.dice import Dice  # noqa: F401  (documents the dice= type)

from .rules import ABILITIES, daily_powers

# p.26: 3d6 score -> ability; (highest score in the band, ability)
ABILITY_BANDS = ((4, -3), (6, -2), (8, -1), (12, 0), (14, 1), (16, 2))

BITE = {  # p.46
    "name": "Bite", "damage": "d6", "ranged": False,
    "notes": "DR10 to attack, must be close; 1-2 on d6 the enemy gets a free attack",
}

_PRESENCE = re.compile(r"Presence\s*\+\s*([0-9]+)", re.I)
_AMMO = re.compile(r"with (Presence\+[0-9]+ [A-Za-z0-9_]+)", re.I)
_BASE = re.compile(r"\s*\(.*$")


def _has(pattern, text):
    """JS /pattern/i.test(text); a missing text is "undefined", no match."""
    return bool(re.search(pattern, "" if text is None else str(text), re.I))


def _pick(items, dice):
    """JS list[floor(random()*len)]: always consumes one float."""
    i = math.floor(dice.random() * len(items))
    return items[i] if 0 <= i < len(items) else None


def _pick_distinct(items, count, dice):
    pool = list(items)
    out = []
    while count is not None and len(out) < count and pool:  # JS: n < undefined is false
        out.append(pool.pop(math.floor(dice.random() * len(pool))))
    return out


def _text(row):
    """JS row.text: reading it off a missing row throws."""
    if row is None:
        raise TypeError("no table row")
    return row.get("text")


def ability_from_score(score):
    """3d6 score -> ability, -3 to +3 (p.26). Not a number is NaN, every
    comparison false, so +3."""
    if isinstance(score, (int, float)) and not isinstance(score, bool):
        for top, ability in ABILITY_BANDS:
            if score <= top:
                return ability
    return 3


def roll_table(entries, table, *, dice):
    """One row of a random table, rolled on the table's own die (p.19, 39-43)."""
    rows = [e for e in entries if e.get("table") == table]
    if not rows:
        return None
    highs = [e.get("high") for e in rows]
    if any(h is None for h in highs):  # JS Math.max(undefined) is NaN: rolls, finds nothing
        dice.random()
        return None
    r = dice.die(max(highs))
    for e in rows:
        low = e.get("low")
        if low is not None and low <= r <= e.get("high"):
            return e
    return None


def with_presence(text, presence):
    """"Presence+4 torches" becomes "6 torches" once Presence is known (p.19)."""
    return _PRESENCE.sub(
        lambda m: "NaN" if presence is None else str(presence + int(m[1])), text)


def random_scroll(scrolls, kind, *, dice):
    """A random sacred or unclean scroll (p.34-35)."""
    s = _pick([x for x in scrolls if x.get("kind") == kind], dice)
    return s and {"name": s.get("name"), "kind": s.get("kind"), "effect": s.get("effect")}


def roll_class(*, dice):
    """Optional classes are a d6 (p.46); the number picks the class."""
    return dice.die(6)


def create_character(ref, cls, *, dice):
    """Create a PC (p.19): equipment, weapon and armor, abilities, HP, then Omens.
    `cls` is a class row (the Classless row for no class)."""
    tables = ref.get("tables")
    rules = cls.get("rules")
    illiterate = _has("illiterate", rules)  # p.47
    scrolls = []
    gear_texts = []

    # 1. starting equipment: container, then a roll on each d12 table (p.19)
    container = roll_table(tables, "starting_container", dice=dice)
    if container and container.get("text") != "Nothing":
        gear_texts.append(container.get("text"))
    for table in ("starting_gear_1", "starting_gear_2"):
        row = roll_table(tables, table, dice=dice)
        # illiterate classes reroll scrolls (p.47)
        while illiterate and _has("scroll", _text(row)):
            row = roll_table(tables, table, dice=dice)
        gear = _text(row)
        scroll = re.search(r"random (sacred|unclean) scroll", gear, re.I)  # None gear throws, as in JS
        if scroll:
            scrolls.append(random_scroll(ref.get("scrolls"), scroll[1].lower(), dice=dice))
        else:
            gear_texts.append(gear)
    if _has("plus one random scroll", rules):  # Esoteric Hermit, p.51
        scrolls.append(random_scroll(
            ref.get("scrolls"), "sacred" if dice.random() < 0.5 else "unclean", dice=dice))

    # 2. weapon and armor; without a class a scroll means d6 / d2 (p.20, 24)
    classless = cls.get("number") is None
    scrolled = classless and len(scrolls) > 0

    def table_row(name, n):
        return next((e for e in tables
                     if e.get("table") == name and e.get("low") == n), None)

    weapon_text = _text(table_row(
        "starting_weapon", dice.roll("d6" if scrolled else cls.get("weapon_die"))))
    reroll_heavy = _has("reroll if you receive heavy|reroll heavy", rules)  # Royalty, p.53
    while True:
        armor_text = _text(table_row(
            "starting_armor", dice.roll("d2" if scrolled else cls.get("armor_die"))))
        if not (reroll_heavy and armor_text == "Heavy armor"):
            break

    # 3. abilities: 3d6 unless the class says otherwise; classless characters
    # roll 4d6-drop-lowest for two of them (p.26)
    best = _pick_distinct(ABILITIES, 2 if classless else 0, dice)
    abilities = {}
    class_abilities = cls.get("abilities")
    if class_abilities is None:
        raise TypeError("class has no abilities")  # JS: cls.abilities[a] on undefined
    for a in ABILITIES:
        if a in best:
            rolled = sorted(dice.die(6) for _ in range(4))
            score = rolled[1] + rolled[2] + rolled[3]
        else:
            score = dice.roll(class_abilities.get(a) or "3d6")
        abilities[a] = ability_from_score(score)

    # 4. HP: Toughness + class die, never below 1 (p.28)
    max_hp = max(1, abilities["toughness"] + dice.roll(cls.get("hp_die")))

    def item(name):
        return next((i for i in ref.get("items") if i.get("name") == name), {})

    weapon_name = _BASE.sub("", weapon_text).strip()
    weapon = item(weapon_name)
    weapons = [{
        "name": weapon.get("name") or weapon_name,
        "damage": weapon.get("damage") or "d4",
        "ranged": bool(weapon.get("ranged")),
        "notes": weapon.get("notes") or "",
    }]
    if _has("bite attack", rules):  # Fanged Deserter, p.46
        weapons.append(dict(BITE))

    equipment = [  # a waterskin and d4 days of food (p.18)
        {"name": "Waterskin", "notes": ""},
        {"name": f"{dice.roll('d4')} days of food", "notes": ""},
        *({"name": with_presence(t, abilities["presence"]), "notes": ""} for t in gear_texts),
    ]
    ammo = _AMMO.search(weapon_text)
    if ammo:  # bow and crossbow bring ammo (p.21)
        equipment.append({"name": with_presence(ammo[1], abilities["presence"]), "notes": ""})
    if _has("portable laboratory", rules):  # Occult Herbmaster, p.56
        equipment.append({"name": "Portable laboratory", "notes": ""})
    shield = any(e["name"].startswith("Shield") for e in equipment)  # p.24

    tier = item(armor_text).get("tier") or 0
    features = _pick_distinct(cls.get("features") or [], cls.get("features_count"), dice)

    def text(table):
        return (roll_table(tables, table, dice=dice) or {}).get("text") or ""

    out = {"name": ""}
    if "id" in cls:  # JS drops an undefined id when serialised
        out["mb_class"] = cls["id"]
    out.update(abilities)
    out.update({
        "hp": max_hp,
        "max_hp": max_hp,
        "omens": dice.roll(cls.get("omens_die")),  # p.38
        "silver": dice.roll(cls.get("silver")),  # p.18
        "powers_today": None,  # rolled last, below
        "infected": False,
        "weapons": weapons,
        "armor": {"name": armor_text, "tier": tier, "current_tier": tier},
        "shield": shield,
        "equipment": [e for e in equipment if not e["name"].startswith("Shield")],
        "scrolls": [s for s in scrolls if s],
        "features": features,
    })
    out["traits"] = {  # p.39-43
        "terrible": _pick_distinct(
            [e.get("text") for e in tables if e.get("table") == "terrible_traits"], 2, dice),
        "body": text("broken_bodies"),
        "habit": text("bad_habits"),
        "tale": text("troubling_tales"),
    }
    # p.34: Presence + d4 Power uses; a new PC has the first day's already.
    # Rolled after everything else, so the earlier rolls match the JS vectors.
    out["powers_today"] = daily_powers(out, dice=dice)
    return out


def extra_specialty(cls):
    """Gutterborn Scum (p.48): the first time they get better another specialty
    is rolled; from then on they may reroll one or both of them."""
    return _has("another specialty", (cls and cls.get("rules")) or "")


def roll_specialties(cls, keep, count=2, *, dice):
    """Keep these specialties and roll the rest, never doubling one you keep (p.48)."""
    pool = [f for f in cls.get("features")
            if not any(k.get("name") == f.get("name") for k in keep)]
    return [*keep, *_pick_distinct(pool, count - len(keep), dice)]


def random_name(names, *, dice):
    """A name off the d6 x d8 table (Frontpapers I). `names` is the rows of
    table "names", where low = (d6 - 1) * 8 + d8."""
    d6, d8 = dice.die(6), dice.die(8)
    low = (d6 - 1) * 8 + d8
    return {"name": next(r["text"] for r in names if r["low"] == low), "d6": d6, "d8": d8}
