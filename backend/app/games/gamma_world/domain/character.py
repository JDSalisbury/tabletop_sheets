"""Gamma World character, level-up and creation rules, ported from the frozen JS
(config.js, catalog.js, createGWC.js). Pure Python, no Django.

Pages are the book's. Anything the JS took a `random` for takes a keyword-only
`dice: Dice` here. Today's behavior is kept, including where it differs from the
book. JS NaN comes back as None (what JSON makes of it), a JS TypeError is a
TypeError, and a key the JS would leave undefined is left out.
"""
import math
import re

from kernel.domain.dice import Dice

# ---- JS value semantics ----

_MISSING = object()  # JS undefined, where it differs from null

_DECIMAL = re.compile(r"[+-]?(Infinity|(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?)", re.ASCII)
_RADIX = re.compile(r"0([xX][0-9a-fA-F]+|[bB][01]+|[oO][0-7]+)")


def _get(obj, key):
    """obj.key"""
    if obj is None or obj is _MISSING:
        raise TypeError(f"cannot read {key!r} of null or undefined")
    return obj.get(key, _MISSING) if isinstance(obj, dict) else _MISSING


def _num(v):
    """Number(v)"""
    if v is None:
        return 0
    if isinstance(v, (int, float)):
        return int(v) if isinstance(v, bool) else v
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return 0
        if _RADIX.fullmatch(s):
            return int(s, 0)
        return float(s) if _DECIMAL.fullmatch(s) else math.nan
    return math.nan


def _out(n):
    """A number as JSON.stringify would write it."""
    if not math.isfinite(n):
        return None
    return int(n) if n == int(n) else n


def _truthy(v):
    if v is _MISSING or v is None or v == "":
        return False
    if isinstance(v, (int, float)):
        return v == v and v != 0
    return True  # arrays and objects are truthy even when empty


def _str(v):
    """String(v), for the values a character holds."""
    if v is _MISSING:
        return "undefined"
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _add(a, b):
    """a + b: a string on either side concatenates."""
    if isinstance(a, str) or isinstance(b, str):
        return _str(a) + _str(b)
    return (math.nan if a is _MISSING else _num(a)) + (math.nan if b is _MISSING else _num(b))


def _lower_trim(v):
    """v.toLowerCase().trim()"""
    if not isinstance(v, str):
        raise TypeError("not a string")
    return v.lower().strip()


def _trim(v):
    if not isinstance(v, str):
        raise TypeError("not a string")
    return v.strip()


# ---- abilities, hit points (p.31, 59) ----


def stats_roll(*, dice: Dice):
    """An unassigned ability score: 3d6 (p.30, 59)."""
    return dice.nd(3, 6)


def ability_mod(ability):
    """(score - 10) / 2 rounded down; zero is the string "0" (p.59)."""
    mod = _out(_num(ability) - 10)
    if mod is None:
        return None
    mod //= 2
    return "0" if mod == 0 else int(mod)


def set_start_hp(con):
    """12 + Constitution score, not modifier (p.31)."""
    return _out(12 + _num(con))


def _max_hp(con, lvl):
    return 12 + _num(con) + 5 * (_num(lvl) - 1)


def max_hp(char):
    """Start HP, +5 per level gained (p.31, 32)."""
    return _out(_max_hp(_get(char, "constitution"), _get(char, "lvl")))


