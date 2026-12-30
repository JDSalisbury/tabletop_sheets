"""Gamma World power and item text: parsed, broken into sections and filled in
with a character's numbers. Ported from the frozen config/encounter.js. Pure
Python, no Django. Traits and trait rules live in encounter.py.

Page numbers are the book's printed ones (PDF page = printed + 1).

Same conventions as encounter.py: today's behavior is kept even where it differs
from the book (see RF-133), JS NaN comes back as None, a JS TypeError is a
TypeError and returned dicts keep the JS key names.
"""
import math
import re
from itertools import islice

from games.gamma_world.domain.character import _get, _num, _out, _str, _truthy
from games.gamma_world.domain.encounter import _capped, _json, _mod, _n0, _or, parse_dice

# Damage type keywords (p.24)
DAMAGE_TYPES = (
    "acid",
    "cold",
    "electricity",
    "fire",
    "force",
    "laser",
    "necrotic",
    "physical",
    "poison",
    "psychic",
    "radiation",
    "sonic",
)

_ABILITIES = {
    "str": "strength",
    "con": "constitution",
    "dex": "dexterity",
    "int": "intelligence",
    "wis": "wisdom",
    "cha": "charisma",
}

# what \s and trim() take in JS; Python's own sets differ
_SPACE = (
    "\t\n\v\f\r \xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008"
    "\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)


def _re(pattern, flags=re.IGNORECASE):
    """A JS regex without /u: ASCII \\d, \\w, \\b and case folding, JS \\s."""
    # [\s-] is the one place \s sits inside a class
    pattern = pattern.replace(r"[\s-]", f"[{_SPACE}-]").replace(r"\s", f"[{_SPACE}]")
    return re.compile(pattern, flags | re.ASCII)


def _strip(s):
    return s.strip(_SPACE)


def _text(v):
    if not isinstance(v, str):
        raise TypeError("not a string")
    return v


def _ability(word):
    """Any word starting like an ability names it."""
    return _ABILITIES.get(word[:3].lower())


def _js(n):
    """`${n}` for a number."""
    if n != n:
        return "NaN"
    if math.isinf(n):
        return "Infinity" if n > 0 else "-Infinity"
    return _str(n)


def _signed(n):
    return f"+{_js(n)}" if n >= 0 else _js(n)


# ---- power text (p.24, 26-27) ----

# Some of these patterns backtrack quadratically, so parse_power and fill_numbers
# cut their input to this length (the longest fixture field is 802 chars)
_MAX_TEXT = 2000

_NAME_SPLIT = _re(r"\s+-\s+")
_FREQUENCY = _re("at-?will|en[c]?ounter|daily")
_ABILITY_WORD = (
    "STR|CON|DEX|INT|WIS|CHA"
    "|Strength|Constitution|Dexterity|Intelligence|Wisdom|Charisma"
)
_ACTION = _re(
    r"\b(standard|move|minor|free)\s*action"
    r"|immediate\s+(reaction|interrupt)"
    r"|opportunity\s+action"
)
_WEAPON = _re(r"\bweapon\b")
_ATTACK = _re(r"attack:\s*([a-z]+)[^.]*?vs\.?\s*([a-z]+)")
_ATTACK_LEVEL = _re(r"attack:(?:\s*|[^.]*?\+\s*)(lvl|your level)")
_ATTACK_BONUS = _re(r"attack:[^.]*?\+\s*(\d+)(?=\s*(?:\+|vs))")  # "your level + 6" (p.18)
_ATTACK_ACCURACY = _re(r"attack:[^.]*?accuracy[^.]*?vs")
# [W] is the weapon's damage die (p.27); the data also writes 1(W) and [1W]
_WEAPON_DIE = r"\d*\s*\[w\]|\d*\s*\(w\)|\[\d*\s*w\]"
# dice, or a flat hit that starts with an ability modifier or the level (p.27)
_HIT = _re(
    r"hit:\s*(?:\([^)]*\)\s*)?"
    rf"(?:(\d+\s*d\s*\d+|{_WEAPON_DIE})|(?=(?:{_ABILITY_WORD})[\s-]*mod|your level|lvl\b))"
    r"([^.]*)"
)
_W = _re(_WEAPON_DIE)
# a term is added with "+", "=", "plus", or directly after the dice
_TERM = r"(?:^\s*|[+=]\s*|\bplus\s+)"
_HIT_ABILITY = _re(_TERM + r"([a-z]+)[\s-]*mod")
_HIT_LEVEL_TIMES = _re(r"(\d)\s*x\s*(lvl|your level)|twice your level")
_HIT_LEVEL = _re(_TERM + r"(lvl|your level)")
_MISS_HALF = _re(r"miss:\s*half (?:damage|dmg)")
_DEFENSES = {"ac": "AC", "for": "FORT", "ref": "REF", "wil": "WILL"}


def _parse_hit(h):
    rest = h[2]
    abil = _HIT_ABILITY.search(rest)
    mult = _HIT_LEVEL_TIMES.search(rest)
    weapon = bool(h[1] and _W.search(h[1]))
    if mult:
        level_times = int(mult[1] or 0) or 2
    else:
        level_times = 1 if _HIT_LEVEL.search(rest) else 0
    hit = {
        "dice": "weapon" if weapon else parse_dice(h[1]),
        "weaponTimes": (_capped(re.sub("[^0-9]", "", h[1]) or "0", 10) or 1) if weapon else 0,
        "ability": _ability(abil[1]) if abil else None,
        "levelTimes": level_times,
    }
    if abil and not hit["ability"]:
        del hit["ability"]  # "LUCK-MOD": undefined in the JS
    return hit


def parse_power(text=None):
    """Reads a power's text: name, frequency (the first keyword, p.24), action type (p.17, 24),
    attack (p.26) and hit (p.27); a second Hit line is "hit2". Text past _MAX_TEXT chars is dropped."""
    t = _text(text)[:_MAX_TEXT] if _truthy(text) else ""
    name = _strip(_NAME_SPLIT.split(t)[0])
    often = _FREQUENCY.search(_NAME_SPLIT.split(t, maxsplit=1)[-1])
    word = often[0][:2].lower() if often else "at"
    frequency = {"at": "at-will", "en": "encounter", "da": "daily"}[word]
    act = _ACTION.search(t)
    # the Weapon keyword (before the action type) adds weapon accuracy (p.24)
    weapon_keyword = bool(act and _WEAPON.search(t[: act.start()]))
    if not act:
        action = "standard"
    elif act[1]:
        action = act[1].lower()
    else:
        action = "immediate" if act[2] else "opportunity"

    attack = None
    atk = _ATTACK.search(t)
    # some attacks are "your level + N" with no ability (p.18)
    if atk and (_ability(atk[1]) or atk[1].lower() in ("your", "lvl")):
        attack = {
            "ability": _ability(atk[1]),
            "level": bool(_ATTACK_LEVEL.search(t)),
            # weapon powers add the weapon's accuracy (p.18, 31)
            "accuracy": weapon_keyword or bool(_ATTACK_ACCURACY.search(t)),
            "vs": _DEFENSES.get(atk[2].lower()[:3]) or atk[2],
        }
        fixed = _ATTACK_BONUS.search(t)
        if fixed:
            attack["bonus"] = _capped(fixed[1])

    hits = [_parse_hit(h) for h in islice(_HIT.finditer(t), 2)]
    # half damage on a miss (p.27)
    miss_half = bool(_MISS_HALF.search(t))
    return {
        "name": name,
        "frequency": frequency,
        "action": action,
        "attack": attack,
        "hit": hits[0] if hits else None,
        "missHalf": miss_half,
        "text": t,
        **({"hit2": hits[1]} if len(hits) > 1 else {}),
    }


# ---- basic attacks (p.74-75) ----

_PAIRS = {"str": ("strength", "constitution"), "dex": ("dexterity", "intelligence")}
_GUN = re.compile("gun")
_STR_PAIR = _re("str|con")

# Unarmed attacks (p.74)
_UNARMED = (
    {"name": "Quick unarmed attack", "pair": "dex", "accuracy": 3,
     "dice": {"count": 1, "sides": 4}, "bonus": 0},
    {"name": "Powerful unarmed attack", "pair": "str", "accuracy": 2,
     "dice": {"count": 1, "sides": 8}, "bonus": 0},
)


def _weapon(w):
    return {
        "name": _or(_get(w, "name"), "Weapon"),
        "gun": bool(_GUN.search(_str(_or(_get(w, "category"), "")))),
        "range": _or(_get(w, "range"), ""),
        "pair": "str" if _STR_PAIR.search(_str(_or(_get(w, "ability_modifier"), ""))) else "dex",
        "accuracy": _n0(_get(w, "accuracy")),
        "dice": parse_dice(_get(w, "dice")) or {"count": 1, "sides": 8},
        "bonus": _n0(_get(w, "bonus")),
    }


def basic_attacks(char):
    """Basic attack with each equipped weapon (p.75), or unarmed (p.74) if none
    is. The better ability of the pair is used for attack and damage (p.75)."""
    weapons = [w for w in _or(_get(char, "weapons"), []) if _truthy(_get(w, "equipped"))]
    attacks = [_weapon(w) for w in weapons] or _UNARMED
    lvl = _num(_get(char, "lvl"))
    out = []
    for w in attacks:
        a, b = _PAIRS[w["pair"]]
        abil = a if _mod(char, a) >= _mod(char, b) else b
        mod = _mod(char, abil)
        accuracy, bonus, dice = w["accuracy"], w["bonus"], w["dice"]
        extra = f" + {_js(bonus)}" if _truthy(bonus) else ""
        out.append(
            {
                "name": f"Basic attack: {_str(w['name'])}",
                "frequency": "at-will",
                "action": "standard",
                "basic": True,
                "gun": w.get("gun", False),
                "range": _or(w.get("range"), ""),
                "attackBonus": _out(mod + lvl + accuracy),
                "accuracy": _json(accuracy),
                "vs": "AC",
                "damage": {"dice": dict(dice), "flat": _out(mod + lvl + bonus)},
                "text": (
                    f"Attack: {abil[:3].upper()} {_signed(mod)} + LVL {_js(lvl)}"
                    f" + accuracy {_js(accuracy)} vs. AC."
                    f" Hit: {dice['count']}d{dice['sides']} {_signed(mod)}"
                    f" + LVL {_js(lvl)}{extra}"
                    f" physical damage ({a[:3].upper()}/{b[:3].upper()} weapon)."
                ),
            }
        )
    return out


def _weapon_attack(char, weapon=0):
    """What a weapon power is delivered with (p.24, 74): `weapon` picks one of
    basic_attacks(char), the equipped weapons or else the two unarmed attacks."""
    return basic_attacks(char)[weapon]


def _damage(char, hit, lvl, weapon):
    dice = _get(hit, "dice")
    # [W]: the weapon's dice, that many times (p.27)
    if dice == "weapon":
        die = _weapon_attack(char, weapon)["damage"]["dice"]
        times = _num(_get(hit, "weaponTimes"))
        dice = {"count": _out(die["count"] * times), "sides": die["sides"]}
    ability = _get(hit, "ability")
    flat = _mod(char, ability) if _truthy(ability) else 0
    damage = {"flat": _out(flat + lvl * _num(_get(hit, "levelTimes")))}
    if "dice" in hit or dice is None:
        damage["dice"] = dice
    return damage


def power_numbers(char, power, weapon=0):
    """Attack bonus and damage numbers for a parsed power (p.18, 26-27, 31)."""
    lvl = _num(_get(char, "lvl"))
    out = {}
    attack = _get(power, "attack")
    if _truthy(attack):
        ability = _get(attack, "ability")
        total = _mod(char, ability) if _truthy(ability) else 0
        total += _n0(_get(attack, "bonus"))
        total += lvl if _truthy(_get(attack, "level")) else 0
        if _truthy(_get(attack, "accuracy")):
            total += _num(_weapon_attack(char, weapon)["accuracy"])
        out["attackBonus"] = _out(total)
    for key, out_key in (("hit", "damage"), ("hit2", "damage2")):
        hit = _get(power, key)
        if _truthy(hit):
            out[out_key] = _damage(char, hit, lvl, weapon)
    return out


# ---- numbers filled into the text ----

# Pieces of rules text that stand for one of the character's numbers
_TOKEN = _re(
    "|".join(
        (
            r"(\d)\s*x\s*(?:LVL|your level)",  # 2x LVL
            "twice your level",
            rf"({_ABILITY_WORD})(?:[\s-]*MOD\b|\s+modifier)",  # CON-MOD, Strength modifier
            rf"\b({_ABILITY_WORD})\b",  # CON in "CON + LVL" is the modifier (p.26)
            r"\baccuracy\b",  # weapon accuracy (p.31)
            r"\bLVL\b|your level",
            r"(\d*)\s*(?:\[W\]|\(W\))|\[(\d+)\s*W\]",  # weapon dice (p.27)
        )
    )
)
_TWICE = _re("^twice")
_ACCURACY = _re("^accuracy$")


def fill_numbers(char, line, weapon=0):
    """A rules line as plain text and {text, value, label} pieces holding this
    character's numbers. Text past _MAX_TEXT chars is dropped."""
    line = _text(line)[:_MAX_TEXT]
    lvl = _num(_get(char, "lvl"))
    out, last = [], 0
    for m in _TOKEN.finditer(line):
        if m.start() > last:
            out.append({"text": line[last : m.start()]})
        whole = m[0]
        times, mod_word, bare_word, before_w, inside_w = m.groups()
        word = mod_word or bare_word
        if times or _TWICE.search(whole):
            n = int(times or 0) or 2
            piece = {"label": f"{n}×LVL", "value": _out(n * lvl)}
        elif word:
            name = _ability(word)
            piece = {"label": name[:3].upper(), "value": _mod(char, name), "signed": True}
        elif _ACCURACY.search(whole):
            piece = {"label": "ACC", "value": _weapon_attack(char, weapon)["accuracy"], "signed": True}
        elif _W.search(whole):
            n = int(before_w or inside_w or 0) or 1
            dice = _weapon_attack(char, weapon)["damage"]["dice"]
            value = f"{_js(n * dice['count'])}d{dice['sides']}"
            piece = {"label": f"{n}[W]", "value": value}
        else:
            piece = {"label": "LVL", "value": _out(lvl)}
        out.append({**piece, "text": whole})
        last = m.end()
    if last < len(line):
        out.append({"text": line[last:]})
    return out


# ---- sections (p.24, 26-27) ----

_SECTION = _re(
    r"\b(Requirement|Trigger|Target|Attack|Hit|Miss|Effect|Special|Sustain\s+\w+"
    r"|Aftereffect)s?:"
)
_NUMBERED = ("attack", "hit", "miss")
_SPACES = _re(r"\s+")
_SEPARATORS = re.compile("[•,]")


def describe_power(char, text=None, weapon=0):
    """A power's text broken into a header and labeled sections for display."""
    power = parse_power(text)
    t = power["text"]
    marks = list(_SECTION.finditer(t))
    head = _strip(t[: marks[0].start()] if marks else t)
    sections = []
    for i, m in enumerate(marks):
        label = _SPACES.sub(" ", m[1]).lower()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(t)
        body = _strip(t[m.end() : end]).removesuffix(".")
        parts = fill_numbers(char, body, weapon) if label in _NUMBERED else [{"text": body}]
        sections.append({"label": label, "parts": parts})

    # header: "NAME - Encounter • Bio, Physical Standard Action Close burst 2"
    after_name = head.partition(" - ")[2]
    action = _ACTION.search(after_name)
    before = after_name[: action.start()] if action else after_name
    keywords = _SEPARATORS.sub(" ", _FREQUENCY.sub("", before, count=1))

    return {
        **power,
        **power_numbers(char, power, weapon),
        "name": power["name"] or head,
        "actionLabel": action[0] if action else "",
        "keywords": [k for k in _SPACES.split(keywords) if k],
        "range": _strip(after_name[action.end() :]) if action else "",
        "sections": sections,
        "plain": not marks and not after_name,  # e.g. a critical benefit sentence
    }
