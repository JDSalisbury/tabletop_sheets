"""ARC command handlers and creation checks. Nothing here saves a row; a
command handler returns (result, patch, log entry) to `kernel.commands.run`."""
import math
import time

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
    if kind == "bonds":
        return rules.nd6(3, dice)  # levels to share among allies (p.61)
    if list_no in POWER_LISTS:
        rows = models.Power.objects.filter(kind=POWER_LISTS[list_no])
    else:
        rows = models.Item.objects.filter(list_no=list_no)
    return rules.roll_on_list([model_to_dict(r) for r in rows], count,
                              [{"name": n} for n in owned], dice=dice)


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


def _merge(raw, rows):
    """`rows`, the edited dicts of `raw`, back in their places (new ones last);
    what isn't a dict is written back unchanged."""
    rows = iter(rows)
    kept = [next(rows) if isinstance(v, dict) else v
            for v in (raw if isinstance(raw, list) else [])]
    return [*kept, *rows]


def _num(value):
    return value if type(value) is int and -1000 < value < 1000 else 0


MAX_MOD = 100  # ponytail: the book sets no limit on a bought modifier; this is ours
MAX_INSTANCES = 30  # ponytail: nor on power instances (p.57); as DraftSerializer
MAX_XP = 100_000  # ponytail: nor on XP; keeps an award inside the column


def _clamp(value, high):
    return max(0, min(_num(value), high))


def derived(c):
    """What the domain says about a saved hero; never stored."""
    approaches, healthy = _map(c.approaches), _map(c.healthy_approaches)
    skills = _map(c.skills)
    carried = _carried(c.inventory)
    bonds = c.bonds if isinstance(c.bonds, list) else []
    return {
        "fallen": rules.fallen({a: _num(approaches.get(a)) for a in rules.APPROACHES}),
        "best_bonuses": {t: {k: rules.best_bonus(carried, t, k) for k in ("damage", "defense")}
                         for t in ("blood", "guts")},
        "major_levels": [rules.major_levels(_num(_map(b).get("minor"))) for b in bonds],
        "bond_undos": [_undoable(_map(b)) for b in bonds],
        "costs": {
            # on the healthy score, not a damaged one (p.80-81)
            "approach": {a: rules.approach_cost(_clamp(healthy.get(a), rules.MAX_RANK)) for a in rules.APPROACHES},
            "skill": {s: rules.skill_cost(_clamp(skills.get(s), rules.MAX_RANK)) for s in rules.SKILLS},
            "mod": {t: rules.mod_cost(_clamp(getattr(c, f"{t}_mod"), MAX_MOD))
                    for t in ("blood", "guts")},
        },
    }


# ---------------------------------------------------------------- checks

# the track an attack with a skill harms (p.74)
ATTACK_TRACKS = {"physique": "blood", "weaponry": "blood", "insight": "guts", "impose": "guts"}


def _carried(inventory):
    """The inventory as `rules.best_bonus` can safely read it (p.54)."""
    return [{"bonuses": [{"track": b.get("track"), "kind": b.get("kind"),
                          "bonus": _clamp(b.get("bonus"), rules.MAX_ITEM_BONUS)}
                         for b in _rows(item.get("bonuses"))]}
            for item in _rows(inventory)]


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
            target,
            rules.best_bonus(_carried(character.inventory), track, "damage") if track else 0)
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


# ---------------------------------------------------------------- harm and rest

def _refuse(why):
    raise ValidationError({"detail": why})


def _entry(section, kind, text):
    return {"section": section, "kind": kind, "text": text}


def damage(character, dice, track, amount):
    """Harm to Blood or Guts; at zero or less the next harm goes to the
    Approaches, which the player then lowers by hand (p.80)."""
    result = rules.take_damage(getattr(character, track), amount)
    if result["toApproaches"]:
        patch, text = {}, f"{amount} {track} damage goes to your Approaches."
    else:
        patch = {track: result["value"]}
        text = f"Took {amount} {track} damage (now {result['value']})."
    return {"track": track, **result}, patch, _entry("health", "harm", text)


def heal(character, dice, amount):
    """The table's own healing: both tracks, never past today's maximum (p.81)."""
    patch = {"blood": min(character.blood_max, character.blood + amount),
             "guts": min(character.guts_max, character.guts + amount)}
    return patch, patch, _entry("health", "success", f"Healed {amount} Blood and {amount} Guts.")


def _fallen(character):
    now = _map(character.approaches)
    return rules.fallen({a: _num(now.get(a)) for a in rules.APPROACHES})


