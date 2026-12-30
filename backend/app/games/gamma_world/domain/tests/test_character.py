"""Gamma World character rules: golden-vector replay (RF-076) plus branch tests."""
import inspect
import json
import re
import unittest
from collections import Counter
from pathlib import Path

from games.gamma_world.domain import character as c
from kernel.domain.dice import Dice

HERE = Path(__file__).parent
VECTORS = json.loads((HERE / "vectors.json").read_text())
FIXTURES = HERE.parent.parent / "fixtures"

# config.js, catalog.js and createGWC.js; the decks and roleplay are RF-078
IN_SCOPE = (
    "statsRoll abilityMod setStartHP maxHP bloodied skillTotals compareTwo addToCompareTwo "
    "compareThreeSkills abilityScores overCharge advancementFor pickPatch "
    "levelUpPick levelUpPatch unlockedPowers discardAlpha junkRoll startingGearRolls "
    "itemsForRolls isMelee isRanged randomName createCharacter"
).split()
# setOverChargeMod is gone: its 8 or 4 has no book basis, the bonus is +2 (p.34)

# Where the book and the frozen JS differ (RF-133), by index in vectors.json.
# These roll DEX, INT and WIS in a different order (p.59): everything else must
# still match, and so must the three values taken together.
ABILITY_ORDER = {
    19, 20, 22, 23, 24, 25, 26, 28, 29, 30, 37, 38, 40, 42, 43, 44, 47, 48, 49, 50, 52, 53,
    54, 111, 115, 116, 118, 119, 120, 121, 124, 125, 126, 127, 128, 131, 132, 133, 134, 135,
    138, 139, 142, 143, 147, 148, 151, 152, 155, 156, 157, 158, 159, 160, 161, 163, 164,
    167, 168, 169, 170, 177, 179, 180, 181, 182, 193,
}
ROLLED = ({"DEX", "INT", "WIS"}, {"dexterity", "intelligence", "wisdom"})
DIVERGES = {
    55: "lower-case ability names take the 18 and 16 (p.59)",
    56: "lower-case ability names take the 18 and 16 (p.59)",
    60: "a string modifier is added, not joined (p.31)",
    194: "the same origin twice rerolls (user ruling, deviates from p.30)",
    579: "a 20 rolls twice more with no cap on results (p.75)",
    **dict.fromkeys(c.UBER_FEATURES, "user-approved paraphrase, p.33"),  # keyed by string
}
CONSTANTS = ("SKILLS", "ADVANCEMENT", "UBER_FEATURES", "POWER_PICKS")


def load(name):
    """Fixture rows as {id: pk, ...fields}, in file order (the vectors' header)."""
    return [{"id": r["pk"], **r["fields"]} for r in json.loads((FIXTURES / name).read_text())]


CATALOG = load("catalog.json")
# Engineered Human (p.56) has its own file: the frozen JS vector exporters walk
# every row of origins.json
ORIGINS = {o["origin"]: o for o in load("origins.json") + load("engineered_human.json")}


def paraphrased(value):
    """The frozen vectors hold the JS wording of the Uber features; swap in ours."""
    text = json.dumps(value)
    js = next(v["out"] for v in VECTORS if v["fn"] == "constants")["UBER_FEATURES"]
    for old, new in zip(js, c.UBER_FEATURES):
        text = text.replace(json.dumps(old), json.dumps(new))
    return json.loads(text)


def snake(name):
    return re.sub(r"(?<=[a-z])([A-Z]+)", r"_\1", name).lower()


def fixed(*floats):
    it = iter(floats)
    return Dice(lambda: next(it))


