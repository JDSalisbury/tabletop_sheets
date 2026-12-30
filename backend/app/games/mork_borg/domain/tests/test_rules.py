"""Mörk Borg play rules: golden-vector replay (RF-074 scope) plus branch tests.

vectors.json is a frozen fixture: it was exported from the old browser rules,
which are deleted, so there is nothing to regenerate it from.
"""
import inspect
import json
import re
import unittest
from pathlib import Path

from games.mork_borg.domain import rules
from kernel.domain.dice import Dice

VECTORS = json.loads((Path(__file__).parent / "vectors.json").read_text())
# creation rules (RF-075) are replayed by test_creation.py
IN_SCOPE = {"roll", "load", "drModifiers", "test", "attack", "soak", "broken",
            "canUsePowers", "dailyPowers", "readScroll", "rest", "getBetter",
            "signed", "constants"}


def snake(name):
    return re.sub(r"([A-Z])", lambda m: "_" + m[1].lower(), name)


def fixed(*floats):
    """A Dice that returns these floats in turn."""
    it = iter(floats)
    return Dice(lambda: next(it))


class VectorTest(unittest.TestCase):
    def test_every_in_scope_vector(self):
        n = 0
        for i, v in enumerate(VECTORS):
            if v["fn"] not in IN_SCOPE:
                continue
            n += 1
            with self.subTest(i=i, fn=v["fn"]):
                if v["fn"] == "constants":
                    got = {k: getattr(rules, k) for k in v["out"]}
                    self.assertEqual(json.loads(json.dumps(got)), v["out"])
                    continue
                floats = iter(v["random"])
                dice = Dice(lambda: next(floats))
                fn = getattr(rules, snake(v["fn"]))
                args = json.loads(json.dumps(v["args"]))
                if "dice" in inspect.signature(fn).parameters:
                    out = fn(*args, dice=dice)
                else:
                    out = fn(*args)
                self.assertEqual(json.loads(json.dumps(out)), v["out"])
                self.assertEqual(list(floats), [], "unconsumed floats")
        self.assertEqual(n, 503)


CHAR = {"strength": 0, "agility": 0, "presence": 1, "toughness": 0,
        "armor": {"tier": 0, "current_tier": 0}, "equipment": [], "weapons": [], "scrolls": []}


def char(**kw):
    return {**CHAR, **kw}


class TestTest(unittest.TestCase):
    def test_crit_and_fumble_p26(self):
        hi = rules.test(char(), "strength", 18, dice=fixed(0.99))
        self.assertTrue(hi["crit"] and hi["success"])
        lo = rules.test(char(strength=3), "strength", 2, dice=fixed(0.0))
        self.assertTrue(lo["fumble"] and not lo["success"])

    def test_dr_modifiers_p24_27_29_47(self):
        heavy = char(armor={"tier": 3, "current_tier": 1})
        self.assertEqual(rules.dr_modifiers(heavy, "agility"), [{"dr": 4, "why": "heavy armor"}])
        self.assertEqual(rules.dr_modifiers(heavy, "agility", {"defence": True}),
                         [{"dr": 2, "why": "heavy armor"}])
        med = char(armor={"tier": 2, "current_tier": 2})
        self.assertEqual(rules.dr_modifiers(med, "strength"), [])
        cls = char(classRules="Presence and agility tests are DR -2")
        self.assertEqual(rules.dr_modifiers(cls, "presence"), [{"dr": -2, "why": "class"}])
        dr14 = char(classRules="Agility tests are DR14")
        self.assertEqual(rules.dr_modifiers(dr14, "agility"), [{"dr": 2, "why": "class"}])
        self.assertEqual(rules.dr_modifiers(dr14, "agility", {"defence": True}), [])

    def test_load_p27(self):
        c = char(equipment=[{}] * 9, weapons=[{"name": "Bite"}, {"name": "Axe"}])
        self.assertEqual(rules.load(c), {"items": 10, "limit": 8, "heavy": True, "impossible": False})
        self.assertEqual(rules.dr_modifiers(c, "strength"), [{"dr": 2, "why": "heavy load"}])

    def test_missing_strength_is_not_heavy_like_js(self):
        c = {"agility": 1, "equipment": [{}] * 30}
        self.assertEqual(rules.dr_modifiers(c, "agility"), [])
        self.assertEqual(rules.load(c)["heavy"], False)
        self.assertEqual(rules.load(c)["impossible"], False)

    def test_unnamed_weapon_counts_in_load(self):
        self.assertEqual(rules.load(char(weapons=[{}]))["items"], 1)


