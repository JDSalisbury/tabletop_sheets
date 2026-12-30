"""ARC rules: golden-vector replay plus one test per branch.

vectors.json is a frozen fixture: it was exported from the old browser rules,
which are deleted, so there is nothing to regenerate it from.
"""
import inspect
import json
import re
import unittest
from pathlib import Path

from games.arc.domain import rules
from kernel.domain.dice import Dice

VECTORS = json.loads((Path(__file__).parent / "vectors.json").read_text())


def snake(name):
    return re.sub(r"([A-Z])", lambda m: "_" + m[1].lower(), name)


def replay(*faces):
    """A Dice that rolls these faces in turn (cycling)."""
    state = {"i": 0}

    def rnd():
        v = (faces[state["i"] % len(faces)] - 1) / 6
        state["i"] += 1
        return v
    return Dice(rnd)


class VectorTest(unittest.TestCase):
    def test_every_vector(self):
        self.assertEqual(len(VECTORS), 188)
        for i, v in enumerate(VECTORS):
            with self.subTest(i=i, fn=v["fn"]):
                if v["fn"] == "constants":
                    got = {k: getattr(rules, k) for k in v["out"]}
                    self.assertEqual(json.loads(json.dumps(got)), v["out"])
                    continue
                floats = iter(v["random"])
                dice = Dice(lambda: next(floats))
                fn = getattr(rules, snake(v["fn"]))
                args = json.loads(json.dumps(v["args"]))
                if v["fn"] == "tn":
                    out = fn(**args[0])
                elif "dice" in inspect.signature(fn).parameters:
                    out = fn(*args, dice=dice)
                else:
                    out = fn(*args)
                self.assertEqual(json.loads(json.dumps(out)), v["out"])
                self.assertEqual(list(floats), [], "unconsumed floats")


class ChecksTest(unittest.TestCase):
    def test_tn_and_outcomes_p70_71(self):
        self.assertEqual(rules.tn(skill=2, approach=1, difficulty=-1, assist=2), 4)
        self.assertEqual(rules.outcome(2, 4, True), "success")
        self.assertEqual(rules.outcome(4, 4, True), "tie")
        self.assertEqual(rules.outcome(5, 4, True), "fail")
        self.assertEqual(rules.outcome(1, 4, True, 1), "flawless")
        self.assertEqual(rules.outcome(1, 4, False, 1), "success")  # unranked

    def test_ranked_one_rolls_again_p71(self):
        self.assertEqual(rules.skill_check(4, True, replay(1, 1)),
                         {"roll": 1, "second": 1, "target": 4, "result": "flawless"})
        self.assertIsNone(rules.skill_check(4, False, replay(1))["second"])

    def test_upgrade_p72(self):
        self.assertEqual(rules.upgrade("tie"), "success")
        self.assertEqual(rules.upgrade("fail"), "tie")
        self.assertTrue(rules.can_upgrade({"result": "fail"}))
        self.assertFalse(rules.can_upgrade({"result": "tie", "upgraded": True}))
        self.assertFalse(rules.can_upgrade({"result": "success"}))
        self.assertFalse(rules.can_upgrade(None))

    def test_attacks_p74_76(self):
        self.assertEqual(rules.attack_damage(4, 2), 6)
        self.assertEqual(rules.attack_damage(-18), 0)
        self.assertEqual(rules.attack_tn(5, 2), 3)
        self.assertEqual(rules.concentration_tn(1), 6)
        self.assertEqual(rules.concentration_tn(3), 4)

    def test_best_bonus(self):
        inv = [{"bonuses": [{"track": "blood", "kind": "defense", "bonus": 1}]}, {}]
        self.assertEqual(rules.best_bonus(inv, "blood", "defense"), 1)
        self.assertEqual(rules.best_bonus(inv, "guts", "damage"), 0)
        self.assertEqual(rules.best_bonus(None, "blood", "damage"), 0)


