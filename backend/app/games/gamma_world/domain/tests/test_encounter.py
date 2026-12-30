"""Gamma World encounter combat math: golden-vector replay (RF-079) plus branch
tests ported from encounter.check.mjs. Pages are the book's printed ones."""
import inspect
import json
import unittest
from collections import Counter
from pathlib import Path

from games.gamma_world.domain import encounter as e
from games.gamma_world.domain.tests.test_character import rolls, snake
from kernel.domain.dice import Dice

HERE = Path(__file__).parent
VECTORS = json.loads((HERE / "encounter_vectors.json").read_text())
FIXTURES = HERE.parent.parent / "fixtures"

# power text lives in test_powers.py
IN_SCOPE = (
    "parseDice d20 rollDice rollEach initiativeMod defenses defenseBreakdown payFor "
    "takeDamage heal hpState rollAttack critExtras rollDamage armorOf attackEffects "
    "ongoingTotal speedOf adjustDamage overchargeBonus activeConditional "
    "traits traitRules carrying"
).split()
# Where the rulings differ from the frozen JS (RF-133), by index in
# encounter_vectors.json
DIVERGES = {
    **dict.fromkeys((8, 203), "the same trait from both origins stacks"),
    **dict.fromkeys((1390, 1391, 1424, 1477, 1478, 1511), "fast healing 3 is regeneration 3"),
    **dict.fromkeys((1369, 1370, 1456, 1457),
                    "Reanimated's level heal is its own key so regeneration adds"),
}
CONSTANTS = ("WEAPON_TABLE", "ARMOR_TABLE", "CONDITIONS", "SITUATIONS")


def load(name, key):
    return {r["fields"][key]: r["fields"] for r in json.loads((FIXTURES / name).read_text())}


ORIGINS = load("origins.json", "origin") | load("engineered_human.json", "origin")
CATALOG = load("catalog.json", "name")
WEAPONS = {w["key"]: w for w in e.WEAPON_TABLE}


def sheet(names, more):
    """The exporter's {origins: [...]} reference (encounter.vectors.mjs)."""
    rows = [ORIGINS[n] for n in names]
    char = {k: 10 + sum(o[k] for o in rows) for k in ("ac", "fort", "ref", "will")}
    for n, o in enumerate(rows, 1):
        char |= {
            f"defense{n}": o["defense"],
            f"defense_ability{n}": o["lvl_1"],
            f"critical{n}": o["lvl_2_or_6"],
            f"novice_{n}": o["novice"],
            f"utility_{n}": o["utility"],
            f"expert_{n}": o["expert"],
        }
    return char | more


def resolve(v):
    if isinstance(v, list):
        return [resolve(x) for x in v]
    if not isinstance(v, dict):
        return v
    if set(v) == {"origin", "field"}:
        return ORIGINS[v["origin"]][v["field"]]
    v = {k: resolve(x) for k, x in v.items()}
    if "origins" in v:
        return sheet(v.pop("origins"), v)
    if isinstance(v.get("gear"), str):
        c = CATALOG[v.pop("gear")]
        return {
            "name": c["name"],
            "note": c["description"],
            "armor_type": c["armor_type"],
            "ac_bonus": c["ac_bonus"],
            "equipped": True,
        } | v
    if isinstance(v.get("weapon"), str):
        c = CATALOG[v.pop("weapon")]
        row = WEAPONS[c["weapon_category"]]
        return {
            "name": c["name"],
            "note": "",
            "category": row["key"],
            "ability_modifier": row["pair"],
            "accuracy": row["accuracy"],
            "dice": row["dice"],
            "range": row.get("range", ""),
            "bonus": 0,
            "equipped": True,
        } | v
    return v


def call(fn, args, dice):
    """Run a vector: a trailing null is an omitted argument, a JS option object
    becomes keyword arguments."""
    f = getattr(e, snake(fn))
    params = inspect.signature(f).parameters
    args = resolve(args)
    while args and args[-1] is None:
        args.pop()
    kw = {}
    options = {"defenses": 1, "payFor": 2, "rollAttack": 1, "rollDamage": 2,
               "attackEffects": 1, "activeConditional": 1, "adjustDamage": 3}
    at = options.get(fn)
    if at is not None and len(args) > at:
        kw = {snake(k): v for k, v in args.pop(at).items()}
    if "dice" in params:
        kw["dice"] = dice
    return f(*args, **kw)