def death(character, dice):
    """A fallen hero who is let die: the Doomsday Clock consumes one Moment.
    Each ally's XP comes from their own bond levels with this hero, which this
    sheet doesn't hold (bonds can be uneven, p.60), so it is only told (p.81)."""
    if character.dead or not _fallen(character):
        _refuse("Only a fallen, living hero can die.")
    patch = {"dead": True}
    text = ("Your hero dies. Each ally gains XP equal to 3x their minor bond "
            "levels with you (p.81).")
    doom = _doom(character.doom)
    moment = doom["used"] < doom["moments"]  # none to take: no clock, or all gone
    if moment:  # p.81; no Omens passed, so no Omen dice (those are an advance's, p.33)
        r = rules.advance_clock({**doom, "omens": []}, dice)
        patch["doom"] = {**doom, "used": r["used"]}
        tail = ("Every moment is gone: the Doom arrives." if r["doomed"]
                else f"{doom['moments'] - r['used']} moments left.")
        text += f" The Doomsday Clock consumes a moment. {tail}"
    return {"moment": moment}, patch, _entry("health", "fail", text)


def fall(character, dice):
    """A fallen hero who lives: Approaches back and a new consequence; the
    sixth kills (p.80)."""
    if character.dead or not _fallen(character):
        _refuse("Only a fallen, living hero can roll a consequence.")
    stored = character.consequences if isinstance(character.consequences, list) else []
    have = sorted({n for n in stored if type(n) is int and 1 <= n <= len(rules.FALLEN)})
    rolled = rules.roll_consequence(have, dice)
    if rolled is None:
        _refuse("Your hero has suffered every consequence.")
    consequences = sorted([*have, rolled])
    dead = len(consequences) >= len(rules.FALLEN)
    healthy = _map(character.healthy_approaches)
    patch = {"approaches": {a: _clamp(healthy.get(a), rules.MAX_RANK) for a in rules.APPROACHES},
             "consequences": consequences, "dead": dead}
    text = ("The sixth consequence: your hero dies." if dead
            else f"Revived. Rolled {rolled}: {rules.FALLEN[rolled - 1]}.")
    powers = _powers(character)
    lost = sum(p["have"] for p in powers)
    if lost:  # a fall loses every instance (p.81)
        patch["powers"] = _merge(character.powers, [{**p, "have": 0} for p in powers])
        text += " All Spell and Technique instances are lost."
    return ({"consequence": rolled, "dead": dead, "instances_lost": lost}, patch,
            _entry("health", "fail" if dead else "harm", text))


def _health(c):
    return {"blood": c.blood, "blood_max": c.blood_max,
            "guts": c.guts, "guts_max": c.guts_max,
            "blood_mod": _clamp(c.blood_mod, MAX_MOD), "guts_mod": _clamp(c.guts_mod, MAX_MOD)}


def short_rest(character, dice):
    result = rules.short_rest(_health(character), dice)  # p.81
    blood, guts = result["rolled"]
    return (result, {"blood": result["blood"], "guts": result["guts"]},
            _entry("health", "success", f"Short rest: +{blood} Blood, +{guts} Guts."))


# ponytail: long rests (p.81, reroll OR 7 points) aren't counted; user ruling:
# trust the table, revisit with the DM panel.
def long_rest_roll(character, dice):
    result = rules.roll_health(_health(character), dice)  # p.81
    text = f"Long rest: today's Blood {result['blood']}, Guts {result['guts']}."
    return result, result, _entry("health", "success", text)


def long_rest_heal(character, dice, blood, guts):
    """Instead of rerolling: 7 points split freely (p.81)."""
    patch = {"blood": min(character.blood_max, character.blood + blood),
             "guts": min(character.guts_max, character.guts + guts)}
    return patch, patch, _entry("health", "success", f"Long rest: +{blood} Blood, +{guts} Guts.")


# ---------------------------------------------------------------- advancement

def _bond(character, bond):
    """(the bonds list, the minor levels and name of the one at `bond`)."""
    bonds = character.bonds if isinstance(character.bonds, list) else []
    if bond >= len(bonds) or not isinstance(bonds[bond], dict):
        _refuse("No such bond.")
    return (bonds, _clamp(bonds[bond].get("minor"), rules.MAX_MINOR),
            str(bonds[bond].get("name") or "an ally")[:120])


def _with_minor(bonds, bond, minor, gained=None):
    new = {"minor": minor} if gained is None else {"minor": minor, "gained": gained}
    return [{**b, **new} if i == bond else b for i, b in enumerate(bonds)]


def _gained(row):
    """Levels a bond got from gains and can still undo. Kept on the row, so it
    follows a rename or a removed neighbour; a player's write can't change it."""
    return _clamp(row.get("gained"), rules.MAX_MINOR)