def bloodied(char):
    """Half the maximum, rounded down (p.31)."""
    hp = max_hp(char)
    return None if hp is None else int(hp // 2)


# ---- skills, overcharge (p.34, 59-60) ----

# Skill Bonus Table, in d10 order (p.60)
SKILLS = (
    {"name": "acrobatics", "ability": "dexterity"},
    {"name": "athletics", "ability": "strength"},
    {"name": "conspiracy", "ability": "intelligence"},
    {"name": "insight", "ability": "wisdom"},
    {"name": "interaction", "ability": "charisma"},
    {"name": "mechanics", "ability": "intelligence"},
    {"name": "nature", "ability": "wisdom"},
    {"name": "perception", "ability": "wisdom"},
    {"name": "science", "ability": "intelligence"},
    {"name": "stealth", "ability": "dexterity"},
)


# p.30 makes a doubled origin Engineered Human; by user ruling create_character
# rerolls instead. Sheets that already hold it keep its rules: the row has one of
# its two +4 skills (Interaction), skill_totals adds the other (p.56, 60).
ENGINEERED_HUMAN = "Engineered Human"


def is_engineered_human(char, *fields):
    return any(_get(char, f) == ENGINEERED_HUMAN for f in fields or
               ("origin1_first", "origin2_second"))


def skill_totals(char, choice_skill=None):
    """Level + key ability modifier + every bonus to that skill (p.60).
    An origin's "Choice" skill (A.I.) goes to `choice_skill`, the one the player
    picked (user ruling); without it, it counts for nothing."""
    out = []
    for skill in SKILLS:
        bonus = 0
        for n in (1, 2, 3):
            name = _get(char, f"skill{n}")
            name = _lower_trim(name if _truthy(name) else "")
            if name == "choice":
                name = _lower_trim(choice_skill or "")
            if name == skill["name"]:
                mod = _get(char, f"skill{n}_mod")
                bonus += _num(mod) if _truthy(mod) else 0
        if skill["name"] == "science" and is_engineered_human(char):  # p.56
            bonus += 4
        score = (_num(_get(char, skill["ability"])) - 10) / 2
        mod = math.floor(score) if math.isfinite(score) else score
        total = _num(_get(char, "lvl")) + mod + bonus
        out.append({**skill, "bonus": _out(bonus), "mod": _out(mod), "total": _out(total)})
    return out


def _ge(a, b):
    """a >= b"""
    if isinstance(a, str) and isinstance(b, str):
        return a >= b
    return _num(a) >= _num(b)


def compare_two(a, b):
    """The better of two modifiers, for defenses (p.31)."""
    return a if _ge(a, b) else b


def add_to_compare_two(a, b, c):
    """Better of a and b, plus c (p.31). Numbers are added, never joined."""
    return _out(_num(compare_two(a, b)) + _num(c))


def compare_three_skills(skill1, skill2, skill3):
    """Two origin skills and one random skill, +4 each; repeats stack (p.60).
    Strings only."""
    out = {
        "skill1mod": 0,
        "skill2mod": 0,
        "skill3mod": 0,
        "skill1ability": "",
        "skill2ability": "",
        "skill3ability": "",
    }

    def give(slot, skill, mod):
        out[f"skill{slot}mod"] = mod
        out[f"skill{slot}ability"] = skill

    if skill1 == skill2 == skill3:
        give(1, skill1, 12)
    elif skill1 == skill2:
        give(1, skill1, 8)
        give(3, skill3, 4)
    elif skill1 == skill3:
        give(1, skill1, 8)
        give(2, skill2, 4)
    elif skill2 == skill3:
        give(2, skill2, 8)
        give(1, skill1, 4)
    else:
        give(1, skill1, 4)
        give(2, skill2, 4)
        give(3, skill3, 4)
    return out


def ability_scores(prime, second, *, dice: Dice):
    """18 in the primary origin's ability, 16 in the secondary's, 20 if they are
    the same; the rest are 3d6, rolled in the order STR, CON, DEX, INT, WIS,
    CHA (p.59). Names are read in any case."""
    abilities = dict.fromkeys(("STR", "CON", "DEX", "INT", "WIS", "CHA"), 0)
    if not (isinstance(prime, str) and isinstance(second, str)):
        raise TypeError("ability names must be strings")
    prime, second = prime.upper(), second.upper()
    if prime == second:
        abilities[prime] = 20
    else:
        abilities[prime] = 18
        abilities[second] = 16
    for name in ("STR", "CON", "DEX", "INT", "WIS", "CHA"):  # p.59
        if abilities[name] == 0:
            abilities[name] = stats_roll(dice=dice)
    return abilities


def over_charge(ob1, ob2):
    """The overcharge sources, listed once if both origins share one. The book
    counts only the primary origin's (p.34); the JS keeps both. Strings only."""
    return {"overChargeBonus1": ob1, "overChargeBonus2": "" if ob1 == ob2 else ob2}


# ---- levels and powers (p.23, 32-34, 67) ----

# Character Advancement Table (p.32)
ADVANCEMENT = tuple(
    {"level": level, "xp": xp, "benefit": benefit, "alpha": alpha}
    for level, xp, benefit, alpha in (
        (1, 0, "Origin traits, novice power for each origin", 1),
        (2, 500, "Critical hit benefit", 1),
        (3, 1000, "Origin utility power", 1),
        (4, 2000, "Second Alpha Mutation", 2),
        (5, 3000, "Origin expert power", 2),
        (6, 4000, "Second critical hit benefit", 2),
        (7, 5000, "Second utility power", 2),
        (8, 6500, "Third Alpha Mutation", 3),
        (9, 8500, "Second expert power", 3),
        (10, 10000, "Uber feature", 3),
    )
)


def advancement_for(level):
    """The advancement table row for a level (p.32)."""
    n = _num(level)
    return next((dict(a) for a in ADVANCEMENT if a["level"] == n), None)


# Uber features (p.33). Characters store the whole string, so it must match the JS.
UBER_FEATURES = (
    "Choose one of your origin expert powers. You can use that power one additional time each encounter.",
    "At the end of each encounter, you can automatically succeed on one Omega Charge check.",
    "At the end of each encounter, you can choose one of your readied Alpha Mutation cards. You don't discard that card, and it remains readied for your next encounter.",
)

# Pick one of the two origins' options at `first` level, get the other one at
# `second` level (p.32, 34)
POWER_PICKS = tuple(
    {"name": name, "first": first, "second": second, "fields": fields, "options": options}
    for name, first, second, fields, options in (
        ("Critical hit benefit", 2, 6,
         ("critical_choice_lvl_2", "critical_choice_lvl_6"), ("critical1", "critical2")),
        ("Utility power", 3, 7,
         ("utility_choice_lvl_3", "utility_choice_lvl_7"), ("utility_1", "utility_2")),
        ("Expert power", 5, 9,
         ("expert_choice_lvl_5", "expert_choice_lvl_9"), ("expert_1", "expert_2")),
    )
)


def _other(char, options, taken):
    """The text of the origin option that is not `taken`."""
    texts = (_get(char, o) for o in options)
    return next((t for t in texts if t != taken), _MISSING)


def pick_patch(char, pick, choice, level):
    """Fields to save for a first pick; the second slot gets the other origin's
    option once the level allows it (p.32, 34)."""
    patch = {pick["fields"][0]: choice}
    if _num(level) >= pick["second"]:
        other = _other(char, pick["options"], choice)
        if other is not _MISSING:
            patch[pick["fields"][1]] = other
    return patch


def _next_level(char):
    return _num(_get(char, "lvl")) + 1


def level_up_pick(char):
    """The pick involved in going up one level: first at 2/3/5, the automatic
    second at 6/7/9 (p.32)."""
    level = _next_level(char)
    return next((dict(p) for p in POWER_PICKS if level in (p["first"], p["second"])), None)


def level_up_patch(char, choice=None, uber=None):
    """Everything that changes on going up a level. Leveling follows an extended
    rest, which restores all hit points (p.23, 32)."""
    level = _next_level(char)
    patch = {"lvl": _out(level), "hp": _out(_max_hp(_get(char, "constitution"), level))}
    if level == 10 and _truthy(uber):  # p.33
        patch["uber_feature"] = uber
    pick = level_up_pick(char)
    if pick:
        saved = _get(char, pick["fields"][0])
        chosen = saved if _truthy(saved) else choice
        if _truthy(chosen):
            patch.update(pick_patch(char, pick, chosen, level))
    return patch


def unlocked_powers(char):
    """Power texts held at the character's level: novice powers, then each
    unlocked critical/utility/expert pick (p.32, 34)."""
    lvl = _num(_get(char, "lvl"))
    lvl = lvl if _truthy(lvl) else 1
    found = [{"kind": "Novice", "text": _get(char, f"novice_{n}")} for n in (1, 2)]
    for pick in POWER_PICKS:
        first = _get(char, pick["fields"][0])
        if not _truthy(first):
            continue
        kind = pick["name"].split(" ")[0]
        if lvl >= pick["first"]:
            found.append({"kind": kind, "level": pick["first"], "text": first})
        if lvl >= pick["second"]:
            second = _get(char, pick["fields"][1])
            if not _truthy(second):
                second = _other(char, pick["options"], first)
            found.append({"kind": kind, "level": pick["second"], "text": second})
    return [p for p in found if _truthy(p["text"])]


def discard_alpha(char):
    """End of an encounter: every readied Alpha card is discarded (p.67), except
    one marked Keep with the matching Uber feature (p.33). Slots: p.32."""
    slots = (advancement_for(_get(char, "lvl")) or advancement_for(1))["alpha"]
    kept = None
    if _get(char, "uber_feature") == UBER_FEATURES[2]:
        cards = _get(char, "alpha_mutations")
        cards = cards if _truthy(cards) else []
        if not isinstance(cards, (list, tuple)):
            raise TypeError("alpha_mutations is not a list")
        kept = next(
            (c for c in cards if _truthy(_get(c, "keep")) and _truthy(_get(c, "name"))), None
        )
    out = [
        {"name": "", "text": "", "used": False, "keep": False, "overcharged": False}
        for _ in range(slots)
    ]
    if kept:
        out[0] = {**kept, "used": False, "keep": False, "overcharged": False}
    return out


# ---- junk and starting gear (p.75, 81) ----


def junk_roll(*, dice: Dice):
    """Ancient Junk: two d10s read as "first-second" (p.81)."""
    return f"{dice.die(10)}-{dice.die(10)}"


def starting_gear_rolls(trade_kit=False, *, dice: Dice):
    """1d4 + 1 rolls on Starting Gear, +1 for trading in the explorer's kit. A 1
    is two Ancient Junk rolls, a 20 rolls twice more (p.75)."""
    rolls = dice.die(4) + 1 + (1 if trade_kit else 0)
    results = []
    pending = rolls
    while pending > 0:
        pending -= 1
        d20 = dice.die(20)
        if d20 == 20:
            results.append({"d20": d20, "rollTwice": True})
            pending += 2
        elif d20 == 1:
            results.append({"d20": d20, "junk": [junk_roll(dice=dice), junk_roll(dice=dice)]})
        else:
            results.append({"d20": d20})
    return {"rolls": rolls, "results": results}


def items_for_rolls(results, catalog):
    """Roll results -> catalog items to add to inventory (p.75, 81)."""
    items = []
    for r in results:
        if _truthy(_get(r, "rollTwice")):
            continue
        junk = _get(r, "junk")
        if _truthy(junk):
            if not isinstance(junk, (list, tuple)):
                raise TypeError("junk is not a list")
            for roll in junk:
                item = next(
                    (c for c in catalog
                     if _get(c, "kind") == "junk" and _get(c, "junk_roll") == roll),
                    None,
                )
                if item:
                    items.append(item)
        else:
            d20 = _get(r, "d20")
            item = next((c for c in catalog if _get(c, "starting_roll") == d20), None)
            if item:
                items.append(item)
    return items


def _category(item):
    category = _get(item, "weapon_category")
    return _str(category) if _truthy(category) else ""


def is_melee(item):
    """A melee row of the weapons table (p.74)."""
    return "melee" in _category(item)


def is_ranged(item):
    """A ranged row of the weapons table (p.74)."""
    return "ranged" in _category(item)


# ---- creation (p.30-31, 59-60) ----

# The app's own name list, not from the book
NAMES = (
    "Seymour", "Sandridge", "Janice", "Jasmin", "Cheree",
    "Constantine", "Suzann", "Soucie", "Janie", "Jarrard",
    "Wen", "Wojtowicz", "Catherin", "Class", "Latrina",
    "Liggett", "Stella", "Slick", "Felice", "Forney",
    "Ellan", "Eckhardt", "Lisbeth", "Lares", "Kurtis",
    "Keeley", "Reina", "Roop", "Christene", "Craney",
    "Karole", "Klosterman", "Laverna", "Larocque", "Ehtel",
    "Esquer", "Dino", "Daily", "Spencer", "Samson",
)


def random_name(*, dice: Dice):
    """A name from the list; players can type their own instead."""
    return dice.pick(NAMES)


def create_character(primary, secondary, origins=(), *, dice: Dice):
    """A level 1 character from two origin rows (p.30). Draws the name, then the
    random +4 skill (p.60), then the ability scores. Defenses are 10 plus the
    origin bonuses; level and ability modifiers are not stored (p.31).

    User ruling, deviates from p.30: the same origin twice rerolls the second
    from `origins` until it differs. Engineered Human is never produced."""
    origin = _get(primary, "origin")
    if origin == ENGINEERED_HUMAN:
        raise ValueError("Engineered Human is never produced")

    def rejected(row):
        name = _get(row, "origin")
        return name == ENGINEERED_HUMAN or (_truthy(origin) and name == origin)

    if rejected(secondary):
        if all(map(rejected, origins)):
            raise ValueError("a doubled origin needs other origins to reroll from")
        while rejected(secondary):
            secondary = dice.pick(origins)
    name = random_name(dice=dice)
    skill = dice.pick(SKILLS)["name"]
    skills = compare_three_skills(
        _lower_trim(_get(primary, "skill")), _lower_trim(_get(secondary, "skill")), skill
    )
    ocb = over_charge(_trim(_get(primary, "bonus")), _trim(_get(secondary, "bonus")))
    score = ability_scores(
        _trim(_get(primary, "ability")), _trim(_get(secondary, "ability")), dice=dice
    )

    def defense(key):
        total = _add(_add(_get(primary, key), _get(secondary, key)), 10)
        return total if isinstance(total, str) else _out(total)

    char = {
        "name": name,
        "origin1_first": _get(primary, "origin"),
        "origin2_second": _get(secondary, "origin"),
        "hp": set_start_hp(score["CON"]),
        "constitution": score["CON"],
        "strength": score["STR"],
        "wisdom": score["WIS"],
        "dexterity": score["DEX"],
        "charisma": score["CHA"],
        "intelligence": score["INT"],
        "skill1_mod": skills["skill1mod"],
        "skill1": skills["skill1ability"],
        "skill2_mod": skills["skill2mod"],
        "skill2": skills["skill2ability"],
        "skill3_mod": skills["skill3mod"],
        "skill3": skills["skill3ability"],
        "overcharge_bonus1": ocb["overChargeBonus1"],
        "overcharge_bonus2": ocb["overChargeBonus2"],
        "ac": defense("ac"),
        "fort": defense("fort"),
        "ref": defense("ref"),
        "will": defense("will"),
        "defense1": _get(primary, "defense"),
        "defense2": _get(secondary, "defense"),
        "defense_ability1": _get(primary, "lvl_1"),
        "defense_ability2": _get(secondary, "lvl_1"),
        "critical1": _get(primary, "lvl_2_or_6"),
        "critical2": _get(secondary, "lvl_2_or_6"),
        "novice_1": _get(primary, "novice"),
        "novice_2": _get(secondary, "novice"),
        "utility_1": _get(primary, "utility"),
        "utility_2": _get(secondary, "utility"),
        "expert_1": _get(primary, "expert"),
        "expert_2": _get(secondary, "expert"),
    }
    return {k: v for k, v in char.items() if v is not _MISSING}