class HarmTest(unittest.TestCase):
    def test_damage_below_zero_goes_to_approaches_p80(self):
        self.assertEqual(rules.take_damage(2, 5), {"value": -3, "toApproaches": 0})
        self.assertEqual(rules.take_damage(-3, 4), {"value": -3, "toApproaches": 4})

    def test_fallen_p80(self):
        self.assertTrue(rules.fallen({"creative": 0, "careful": 0, "concerted": 0}))
        self.assertFalse(rules.fallen({"creative": 0, "careful": 1, "concerted": 0}))

    def test_consequence_repeats_reroll_and_sixth_kills_p80(self):
        self.assertEqual(rules.roll_consequence([1, 2], replay(2, 1, 5)), 5)
        self.assertIsNone(rules.roll_consequence([1, 2, 3, 4, 5, 6], replay(1)))

    def test_rests_p81(self):
        hurt = {"blood": 3, "blood_max": 8, "guts": 7, "guts_max": 8}
        self.assertEqual(rules.short_rest(hurt, replay(6, 4)),
                         {"rolled": [6, 4], "blood": 8, "guts": 8})
        self.assertEqual(rules.roll_health({"blood_mod": 4, "guts_mod": 2}, replay(3, 3, 1, 2)),
                         {"blood": 10, "blood_max": 10, "guts": 5, "guts_max": 5})


class BondsXpTest(unittest.TestCase):
    def test_bonds_p61(self):
        self.assertEqual(rules.major_levels(6), 1)
        self.assertEqual(rules.major_levels(12), 3)
        self.assertEqual(rules.gain_bond(7, 2, 2), 8)
        self.assertEqual(rules.gain_bond(4, 1, 1), 4)  # only fills box 1
        self.assertEqual(rules.gain_bond(8, 4, 3), 12)
        self.assertEqual(rules.gain_bond(9, 1, 2), 9)  # past the box: keeps minor

    def test_xp_p81(self):
        self.assertEqual(rules.approach_cost(1), 6)
        self.assertEqual(rules.skill_cost(2), 6)
        self.assertEqual(rules.mod_cost(4), 5)


class CreationTest(unittest.TestCase):
    def test_assignment_p44_50(self):
        self.assertTrue(rules.approaches_valid({"creative": 2, "careful": 0, "concerted": 1}))
        self.assertFalse(rules.approaches_valid({"creative": 2, "careful": 2, "concerted": 0}))
        self.assertTrue(rules.mods_valid(4, 2))
        self.assertFalse(rules.mods_valid(7, -1))
        self.assertTrue(rules.skills_valid({"academic": 2, "guile": 2, "focus": 1, "trade": 1, "observe": 1}))
        self.assertFalse(rules.skills_valid({"academic": 2, "guile": 2, "focus": 1}))

    def test_random_creation_bounds_p44_51(self):
        d = Dice()
        for _ in range(200):
            a = rules.roll_approaches(d)
            self.assertTrue(1 <= sum(a.values()) <= 6 and max(a.values()) <= 3)
            s = rules.roll_skills(d)
            self.assertTrue(2 <= sum(s.values()) <= 12 and max(s.values()) <= 3)

    def test_random_skills_table_p51(self):
        self.assertEqual(rules.roll_skills(replay(1, 2, 1, 1, 6, 6)), {"academic": 2, "focus": 1})
        # +2 Insight with one point left becomes +1
        self.assertEqual(rules.roll_skills(replay(1, 2, 2, 1, 2, 2)), {"impose": 2, "insight": 1})

    def test_extra_inventory_p53(self):
        weak = {"approaches": {"creative": 1, "careful": 0, "concerted": 0},
                "blood_mod": 1, "guts_mod": 1, "skills": {"tinker": 1, "trade": 1}}
        self.assertEqual(rules.extra_shares(weak), 3)
        self.assertEqual(rules.point_budget(weak), 57)
        self.assertEqual(rules.dice_budget(weak), 21)
        strong = {**weak, "approaches": {"creative": 2, "careful": 1, "concerted": 0},
                  "blood_mod": 3, "guts_mod": 3, "skills": {"a": 2, "b": 2, "c": 1}}
        self.assertEqual(rules.point_budget(strong), 30)

    def test_roll_on_list_p52_54(self):
        lst = [{"name": "Sword", "points": 13, "bonuses": []},
               {"name": "Darts", "points": 7, "bonuses": []},
               {"name": "Crit", "points": 12, "bonuses": [{"track": "guts", "kind": "defense", "bonus": 2}]}]
        self.assertEqual(rules.roll_on_list(lst, 3, dice=replay(6, 6, 1))["name"], "Sword")
        # an owned Guts item rerolls: 12 then 7
        self.assertEqual(rules.roll_on_list(lst, 2, [lst[2]], dice=replay(6, 6, 6, 1))["name"], "Darts")
        self.assertIsNone(rules.roll_on_list(lst, 4, dice=replay(6)))  # 24: never on a list

    def test_powers_stack_p57(self):
        bw = {"name": "Bind Weapon", "kind": "spell"}
        two = rules.add_power(rules.add_power([], bw), bw)
        self.assertEqual(two, [{"name": "Bind Weapon", "kind": "spell", "have": 2, "max": 2}])

    def test_finish_hero_p45_80(self):
        done = rules.finish_hero({**rules.blank_hero(), "approaches": {"creative": 2, "careful": 1, "concerted": 0}},
                                 replay(1, 1, 6, 6))
        self.assertEqual((done["blood"], done["guts"]), (5, 15))
        self.assertEqual(done["healthy_approaches"], {"creative": 2, "careful": 1, "concerted": 0})


