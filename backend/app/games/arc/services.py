"""ARC command handlers and creation checks. Nothing here saves a row; a
command handler returns (result, patch, log entry) to `kernel.commands.run`."""
import math

from django.forms.models import model_to_dict
from rest_framework.exceptions import ValidationError

from games.arc import models
from games.arc.domain import rules
from kernel.models import PlayLog

POWER_LISTS = {4: "spell", 5: "technique"}  # Lists 1-3 are Items (p.54-59)


def roll(kind, dice, list_no=None, count=None, owned=()):
    if kind == "approaches":
        return rules.roll_approaches(dice)
    if kind == "mods":
        return rules.roll_mods(dice)
    if kind == "skills":
        return rules.roll_skills(dice)
    if list_no in POWER_LISTS:
        rows = models.Power.objects.filter(kind=POWER_LISTS[list_no])
    else:
        rows = models.Item.objects.filter(list_no=list_no)
    return rules.roll_on_list([model_to_dict(r) for r in rows], count,
                              [{"name": n} for n in owned], dice=dice)


def infer_rolls(draft):
    """A draft that isn't a book assignment but could have been rolled counts
    as rolled (p.44, p.46, p.51), unless it says how it was made.
    ponytail: today's create page doesn't say; drop this once it does (RF-123)."""
    out = dict(draft)
    approaches, skills = draft["approaches"], draft["skills"]
    if not rules.approaches_valid(approaches) and 1 <= sum(approaches.values()) <= 6:
        out.setdefault("approach_pool", sum(approaches.values()))
    if 1 <= draft["blood_mod"] <= 6 and 1 <= draft["guts_mod"] <= 6:
        out.setdefault("mods_rolled", True)
    if not rules.skills_valid(skills) and 2 <= sum(skills.values()) <= 12:
        out.setdefault("skill_pool", sum(skills.values()))
    return out


def _inventory(draft):
    """(cost of each thing taken, problems with the choices)."""
    costs, problems, guts = [], [], set()
    items = {i.name: i for i in models.Item.objects.all()}
    powers = {p.name: p for p in models.Power.objects.all()}
    for taken in draft["inventory"]:
        item = items.get(taken["name"])
        if item is None:
            problems.append(f"Step 4: {taken['name']} is not on the lists.")
            continue
        costs.append(item.points)
        if rules.is_guts_item(model_to_dict(item)):
            if item.name in guts:
                problems.append(f"Step 4: only one {item.name} (p.54).")
            guts.add(item.name)
    for taken in draft["powers"]:
        power = powers.get(taken["name"])
        if power is None:
            problems.append(f"Step 4: {taken['name']} is not on the lists.")
        else:
            costs += [power.points] * taken["have"]
    return costs, problems


def check_draft(draft):
    """Validity and budgets of a draft (the create page's steps 1-4)."""
    problems = []
    approaches, skills = draft["approaches"], draft["skills"]

    pool = draft.get("approach_pool")
    if pool is None:
        if not rules.approaches_valid(approaches):
            problems.append("Step 1: use +0, +1 and +2 once each (p.44).")
    elif sum(approaches.values()) != pool:
        problems.append(f"Step 1: place exactly {pool} point(s) (p.44).")

    blood, guts = draft["blood_mod"], draft["guts_mod"]
    if draft.get("mods_rolled"):
        if not (1 <= blood <= 6 and 1 <= guts <= 6):
            problems.append("Step 2: rolled modifiers are 1d6 each (p.46).")
    elif not rules.mods_valid(blood, guts):
        problems.append("Step 2: modifiers must add up to 6 (p.46).")

    pool = draft.get("skill_pool")
    if not set(skills) <= set(rules.SKILLS):
        problems.append("Step 3: unknown skill.")
    if pool is None:
        if not rules.skills_valid(skills):
            problems.append("Step 3: two skills at +2 and three at +1 (p.50).")
    elif sum(skills.values()) != pool:
        problems.append(f"Step 3: place exactly {pool} rank(s) (p.51).")

    costs, bad = _inventory(draft)
    problems += bad
    point_budget, dice_budget = rules.point_budget(draft), rules.dice_budget(draft)
    over_points = sum(costs) > point_budget
    # nd6 reaches at most 6n, so an item costing c took at least ceil(c/6) dice
    dice_spent = max(draft.get("dice_spent", 0), sum(math.ceil(c / 6) for c in costs))
    over_dice = dice_spent > dice_budget
    over = {"points": over_points, "dice": over_dice}.get(
        draft.get("inv_mode"), over_points and over_dice)
    if over:
        problems.append("Step 4: over budget (p.52-53).")

    if draft["xp_total"] not in (0, 15, 30):
        problems.append("Stronger heroes start with 0, 15 or 30 XP (p.62).")

    return {"valid": not problems, "problems": problems,
            "extra_shares": rules.extra_shares(draft),
            "point_budget": point_budget, "dice_budget": dice_budget}


def finish(draft, dice):
    """The checked and rolled fields a new hero is saved with (p.45, p.80)."""
    hero = rules.finish_hero(draft, dice)
    return {k: hero[k] for k in (
        "approaches", "healthy_approaches", "skills", "blood_mod", "guts_mod",
        "blood", "blood_max", "guts", "guts_max", "xp_total", "xp_unspent")}


