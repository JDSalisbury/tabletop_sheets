"""ARC: Doom Tabletop RPG rules, first ported from the old browser arc.js.

Pure Python, no Django. Page numbers are the book's. Anything the JS took a
`random` for takes a `dice: Dice` here (always the last argument).
"""
import math
import time

from kernel.domain.dice import Dice, signed  # noqa: F401  (signed is re-exported)

APPROACHES = ("creative", "careful", "concerted")  # p.43

# 18 skills in 5 categories (p.46-50), in the book's order
SKILL_GROUPS = {
    "knowledge": ("academic", "culture", "observe", "tactics"),
    "social": ("charisma", "guile", "impose", "insight"),
    "physical": ("acrobatics", "coordination", "physique", "weaponry"),
    "pragmatic": ("artistry", "survival", "tinker", "trade"),
    "prowess": ("arcana", "focus"),
}
SKILLS = tuple(s for g in SKILL_GROUPS.values() for s in g)

# what each approach looks like per category (p.68)
APPROACH_VERBS = {
    "knowledge": ("theorize, think laterally", "assess, analyze", "recall, restore"),
    "social": ("charm, incite, inspire", "reason, guide", "intimidate, enforce"),
    "physical": ("bedazzle, innovate", "optimize, safeguard", "charge, endure"),
    "pragmatic": ("invent, adapt", "soothe, refine, survey", "rush, brute force"),
    "prowess": ("explore, create", "sense, attune", "memorize, commit"),
}

# set by the Guide before the roll (p.69)
DIFFICULTY = (
    (1, "Easy"),
    (0, "Difficult"),
    (-1, "Very difficult"),
    (-2, "Staggeringly difficult"),
    (-3, "Impossibly difficult"),
)

# Initiative Category, in order (p.77)
INITIATIVE = (
    "Stand ground",
    "Non-harmful actions",
    "Attack or harm",
    "Spells & Techniques",
    "Move far (over 2 heights)",
)

# a fallen hero who lives gets one of these, no repeats; all 6 = dead (p.80)
FALLEN = (
    "Can't speak or sign, but gains telepathy",
    "Bears a wound that bleeds forever but does no harm",
    "Unnerving presence: children and animals flee",
    "Had a vision of three pale girls clawing out of the soil",
    "Never blinks; must keep wetting their eyes",
    "Can speak to the dead",
)

QUESTIONS = (  # p.60
    ("different", "What makes them different from others?"),
    ("rumors", "Three rumors about them, and who believes each?"),
    ("lesson", "The most painful lesson they had to learn?"),
)

UPGRADE_COST = 3  # Blood or Guts to upgrade a result (p.72)
START_POINTS = 30  # inventory points (p.52)
START_DICE = 12  # or roll this many d6 on the lists (p.52)
EXTRA_POINTS = 9  # per shortfall, or 3d6 (p.53)
MINOR_PER_MAJOR = 4  # a box has four quadrants (p.60)
MAX_MINOR = 12  # three boxes
MAX_RANK = 3  # approaches and skills run +0 to +3 (p.43, p.50)
MAX_ITEM_BONUS = 3  # items run +0 to +3 (p.54)
LONG_REST_HEAL = 7  # a long rest heals 7 points split as you like (p.81)
START_OMENS = 3  # 2 for games under 3 hours (p.31)
ENHANCED_REST_MS = 15 * 60 * 1000  # p.86

RESULT_TEXT = {
    "flawless": "Flawless: success with Opportunity",
    "success": "Success",
    "tie": "Tie: succeed with Consequence, or fail with Opportunity",
    "fail": "Failure",
}
XP_AWARDS = "3 XP per real-time hour for 1-3 session games; 12 XP per session in campaigns."  # p.81


def group_of(skill):
    return next((g for g, ss in SKILL_GROUPS.items() if skill in ss), None)


def d6(dice):
    return dice.die(6)


def nd6(n, dice):
    return dice.nd(n, 6)


def _sum(o):
    return sum((v or 0) for v in (o or {}).values())


# ---------------------------------------------------------------- checks

def tn(skill=0, approach=0, difficulty=0, assist=0):
    """TN = skill + approach + difficulty + assisting hero's major bonds (p.70)."""
    return skill + approach + difficulty + assist


def outcome(roll, target, ranked, second=None):
    """Roll 1d6 against the TN (p.71): under succeeds, over fails, equal is a
    tie. A 1 on a ranked skill rolls again; a second 1 is flawless."""
    if roll == 1 and ranked and second == 1:
        return "flawless"
    if roll < target:
        return "success"
    if roll == target:
        return "tie"
    return "fail"