class VectorTest(unittest.TestCase):
    def test_every_vector(self):
        seen = Counter()
        for i, v in enumerate(VECTORS):
            fn = v["fn"]
            if fn not in IN_SCOPE:
                continue
            seen[fn] += 1
            with self.subTest(i=i, fn=fn):
                floats = iter(v["random"])
                out = call(fn, v["args"], Dice(lambda: next(floats)))
                got = json.loads(json.dumps(out, allow_nan=False))
                if i in DIVERGES:
                    self.assertNotEqual(got, v["out"], "stale allowlist entry")
                    continue
                self.assertEqual(got, v["out"])
                self.assertEqual(list(floats), [], "unconsumed floats")
        self.assertEqual(set(seen), set(IN_SCOPE))
        self.assertEqual(sum(seen.values()), 809)

    def test_constants(self):
        js = next(v["out"] for v in VECTORS if v["fn"] == "constants")
        for name in CONSTANTS:
            with self.subTest(name):
                self.assertEqual(json.loads(json.dumps(getattr(e, name))), js[name])


# the check file's sample sheet
ELLAN = {
    "lvl": 6, "constitution": 18, "strength": 16, "dexterity": 15, "intelligence": 4,
    "wisdom": 13, "charisma": 8, "ac": 10, "fort": 12, "ref": 13, "will": 12,
    "hp": 55, "weapons": [],
}
LIGHT = {"name": "Duster", "armor_type": "light", "ac_bonus": 3, "equipped": True}
HEAVY = {"name": "Riot gear", "armor_type": "heavy", "ac_bonus": 7, "equipped": True}
SHIELD = {"name": "Yield sign", "armor_type": "shield", "ac_bonus": 1, "equipped": True}
PULSE = {"attackBonus": 10, "damage": {"dice": {"count": 1, "sides": 10}, "flat": 16}}


def ellan(**more):
    return ELLAN | more


class ActionsTest(unittest.TestCase):
    def test_trading_down_p17(self):  # p.17
        self.assertEqual(e.pay_for("standard", {}), "standard")
        self.assertIsNone(e.pay_for("standard", {"standard": True}))
        self.assertEqual(e.pay_for("move", {"move": True}), "standard")
        self.assertEqual(e.pay_for("minor", {"minor": True, "move": True}), "standard")
        self.assertIsNone(e.pay_for("free", {}))

    def test_dazed_gets_one_action_p84(self):  # p.84
        self.assertIsNone(e.pay_for("minor", {"move": True}, dazed=True))
        self.assertEqual(e.pay_for("minor", {}, dazed=True), "minor")


class HitPointsTest(unittest.TestCase):
    def test_negative_damage_is_nothing_p22(self):  # p.22
        self.assertEqual(e.take_damage(10, 2, -5), {"hp": 10, "temp": 2})

    def test_temporary_hit_points_go_first_p22(self):  # p.22
        self.assertEqual(e.take_damage(20, 5, 8), {"hp": 17, "temp": 0})
        self.assertEqual(e.take_damage(20, 10, 8), {"hp": 20, "temp": 2})

    def test_healing_from_dying_p23(self):  # p.22, 23
        self.assertEqual(e.heal(ellan(hp=-4), 10), 10)
        self.assertEqual(e.heal(ellan(hp=50), 27), 55)

    def test_missing_amount_is_an_error(self):
        """Damage and healing need a number (p.22)."""
        for call in (
            lambda: e.take_damage(20, 5, None),
            lambda: e.heal(ellan(), None),
            lambda: e.adjust_damage(ellan(), None),
        ):
            with self.assertRaises(TypeError):
                call()

    def test_bloodied_dying_dead_p23(self):  # p.22, 23
        self.assertEqual(e.hp_state(ellan(hp=28)), "ok")
        self.assertEqual(e.hp_state(ellan(hp=27)), "bloodied")
        self.assertEqual(e.hp_state(ellan(hp=0)), "dying")
        self.assertEqual(e.hp_state(ellan(hp=-27)), "dead")