class ViolenceTest(unittest.TestCase):
    def test_attack_p29(self):
        sword = {"name": "Sword", "damage": "d8"}
        self.assertEqual(rules.attack(char(), sword, 12, dice=fixed(0.0))["damage"], 0)
        self.assertEqual(rules.attack(char(), sword, 12, dice=fixed(0.99, 0.0))["damage"], 2)  # crit doubles
        bite = rules.attack(char(), {"name": "Bite", "damage": "d4"}, 18, dice=fixed(0.45, 0.0))
        self.assertEqual(bite["dr"], 10)

    def test_unnamed_weapon_is_not_bite(self):
        r = rules.attack(char(), {"damage": "d4"}, 18, dice=fixed(0.0))
        self.assertEqual(r["dr"], 18)

    def test_ranged_tests_presence_p29(self):
        r = rules.attack(char(presence=3), {"name": "Bow", "damage": "d6", "ranged": True},
                         dice=fixed(0.0))
        self.assertEqual(r["ability"], "presence")

    def test_soak_p29(self):
        c = char(armor={"tier": 3, "current_tier": 3}, shield=True)
        self.assertEqual(rules.soak(c, 3, dice=fixed(0.99)), {"armor": 6, "shield": 1, "taken": 0})
        self.assertEqual(rules.soak(char(), 3, dice=fixed())["taken"], 3)

    def test_broken_p29(self):
        self.assertIn("Unconscious", rules.broken(dice=fixed(0.0, 0.0, 0.0))["text"])
        self.assertIn("Broken or severed limb", rules.broken(dice=fixed(0.3, 0.0, 0.0, 0.0))["text"])
        self.assertIn("Lost eye", rules.broken(dice=fixed(0.3, 0.99, 0.0, 0.0))["text"])
        self.assertIn("Hemorrhage", rules.broken(dice=fixed(0.6, 0.0))["text"])
        self.assertEqual(rules.broken(dice=fixed(0.99)), {"r": 4, "text": "Dead.", "dead": True})


class FixtureClassRulesTest(unittest.TestCase):
    """The rules match on words in the class text, so check the real fixture rows."""

    classes = {r["fields"]["name"]: r["fields"]["rules"] for r in json.loads(
        (Path(__file__).parents[2] / "fixtures" / "classes.json").read_text())}

    def of(self, name, **kw):
        return char(classRules=self.classes[name], **kw)

    def test_dr_modifiers_p47_48(self):
        scum, deserter = self.of("Gutterborn Scum"), self.of("Fanged Deserter")
        self.assertEqual(rules.test(scum, "presence", 12, dice=fixed(0.5))["dr"], 10)
        self.assertEqual(rules.test(deserter, "agility", 12, dice=fixed(0.5))["dr"], 14)
        self.assertEqual(rules.test(deserter, "agility", 12, {"defence": True}, dice=fixed(0.5))["dr"], 12)

    def test_powers_p47_55(self):
        armor = {"tier": 2}
        self.assertEqual(rules.can_use_powers(self.of("Heretical Priest", armor=armor)), "")
        self.assertIn("Illiterate", rules.can_use_powers(self.of("Fanged Deserter")))


