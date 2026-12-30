"""MÖRK BORG play rules, first ported from the old browser morkborg.js.

Pure Python, no Django. Page numbers are the book's. Anything the JS took a
`random` for takes a keyword-only `dice: Dice` here. Character creation is
RF-075 (creation.py); this file is tests, violence, HP, powers, rests and
getting better.
"""
import re

from kernel.domain.dice import Dice, signed  # noqa: F401  (signed is re-exported)

ABILITIES = ("strength", "agility", "presence", "toughness")
ABILITY_USE = {
    "agility": "Defend, balance, swim, flee",
    "presence": "Perceive, aim, charm, wield Powers",
    "strength": "Crush, lift, strike, grapple",
    "toughness": "Resist poison/cold/heat, survive falling",
}
DRS = (
    (6, "so simple people laugh at you for failing"),
    (8, "routine but some chance of failure"),
    (10, "pretty simple"),
    (12, "normal"),
    (14, "difficult"),
    (16, "really hard"),
    (18, "should not be possible"),
)
OMEN_USES = (
    "Deal maximum damage with one attack",
    "Reroll a die roll (yours or someone else's)",
    "Lower damage dealt to you by d6",
    "Neutralize a Crit or Fumble",
    "Lower one test's DR by 4",
)
# Armor soaks damage by its current tier's die (p.29)
ARMOR_DIE = (None, "d2", "d4", "d6")


def roll(expr, *, dice):
    """"d4", "3d6+2", "2d6x10", "66+d6" -> a total."""
    return dice.roll(expr)


def _tier(char, key="tier"):
    return (char.get("armor") or {}).get(key) or 0


def load(char):
    """Carrying more than Strength+8 is heavy; double is impossible (p.27)."""
    items = (
        len(char.get("equipment") or [])
        + len([w for w in (char.get("weapons") or []) if w.get("name") != "Bite"])
        + len(char.get("scrolls") or [])
    )
    str_ = char.get("strength")
    if str_ is None:  # JS: undefined + 8 = NaN, every comparison false
        return {"items": items, "limit": None, "heavy": False, "impossible": False}
    limit = str_ + 8
    return {"items": items, "limit": limit, "heavy": items > limit,
            "impossible": items > limit * 2}


def dr_modifiers(char, ability, opts=None):
    """How the DR of a test changes for this character (p.24, 27, 47-48).
    Armor penalties use the armor's original tier, even when damaged (p.29)."""
    defence = bool((opts or {}).get("defence"))
    out = []
    tier = _tier(char)
    rules = (char.get("classRules") or "").lower()
    if ability == "agility":
        if tier == 2:
            out.append({"dr": 2, "why": "medium armor"})
        if tier == 3:
            out.append({"dr": 2 if defence else 4, "why": "heavy armor"})
        if not defence and "agility tests are dr14" in rules:
            out.append({"dr": 2, "why": "class"})
    if ability in ("agility", "presence") and "presence and agility tests are dr -2" in rules:
        out.append({"dr": -2, "why": "class"})
    if ability in ("strength", "agility") and load(char)["heavy"]:
        out.append({"dr": 2, "why": "heavy load"})
    return out


def test(char, ability, dr=12, opts=None, *, dice):
    """d20 + ability against a DR; 20 is a Crit, 1 a Fumble (p.26, 29)."""
    mods = dr_modifiers(char, ability, opts)
    target = dr + sum(m["dr"] for m in mods)
    d = dice.die(20)
    total = d + (char.get(ability) or 0)
    return {
        "ability": ability, "die": d, "total": total, "dr": target, "mods": mods,
        "success": d != 1 and (d == 20 or total >= target),
        "crit": d == 20, "fumble": d == 1,
    }


def attack(char, weapon, dr=12, *, dice):
    """Melee tests Strength, ranged Presence, DR12 (p.29). A Crit doubles damage."""
    bite = weapon.get("name") == "Bite"
    result = test(char, "presence" if weapon.get("ranged") else "strength",
                  10 if bite else dr, None, dice=dice)
    if not result["success"]:
        return {**result, "damage": 0}
    dmg = dice.roll(weapon.get("damage") or "d4")
    return {**result, "damage": dmg * 2 if result["crit"] else dmg}


def soak(char, damage, *, dice):
    """Armor soaks by its current tier's die; a shield soaks 1 more (p.29; shield p.24)."""
    t = _tier(char, "current_tier")
    die = ARMOR_DIE[t] if 0 <= t < len(ARMOR_DIE) else None  # JS: undefined -> no armor die
    armor = dice.roll(die) if die else 0
    shield = 1 if char.get("shield") else 0
    return {"armor": armor, "shield": shield, "taken": max(0, damage - armor - shield)}