class DefensesTest(unittest.TestCase):
    def test_prone_against_far_ranged_attacks_p85(self):  # p.85
        char = {"lvl": 1, "ac": 10, "fort": 10, "ref": 10, "will": 10}
        base = e.defenses(char)
        far = e.defenses(char, conditions=["prone"], ranged_nonadjacent=True)
        self.assertEqual({k: far[k] - base[k] for k in base}, dict.fromkeys(base, 2))
        self.assertEqual(e.defenses(char, conditions=["prone"]), base)
        self.assertEqual(e.defenses(char, ranged_nonadjacent=True), base)

    def test_stats_p31(self):  # p.31
        self.assertEqual(
            e.defenses(ellan(ref=14)), {"AC": 18, "FORT": 22, "REF": 22, "WILL": 19}
        )
        self.assertEqual(e.initiative_mod(ELLAN), 8)

    def test_second_wind_p22(self):  # p.22
        self.assertEqual(e.defenses(ELLAN, second_wind=True)["AC"], e.defenses(ELLAN)["AC"] + 2)

    def test_unconscious_p85(self):  # p.85
        self.assertEqual(
            e.defenses(ELLAN, conditions=["unconscious"])["WILL"],
            e.defenses(ELLAN)["WILL"] - 5,
        )

    def test_best_armor_and_shield_p72(self):  # p.72
        base = e.defenses(ELLAN)["AC"]
        ac = lambda *gear: e.defenses(ellan(gear=list(gear)))["AC"]
        self.assertEqual(ac(LIGHT), base + 3)
        self.assertEqual(ac(HEAVY, SHIELD), base - 2 + 7 + 1)
        self.assertEqual(ac(LIGHT, HEAVY), base - 2 + 7)
        self.assertEqual(ac(HEAVY | {"equipped": False}), base)
        rope = {"name": "Rope", "ac_bonus": 0, "equipped": True}
        self.assertEqual(e.armor_of({"gear": [rope]})["armor"], 0)

    def test_breakdown_totals_match_p31(self):  # p.31, 72
        cases = [
            ELLAN,
            ellan(gear=[LIGHT, SHIELD]),
            ellan(gear=[HEAVY]),
            ellan(defense1="While you're Conscious, you gain +2 AC and Ref."),
            ellan(defense1="You gain a +1 to your Reflex, AC, and Speed "
                           "when you are not wearing heavy armor."),
        ]
        for c in cases:
            d = e.defenses(c)
            for row in e.defense_breakdown(c):
                self.assertEqual(row["total"], d[row["key"]], row["key"])
        heavy = e.defense_breakdown(cases[2])[0]
        self.assertTrue(any(p.get("note") == "not with heavy armor" for p in heavy["parts"]))


class RulingsTest(unittest.TestCase):
    def test_fast_healing_is_regeneration(self):  # user ruling
        hemo = {"defense_ability1": ORIGINS["Hemokinetic"]["lvl_1"]}
        self.assertEqual(e.trait_rules(hemo)["startHeal"], 3)

    def test_heavy_wins_an_armor_tie(self):  # user ruling, p.72
        light, heavy = LIGHT | {"ac_bonus": 0}, HEAVY | {"ac_bonus": 0}
        for gear in ([light, heavy], [heavy, light]):
            self.assertEqual(e.armor_of({"gear": gear})["type"], "heavy")

    def test_duplicate_traits_stack(self):  # user ruling, p.34
        char = {"defense_ability1": ORIGINS["Extraterrestrial"]["lvl_1"],
                "defense_ability2": ORIGINS["Engineered Human"]["lvl_1"]}
        self.assertEqual(e.trait_rules(char)["omegaCharge"], 4)