# ---------------------------------------------------------------- the sheet
# Its JSON fields are written by plain PATCH, so read them defensively.

def _map(value):
    return value if isinstance(value, dict) else {}


def _rows(value):
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _num(value):
    return value if type(value) is int and -1000 < value < 1000 else 0


def derived(c):
    """What the domain says about a saved hero; never stored."""
    approaches, healthy = _map(c.approaches), _map(c.healthy_approaches)
    skills = _map(c.skills)
    return {
        "fallen": rules.fallen({a: _num(approaches.get(a)) for a in rules.APPROACHES}),
        "major_levels": [rules.major_levels(_num(b.get("minor"))) for b in _rows(c.bonds)],
        "costs": {
            # on the healthy score, not a damaged one (p.80-81)
            "approach": {a: rules.approach_cost(_num(healthy.get(a))) for a in rules.APPROACHES},
            "skill": {s: rules.skill_cost(_num(skills.get(s))) for s in rules.SKILLS},
            "mod": {"blood": rules.mod_cost(c.blood_mod), "guts": rules.mod_cost(c.guts_mod)},
        },
    }


# ---------------------------------------------------------------- checks

def _clamp(value, high):
    return max(0, min(_num(value), high))

# the track an attack with a skill harms (p.74)
ATTACK_TRACKS = {"physique": "blood", "weaponry": "blood", "insight": "guts", "impose": "guts"}


def _damage_bonus(inventory, track):
    carried = [{"bonuses": [{"track": b.get("track"), "kind": b.get("kind"),
                             "bonus": _clamp(b.get("bonus"), rules.MAX_ITEM_BONUS)}
                            for b in _rows(item.get("bonuses"))]}
               for item in _rows(inventory)]
    return rules.best_bonus(carried, track, "damage")


def _hit_text(hit, result):
    """A tie may be taken as success with a Consequence: still a hit (p.71, p.74)."""
    if not hit or result not in ("tie", "success", "flawless"):
        return ""
    return f" If you take the success: hit {hit}" if result == "tie" else f" Hit {hit}"


def check(character, dice, skill=None, approach=None, difficulty=0, assist=0,
          attack=False, defense=0, concentration=None):
    """A skill check or attack (p.68-75), or a concentration roll (p.76)."""
    if concentration is not None:
        return _concentrate(dice, concentration)
    rank = _clamp(_map(character.skills).get(skill), rules.MAX_RANK)  # p.50
    score = _clamp(_map(character.approaches).get(approach), rules.MAX_RANK)  # p.43
    target = rules.tn(rank, score, difficulty, assist)
    hit = None
    if attack:
        target = rules.attack_tn(target, defense)
        track = ATTACK_TRACKS.get(skill)
        damage = rules.attack_damage(
            target, _damage_bonus(character.inventory, track) if track else 0)
        hit = f"for {damage}{f' {track}' if track else ''} damage."
    result = {**rules.skill_check(target, rank > 0, dice), "hit": hit}
    rolled = result["roll"]
    if result["second"]:
        rolled = f"{rolled}, then {result['second']}"
    text = (f"{approach} {skill}: rolled {rolled} vs TN {target}. "
            f"{rules.RESULT_TEXT[result['result']]}.{_hit_text(hit, result['result'])}")
    return result, {}, {"section": "check", "kind": result["result"], "text": text,
                        "data": {"check": result}}


def _concentrate(dice, attack_number):
    target = rules.concentration_tn(attack_number)
    roll = rules.d6(dice)
    # "like with Skill Checks" (p.76): a tie is the player's choice (p.71)
    kind = rules.outcome(roll, target, ranked=False)
    held = {"success": True, "tie": None, "fail": False}[kind]
    result = {"roll": roll, "target": target, "held": held}
    said = {"success": "Held.", "fail": "Lost; no instance used.",
            "tie": f"{rules.RESULT_TEXT['tie']}. If you fail, no instance is used."}[kind]
    text = f"Concentration (attack #{attack_number}): rolled {roll} vs TN {target}. {said}"
    return result, {}, {"section": "powers", "kind": kind,
                        "text": text, "data": {"concentration": result}}


def upgrade(character, dice, track):
    """Spend 3 Blood or Guts on the last check (p.72). Only a command writes
    `data`, so the entry it is read from can't be made up by a client."""
    last = PlayLog.objects.filter(
        game="arc", character_id=character.pk, data__has_key="check").first()
    checked = last.data["check"] if last else None
    if not rules.can_upgrade(checked):
        raise ValidationError({"detail": "Only your last check can be upgraded, "
                                         "once, from a tie or a failure."})
    have = getattr(character, track)
    if have < rules.UPGRADE_COST:
        raise ValidationError({"detail": f"Not enough {track} to upgrade."})
    result = {**checked, "result": rules.upgrade(checked["result"]), "upgraded": True}
    text = (f"Spent {rules.UPGRADE_COST} {track}: now {rules.RESULT_TEXT[result['result']]}."
            f"{_hit_text(result['hit'], result['result'])}")
    return result, {track: have - rules.UPGRADE_COST}, {
        "section": "check", "kind": result["result"], "text": text, "data": {"check": result}}