def skill_check(target, ranked, dice):
    roll = d6(dice)
    second = d6(dice) if roll == 1 and ranked else None
    return {"roll": roll, "second": second, "target": target,
            "result": outcome(roll, target, ranked, second)}


def upgrade(result):
    """Spend 3 Blood or Guts to move a result one step up (p.72)."""
    return {"tie": "success", "fail": "tie"}.get(result, result)


def can_upgrade(check):
    """One upgrade per check: a fail goes to a tie, not on to success (p.72)."""
    return check is not None and not check.get("upgraded") and check.get("result") in ("tie", "fail")


def attack_tn(target, defense=0):
    """The target's defense lowers the TN (p.74)."""
    return target - defense


def attack_damage(target, damage_bonus=0):
    """A hit deals the attack's TN plus the damage item's bonus (p.74)."""
    # p.74 (book silent below TN 1; user ruling: floor at 0)
    return max(0, target + damage_bonus)


def concentration_tn(attack_number):
    """Holding a Spell or Technique through attacks: TN 6, then 5, ... (p.76)."""
    return 7 - attack_number


def best_bonus(inventory, track, kind):
    """Best bonus of a kind on a track from what you carry."""
    best = 0
    for item in inventory or []:
        for b in item.get("bonuses") or []:
            if b["track"] == track and b["kind"] == kind:
                best = max(best, b["bonus"])
    return best


# ---------------------------------------------------------------- harm

def take_damage(current, amount):
    """At zero or less, further damage comes off the Approaches (p.80)."""
    if current <= 0:
        return {"value": current, "toApproaches": amount}
    return {"value": current - amount, "toApproaches": 0}


def fallen(approaches):
    return all((approaches.get(a) or 0) <= 0 for a in APPROACHES)


def roll_consequence(have, dice):
    """A consequence not had yet; the sixth kills (None) (p.80)."""
    if len(have) >= len(FALLEN):
        return None
    while True:
        n = d6(dice)
        if n not in have:
            return n


# rests (p.81); Blood & Guts don't go past today's maximum
def short_rest(c, dice):
    b = d6(dice)
    g = d6(dice)
    return {"rolled": [b, g], "blood": min(c["blood_max"], c["blood"] + b),
            "guts": min(c["guts_max"], c["guts"] + g)}


def roll_health(c, dice):
    """A long rest rolls fresh Blood & Guts for the day (p.81)."""
    blood = nd6(2, dice) + c["blood_mod"]
    guts = nd6(2, dice) + c["guts_mod"]
    return {"blood": blood, "blood_max": blood, "guts": guts, "guts_max": guts}


# ---------------------------------------------------------------- bonds

def major_levels(minor):
    return minor // MINOR_PER_MAJOR


# how bonds grow in play (p.61): (label, minor levels, highest box reachable)
BOND_GAINS = (
    ("Accept inconvenience for an ally", 1, 1),
    ("Accept harm or serious risk", 2, 2),
    ("Life-changing choice or likely-fatal sacrifice", 4, 3),
)


def gain_bond(minor, levels, max_box):
    return max(minor, min(minor + levels, max_box * MINOR_PER_MAJOR))


# ---------------------------------------------------------------- XP (p.81)

def approach_cost(current):
    return 3 * (current + 1)


def skill_cost(current):
    return 2 * (current + 1)


def mod_cost(current):
    return current + 1


# ---------------------------------------------------------------- creation

def approaches_valid(a):
    """Assign +0, +1 and +2 (p.44)."""
    return sorted(str(a.get(k)) for k in APPROACHES) == ["0", "1", "2"]