class EngineeredHumanTest(unittest.TestCase):
    def test_overcharge_p56(self):  # p.34, 56
        self.assertEqual(
            e.overcharge_bonus({"origin1_first": "Engineered Human"}, ["Psi"]), 2)
        self.assertEqual(e.overcharge_bonus(
            {"origin2_second": "Engineered Human", "overcharge_bonus1": "Bio"}, ["Psi"]), 0)

    def test_traits_p56(self):  # p.56
        row = ORIGINS["Engineered Human"]
        self.assertEqual(e.trait_rules({"defense_ability2": row["lvl_1"]})["omegaCharge"], 2)


class AttackTest(unittest.TestCase):
    def test_max_dice_p18(self):  # p.18
        self.assertEqual(e.roll_dice({"count": 2, "sides": 8}, True, dice=rolls()), 16)
        self.assertEqual(e.roll_dice({"count": 3, "sides": 6}, dice=Dice(lambda: 0)), 3)

    def test_attack_roll_p18(self):  # p.18, 67
        self.assertEqual(
            e.roll_attack(PULSE, dice=rolls((11, 20))),
            {"die": 11, "bonus": 10, "advantage": False, "total": 21,
             "crit": False, "fumble": False},
        )
        self.assertEqual(e.roll_attack(PULSE, advantage=True, dice=rolls((11, 20)))["total"], 23)
        self.assertEqual(e.roll_attack(PULSE, modifier=-2, dice=rolls((11, 20)))["total"], 19)
        self.assertTrue(e.roll_attack(PULSE, dice=rolls((20, 20)))["crit"])
        self.assertTrue(e.roll_attack(PULSE, dice=rolls((1, 20)))["fumble"])

    def test_hit_damage_p18(self):  # p.18
        self.assertEqual(e.roll_damage(ELLAN, PULSE, dice=rolls((3, 10)))["total"], 19)

    def test_critical_adds_benefit_dice_p34(self):  # p.18, 34
        c = ellan(
            critical_choice_lvl_2="When you score a critical hit the attack deals "
                                  "1d10 extra DMG and one creature is immobilized.",
            critical_choice_lvl_6="When you score a critical hit, the target takes "
                                  "ongoing 10 physical (save ends).",
            critical1="a",
            critical2="b",
        )
        self.assertEqual(len(e.crit_extras(c)), 2)
        out = e.roll_damage(c, PULSE, crit=True, dice=rolls((6, 10)))
        self.assertEqual(out["rolls"], [10])
        self.assertEqual([x["rolls"] for x in out["extra"]], [[6]])
        self.assertEqual(out["total"], 10 + 16 + 6)

    def test_miss_half_damage_p27(self):  # p.16, 27
        streak = {"damage": {"dice": {"count": 2, "sides": 10}, "flat": 9}}
        out = e.roll_damage(ELLAN, streak, miss=True, dice=rolls((3, 10), (4, 10)))
        self.assertEqual(out["total"], 8)

    def test_weakened_halves_p85(self):  # p.16, 85
        item = {"damage": {"dice": {"count": 1, "sides": 10}, "flat": 9}}
        out = e.roll_damage(ELLAN, item, weakened=True, dice=rolls((3, 10)))
        self.assertEqual(out["total"], 6)
        self.assertEqual(e.halve(15, True, True), 3)
        self.assertEqual(e.halve(15, False, False), 15)

    def test_bonus_dice_are_part_of_the_damage_p18(self):  # p.16, 18, 85
        item = {"damage": {"dice": {"count": 1, "sides": 8}, "flat": 0}}
        hit = e.roll_damage({"lvl": 1}, item, dice=rolls((5, 8)))
        weak = e.add_bonus_dice(hit, "1d12", weakened=True, dice=rolls((7, 12)))
        self.assertEqual((weak["total"], weak["weakened"]), (6, True))  # (5 + 7) // 2
        weak_hit = e.roll_damage({"lvl": 1}, item, weakened=True, dice=rolls((5, 8)))
        again = e.add_bonus_dice(weak_hit, "1d12", dice=rolls((7, 12)))
        self.assertEqual(again["total"], 6)
        self.assertEqual(e.add_bonus_dice(hit, "1d12", dice=rolls((7, 12)))["total"], 12)
        crit = e.roll_damage({"lvl": 1}, item, crit=True, dice=rolls())
        self.assertEqual(e.add_bonus_dice(crit, "1d12", dice=rolls())["total"], 20)
        miss = e.roll_damage({"lvl": 1}, item, miss=True, dice=rolls((5, 8)))
        self.assertIs(e.add_bonus_dice(miss, "1d12", dice=rolls()), miss)
        self.assertIs(e.add_bonus_dice(hit, "", dice=rolls()), hit)

    def test_flat_hit_rolls_nothing(self):  # p.27
        item = {"damage": {"flat": 7}}
        self.assertEqual(e.roll_damage({}, item, dice=rolls())["total"], 7)