def rolls(*faces):
    """Dice that roll these (face, sides) in turn."""
    return fixed(*((face - 0.5) / sides for face, sides in faces))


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
                args = paraphrased(v["args"])
                if fn == "createCharacter":
                    args = [ORIGINS[a] for a in args] + [list(ORIGINS.values())]
                elif fn == "itemsForRolls":
                    args = [CATALOG if a == "$catalog" else a for a in args]
                elif fn == "startingGearRolls":
                    args = [o.get("tradeKit", False) for o in args]
                f = getattr(c, snake(fn))
                kw = {}
                if "dice" in inspect.signature(f).parameters:
                    # a diverging run may draw more than the JS recorded
                    spare = (0.5,) if i in DIVERGES else ()
                    kw["dice"] = Dice(lambda: next(floats, *spare))
                out = f(*args, **kw)
                got, want = json.loads(json.dumps(out, allow_nan=False)), paraphrased(v["out"])
                if i in DIVERGES:
                    self.assertNotEqual(got, want, "stale allowlist entry")
                    continue
                if i in ABILITY_ORDER:
                    self.assertNotEqual(got, want, "stale allowlist entry")
                    keys = next(k for k in ROLLED if k <= got.keys())
                    self.assertEqual(sorted(got[k] for k in keys),
                                     sorted(want[k] for k in keys))
                    got = {k: x for k, x in got.items() if k not in keys}
                    want = {k: x for k, x in want.items() if k not in keys}
                self.assertEqual(got, want)
                self.assertEqual(list(floats), [], "unconsumed floats")
        self.assertEqual(set(seen), set(IN_SCOPE))
        self.assertEqual(sum(seen.values()), 411)

    def test_constants(self):
        js = next(v["out"] for v in VECTORS if v["fn"] == "constants")
        for name in CONSTANTS:
            with self.subTest(name):
                got = json.loads(json.dumps(getattr(c, name)))
                if name == "UBER_FEATURES":
                    self.assertEqual(len(got), len(js[name]))
                    for new, old in zip(got, js[name]):
                        self.assertIn(new, DIVERGES)
                        self.assertNotEqual(new, old, "stale allowlist entry")
                    continue
                self.assertEqual(got, js[name])


class RollsTest(unittest.TestCase):
    def test_stats_are_3d6_p30(self):  # p.30, 59
        self.assertEqual(c.stats_roll(dice=fixed(0, 0, 0)), 3)
        self.assertEqual(c.stats_roll(dice=fixed(0.999, 0.999, 0.999)), 18)

    def test_1d4_plus_1_rolls_p75(self):  # p.75
        self.assertEqual(c.starting_gear_rolls(dice=rolls((1, 4), (5, 20), (5, 20)))["rolls"], 2)
        six = rolls((4, 4), *[(5, 20)] * 6)
        self.assertEqual(c.starting_gear_rolls(True, dice=six)["rolls"], 6)

    def test_20_rolls_twice_and_1_is_junk_p75(self):  # p.75, 81
        r = c.starting_gear_rolls(dice=rolls(
            (1, 4), (20, 20), (1, 20), (3, 10), (7, 10), (10, 10), (10, 10), (8, 20), (14, 20)))
        self.assertEqual([x["d20"] for x in r["results"]], [20, 1, 8, 14])
        self.assertEqual(r["results"][1]["junk"], ["3-7", "10-10"])
        catalog = [
            {"name": "Tent", "kind": "gear", "starting_roll": 8},
            {"name": "Fuel", "kind": "gear", "starting_roll": 14},
            {"name": "Board game", "kind": "junk", "junk_roll": "3-7"},
            {"name": "Weed whacker", "kind": "junk", "junk_roll": "10-10"},
        ]
        self.assertEqual([i["name"] for i in c.items_for_rolls(r["results"], catalog)],
                         ["Board game", "Weed whacker", "Tent", "Fuel"])

    def test_20s_are_not_capped_p75(self):  # p.75
        r = c.starting_gear_rolls(dice=rolls((1, 4), *[(20, 20)] * 25, *[(5, 20)] * 27))
        self.assertEqual(len(r["results"]), 52)

    def test_junk_roll_p81(self):  # p.81
        self.assertEqual(c.junk_roll(dice=rolls((8, 10), (4, 10))), "8-4")

    def test_random_name(self):  # app's list
        self.assertEqual(c.random_name(dice=fixed(0)), "Seymour")


HERO = {
    "lvl": 1, "hp": 16, "constitution": 18,
    "critical1": "crit A", "critical2": "crit B",
    "utility_1": "util A", "utility_2": "util B",
    "expert_1": "exp A", "expert_2": "exp B",
}
CRIT, UTIL, _ = c.POWER_PICKS


class AbilityTest(unittest.TestCase):
    def test_rolled_in_book_order_p59(self):  # p.59
        three = lambda face: ((face, 6),) * 3
        got = c.ability_scores("STR", "CHA", dice=rolls(
            *three(1), *three(2), *three(3), *three(4)))
        self.assertEqual(got, {"STR": 18, "CON": 3, "DEX": 6, "INT": 9, "WIS": 12, "CHA": 16})

    def test_names_in_any_case_p59(self):  # p.59
        got = c.ability_scores("str", "Con", dice=fixed(*[0] * 12))
        self.assertEqual(list(got), ["STR", "CON", "DEX", "INT", "WIS", "CHA"])
        self.assertEqual((got["STR"], got["CON"]), (18, 16))

    def test_better_modifier_plus_bonus_is_a_number_p31(self):  # p.31
        self.assertEqual(c.add_to_compare_two(2, "3", 1), 4)
        self.assertEqual(c.add_to_compare_two("0", -1, 10), 10)