class ClockTest(unittest.TestCase):
    def test_build_clock_p32(self):
        self.assertEqual(rules.build_clock(1, 4), {"moments": 12, "every": "30 minutes"})
        self.assertEqual(rules.build_clock(1, 2.5)["moments"], 8)
        self.assertEqual(rules.build_clock(2, 5), {"moments": 15, "every": "hour"})
        self.assertEqual(rules.build_clock(7, 4), {"moments": 11, "every": "session"})

    def test_advance_clock_p33(self):
        clock = {**rules.blank_doom(), "moments": 9, "used": 2}
        self.assertEqual(rules.advance_clock(clock, replay(2, 5, 5)),
                         {"used": 5, "dice": [2, 5, 5], "extra": 2, "doomed": False})
        soft = {**clock, "softer": True, "omens": [{"resolved": True}, {}, {}]}
        r = rules.advance_clock(soft, replay(6, 6))
        self.assertEqual((r["used"], len(r["dice"])), (4, 2))
        end = rules.advance_clock({**clock, "used": 8}, replay(6, 6, 6))
        self.assertEqual((end["used"], end["doomed"]), (9, True))

    def test_resting_ms_p86(self):
        self.assertEqual(rules.resting_ms({"rest_until": 1000 + rules.ENHANCED_REST_MS}, 1000), 900000)
        self.assertEqual(rules.resting_ms({"rest_until": 500}, 1000), 0)
        self.assertEqual(rules.resting_ms({}, 1000), 0)
        self.assertIsInstance(rules.resting_ms({"rest_until": 10 ** 18}), int)

    def test_extra_shares_missing_keys_match_js(self):
        # node: {blood_mod:1,guts_mod:1} -> 2; {approaches:{a:1},skills:{a:9},blood_mod:9} -> 1; {} -> 1
        self.assertEqual(rules.extra_shares({"blood_mod": 1, "guts_mod": 1}), 2)
        self.assertEqual(rules.extra_shares({"approaches": {"a": 1}, "skills": {"a": 9}, "blood_mod": 9}), 1)
        self.assertEqual(rules.extra_shares({}), 1)


if __name__ == "__main__":
    unittest.main()