class TraitTest(unittest.TestCase):
    def test_initiative_saves_resist_p31(self):  # pp.35-57
        t = e.traits(
            {
                "defense1": "Ref +2",
                "defense_ability1": "Gain +8 bonus to initiative checks.",
                "defense2": "You gain a +2 bonus on saving throws.",
                "defense_ability2": "Gain resist 10 electricity.",
            }
        )
        self.assertEqual((t["initiative"], t["saves"]), (8, 2))
        self.assertEqual(t["resist"], [{"amount": 10, "type": "electricity", "when": ""}])
        allies = "Allies adjacent to you gain a +5 bonus to death saving throws."
        self.assertEqual(e.traits({"defense_ability1": allies})["saves"], 0)

    def test_speed_p31(self):  # p.31, 72, 85
        speedster = {
            "lvl": 1, "dexterity": 10, "speed": 6,
            "defense_ability1": "Gain a +2 Bonus to speed while wearing light armor or no armor.",
        }
        self.assertEqual(e.speed_of(speedster), 8)
        self.assertEqual(e.speed_of(speedster | {"gear": [HEAVY]}), 5)
        for text, speed in (
            ("Take a -1 penalty to speed.", 5),
            ("Reduce your speed by 1.", 5),
            ("You gain a +1 to Speed.", 7),
            ("You have a -1 to speed.", 5),
        ):
            self.assertEqual(e.speed_of({"speed": 6, "defense_ability1": text}), speed, text)
        giant = "You move your speed, even while wearing heavy armor or carrying a heavy load."
        self.assertEqual(
            e.speed_of({"speed": 6, "defense_ability1": giant, "gear": [HEAVY]}), 6
        )
        self.assertEqual(e.speed_of({"speed": 6}, ["slowed"]), 2)
        self.assertEqual(e.speed_of({"speed": 6}, ["immobilized"]), 0)

    def test_resist_and_vulnerable_p104(self):  # p.104, pp.35-57
        amount = lambda c, n, kind, **kw: e.adjust_damage(c, n, kind, **kw)["amount"]
        plant = {"defense_ability1": "Whenever you take fire damage, you take 5 extra fire damage."}
        self.assertEqual(amount(plant, 8, "fire"), 13)
        self.assertEqual(
            amount({"defense_ability1": "Gain resist 10 electricity."}, 8, "electricity"), 0
        )
        ecto = {"defense_ability1": "While you're bloodied, you gain resist 5 to all DMG."}
        self.assertEqual(amount(ecto, 8, "fire"), 8)
        self.assertEqual(amount(ecto, 8, "fire", bloodied=True), 3)
        rats = {
            "defense1": "Gain resist 5 to all DMG against melee and raged attacks, "
                        "and vulnerable 5 to DMG from area and close attacks.",
            "defense_ability1": "You can't be knocked prone.",
        }
        self.assertEqual(amount(rats, 10, "physical", attack_kind="melee"), 5)
        self.assertEqual(amount(rats, 10, "physical", attack_kind="area"), 15)
        self.assertEqual(amount(rats, 10, "physical"), 10)
        self.assertEqual(e.trait_rules(rats)["immune"], ["prone"])
        lep = {"defense1": "You gain resist 10 to a type you specify "
                           "at the start of each encounter."}
        self.assertEqual(amount(lep, 12, "fire", chosen="fire"), 2)
        self.assertEqual(amount(lep, 12, "cold", chosen="fire"), 12)

    def test_overcharge_p34(self):  # p.34
        char = {"overcharge_bonus1": "Dark", "overcharge_bonus2": "Bio"}
        self.assertEqual(e.overcharge_bonus(char, ["Dark", "Psychic"]), 2)
        self.assertEqual(e.overcharge_bonus(char, ["Bio"]), 0)

    def test_conscious_and_telekinesis_p85(self):  # pp.35-57, 85
        tk = ellan(
            defense1="While you're Conscious, you gain +2 AC and Ref.",
            defense_ability1="You take a -2 penalty to attack rolls of attacks "
                             "you make using this trait.",
        )
        self.assertEqual(e.defenses(tk)["AC"], e.defenses(ELLAN)["AC"] + 2)
        self.assertEqual(
            e.defenses(tk, conditions=["unconscious"])["AC"], e.defenses(ELLAN)["AC"] - 5
        )
        self.assertEqual(e.attack_effects(char=tk, situations=["telekinesis"])["modifier"], -2)
        self.assertEqual(e.trait_rules(tk)["situations"], ["telekinesis"])

    def test_flying_penalty(self):  # pp.35-57
        hawk = {"defense_ability1": "While flying you take a -2 penalty to attack rolls."}
        angel = {"defense1": "You take a -2 penalty to attacks while flying."}
        for char in (hawk, angel):
            self.assertEqual(e.attack_effects(char=char, situations=["flying"])["modifier"], -2)
        self.assertEqual(e.attack_effects(char=angel)["modifier"], 0)

    def test_not_heavy_armor(self):  # pp.35-57, 72
        fey = ellan(
            speed=6,
            defense1="You gain a +1 to your Reflex, AC, and Speed "
                     "when you are not wearing heavy armor.",
        )
        self.assertEqual(e.defenses(fey)["REF"], e.defenses(ELLAN)["REF"] + 1)
        self.assertEqual(e.speed_of(fey), 7)
        self.assertEqual(e.speed_of(fey | {"gear": [HEAVY]}), 5)

    def test_combat_advantage_and_stunned_p84(self):  # pp.35-57, 84-85
        empath = {"defense1": "You and each ally adjacent to you never grant combat advantage."}
        self.assertFalse(e.attack_effects(["stunned"], char=empath)["grantsCA"])
        ai = {"defense_ability1": "You don't grant combat advantage while dazed. You can take "
                                  "one standard action on your turn while stunned."}
        self.assertFalse(e.attack_effects(["dazed"], char=ai)["grantsCA"])
        out = e.attack_effects(["stunned"], char=ai)
        self.assertEqual((out["noActions"], out["standardOnly"]), (False, True))

    def test_saving_throw_bonuses(self):  # pp.35-57
        two = e.traits({"defense1": "You gain a +5 bonus to saving throws to end stunned or dazed."})
        self.assertEqual(two["saves"], 0)
        self.assertEqual(two["rules"]["saveVs"], {"stunned": 5, "dazed": 5})
        witch = {"defense_ability1": "You gain a +2 bonus to stealth, perception, "
                                     "and saving throws when you are outdoors."}
        self.assertEqual(e.traits(witch)["saves"], 0)
        self.assertEqual(e.active_conditional(witch, situations=["outdoors"])[0]["saves"], 2)

    def test_one_off_rules(self):  # pp.35-57
        for text, key, value in (
            ("At the start of each encounter, you gain combat advantage against all targets "
             "until the end of your first turn.", "startCA", True),
            ("You have regeneration 1.", "startHeal", 1),
            ("Whenever you start your turn and have at least 1 hit point, you regain hit "
             "points equal to your LVL.", "startHealLevel", True),
            ("Whenever you regain hit points, you take a -2 penalty to all defenses.",
             "healPenalty", 2),
            ("Whenever you take fire, radiation, or radiant damage, make a saving throw. If "
             "you fail, you become dazed.", "dazeOn", ["fire", "radiation", "radiant"]),
            ("Gain a +2 bonus to opportunity attack rolls.", "opportunity", 2),
            ("You gain a +1 bonus to attack rolls against bloodied opponents", "vsBloodied", 1),
            ("When you run, add +3 to speed instead of +2.", "runSpeed", 3),
            ("You gain a +2 bonus to Omega Charge checks.", "omegaCharge", 2),
            ("You take a -2 penalty to Omega Charge rolls.", "omegaCharge", -2),
            ("Your effective leve is increased by two for the purposes of salvaging.",
             "salvageLevel", 2),
            ("When you hit an enemy on a surprise round, you deal +1d12 damage.",
             "surpriseDice", "1d12"),
            ("You are never surpirsed", "immune", ["surprised"]),
            ("When you are dying, you don't fall uncounscious until you have failed one death "
             "saving throw.", "dyingConscious", True),
            ("When you pass a death save, you regain hit points equal to your level.",
             "deathSaveHeal", "level"),
        ):
            self.assertEqual(e.trait_rules({"defense_ability1": text})[key], value, text)


