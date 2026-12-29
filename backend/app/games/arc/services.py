"""ARC creation: rolls and draft checks. Nothing here saves a row."""
import math

from django.forms.models import model_to_dict

from games.arc import models
from games.arc.domain import rules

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