class CommandRulesTest(unittest.TestCase):
    def test_initiative_p29(self):
        low = rules.initiative(char(agility=2), dice=fixed(0.4, 0.99))  # 3, then 6
        self.assertEqual(low, {"side": 3, "pcs_first": False, "total": 8})
        high = rules.initiative(char(agility=-3), dice=fixed(0.5, 0.0))  # 4, then 1
        self.assertEqual(high, {"side": 4, "pcs_first": True, "total": -2})

    def test_defence_fumble_drops_armor_a_tier_p29(self):
        worn = char(armor={"tier": 2, "current_tier": 2})
        self.assertEqual(rules.defend(worn, dice=fixed(0.0))["current_tier"], 1)
        self.assertIsNone(rules.defend(worn, dice=fixed(0.5))["current_tier"])
        self.assertIsNone(rules.defend(char(), dice=fixed(0.0))["current_tier"])  # no armor

    def test_zero_hp_is_broken_and_a_4_kills_p28_29(self):
        self.assertEqual(rules.set_hp(3, 0, dice=fixed(0.99))["hp"], -1)
        self.assertEqual(rules.set_hp(3, 0, dice=fixed(0.6, 0.0))["hp"], 0)
        self.assertEqual(rules.set_hp(3, -2, dice=fixed()), {"hp": -2, "broken": None})
        self.assertEqual(rules.set_hp(0, 0, dice=fixed()), {"hp": 0, "broken": None})

    def test_omens_regain_only_when_depleted_p38(self):
        self.assertEqual(rules.regain_omens(0, "d4", dice=fixed(0.99)), 4)
        self.assertIsNone(rules.regain_omens(1, "d4", dice=fixed()))
        self.assertEqual(rules.omens_max("d2"), 2)


class PowersRestTest(unittest.TestCase):
    def test_can_use_powers_p24_55(self):
        self.assertEqual(rules.can_use_powers(char()), "")
        self.assertIn("medium", rules.can_use_powers(char(armor={"tier": 2})))
        priest = char(armor={"tier": 2}, classRules="Use Powers while wearing medium armor")
        self.assertEqual(rules.can_use_powers(priest), "")
        self.assertIn("medium", rules.can_use_powers({**priest, "armor": {"tier": 3}}))
        self.assertIn("Illiterate", rules.can_use_powers(char(classRules="Illiterate")))
        self.assertIn("zweih", rules.can_use_powers(char(weapons=[{"name": "Zweihänder"}])))

    def test_unnamed_weapon_can_use_powers(self):
        self.assertEqual(rules.can_use_powers(char(weapons=[{}])), "")

    def test_daily_powers_p34(self):
        self.assertEqual(rules.daily_powers(char(presence=-3), dice=fixed(0.0)), 0)
        self.assertEqual(rules.daily_powers(char(presence=2), dice=fixed(0.99)), 6)

    def test_read_scroll_failure_costs_hp_p34(self):
        self.assertEqual(rules.read_scroll(char(), dice=fixed(0.0, 0.99))["hpLost"], 2)
        self.assertNotIn("hpLost", rules.read_scroll(char(), dice=fixed(0.99)))

    def test_rest_p31(self):
        c = {"hp": 2, "max_hp": 5}
        self.assertEqual(rules.rest(c, "night", dice=fixed(0.99))["hp"], 5)  # capped
        self.assertEqual(rules.rest(c, "breath", dice=fixed(0.0))["hp"], 3)
        sick = {**c, "infected": True}
        self.assertEqual(rules.rest(sick, "night", dice=fixed(0.99))["hp"], -4)
        self.assertEqual(rules.rest(sick, "breath", dice=fixed(0.0))["hp"], 3)  # only night is infected


class GetBetterTest(unittest.TestCase):
    base = {"max_hp": 4, "strength": 6, "agility": 1, "presence": -3, "toughness": 0, "silver": 10}

    def test_get_better_p33(self):
        # 6d10 = 60 >= max_hp: +d6(1); strength up capped at 6; agility 1 rolling 1
        # drops; presence floors at -3; debris 4 is 3d10 silver
        r = rules.get_better(self.base, dice=fixed(
            *[0.99] * 6, 0.0, 0.99, 0.0, 0.0, 0.5, 0.5, 0.0, 0.0, 0.0))
        self.assertEqual(r["next"], {"max_hp": 5, "strength": 6, "agility": 0, "presence": -3,
                                     "toughness": 1, "silver": 13})
        self.assertIsNone(r["scroll"])

    def test_debris_scrolls_p33(self):
        for f, kind in ((0.7, "unclean"), (0.99, "sacred")):
            r = rules.get_better(self.base, dice=fixed(*[0.0] * 11, f))
            self.assertEqual(r["scroll"], kind)


if __name__ == "__main__":
    unittest.main()