def _undoable(row):
    return bool(_gained(row) and _clamp(row.get("minor"), rules.MAX_MINOR))


def bond_gain(character, dice, bond, gain):
    """One of the three ways a bond grows in play (p.61)."""
    bonds, have, name = _bond(character, bond)
    _, levels, box = rules.BOND_GAINS[gain]
    minor = rules.gain_bond(have, levels, box)
    if minor == have:
        _refuse("That can't raise this bond any further.")
    bonds = _with_minor(bonds, bond, minor, _gained(bonds[bond]) + minor - have)
    # the page logs nothing here
    text = f"Bond with {name}: +{minor - have} minor (now {minor})."
    return ({"bond": bond, "minor": minor}, {"bonds": bonds},
            _entry("bonds", "success", text))


def bond_sacrifice(character, dice, bond):
    """Give up a minor level for an immediate reroll (p.70, p.76)."""
    bonds, have, name = _bond(character, bond)
    if not have:
        _refuse("No minor bond levels to sacrifice.")
    gained = _gained(bonds[bond])  # the newest level goes first
    bonds = _with_minor(bonds, bond, have - 1, gained - 1 if gained else None)
    return ({"bond": bond, "minor": have - 1}, {"bonds": bonds},
            _entry("bonds", "", f"Sacrificed a bond level with {name}: reroll."))


def bond_gain_undo(character, dice, bond):
    """Take back one level a gain added: a misclick, so no reroll."""
    bonds, have, name = _bond(character, bond)
    if not _undoable(bonds[bond]):
        _refuse("No bond gain to undo.")
    gained = _gained(bonds[bond])
    return ({"bond": bond, "minor": have - 1},
            {"bonds": _with_minor(bonds, bond, have - 1, gained - 1)},
            _entry("bonds", "", f"Undid a bond level with {name} (now {have - 1})."))


def award_xp(character, dice, amount):
    """XP for time played (p.81)."""
    if max(character.xp_total, character.xp_unspent) > MAX_XP - amount:
        _refuse(f"XP can't go past {MAX_XP}.")
    patch = {"xp_total": character.xp_total + amount,
             "xp_unspent": character.xp_unspent + amount}
    text = f"Gained {amount} XP (total {patch['xp_total']}, {patch['xp_unspent']} unspent)."
    return patch, patch, {**_entry("xp", "success", text), "data": {"xp_award": amount}}


def last_award(character_id):
    """(log id, amount) of the newest XP award not yet undone, else None."""
    log = PlayLog.objects.filter(game="arc", character_id=character_id)  # newest first
    undone = [_map(e.data).get("xp_undo") for e in log.filter(data__has_key="xp_undo")]
    for entry in log.filter(data__has_key="xp_award"):
        amount = _num(_map(entry.data).get("xp_award"))
        if amount > 0 and entry.pk not in undone:
            return entry.pk, amount
    return None


def xp_award_undo(character, dice):
    """Take back an XP award made by mistake, unless it has been spent."""
    award = last_award(character.pk)
    if award is None:
        _refuse("No XP award to undo.")
    entry_id, amount = award
    if character.xp_unspent < amount:
        _refuse(f"That {amount} XP has already been spent.")
    patch = {"xp_total": max(0, character.xp_total - amount),
             "xp_unspent": character.xp_unspent - amount}
    text = (f"Undid an award of {amount} XP (total {patch['xp_total']}, "
            f"{patch['xp_unspent']} unspent).")
    return patch, patch, {**_entry("xp", "", text), "data": {"xp_undo": entry_id}}


def spend_xp(character, dice, kind, name):
    """Raise an Approach, Skill or modifier by one (p.81)."""
    # XP stays player-editable by PATCH, beside `award_xp`
    if kind == "approach":
        healthy = _map(character.healthy_approaches)
        have = _clamp(healthy.get(name), rules.MAX_RANK)  # the healthy score (p.80-81)
        cost, high = rules.approach_cost(have), rules.MAX_RANK  # p.43
    elif kind == "skill":
        have = _clamp(_map(character.skills).get(name), rules.MAX_RANK)
        cost, high = rules.skill_cost(have), rules.MAX_RANK  # p.50
    else:
        have = _clamp(getattr(character, f"{name}_mod"), MAX_MOD)
        cost, high = rules.mod_cost(have), MAX_MOD
    if have >= high:
        _refuse(f"{name} can't go any higher.")
    if character.xp_unspent < cost:
        _refuse(f"Needs {cost} XP; you have {character.xp_unspent}.")
    value = have + 1
    patch = {"xp_unspent": character.xp_unspent - cost}
    if kind == "approach":
        now = _map(character.approaches)
        patch["healthy_approaches"] = {**healthy, name: value}
        patch["approaches"] = {**now, name: min(high, _clamp(now.get(name), high) + 1)}
        what = f"{name} now +{value}"
    elif kind == "skill":
        patch["skills"] = {**_map(character.skills), name: value}
        what = f"{name} now +{value}"
    else:
        patch[f"{name}_mod"] = value
        what = f"{name} modifier now +{value}"
    # the page logs nothing here
    return ({"cost": cost, "value": value}, patch,
            _entry("", "success", f"Spent {cost} XP: {what}."))