class EngineeredHumanTest(unittest.TestCase):
    ROW = ORIGINS["Engineered Human"]

    def test_same_origin_twice_rerolls(self):  # user ruling, deviates from p.30
        yeti, giant = ORIGINS["Yeti"], ORIGINS["Giant"]
        pool = [yeti, self.ROW, giant]
        # three draws among three rows: Yeti, Engineered Human, then Giant
        got = c.create_character(yeti, yeti, pool, dice=fixed(0, 0.5, 0.9, *[0] * 17))
        self.assertEqual((got["origin1_first"], got["origin2_second"]), ("Yeti", "Giant"))
        with self.assertRaises(ValueError):
            c.create_character(yeti, yeti, [yeti, self.ROW], dice=fixed())

    def test_engineered_human_is_never_produced(self):  # user ruling
        yeti = ORIGINS["Yeti"]
        got = c.create_character(
            yeti, self.ROW, [ORIGINS["Giant"]], dice=fixed(0, *[0] * 17))
        self.assertEqual(got["origin2_second"], "Giant")
        with self.assertRaises(ValueError):
            c.create_character(self.ROW, yeti, [yeti], dice=fixed())

    def test_two_skills_p56(self):  # p.56, 60
        char = {"lvl": 1, "origin2_second": "Engineered Human",
                "skill1": "science", "skill1_mod": 4, "skill2": "interaction", "skill2_mod": 4}
        bonus = {s["name"]: s["bonus"] for s in c.skill_totals(char)}
        self.assertEqual((bonus["science"], bonus["interaction"]), (8, 4))


class ChoiceSkillTest(unittest.TestCase):
    def test_picked_skill_gets_the_bonus(self):  # user ruling, p.60
        char = {"lvl": 1, "skill1": "Choice", "skill1_mod": 4, "skill2": "science", "skill2_mod": 4}
        bonus = {s["name"]: s["bonus"] for s in c.skill_totals(char, choice_skill="Stealth")}
        self.assertEqual((bonus["stealth"], bonus["science"], bonus["nature"]), (4, 4, 0))
        stacked = c.skill_totals(char, choice_skill="science")
        self.assertEqual(sum(s["bonus"] for s in stacked), 8)


class LevelTest(unittest.TestCase):
    def test_level_2_adds_5_hp_and_a_critical_p32(self):  # p.31-32
        self.assertEqual(c.level_up_patch(HERO, "crit B"),
                         {"lvl": 2, "hp": 35, "critical_choice_lvl_2": "crit B"})

    def test_level_4_has_no_pick_p32(self):  # p.32
        self.assertEqual(c.level_up_patch({**HERO, "lvl": 3}), {"lvl": 4, "hp": 45})

    def test_level_6_gives_the_other_critical_p34(self):  # p.34
        got = c.level_up_patch({**HERO, "lvl": 5, "critical_choice_lvl_2": "crit B"})
        self.assertEqual(got, {"lvl": 6, "hp": 55, "critical_choice_lvl_2": "crit B",
                               "critical_choice_lvl_6": "crit A"})

    def test_missed_pick_fills_both_slots_p32(self):  # p.32
        self.assertEqual(c.pick_patch(HERO, UTIL, "util A", 7),
                         {"utility_choice_lvl_3": "util A", "utility_choice_lvl_7": "util B"})
        self.assertEqual(c.pick_patch(HERO, CRIT, "crit A", 3), {"critical_choice_lvl_2": "crit A"})
        self.assertEqual(c.level_up_patch({**HERO, "lvl": 6}, "util B"),
                         {"lvl": 7, "hp": 60, "utility_choice_lvl_3": "util B",
                          "utility_choice_lvl_7": "util A"})

    def test_advancement_table_p32(self):  # p.32
        self.assertEqual(c.advancement_for("7")["xp"], 5000)
        self.assertIsNone(c.advancement_for(11))

    def test_level_10_records_uber_p33(self):  # p.33
        self.assertEqual(c.level_up_patch({**HERO, "lvl": 9}, None, "uber 2")["uber_feature"], "uber 2")

    def test_hit_points_p31(self):  # p.31
        self.assertEqual(c.set_start_hp(18), 30)
        self.assertEqual(c.max_hp({"constitution": 17, "lvl": 3}), 39)
        self.assertEqual(c.bloodied({"constitution": 17, "lvl": 3}), 19)

    def test_skills_stack_p60(self):  # p.60
        got = c.skill_totals({
            "lvl": 6, "strength": 16, "dexterity": 15, "wisdom": 13, "intelligence": 4,
            "charisma": 8, "skill1": "athletics", "skill1_mod": 4, "skill2": "Athletics",
            "skill2_mod": 4, "skill3": "", "skill3_mod": 0})
        by = {s["name"]: s for s in got}
        self.assertEqual(len(got), 10)
        self.assertEqual(by["athletics"]["total"], 6 + 3 + 8)
        self.assertEqual(by["science"]["total"], 6 - 3)
        self.assertEqual(by["stealth"]["bonus"], 0)

    def test_unlocked_powers_p32(self):  # p.32, 34
        char = {"lvl": 7, "novice_1": "n1", "novice_2": "n2", "critical1": "cA", "critical2": "cB",
                "utility_1": "uA", "utility_2": "uB", "critical_choice_lvl_2": "cB",
                "utility_choice_lvl_3": "uA"}
        self.assertEqual([p["text"] for p in c.unlocked_powers(char)],
                         ["n1", "n2", "cB", "cA", "uA", "uB"])
        low = {**char, "lvl": 2, "utility_choice_lvl_3": None}
        self.assertEqual([p["text"] for p in c.unlocked_powers(low)], ["n1", "n2", "cB"])

    def test_discard_and_keep_p67(self):  # p.33, 67
        cards = [{"name": "A", "used": True, "keep": False},
                 {"name": "B", "used": True, "keep": True}]
        got = c.discard_alpha({"lvl": 4, "alpha_mutations": cards})
        self.assertEqual([x["name"] for x in got], ["", ""])
        kept = c.discard_alpha(
            {"lvl": 8, "uber_feature": c.UBER_FEATURES[2], "alpha_mutations": cards})
        self.assertEqual([(x["name"], x["used"]) for x in kept],
                         [("B", False), ("", False), ("", False)])