def broken(*, dice):
    """Zero HP: Broken (d4, p.29). Below zero: dead."""
    r = dice.die(4)
    if r == 1:
        return {"r": r, "text": f"Unconscious for {dice.roll('d4')} rounds, "
                                f"then awaken with {dice.roll('d4')} HP."}
    if r == 2:
        limb = "Broken or severed limb" if dice.die(6) <= 5 else "Lost eye"
        return {"r": r, "text": f"{limb}. Can't act for {dice.roll('d4')} rounds, "
                                f"then active with {dice.roll('d4')} HP."}
    if r == 3:
        return {"r": r, "text": f"Hemorrhage: death in {dice.roll('d2')} hours unless "
                                "treated. All tests DR16 the first hour, DR18 the last."}
    return {"r": r, "text": "Dead.", "dead": True}


def initiative(char, *, dice):
    """d6 for the sides: 1-3 enemies first, 4-6 PCs first; your own is Agility+d6 (p.29)."""
    side = dice.die(6)
    return {"side": side, "pcs_first": side >= 4,
            "total": (char.get("agility") or 0) + dice.die(6)}


def defend(char, *, dice):
    """Agility DR12; a Fumble also reduces your armor one tier (p.29).
    `current_tier` is the new tier, or None when the armor doesn't change."""
    result = test(char, "agility", 12, {"defence": True}, dice=dice)
    tier = _tier(char, "current_tier")
    return {**result, "current_tier": tier - 1 if result["fumble"] and tier > 0 else None}


def set_hp(was, hp, *, dice):
    """What reaching `hp` does: zero is Broken, below zero is dead (p.28);
    a 4 on the Broken table is death (p.29). Staying at zero rolls nothing."""
    if hp == 0 and was != 0:
        b = broken(dice=dice)
        return {"hp": -1 if b.get("dead") else 0, "broken": b}
    return {"hp": hp, "broken": None}


def omens_max(omens_die):
    """Omens only come from the class die, "d2" or "d4", so it caps them (p.38)."""
    return int(omens_die[1:])


def regain_omens(omens, omens_die, *, dice):
    """Once depleted, roll the class die after six hours' rest (p.38).
    None, and no roll, while any Omens are left."""
    return None if omens > 0 else dice.roll(omens_die)


def can_use_powers(char):
    """Scrolls fail in medium or heavy armor (priests may wear medium) (p.24, 55)."""
    tier = _tier(char)
    rules = char.get("classRules") or ""
    priest = re.search(r"powers while wearing medium armor", rules, re.I)
    if re.search("illiterate", rules, re.I):
        return "Illiterate: you can't use scrolls"
    if tier == 3 or (tier == 2 and not priest):
        return "Scrolls won't work in medium or heavy armor"
    if any("Zweih" in (w.get("name") or "") for w in char.get("weapons") or []):
        return "Scrolls won't work while wielding a zweihänder (put it away first)"
    return ""


def daily_powers(char, *, dice):
    """Each morning: Presence + d4 Power uses for the day (p.34)."""
    return max(0, char["presence"] + dice.roll("d4"))


def read_scroll(char, *, dice):
    """Presence DR12; failing costs d2 HP and an hour of dizziness (p.34)."""
    result = test(char, "presence", 12, None, dice=dice)
    return result if result["success"] else {**result, "hpLost": dice.roll("d2")}


def rest(char, kind, *, dice):
    """Catch your breath d4, a night's sleep d6, infection loses d6 (p.31)."""
    if kind == "night" and char.get("infected"):
        lost = dice.roll("d6")
        return {"hp": char["hp"] - lost, "text": f"Infected: no healing, lost {lost} HP."}
    healed = dice.roll("d6" if kind == "night" else "d4")
    return {"hp": min(char["max_hp"], char["hp"] + healed), "text": f"Healed {healed} HP."}


def get_better(char, *, dice):
    """Getting better (p.33): more HP, ability changes, and something in the debris."""
    changes = []
    nxt = {}
    hp_roll = dice.roll("6d10")
    nxt["max_hp"] = char["max_hp"]
    if hp_roll >= char["max_hp"]:
        gain = dice.roll("d6")
        nxt["max_hp"] += gain
        changes.append(f"Max HP +{gain} (6d10 rolled {hp_roll})")
    else:
        changes.append(f"Max HP unchanged (6d10 rolled {hp_roll})")
    for a in ABILITIES:
        v = char[a]
        d = dice.die(6)
        up = d != 1 if v <= 1 else d >= v
        nxt[a] = max(-3, min(6, v + (1 if up else -1)))
        if nxt[a] != v:
            changes.append(f"{a[0].upper() + a[1:]} {signed(v)} → {signed(nxt[a])} (d6 {d})")
    debris = dice.die(6)
    found = "nothing"
    if debris == 4:
        s = dice.roll("3d10")
        nxt["silver"] = char["silver"] + s
        found = f"{s} silver"
    elif debris == 5:
        found = "an unclean scroll"
    elif debris == 6:
        found = "a sacred scroll"
    changes.append(f"In the debris: {found}")
    return {"next": nxt, "changes": changes,
            "scroll": "unclean" if debris == 5 else "sacred" if debris == 6 else None}