class ConditionsTest(unittest.TestCase):
    def test_prone_weakened_running_p85(self):  # p.20, 84-85
        self.assertEqual(
            e.attack_effects(["prone", "weakened"]),
            {"modifier": -2, "halfDamage": True, "grantsCA": True, "noActions": False,
             "standardOnly": False, "dazed": False},
        )
        self.assertEqual(e.attack_effects(running=True)["modifier"], -5)
        self.assertTrue(e.attack_effects(["stunned"])["noActions"])
        self.assertEqual(len(e.CONDITIONS), 13)
        self.assertEqual(len(e.WEAPON_TABLE), 12)

    def test_ongoing_highest_per_type_p84(self):  # p.27, 84
        self.assertEqual(
            e.ongoing_total(
                [{"amount": 5, "type": "fire"}, {"amount": 10, "type": "fire"},
                 {"amount": 5, "type": "poison"}]
            ),
            [{"type": "fire", "amount": 10}, {"type": "poison", "amount": 5}],
        )


if __name__ == "__main__":
    unittest.main()


class SheetTextLimitTests(unittest.TestCase):
    """Sheet text is player-written."""

    def test_parse_dice_drops_text_past_the_cap(self):
        self.assertEqual(e.parse_dice("x" * 1997 + "2d8"),
                         {"count": 2, "sides": 8})
        self.assertIsNone(e.parse_dice("x" * 2000 + "2d8"))
        self.assertIsNone(e.parse_dice("1" * 100_000))  # quadratic if not cut

    def test_huge_numbers_are_capped(self):
        self.assertEqual(e.parse_dice("999999999d999999999"),
                         {"count": 20, "sides": 100})
        t = e.traits({"defense1": "resist " + "9" * 5000 + " to fire"})
        self.assertEqual(t["resist"][0]["amount"], 100)

    def test_a_5000_digit_salvage_level_is_no_bonus(self):
        text = "effective level is increased by " + "9" * 5000 + " for the purposes of salvaging"
        self.assertEqual(e.trait_rules({"defense1": text})["salvageLevel"], 0)

    def test_start_heal(self):
        self.assertEqual(e.start_heal({"startHealLevel": True}, 4), 4)
        self.assertEqual(e.start_heal({"startHeal": 3}, 4), 3)
        self.assertEqual(e.start_heal({}, 4), 0)

    def test_level_heal_and_regeneration_add(self):  # RF-138, pp.35-57
        undead = ORIGINS["Reanimated"]["defense"]
        for other, alone, both in (("Vampire", 1, 5), ("Hemokinetic", 3, 7)):
            with self.subTest(other):
                o = ORIGINS[other]
                text = {"defense_ability1": o["defense"], "defense_ability2": o["lvl_1"]}
                self.assertEqual(e.start_heal(e.trait_rules(text), 4), alone)
                rules = e.trait_rules(text | {"defense1": undead})
                self.assertEqual(rules["startHeal"], alone)
                self.assertEqual(e.start_heal(rules, 4), both)
        self.assertEqual(e.start_heal(e.trait_rules({"defense1": undead}), 4), 4)