def roll_approaches(dice):
    """Roll 1d6 points, handed out at random: 1-2 creative, 3-4 careful,
    5-6 concerted; nothing goes past +3 (p.44)."""
    out = {"creative": 0, "careful": 0, "concerted": 0}
    points = d6(dice)
    while points > 0:
        k = APPROACHES[(d6(dice) - 1) // 2]
        if out[k] < MAX_RANK:
            out[k] += 1
            points -= 1
    return out


def mods_valid(blood, guts):
    """Blood & Guts modifiers add up to 6, none below 0 (p.46)."""
    return blood >= 0 and guts >= 0 and blood + guts == 6


def roll_mods(dice):
    return {"blood_mod": d6(dice), "guts_mod": d6(dice)}  # or 1d6 each (p.46)


def skills_valid(skills):
    """Two skills at +2 and three at +1 (p.50)."""
    v = [n for n in skills.values() if n > 0]
    return len(v) == 5 and v.count(2) == 2 and v.count(1) == 3


def roll_skills(dice):
    """Random Skills Table (p.51): 2d6 ranks; first die 1-3 gives +2 to a
    column, 4-6 gives +1; the second picks the row. A +2 with one point left
    becomes +1. Ranks stop at +3."""
    skills = {}
    points = nd6(2, dice)
    guard = 0
    while points > 0 and guard < 500:
        guard += 1
        first = d6(dice)
        second = d6(dice)
        skill = SKILLS[((first - 1) % 3) * 6 + (second - 1)]
        add = min(2 if first <= 3 else 1, points)
        room = MAX_RANK - skills.get(skill, 0)
        if room <= 0:
            continue
        n = min(add, room)
        skills[skill] = skills.get(skill, 0) + n
        points -= n
    return skills


def extra_shares(draft):
    """Each shortfall adds 9 points (or 3d6) to the inventory budget (p.53)."""
    # a missing key acts like JS: no group counts as 0, a missing mod is NaN (no share)
    blood, guts = draft.get("blood_mod"), draft.get("guts_mod")
    return ((1 if _sum(draft.get("approaches")) == 1 else 0)
            + (1 if blood is not None and guts is not None and blood + guts <= 3 else 0)
            + (1 if _sum(draft.get("skills")) <= 4 else 0))


def point_budget(draft):
    return START_POINTS + EXTRA_POINTS * extra_shares(draft)


def dice_budget(draft):
    return START_DICE + 3 * extra_shares(draft)


def is_guts_item(item):
    """Guts Damage and Guts Defense items are one of each, at most (p.54)."""
    return any(b["track"] == "guts" for b in item.get("bonuses") or [])


def roll_on_list(entries, count, owned=(), *, dice):
    """Roll `count`d6 on a list and take the item with that number. Spells and
    Techniques at 21 and 24 can only be bought with points (p.52-54)."""
    for _ in range(50):
        n = nd6(count, dice)
        item = next((e for e in entries if e["points"] == n), None)
        if item is None:
            continue
        # a repeated Guts item is rerolled
        if is_guts_item(item) and any(o["name"] == item["name"] for o in owned):
            continue
        return item
    return None


def add_power(powers, power):
    """One entry per power, counting instances (p.57)."""
    have = next((p for p in powers if p["name"] == power["name"]), None)
    if have is not None:
        return [{**p, "have": p["have"] + 1, "max": p["max"] + 1} if p is have else p
                for p in powers]
    return [*powers, {"name": power["name"], "kind": power["kind"], "have": 1, "max": 1}]


def resting_ms(power, now=None):
    """After an enhanced version the power rests 15 minutes (p.86); epoch ms."""
    if now is None:
        now = time.time_ns() // 1_000_000
    return max(0, (power.get("rest_until") or 0) - now)


# ---- the Doomsday Clock (p.32-33) and Omens (p.30-31)

def build_clock(sessions, hours_each):
    """Moments and how often the clock advances, from the play plan (p.32)."""
    if sessions <= 1:
        return {"moments": math.ceil(3 * hours_each), "every": "30 minutes"}
    if sessions <= 3:
        return {"moments": math.ceil(1.5 * sessions * hours_each), "every": "hour"}
    return {"moments": math.ceil(1.5 * sessions), "every": "session"}


def advance_clock(doom, dice):
    """An advance consumes a moment, then a d6 per Omen still in play eats one
    more on each 5 or 6; softer risks cap the extra at one (p.33)."""
    open_ = sum(1 for o in doom.get("omens") or [] if not o.get("resolved"))
    rolled = [d6(dice) for _ in range(open_)]
    extra = sum(1 for d in rolled if d >= 5)
    if doom.get("softer"):
        extra = min(extra, 1)
    used = min(doom["moments"], (doom.get("used") or 0) + 1 + extra)
    return {"used": used, "dice": rolled, "extra": extra, "doomed": used >= doom["moments"]}


def blank_doom():
    return {"moments": 0, "used": 0, "every": "", "softer": False,
            "omens": [{"text": "", "resolved": False} for _ in range(START_OMENS)]}


def blank_hero():
    return {
        "name": "", "pronouns": "",
        "approaches": {"creative": 0, "careful": 0, "concerted": 0},
        "blood_mod": 3, "guts_mod": 3,
        "skills": {}, "inventory": [], "powers": [], "bonds": [],
        "answers": {"different": "", "rumors": "", "lesson": ""},
        "notes": "", "image": "",
    }


def finish_hero(draft, dice):
    """Roll the first day's Blood & Guts (p.45) and remember the healthy
    Approaches for revival (p.80)."""
    return {**draft, **roll_health(draft, dice),
            "healthy_approaches": dict(draft["approaches"]),
            "xp_total": draft.get("xp_total") or 0,
            "xp_unspent": draft.get("xp_total") or 0}
