"""Gamma World encounter combat math, ported from the frozen JS
(config/encounter.js and the halving in AttackRoller.vue). Pure Python, no Django.

Page numbers are the book's printed ones (PDF page = printed + 1).

Same conventions as character.py: today's behavior is kept even where it differs
from the book (see RF-133), JS NaN comes back as None, a JS TypeError is a
TypeError, and a key the JS would leave undefined is left out. JS option objects
are keyword arguments; returned dicts keep the JS key names. Condition,
situation and damage-type names are strings only. A None argument is JS null;
arrays and objects where a number belongs are not mirrored.

traits, trait_rules, SITUATIONS and carrying are here because defenses and speed
need them; the rest of the power text is in powers.py.
"""
import math
import re

from games.gamma_world.domain.character import (
    _MISSING,
    _add,
    _get,
    _num,
    _out,
    _str,
    _truthy,
    ability_mod,
    bloodied as bloodied_value,
    is_engineered_human,
    max_hp,
    unlocked_powers,
)
from kernel.domain.dice import Dice

# ---- JS value semantics ----


def _n0(v):
    """Number(v) || 0"""
    n = _num(v)
    return n if _truthy(n) else 0


def _json(v):
    return _out(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v


def _min(a, b):
    """Math.min, where NaN wins."""
    return math.nan if a != a or b != b else min(a, b)


def _max(a, b):
    """Math.max, where NaN wins."""
    return math.nan if a != a or b != b else max(a, b)


def _or(v, fallback):
    """v || fallback"""
    return v if _truthy(v) else fallback


def _lower(v):
    if not isinstance(v, str):
        raise TypeError("not a string")
    return v.lower()


def _mod(char, ability):
    """Ability modifier as a number; unreadable scores count 0 (p.59)."""
    mod = ability_mod(_get(char, ability))
    return 0 if mod is None else int(mod)


def _lvl(char):
    return _num(_get(char, "lvl"))


# ---- dice (p.18, 27) ----

_DICE = re.compile(r"([0-9]+)\s*d\s*([0-9]+)", re.IGNORECASE)


# Sheet text is player-written: _DICE backtracks quadratically, and a huge number
# would roll without end. Far above anything in the book.
_MAX_TEXT = 2000
_MAX_DICE, _MAX_SIDES, _MAX_NUMBER = 20, 100, 100


def _capped(digits, top=_MAX_NUMBER):
    """A run of digits from sheet text as an int, never above `top`. Only six
    digits are converted: int() refuses a run past 4300."""
    return min(int(digits[:6]), top)


def parse_dice(text=None):
    """ "2d8" -> {count, sides}, or None (p.73). Text past _MAX_TEXT chars is
    dropped, and the numbers are capped."""
    m = _DICE.search(_str(text)[:_MAX_TEXT] if _truthy(text) else "")
    return {"count": _capped(m[1], _MAX_DICE),
            "sides": _capped(m[2], _MAX_SIDES)} if m else None


def d20(*, dice: Dice):
    """(p.18)"""
    return dice.die(20)


def _face(sides, dice):
    if math.isfinite(sides):
        return dice.die(sides)
    dice.random()  # the JS still consumes a float and gets NaN
    return math.nan


def _faces(spec, count, maximum, dice):
    sides = _num(_get(spec, "sides"))
    return [sides if _truthy(maximum) else _face(sides, dice) for _ in range(count)]


def roll_dice(spec, maximum=False, *, dice: Dice):
    """Total of {count, sides}; `maximum` is the critical hit, which scores the
    most the dice can (p.18)."""
    count = _n0(_get(spec, "count"))
    return _out(sum(_faces(spec, math.ceil(count), maximum, dice)))


def roll_each(spec, maximum=False, *, dice: Dice):
    """Each die of {count, sides} (p.18, 27). No spec, no dice: a flat hit."""
    if not _truthy(spec):
        return []
    count = int(_n0(_get(spec, "count")))
    return [_json(f) for f in _faces(spec, count, maximum, dice)]


# ---- gear (p.72, 74, 77) ----

# Weapons table (p.74)
WEAPON_TABLE = tuple(
    {
        "key": key,
        "group": group,
        "name": name,
        "pair": pair,
        "accuracy": accuracy,
        "dice": damage,
        **({"range": f"{squares} squares"} if squares else {}),
    }
    for key, group, name, pair, accuracy, damage, squares in (
        ("light-melee-1h", "Light melee", "One-handed weapon", "Dex/Int", 3, "1d8", 0),
        ("light-melee-2h", "Light melee", "Two-handed weapon", "Dex/Int", 3, "1d12", 0),
        ("heavy-melee-1h", "Heavy melee", "One-handed weapon", "Str/Con", 2, "1d10", 0),
        ("heavy-melee-2h", "Heavy melee", "Two-handed weapon", "Str/Con", 2, "2d8", 0),
        ("light-ranged-1h", "Light ranged", "One-handed weapon", "Dex/Int", 3, "1d8", 5),
        ("light-ranged-1h-gun", "Light ranged", "One-handed gun*", "Dex/Int", 4, "1d8", 10),
        ("light-ranged-2h", "Light ranged", "Two-handed weapon", "Dex/Int", 3, "1d12", 10),
        ("light-ranged-2h-gun", "Light ranged", "Two-handed gun*", "Dex/Int", 4, "1d12", 20),
        ("heavy-ranged-1h", "Heavy ranged", "One-handed weapon", "Str/Con", 2, "1d10", 5),
        ("heavy-ranged-1h-gun", "Heavy ranged", "One-handed gun*", "Str/Con", 2, "2d6", 10),
        ("heavy-ranged-2h", "Heavy ranged", "Two-handed weapon", "Str/Con", 2, "2d8", 10),
        ("heavy-ranged-2h-gun", "Heavy ranged", "Two-handed gun*", "Str/Con", 2, "2d10", 20),
    )
)

# Armor bonuses (p.72)
ARMOR_TABLE = {
    "light": {"name": "Light armor", "bonus": 3},
    "heavy": {"name": "Heavy armor", "bonus": 7},
    "shield": {"name": "Shield", "bonus": 1},
}


def _best_armor(pieces):
    top = None
    for g in pieces:
        # a tie between light and heavy goes to heavy (user ruling)
        if top is not None and _num(_get(g, "ac_bonus")) == _num(_get(top, "ac_bonus")):
            heavy = _get(g, "armor_type") == "heavy"
            if heavy != (_get(top, "armor_type") == "heavy"):
                top = g if heavy else top
                continue
        beat = _get(top, "ac_bonus") if top is not None else _MISSING
        if _num(_get(g, "ac_bonus")) > _num(_or(beat, -1)):
            top = g
    return top


def armor_of(char):
    """Only the largest armor bonus and the largest shield bonus count (p.72)."""
    worn = [
        g
        for g in _or(_get(char, "gear"), [])
        if _truthy(_get(g, "equipped")) and _str(_get(g, "armor_type")) in ARMOR_TABLE
    ]
    armor = _best_armor(g for g in worn if g.get("armor_type") != "shield")
    shield = _best_armor(g for g in worn if g.get("armor_type") == "shield")
    out = {
        "type": armor.get("armor_type") if armor is not None else "",
        "armor": _json(_n0(_get(armor, "ac_bonus"))) if armor is not None else 0,
        "shield": _json(_n0(_get(shield, "ac_bonus"))) if shield is not None else 0,
        "name": _get(armor, "name") if armor is not None else "",
    }
    if out["name"] is _MISSING:
        del out["name"]
    return out


def carrying(char):
    """Normal load is Strength x 10, lift x2, drag x5 (p.77). The book gives no
    item weights, so only items with one filled in count."""
    normal = _n0(_get(char, "strength")) * 10

    def load(key, per_quantity):
        return sum(
            _n0(_get(i, "weight"))
            * (_or(_num(_get(i, "quantity")), 1) if per_quantity else 1)
            for i in _or(_get(char, key), [])
        )

    total = load("inventory_items", True) + load("gear", False) + load("weapons", False)
    shown = math.floor(total * 10 + 0.5) / 10 if math.isfinite(total) else total
    return {
        "total": _out(shown),
        "normal": _out(normal),
        "lift": _out(normal * 2),
        "drag": _out(normal * 5),
        "status": "over" if total > normal * 2 else "heavy" if total > normal else "ok",
    }


# ---- origin traits with numbers in them (pp.35-57) ----

_TRAIT_FIELDS = ("defense1", "defense2", "defense_ability1", "defense_ability2")

# Situations a trait can depend on (pp.35-57)
SITUATIONS = {
    "flying": "Flying",
    "telekinesis": "Attacking with telekinesis",
    "outdoors": "Outdoors",
    "underwater": "Underwater",
    "crowded": "Adjacent to 2+ larger creatures",
}


def _re(pattern):
    # JS /i without /u: ASCII case folding, \d and \w
    return re.compile(pattern, re.IGNORECASE | re.ASCII)


def _salvage(n):
    # players can edit the text: anything but a small number is no bonus
    n = {"one": 1, "two": 2, "three": 3}.get(n, n)
    return {"salvageLevel": n if type(n) is int and n < 100 else 0}


# (id, pattern, effect); `n` is the number in the trait text (pp.35-57)
_TRAIT_RULES = tuple(
    (rule_id, _re(pattern), effect)
    for rule_id, pattern, effect in (
        ("conscious-ac-ref", r"while you're conscious, you gain \+(\d+) AC and Ref",
         lambda n: {"defenses": {"AC": n, "REF": n}, "when": "conscious"}),
        ("flying-attack",
         r"flying[^.]*-(\d+) penalty to attack|-(\d+) penalty to attack[^.]*flying",
         lambda n: {"attack": -n, "when": "flying"}),
        ("telekinesis-attack",
         r"-(\d+) penalty to attack rolls of attacks you make using this trait",
         lambda n: {"attack": -n, "when": "telekinesis"}),
        ("underwater", r"while underwater you gain a \+(\d+) to attack, \+(\d+) Reflex",
         lambda n, m: {"attack": n, "defenses": {"REF": m}, "when": "underwater"}),
        ("outdoors",
         r"\+(\d+) bonus to stealth, perception, and saving throws when you are outdoors",
         lambda n: {"saves": n, "skills": {"stealth": n, "perception": n}, "when": "outdoors"}),
        ("crowded-ac",
         r"\+(\d+) to AC when you are adjacent to at least two creatures that are larger",
         lambda n: {"defenses": {"AC": n}, "when": "crowded"}),
        ("no-heavy",
         r"\+(\d+) to your Reflex, AC, and Speed when you are not wearing heavy armor",
         lambda n: {"defenses": {"AC": n, "REF": n}, "speed": n, "when": "not heavy armor"}),
        ("vs-melee-ranged", r"\+(\d+) to your AC and Reflex against melee and ranged attacks",
         lambda n: {"note": f"+{n} AC and Reflex against melee and ranged attacks"}),
        ("opportunity", r"\+(\d+) bonus to opportunity attack",
         lambda n: {"opportunity": n}),
        ("vs-bloodied", r"\+(\d+) bonus to attack rolls against bloodied",
         lambda n: {"vsBloodied": n}),
        ("never-ca", r"never grant combat advantage", lambda: {"noCA": ["always"]}),
        ("no-ca-dazed", r"don't grant combat advantage while dazed",
         lambda: {"noCA": ["dazed"]}),
        ("no-ca-prone", r"do not grant combat advantage while prone",
         lambda: {"noCA": ["prone"]}),
        ("stunned-standard", r"one standard action on your turn while stunned",
         lambda: {"stunnedStandard": True}),
        ("save-vs", r"\+(\d+) bonus to saving throws to end stunned or dazed",
         lambda n: {"saveVs": {"stunned": n, "dazed": n}}),
        ("no-prone", r"can't be knocked prone", lambda: {"immune": ["prone"]}),
        # "surpirsed" is how the origin data spells it
        ("never-surprised", r"never surp\w*sed", lambda: {"immune": ["surprised"]}),
        ("start-heal-level",
         r"start your turn and have at least 1 hit point, "
         r"you regain hit points equal to your LVL",
         # its own key, so a regeneration source adds to it (RF-138)
         lambda: {"startHealLevel": True}),
        # Hemokinetic's "fast healing 3" is regeneration 3 (user ruling)
        ("regeneration", r"(?:regeneration|fast healing) (\d+)", lambda n: {"startHeal": n}),
        ("heal-penalty",
         r"whenever you regain hit points, you take a -(\d+) penalty to all defenses",
         lambda n: {"healPenalty": n}),
        ("death-save-heal",
         r"when you pass a death save, you regain hit points equal to your level",
         lambda: {"deathSaveHeal": "level"}),
        ("dying-conscious",
         r"when you are dying, you don't fall un\w*cious "
         r"until you have failed one death saving throw",
         lambda: {"dyingConscious": True}),
        ("fire-daze",
         r"whenever you take ([a-z, ]+) damage, make a saving throw\. "
         r"If you fail, you become dazed",
         lambda types: {"dazeOn": [
             t.strip() for t in re.split(r",\s*(?:or\s+)?|\s+or\s+", _str(types)) if t.strip()
         ]}),
        ("start-ca",
         r"at the start of each encounter, you gain combat advantage against all targets "
         r"until the end of your first turn",
         lambda: {"startCA": True}),
        ("start-invisible", r"start of each encounter, you are invisible until you attack",
         lambda: {"startInvisible": True}),
        ("untargetable",
         r"if you are not surprised at the beginning of an encounter, "
         r"you can not be included as the target",
         lambda: {"note": "If you're not surprised, you can't be targeted until "
                          "the start of your next turn"}),
        ("run-speed", r"when you run, add \+(\d+) to speed", lambda n: {"runSpeed": n}),
        ("surprise-actions", r"both a Move action and a Standard action on a surprise round",
         lambda: {"surpriseMove": True}),
        ("surprise-damage", r"hit an enemy on a surprise round, you deal \+(\d+d\d+) damage",
         lambda damage: {"surpriseDice": damage}),
        ("omega-bonus", r"\+(\d+) bonus to Omega Charge checks",
         lambda n: {"omegaCharge": n}),
        ("omega-penalty", r"-(\d+) penalty to Omega Charge",
         lambda n: {"omegaCharge": -n}),
        ("salvage-level",
         r"effective leve[l]? is increased by (\w+) for the purposes of salvaging",
         _salvage),
    )
)

_RULE_KEYS = (
    "opportunity", "vsBloodied", "stunnedStandard", "saveVs", "startHeal", "startHealLevel",
    "healPenalty", "deathSaveHeal", "dyingConscious", "dazeOn", "startCA", "startInvisible", "runSpeed",
    "surpriseMove", "surpriseDice", "omegaCharge", "salvageLevel",
)


def _trait_texts(char):
    return [_str(_or(_get(char, f), "")) for f in _TRAIT_FIELDS]


def trait_rules(char):
    """The situational and one-off origin rules found in the trait text, merged.
    You gain the traits of both origins (p.34), and the same rule in two traits
    stacks (user ruling)."""
    out = {"situations": [], "noCA": [], "immune": [], "notes": [], "conditional": []}
    texts = _trait_texts(char)
    matches = (
        (rule_id, m, effect)
        for rule_id, pattern, effect in _TRAIT_RULES
        for m in filter(None, map(pattern.search, texts))
    )
    for rule_id, m, effect in matches:
        args = [_capped(x) if re.fullmatch("[0-9]+", x) else x for x in m.groups() if x is not None]
        e = effect(*args)
        if e.get("when"):
            out["conditional"].append({"id": rule_id, **e})
            if e["when"] in SITUATIONS and e["when"] not in out["situations"]:
                out["situations"].append(e["when"])
        for k in ("noCA", "immune"):
            out[k] += [x for x in e.get(k, []) if x not in out[k]]
        if e.get("note"):
            out["notes"].append(e["note"])
        for k in _RULE_KEYS:
            if k in e:
                old, new = out.get(k), e[k]
                both = isinstance(old, int) and isinstance(new, int) and not isinstance(new, bool)
                out[k] = old + new if both else new
    return out


def start_heal(rules, level):
    """Hit points regained at the start of a turn with at least 1 HP
    (Reanimated, Vampire, Hemokinetic traits, pp.35-57). Reanimated's level
    heal and regeneration are separate heals, so they add."""
    return rules.get("startHeal", 0) + (level if rules.get("startHealLevel") else 0)


_SENTENCE = re.compile(r"(?<=\.)\s+|\.\s*\Z")
_INITIATIVE = _re(r"\+(\d+) bonus to initiative")
_NOT_GLOBAL_SAVE = _re(r"to end|outdoors|death saving")
_SAVES = _re(r"\+(\d+) bonus (?:on|to) saving throws")
_SPEED = _re(r"([+-]\d+)(?: (bonus|penalty))? to speed")
_SPEED_REDUCE = _re(r"reduce your speed by (\d+)")
_RESIST = _re(r"resist (\d+) (?:to )?(all|[a-z]+)")
_VULNERABLE = _re(r"vulnerable (\d+) (?:to )?([a-z]+)")
_EXTRA = _re(r"take (\d+) extra (\w+) (?:damage|dmg)")


def traits(char):
    """Numbers from the origin traits: initiative, saves, speed, resistances
    and vulnerabilities (pp.35-57)."""
    out = {
        "initiative": 0,
        "saves": 0,
        "speed": [],
        "ignoreHeavy": False,
        "resist": [],
        "vulnerable": [],
        "rules": trait_rules(char),
    }
    for s in filter(None, _SENTENCE.split(". ".join(_trait_texts(char)))):
        out["initiative"] += sum(_capped(m[1]) for m in _INITIATIVE.finditer(s))
        if not _NOT_GLOBAL_SAVE.search(s):
            out["saves"] += sum(_capped(m[1]) for m in _SAVES.finditer(s))
        speed = _SPEED.search(s) or _SPEED_REDUCE.search(s)
        if speed and not re.search("when you are not wearing heavy armor", s, re.I | re.A):
            n = max(-_MAX_NUMBER, min(int(speed[1][:6]), _MAX_NUMBER))
            penalty = speed.re is _SPEED and speed[2] == "penalty"  # case-sensitive, as the JS
            if penalty or re.search("reduce", speed[0], re.I | re.A):
                n = -abs(n)
            out["speed"].append(
                {
                    "amount": n,
                    "lightOnly": bool(re.search("light armor or no armor", s, re.I | re.A)),
                }
            )
        if re.search("even while wearing heavy armor", s, re.I | re.A):
            out["ignoreHeavy"] = True
        if re.search("while you're bloodied", s, re.I | re.A):
            when = "bloodied"
        elif re.search("melee and ra[n]?ged", s, re.I | re.A):
            when = "melee or ranged"
        else:
            when = ""
        chosen = re.search("type you specify", s, re.I | re.A)
        for m in _RESIST.finditer(s):
            kind = "chosen" if chosen else m[2].lower()
            out["resist"].append({"amount": _capped(m[1]), "type": kind, "when": when})
        for m in _VULNERABLE.finditer(s):
            kind = m[2].lower()
            out["vulnerable"].append(
                {
                    "amount": _capped(m[1]),
                    "type": "all" if kind == "dmg" else kind,
                    "when": "area or close" if re.search("area and close", s, re.I | re.A) else "",
                }
            )
        for m in _EXTRA.finditer(s):
            out["vulnerable"].append({"amount": _capped(m[1]), "type": m[2].lower(), "when": ""})
    return out


def active_conditional(char, *, conditions=(), situations=(), armor_type=_MISSING):
    """The conditional trait bonuses that hold right now (pp.35-57)."""
    if armor_type is _MISSING:
        armor_type = armor_of(char)["type"]
    conscious = "unconscious" not in conditions  # p.85
    return [
        c
        for c in traits(char)["rules"]["conditional"]
        if (
            conscious
            if c["when"] == "conscious"
            else armor_type != "heavy"
            if c["when"] == "not heavy armor"
            else c["when"] in situations
        )
    ]


# ---- conditions (pp.84-85) ----

# Effects on your own numbers and actions
CONDITIONS = {
    "blinded": {  # p.84
        "grantsCA": True,
        "text": "You can't see; your targets have total concealment. -10 Perception. Can't flank.",
    },
    "dazed": {  # p.84
        "grantsCA": True,
        "dazed": True,
        "text": "Only one action on your turn (standard, move or minor), plus free actions. "
        "No immediate or opportunity actions. Can't flank.",
    },
    "deafened": {"text": "You can't hear anything. -10 Perception."},  # p.84
    "dominated": {  # p.84
        "grantsCA": True,
        "noActions": True,
        "text": "You can't take actions; the dominating creature picks one (at-will powers only). "
        "Can't flank.",
    },
    "helpless": {"grantsCA": True, "text": "Usually because you're unconscious."},  # p.84
    "immobilized": {  # p.85
        "speed": 0,
        "text": "You can't move from your square, but can teleport and be pulled, pushed or slid.",
    },
    "prone": {  # p.85
        "attack": -2,
        "text": "Grant combat advantage to melee attackers; +2 to all defenses vs ranged attacks "
        "from nonadjacent enemies. -2 to attack. Crawl only; standing up is a move action.",
    },
    "restrained": {  # p.85
        "grantsCA": True,
        "attack": -2,
        "speed": 0,
        "text": "You can't move (not even forced movement), but can teleport. -2 to attack.",
    },
    "slowed": {"text": "Your speed becomes 2 if it was higher."},  # p.85
    "stunned": {  # p.85
        "grantsCA": True,
        "noActions": True,
        "text": "You can't take actions. Can't flank.",
    },
    "surprised": {  # p.85
        "grantsCA": True,
        "noActions": True,
        "text": "You can't take actions. Can't flank.",
    },
    "unconscious": {  # p.85
        "grantsCA": True,
        "noActions": True,
        "defenses": -5,
        "text": "Helpless and unaware. -5 to all defenses. You fall prone. Can't flank.",
    },
    "weakened": {  # p.85
        "halfDamage": True,
        "text": "Your attacks deal half damage (not ongoing damage, "
        "or damage without an attack roll).",
    },
}


def _condition(name):
    return CONDITIONS.get(name, {})


def attack_effects(conditions=(), *, running=False, char=None, situations=()):
    """What your conditions, running and traits do to your attacks this turn
    (p.20, 84-85)."""
    found = [_condition(c) for c in conditions]
    has_char = _truthy(char)
    rules = traits(char)["rules"] if has_char else {"noCA": []}
    trait_attack = (
        sum(
            c.get("attack", 0)
            for c in active_conditional(char, conditions=conditions, situations=situations)
        )
        if has_char
        else 0
    )
    running = _truthy(running)
    # traits that stop you granting combat advantage (pp.35-57)
    grants = [
        c
        for c in (["running"] if running else [])
        + [c for c in conditions if _condition(c).get("grantsCA") or c == "prone"]
        if c not in rules["noCA"] and "always" not in rules["noCA"]
    ]
    stunned_standard = bool(rules.get("stunnedStandard"))
    return {
        # running is -5 to attack (p.20)
        "modifier": sum(c.get("attack", 0) for c in found)
        + (-5 if running else 0)
        + trait_attack,
        "halfDamage": any(c.get("halfDamage") for c in found),  # p.85
        "grantsCA": bool(grants),  # p.18
        "noActions": any(
            _condition(c).get("noActions") and not (c == "stunned" and stunned_standard)
            for c in conditions
        ),
        "standardOnly": "stunned" in conditions and stunned_standard,
        "dazed": any(c.get("dazed") for c in found),  # p.84
    }


# ---- initiative, defenses, speed (p.31) ----


def initiative_mod(char):
    """Dexterity modifier + level + origin bonuses (p.31)."""
    return _out(_mod(char, "dexterity") + _lvl(char) + traits(char)["initiative"])


def defenses(
    char, *, second_wind=False, conditions=(), situations=(), heal_penalty=0,
    ranged_nonadjacent=False,
):
    """10 + level + the better modifier of each pair; AC adds armor and shield,
    and DEX/INT only without heavy armor (p.31, 72). The stored ac, fort, ref
    and will are already 10 + the origin bonuses. Second wind +2 (p.22),
    unconscious -5 (p.85). Prone is +2 against ranged attacks from nonadjacent
    enemies (p.85): say so with `ranged_nonadjacent`."""
    lvl = _lvl(char)

    def best(a, b):
        return max(_mod(char, a), _mod(char, b))

    worn = armor_of(char)
    bonus = (
        (2 if _truthy(second_wind) else 0)
        - _num(heal_penalty)
        + (2 if _truthy(ranged_nonadjacent) and "prone" in conditions else 0)  # p.85
        + sum(_condition(c).get("defenses", 0) for c in conditions)
    )
    extra = {"AC": 0, "FORT": 0, "REF": 0, "WILL": 0}
    for c in active_conditional(
        char, conditions=conditions, situations=situations, armor_type=worn["type"]
    ):
        for k, v in c.get("defenses", {}).items():
            extra[k] += v

    def total(key, stored, *parts):
        return _out(sum((_num(_get(char, stored)), lvl, *parts, bonus, extra[key])))

    return {
        "AC": total(
            "AC",
            "ac",
            worn["armor"],
            worn["shield"],
            0 if worn["type"] == "heavy" else best("dexterity", "intelligence"),
        ),
        "FORT": total("FORT", "fort", best("strength", "constitution")),
        "REF": total("REF", "ref", best("dexterity", "intelligence")),
        "WILL": total("WILL", "will", best("wisdom", "charisma")),
    }


def defense_breakdown(char):
    """Where each defense comes from (p.31, 72)."""
    lvl = _lvl(char)
    worn = armor_of(char)
    conditional = active_conditional(char, armor_type=worn["type"])

    def row(key, stored, pair, extra=()):
        a, b = pair
        best = a if _mod(char, a) >= _mod(char, b) else b
        no_dex = key == "AC" and worn["type"] == "heavy"
        parts = [
            {"label": "Base", "value": 10},
            {"label": "Origins", "value": _num(_get(char, stored)) - 10},
            {"label": "Level", "value": lvl},
            *extra,
            {
                "label": f"{best[:3].upper()} (better of {a[:3].upper()}/{b[:3].upper()})",
                "value": 0 if no_dex else _mod(char, best),
                "note": "not with heavy armor" if no_dex else "",
            },
            *(
                {"label": f"Trait ({c['when']})", "value": c["defenses"][key]}
                for c in conditional
                if c.get("defenses", {}).get(key)
            ),
        ]
        parts = [
            p for p in parts if _truthy(p["value"]) or p["label"] == "Base" or p.get("note")
        ]
        total = sum(p["value"] for p in parts)
        return {
            "key": key,
            "total": _out(total),
            "parts": [{**p, "value": _json(p["value"])} for p in parts],
        }

    armor = []
    if worn["armor"]:
        armor.append({"label": _or(worn.get("name", _MISSING), "Armor"), "value": worn["armor"]})
    if worn["shield"]:
        armor.append({"label": "Shield", "value": worn["shield"]})
    return [
        row("AC", "ac", ("dexterity", "intelligence"), armor),
        row("FORT", "fort", ("strength", "constitution")),
        row("REF", "ref", ("dexterity", "intelligence")),
        row("WILL", "will", ("wisdom", "charisma")),
    ]


def speed_of(char, conditions=(), situations=()):
    """6 plus origin traits (p.31), heavy armor -1 (p.72), slowed or a heavy
    load caps at 2 (p.77, 85), immobilized and restrained can't move (p.85)."""
    worn = armor_of(char)
    t = traits(char)
    speed = _or(_num(_get(char, "speed")), 6)
    for s in t["speed"]:
        if not s["lightOnly"] or worn["type"] != "heavy":
            speed += s["amount"]
    for c in active_conditional(char, conditions=conditions, situations=situations):
        speed += c.get("speed", 0)
    if worn["type"] == "heavy" and not t["ignoreHeavy"]:
        speed -= 1
    heavy_load = carrying(char)["status"] != "ok" and not t["ignoreHeavy"]
    if "slowed" in conditions or heavy_load:
        speed = _min(speed, 2)
    if any(_condition(c).get("speed") == 0 for c in conditions):
        speed = 0
    return _out(_max(0, speed))


# ---- actions (p.17, 84) ----

# trading down: a move can be paid with a standard, a minor with either (p.17)
_PAYS_WITH = {
    "standard": ("standard",),
    "move": ("move", "standard"),
    "minor": ("minor", "move", "standard"),
}


def pay_for(action, spent, *, dazed=False):
    """The action slot that pays for `action`, or None (p.17). Dazed: only one
    action on your turn (p.84)."""
    if _truthy(dazed) and any(_truthy(v) for v in spent.values()):
        return None
    return next(
        (slot for slot in _PAYS_WITH.get(action, ()) if not _truthy(_get(spent, slot))), None
    )


# ---- hit points (p.22-23) ----


def _need_amount(amount):
    """Where the JS gives NaN for a missing amount, refuse rather than do nothing."""
    if amount is None:
        raise TypeError("amount is required")


def take_damage(hp, temp, amount):
    """Temporary hit points go first. Damage only ever reduces (p.22), so less
    than 0 counts as 0."""
    _need_amount(amount)
    temp, amount = _n0(temp), _max(0, _num(amount))
    from_temp = _min(temp, amount)
    return {"hp": _out(_num(hp) - (amount - from_temp)), "temp": _out(temp - from_temp)}


def heal(char, amount):
    """A dying character is healed from 0 (p.23); never above the maximum (p.22)."""
    _need_amount(amount)
    top = max_hp(char)
    base = _max(0, _num(_get(char, "hp")))
    return _out(_min(math.nan if top is None else top, _num(_add(base, amount))))


def hp_state(char):
    """Bloodied at half the maximum (p.22), dying at 0, dead at minus the
    bloodied value (p.23)."""
    hp = _num(_get(char, "hp"))
    half = bloodied_value(char)
    half = math.nan if half is None else half
    if hp <= -half:
        return "dead"
    if hp <= 0:
        return "dying"
    if hp <= half:
        return "bloodied"
    return "ok"


# ---- attacks and damage (p.18, 27, 34, 85) ----


def roll_attack(item, *, advantage=False, modifier=0, dice: Dice):
    """d20 + attack bonus, +2 with combat advantage (p.18). A natural 20 is a
    critical hit (p.18), a natural 1 causes Alpha flux (p.67). `modifier`
    carries condition penalties."""
    die = dice.die(20)
    bonus = _add(_add(_get(item, "attackBonus"), 2 if _truthy(advantage) else 0), modifier)
    return {
        "die": die,
        "bonus": _json(bonus),
        "advantage": advantage,
        "total": _json(_add(die, bonus)),
        "crit": die == 20,
        "fumble": die == 1,
    }


_CRIT_EXTRA = _re(r"([0-9]+\s*d\s*[0-9]+)\s*extra")


def crit_extras(char):
    """Extra dice from the critical hit benefits held at this level (p.34)."""
    out = []
    for p in unlocked_powers(char):
        if p["kind"] == "Critical":
            m = _CRIT_EXTRA.search(_str(p["text"])[:_MAX_TEXT])
            out.append({"text": p["text"], "dice": parse_dice(m[1] if m else None)})
    return out


def halve(total, *flags):
    """Halve once per true flag (a miss, weakened), rounding down each time
    (p.16, 27, 85)."""
    for flag in flags:
        if _truthy(flag):
            n = _num(total) / 2
            total = math.floor(n) if math.isfinite(n) else n
    return total


def _total_of(faces):
    return sum(math.nan if f is None else f for f in faces)


def roll_damage(char, item, *, crit=False, miss=False, weakened=False, dice: Dice):
    """A critical hit maxes the power's dice and rolls the extra dice from
    critical benefits (p.18, 34). "Miss: Half damage" (p.27) and weakened
    (p.85) halve, rounding down (p.16)."""
    damage = _get(item, "damage")
    spec, flat = _get(damage, "dice"), _get(damage, "flat")
    rolls = roll_each(spec, crit, dice=dice)
    extra = (
        [
            {**c, "rolls": roll_each(c["dice"], dice=dice)}
            for c in crit_extras(char)
            if c["dice"]
        ]
        if _truthy(crit)
        else []
    )

    full = _add(_add(_total_of(rolls), flat), sum(_total_of(e["rolls"]) for e in extra))
    out = {
        "dice": spec,
        "rolls": rolls,
        "flat": flat,
        "extra": extra,
        "crit": crit,
        "halved": miss,
        "weakened": weakened,
        "total": _json(halve(full, miss, weakened)),
    }
    return {k: v for k, v in out.items() if v is not _MISSING}


def add_bonus_dice(result, bonus_dice, *, weakened=False, dice: Dice):
    """Add a trait's surprise round dice to a damage result (pp.35-57). They are
    part of the hit's damage: none on a miss, maxed on a critical hit (p.18), and
    weakened halves the whole total once (p.16, 85)."""
    spec = parse_dice(bonus_dice)
    if not spec or _truthy(result.get("halved")):
        return result
    rolls = roll_each(spec, result.get("crit"), dice=dice)
    extra = [*result["extra"], {"dice": spec, "rolls": rolls, "text": "surprise round"}]
    full = _add(
        _add(_total_of(result["rolls"]), result.get("flat", _MISSING)),
        sum(_total_of(e["rolls"]) for e in extra),
    )
    weakened = _truthy(weakened) or _truthy(result.get("weakened"))
    return {**result, "extra": extra, "weakened": weakened,
            "total": _json(halve(full, weakened))}


def adjust_damage(char, amount, type=None, *, bloodied=False, attack_kind="", chosen=""):
    """Resistance lowers damage of a type, vulnerability raises it; only the
    highest of each counts (p.104; the traits are pp.35-57)."""
    _need_amount(amount)
    t = traits(char)
    amount = _num(amount)

    def kind_ok(when):
        if when == "bloodied":
            return _truthy(bloodied)
        if when == "melee or ranged":
            return attack_kind in ("melee", "ranged")
        if when == "area or close":
            return attack_kind in ("area", "close")
        return not when

    def highest(entries):
        return max(
            (
                e["amount"]
                for e in entries
                if (
                    e["type"] == type
                    or e["type"] == "all"
                    or (e["type"] == "chosen" and _truthy(chosen) and chosen == type)
                )
                and kind_ok(e["when"])
            ),
            default=0,
        )

    resist, vulnerable = highest(t["resist"]), highest(t["vulnerable"])
    return {
        "amount": _out(_max(0, amount - resist + (vulnerable if amount > 0 else 0))),
        "resist": resist,
        "vulnerable": vulnerable,
    }


def overcharge_bonus(char, keywords=()):
    """+2 to overcharge Alpha powers sharing the primary origin's power source
    (p.34). A primary Engineered Human has no source but +2 to all (p.56)."""
    if is_engineered_human(char, "origin1_first"):
        return 2
    source = _lower(_or(_get(char, "overcharge_bonus1"), ""))
    return 2 if source and any(_lower(k) == source for k in keywords) else 0


def ongoing_total(ongoing=()):
    """Ongoing damage taken at the start of your turn (p.17, 27). Identical
    effects aren't cumulative (p.84): the highest of each type."""
    by_type = {}
    for o in ongoing:
        kind = _str(_get(o, "type"))
        by_type[kind] = _max(by_type.get(kind, 0), _n0(_get(o, "amount")))
    return [{"type": k, "amount": _out(v)} for k, v in by_type.items()]