# ---------------------------------------------------------------- powers

def _powers(character):
    return [{**p, "name": str(p.get("name") or ""),
             "have": _clamp(p.get("have"), MAX_INSTANCES),
             "max": _clamp(p.get("max"), MAX_INSTANCES)} for p in _rows(character.powers)]


def add_power(character, dice, name):
    """Learn a Spell or Technique, or gain another instance (p.57, p.87)."""
    power = models.Power.objects.filter(name=name).first()
    if power is None:
        _refuse("No such Spell or Technique.")
    powers = _powers(character)
    if any(p["name"] == name and p["max"] >= MAX_INSTANCES for p in powers):
        _refuse(f"No more instances of {name}.")
    powers = rules.add_power(powers, {"name": power.name, "kind": power.kind})
    result = next(p for p in powers if p["name"] == name)
    # the page logs nothing here
    text = (f"{name}: learned." if result["max"] == 1
            else f"{name}: gained an instance (now {result['max']}).")
    return result, {"powers": _merge(character.powers, powers)}, _entry("powers", "success", text)


def _refuse_resting(held, now):
    """An enhanced version's 15 minutes (p.86)."""
    until = held.get("rest_until")
    if rules.resting_ms({"rest_until": until if type(until) in (int, float) else 0}, now) > 0:
        _refuse(f"{held['name']} is still resting.")


def _held(character, name):
    powers = _powers(character)
    held = next((p for p in powers if p["name"] == name), None)
    if held is None:
        _refuse(f"You don't hold {name}.")
    return powers, held


def _set_power(character, powers, held, **fields):
    return {"powers": _merge(character.powers,
                             [{**p, **fields} if p is held else p for p in powers])}