class TodaysBehaviorTest(unittest.TestCase):
    """What the JS does with odd or missing values, each confirmed with node."""

    def test_choice_skill_is_not_counted(self):
        got = c.skill_totals({"lvl": 1, "skill1": "choice", "skill1_mod": 4})
        self.assertEqual({s["bonus"] for s in got}, {0})

    def test_missing_is_nan_but_null_is_zero(self):
        self.assertIsNone(c.set_start_hp(c._MISSING))
        self.assertEqual(c.set_start_hp(None), 12)
        self.assertIsNone(c.max_hp({}))
        self.assertIsNone(c.bloodied({"lvl": 1}))
        self.assertEqual(c.max_hp({"constitution": None, "lvl": None}), 7)
        self.assertIsNone(c.ability_mod("x"))
        self.assertEqual(c.ability_mod(None), -5)
        self.assertEqual(c.level_up_patch({}), {"lvl": None, "hp": None})
        self.assertIsNone(c.level_up_pick({}))
        self.assertIsNone(c.advancement_for(None))
        athletics = c.skill_totals({})[1]
        self.assertEqual((athletics["bonus"], athletics["mod"], athletics["total"]), (0, None, None))

    def test_empty_character(self):
        self.assertEqual(c.unlocked_powers({}), [])
        self.assertEqual(len(c.discard_alpha({})), 1)
        self.assertFalse(c.is_melee({}))
        self.assertEqual(c.items_for_rolls([{}], [{"starting_roll": None}]), [])

    def test_missing_option_text_drops_the_key(self):
        self.assertEqual(c.pick_patch({}, CRIT, "x", 6), {"critical_choice_lvl_2": "x"})
        self.assertEqual(
            c.unlocked_powers({"lvl": 6, "critical_choice_lvl_2": "x"}),
            [{"kind": "Critical", "level": 2, "text": "x"}])

    def test_type_errors(self):
        for call in (
            lambda: c.max_hp(None),
            lambda: c.skill_totals({"skill1": 5}),
            lambda: c.ability_scores(None, "STR", dice=fixed()),
            lambda: c.discard_alpha(
                {"uber_feature": c.UBER_FEATURES[2], "alpha_mutations": [None]}),
            lambda: c.items_for_rolls(None, []),
            lambda: c.create_character({}, {}, dice=fixed(0, 0)),
        ):
            with self.assertRaises(TypeError):
                call()

    def test_origin_without_fields_drops_keys(self):
        origin = {"skill": "Nature", "bonus": "Bio", "ability": "CON"}
        got = c.create_character(origin, origin, dice=fixed(*[0] * 17))
        self.assertNotIn("novice_1", got)
        self.assertIsNone(got["ac"])


if __name__ == "__main__":
    unittest.main()