def power_perform(character, dice, name):
    """The base version: its effect applies and uses one instance (p.86)."""
    powers, held = _held(character, name)
    power = models.Power.objects.filter(name=name).first()
    if power and not power.effect:  # a custom one has no row, and may
        _refuse(f"{name} has no base version.")
    if not held["have"]:
        _refuse(f"No instances of {name} left.")
    _refuse_resting(held, time.time_ns() // 1_000_000)
    have = held["have"] - 1
    return ({"name": name, "have": have}, _set_power(character, powers, held, have=have),
            _entry("powers", "success", f"{name}: performed."))


def power_ritual(character, dice, name):
    """Its ritual done by the end of a long rest: every instance back (p.86)."""
    powers, held = _held(character, name)
    return ({"name": name, "have": held["max"]},
            _set_power(character, powers, held, have=held["max"]),
            _entry("powers", "success", f"{name}: ritual done, all {held['max']} restored."))


def power_rest(character, dice, name, approach, difficulty=0):
    """The enhanced version: pay its Guts, check Arcana or Focus, use an
    instance even on a failure, then 15 minutes' rest (p.86)."""
    power = models.Power.objects.filter(name=name).first()
    powers = _powers(character)
    held = next((p for p in powers if p["name"] == name), None)
    if power is None or held is None or not power.enhanced:
        _refuse("You hold no enhanced version of that.")
    # `have` and `rest_until` are player-editable by PATCH
    if not held["have"]:
        _refuse(f"No instances of {name} left.")
    now = time.time_ns() // 1_000_000
    _refuse_resting(held, now)
    if character.guts < power.guts:  # never more than you have (p.86)
        _refuse("Not enough guts.")
    skill = "arcana" if power.kind == "spell" else "focus"
    rank = _clamp(_map(character.skills).get(skill), rules.MAX_RANK)
    score = _clamp(_map(character.approaches).get(approach), rules.MAX_RANK)
    check_ = rules.skill_check(rules.tn(rank, score, difficulty), rank > 0, dice)
    rest_until = now + rules.ENHANCED_REST_MS
    patch = {"guts": character.guts - power.guts,
             "powers": _merge(character.powers, [
                 {**p, "have": p["have"] - 1, "rest_until": rest_until}
                 if p is held else p for p in powers])}
    said = ("It fizzles; the instance is used" if check_["result"] == "fail"
            else rules.RESULT_TEXT[check_["result"]])
    text = (f"{name} enhanced: spent {power.guts} Guts, rolled {check_['roll']} vs TN "
            f"{check_['target']}. {said}. Not again for 15 real-time minutes.")
    return ({**check_, "rest_until": rest_until}, patch,
            _entry("powers", check_["result"], text))


# ---------------------------------------------------------------- the Doomsday Clock
# Each `_clock_*` takes the doom dict only and returns (result, new doom, entry),
# so a campaign-held clock (F1) can use them unchanged.

# ponytail: the book limits neither the play plan nor the Omens (p.30-33); ours
MAX_SESSIONS = 100
MAX_HOURS = 24
MAX_MOMENTS = math.ceil(1.5 * MAX_SESSIONS)  # the longest clock those build (p.32)
MAX_OMENS = 20
MAX_OMEN_TEXT = 200


def _doom(value):
    """The saved clock as the page reads it: blanks filled in."""
    doom = {**rules.blank_doom(), **_map(value)}
    doom["moments"] = _clamp(doom["moments"], MAX_MOMENTS)
    doom["used"] = _clamp(doom["used"], doom["moments"])
    if not isinstance(doom["omens"], list):
        doom["omens"] = []
    return doom


def _clock_setup(doom, sessions, hours, softer=None):
    """Moments from the play plan (p.32); the Omens stay."""
    if doom["moments"]:
        _refuse("A clock is already running.")
    built = rules.build_clock(sessions, hours)
    new = {**doom, **built, "used": 0}
    if softer is not None:
        new["softer"] = softer
    text = f"New Doomsday Clock: {built['moments']} moments, one every {built['every']}."
    return built, new, _entry("doom", "", text)


def _clock_advance(doom, dice):
    """One moment, plus the open Omens' 5s and 6s (p.33)."""
    if not doom["moments"]:
        _refuse("Build the Doomsday Clock first.")
    if doom["used"] >= doom["moments"]:
        _refuse("Every moment is gone already.")
    open_ = [o for o in _rows(doom["omens"]) if not o.get("resolved")]
    r = rules.advance_clock({**doom, "omens": open_[:MAX_OMENS]}, dice)
    said = f" Omen dice: {' '.join(map(str, r['dice']))}." if r["dice"] else ""
    more = f" {r['extra']} more consumed." if r["extra"] else ""
    tail = ("Every moment is gone: the Doom arrives." if r["doomed"]
            else f"{doom['moments'] - r['used']} moments left.")
    kind = "fail" if r["doomed"] else "harm" if r["extra"] else ""
    return r, {**doom, "used": r["used"]}, _entry("doom", kind, f"The clock advances.{said}{more} {tail}")


def _omen_add(doom, text=""):
    if len(doom["omens"]) >= MAX_OMENS:
        _refuse(f"No more than {MAX_OMENS} Omens.")
    omen = {"text": text, "resolved": False}
    new = {**doom, "omens": [*doom["omens"], omen]}
    # the page logs nothing here, nor on resolving; no section, so the last
    # advance stays beside the clock
    return ({"omen": len(new["omens"]) - 1}, new,
            _entry("", "", f"Omen added{f': {text}' if text else '.'}"))


def _omen_resolve(doom, omen):
    """Its cause is removed or made moot (p.31)."""
    omens = doom["omens"]
    if omen >= len(omens) or not isinstance(omens[omen], dict):
        _refuse("No such Omen.")
    if omens[omen].get("resolved"):
        _refuse("That Omen is already resolved.")
    new = {**doom, "omens": [{**o, "resolved": True} if i == omen else o
                             for i, o in enumerate(omens)]}
    name = str(omens[omen].get("text") or "")[:MAX_OMEN_TEXT]
    return ({"omen": omen}, new,
            _entry("", "success", f"Omen resolved{f': {name}' if name else '.'}"))


def _on_doom(character, fn, **kwargs):
    """Run a clock function on the hero's `doom` field."""
    result, doom, entry = fn(_doom(character.doom), **kwargs)
    return result, {"doom": doom}, entry


def clock_setup(character, dice, **data):
    return _on_doom(character, _clock_setup, **data)


def clock_advance(character, dice):
    return _on_doom(character, _clock_advance, dice=dice)


def omen_add(character, dice, **data):
    return _on_doom(character, _omen_add, **data)


def omen_resolve(character, dice, **data):
    return _on_doom(character, _omen_resolve, **data)
