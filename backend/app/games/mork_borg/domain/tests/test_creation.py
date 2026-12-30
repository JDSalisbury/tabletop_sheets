"""Mörk Borg character creation: golden-vector replay (RF-075) plus branch tests."""
import inspect
import json
import re
import unittest
from pathlib import Path

from games.mork_borg.domain import creation
from kernel.domain.dice import Dice

HERE = Path(__file__).parent
VECTORS = json.loads((HERE / "vectors.json").read_text())
FIXTURES = HERE.parent.parent / "fixtures"
IN_SCOPE = {"abilityFromScore", "rollTable", "randomScroll", "createCharacter",
            "extraSpecialty", "rollSpecialties", "randomName", "withPresence"}


def load(name):
    """Fixture rows as {id: pk, ...fields}, in file order (the vectors' header)."""
    return [{"id": r["pk"], **r["fields"]} for r in json.loads((FIXTURES / name).read_text())]


REF = {k: load(f"{k}.json") for k in ("classes", "items", "scrolls", "tables")}


def cls(name):
    return next(c for c in REF["classes"] if c["name"] == name)


def snake(name):
    return re.sub(r"([A-Z])", lambda m: "_" + m[1].lower(), name)


def fixed(*floats):
    it = iter(floats)
    return Dice(lambda: next(it))


def resolve(fn, args):
    """Vector args name the fixtures ("$ref", "$tables", a class) instead of repeating them."""
    out = []
    for i, a in enumerate(args):
        if a == "$ref":
            a = REF
        elif a in ("$tables", "$scrolls"):
            a = REF[a[1:]]
        elif isinstance(a, str) and fn == "createCharacter" and i == 1:
            a = cls(a)
        elif isinstance(a, str) and fn in ("extraSpecialty", "rollSpecialties") and i == 0:
            a = cls(a)
        out.append(a)
    return out


NAMES = [r for r in REF["tables"] if r["table"] == "names"]
# user ruling Q16: names come off the book's table, not the JS syllables
# user ruling 2026-12-29 (p.34): a new PC rolls Presence+d4 Power uses
DIVERGES = {"randomName": "user ruling Q16", "createCharacter": "user ruling 2026-12-29"}


class VectorTest(unittest.TestCase):
    def test_every_creation_vector(self):
        n = 0
        for i, v in enumerate(VECTORS):
            if v["fn"] not in IN_SCOPE:
                continue
            n += 1
            with self.subTest(i=i, fn=v["fn"]):
                # createCharacter rolls one die more than the JS: the Power uses
                floats = iter(v["random"] + [0] * (v["fn"] == "createCharacter"))
                dice = Dice(lambda: next(floats))
                fn = getattr(creation, snake(v["fn"]))
                args = resolve(v["fn"], json.loads(json.dumps(v["args"])))
                if v["fn"] == "randomName":
                    args = [NAMES]
                if "dice" in inspect.signature(fn).parameters:
                    out = fn(*args, dice=dice)
                else:
                    out = fn(*args)
                if v["fn"] == "randomName":
                    self.assertNotEqual(out["name"], v["out"], "stale allowlist entry")
                elif v["fn"] in DIVERGES:
                    out = json.loads(json.dumps(out))
                    self.assertNotEqual(out, v["out"], "stale allowlist entry")
                    # the extra die (a 1) is the only difference
                    self.assertEqual(out, {**v["out"], "powers_today": max(0, out["presence"] + 1)})
                else:
                    self.assertEqual(json.loads(json.dumps(out)), v["out"])
                self.assertEqual(list(floats), [], "unconsumed floats")
        self.assertEqual(n, 287)


class AbilityTest(unittest.TestCase):
    def test_table_p26(self):  # p.26
        got = [creation.ability_from_score(s) for s in (3, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16, 17, 20)]
        self.assertEqual(got, [-3, -3, -2, -2, -1, -1, 0, 0, 1, 1, 2, 2, 3, 3])

    def test_not_a_number_is_plus_three(self):  # JS: undefined/NaN fail every <=, so 3
        self.assertEqual(creation.ability_from_score(None), 3)
        self.assertEqual(creation.ability_from_score(float("nan")), 3)


class TableTest(unittest.TestCase):
    def test_unknown_table_rolls_nothing(self):  # p.19
        self.assertIsNone(creation.roll_table(REF["tables"], "nope", dice=fixed()))

    def test_row_found_on_the_tables_own_die(self):  # p.19: d6 container, 1-2 nothing
        row = creation.roll_table(REF["tables"], "starting_container", dice=fixed(0.9))  # d6: a 6
        self.assertTrue(row["low"] <= 6 <= row["high"])

    def test_missing_high_rolls_once_and_finds_nothing(self):  # JS Math.max(undefined) = NaN
        rows = [{"table": "t", "low": 1}]
        d = fixed(0.5)
        self.assertIsNone(creation.roll_table(rows, "t", dice=d))
        self.assertEqual(d.rolled, [])

    def test_gap_finds_nothing(self):
        rows = [{"table": "t", "low": 1, "high": 1}, {"table": "t", "low": 3, "high": 4}]
        self.assertIsNone(creation.roll_table(rows, "t", dice=fixed(0.4)))  # rolls 2


class ScrollTest(unittest.TestCase):
    def test_empty_pool_still_consumes_a_float(self):  # JS pick on []
        d = fixed(0.3)
        self.assertIsNone(creation.random_scroll([], "sacred", dice=d))

    def test_shape(self):  # p.34-35
        s = creation.random_scroll(REF["scrolls"], "unclean", dice=fixed(0))
        self.assertEqual(set(s), {"name", "kind", "effect"})


class WithPresenceTest(unittest.TestCase):
    def test_resolves_presence_p19(self):  # p.19: Presence+4 torches
        self.assertEqual(creation.with_presence("Presence+4 torches", 2), "6 torches")

    def test_missing_presence_is_nan(self):  # JS: undefined + 4 -> "NaN"
        self.assertEqual(creation.with_presence("Presence+4 torches", None), "NaN torches")


class ClassRollTest(unittest.TestCase):
    def test_d6_p46(self):  # p.46: optional classes are a d6
        self.assertEqual([creation.roll_class(dice=fixed(f)) for f in (0, 0.5, 0.999)], [1, 4, 6])

    def test_every_number_has_a_class(self):  # p.46: classes 1-6
        self.assertEqual(sorted(c["number"] for c in REF["classes"] if c["number"]), [1, 2, 3, 4, 5, 6])


class CreateTest(unittest.TestCase):
    def test_fanged_deserter_illiterate_and_bite(self):  # p.46-47
        for _ in range(30):
            c = creation.create_character(REF, cls("Fanged Deserter"), dice=Dice())
            self.assertEqual(c["scrolls"], [])
            self.assertEqual(c["weapons"][-1]["name"], "Bite")

    def test_hermit_extra_scroll_both_kinds(self):  # p.51: sacred or unclean on random() < 0.5
        for f, kind in ((0.4, "sacred"), (0.5, "unclean")):
            c = creation.create_character(REF, cls("Esoteric Hermit"), dice=Dice(lambda f=f: f))
            self.assertEqual(c["scrolls"][-1]["kind"], kind)

    def test_royalty_never_heavy_armor(self):  # p.53
        for _ in range(60):
            c = creation.create_character(REF, cls("Wretched Royalty"), dice=Dice())
            self.assertNotEqual(c["armor"]["name"], "Heavy armor")

    def test_classless_with_scroll_gets_d6_weapon_d2_armor(self):  # p.20, 24
        n = 0
        for _ in range(300):
            c = creation.create_character(REF, cls("Classless"), dice=Dice())
            if c["scrolls"]:
                n += 1
                self.assertLessEqual(c["armor"]["tier"], 1)
                self.assertIn(c["weapons"][0]["name"],
                              ["Femur", "Staff", "Shortsword", "Knife", "Warhammer", "Sword"])
        self.assertTrue(n)

    def test_scum_light_armor_at_most(self):  # p.48: d2 on the armor table
        for _ in range(60):
            self.assertLessEqual(
                creation.create_character(REF, cls("Gutterborn Scum"), dice=Dice())["armor"]["tier"], 1)

    def test_herbmaster_carries_laboratory(self):  # p.56
        c = creation.create_character(REF, cls("Occult Herbmaster"), dice=Dice())
        self.assertIn("Portable laboratory", [e["name"] for e in c["equipment"]])

    def test_power_uses_are_presence_plus_d4_p34(self):  # p.34
        for face, k in ((f, k) for f in (0, 0.999) for k in REF["classes"]):
            d = Dice(lambda face=face: face)
            c = creation.create_character(REF, k, dice=d)
            self.assertEqual(c["powers_today"], max(0, c["presence"] + d.rolled[-1]))
            self.assertEqual(d.rolled[-1], 1 if face == 0 else 4)

    def test_legal_sheet_for_every_class(self):  # p.26, 28
        for k in REF["classes"]:
            for _ in range(60):
                c = creation.create_character(REF, k, dice=Dice())
                for a in creation.ABILITIES:
                    self.assertTrue(-3 <= c[a] <= 3)
                self.assertTrue(c["max_hp"] >= 1 and c["hp"] == c["max_hp"])
                self.assertEqual(len(c["features"]), k["features_count"])
                self.assertEqual(len({f["name"] for f in c["features"]}), len(c["features"]))
                self.assertEqual(len(c["traits"]["terrible"]), 2)
                self.assertTrue(c["traits"]["body"] and c["traits"]["habit"] and c["traits"]["tale"])
                self.assertTrue(c["weapons"][0]["damage"])
                self.assertIn(c["armor"]["tier"], (0, 1, 2, 3))
                self.assertFalse(any("Presence+" in e["name"] for e in c["equipment"]))

    def test_missing_class_keys_read_as_js_undefined(self):
        """Pinned from node: a bare class {} has no number (classless), roll("undefined")
        is 0, features_count undefined picks none, and the id is dropped from the JSON."""
        bare = {}
        d = Dice(lambda: 0.5)
        with self.assertRaises(TypeError):  # JS: weapon row .text on undefined
            creation.create_character(REF, bare, dice=d)
        with self.assertRaises(TypeError):  # dice but no abilities: JS reads undefined.strength
            creation.create_character(REF, {"weapon_die": "d6", "armor_die": "d2"}, dice=d)
        c = creation.create_character(REF, {"abilities": {}, "weapon_die": "d6", "armor_die": "d2"},
                                      dice=Dice(lambda: 0.5))
        self.assertNotIn("mb_class", c)
        self.assertEqual(c["features"], [])
        self.assertEqual((c["omens"], c["silver"]), (0, 0))
        self.assertEqual(c["max_hp"], 1)  # max(1, toughness + 0)

    def test_no_weapon_row_throws(self):  # JS: weaponRow(0).text on undefined
        with self.assertRaises(TypeError):
            creation.create_character(REF, {**cls("Classless"), "weapon_die": "0"}, dice=Dice(lambda: 0.5))

    def test_unknown_weapon_falls_back_to_base_name_d4(self):
        ref = {**REF, "items": []}
        c = creation.create_character(ref, cls("Wretched Royalty"), dice=Dice(lambda: 0.5))
        self.assertEqual(c["weapons"][0]["damage"], "d4")
        self.assertEqual(c["armor"]["tier"], 0)

    def test_shield_moves_off_the_equipment_list(self):  # p.24
        tables = [{"table": "starting_container", "low": 1, "high": 6, "text": "Shield (-1)"},
                  {"table": "starting_gear_1", "low": 1, "high": 12, "text": "Rope"},
                  {"table": "starting_gear_2", "low": 1, "high": 12, "text": "Tent"},
                  {"table": "starting_weapon", "low": 1, "high": 6, "text": "Femur"},
                  {"table": "starting_armor", "low": 1, "high": 2, "text": "No armor"}]
        k = {"id": 9, "number": 1, "rules": "", "abilities": {}, "weapon_die": "d6",
             "armor_die": "d2", "hp_die": "d8", "omens_die": "d2", "silver": "d6",
             "features_count": 0}
        c = creation.create_character({**REF, "tables": tables}, k, dice=Dice(lambda: 0.1))
        self.assertTrue(c["shield"])
        self.assertEqual([e["name"] for e in c["equipment"]][-2:], ["Rope", "Tent"])
        self.assertEqual(c["mb_class"], 9)


class SpecialtyTest(unittest.TestCase):
    def test_extra_specialty_only_scum_p48(self):  # p.48
        self.assertTrue(creation.extra_specialty(cls("Gutterborn Scum")))
        self.assertFalse(creation.extra_specialty(cls("Heretical Priest")))
        self.assertFalse(creation.extra_specialty(None))
        self.assertFalse(creation.extra_specialty({}))

    def test_never_doubles_a_kept_one_p48(self):  # p.48
        scum = cls("Gutterborn Scum")
        two = creation.roll_specialties(scum, [scum["features"][0]], 2, dice=fixed(0))
        self.assertEqual(len(two), 2)
        self.assertNotEqual(two[1]["name"], scum["features"][0]["name"])

    def test_missing_names_match_each_other(self):  # JS: undefined === undefined
        c = {"features": [{"text": "a"}, {"name": "x"}]}
        out = creation.roll_specialties(c, [{"text": "k"}], 2, dice=fixed(0))
        self.assertEqual(out, [{"text": "k"}, {"name": "x"}])

    def test_missing_features_throws(self):  # JS: undefined.filter
        with self.assertRaises(TypeError):
            creation.roll_specialties({}, [], dice=fixed())


class NameTest(unittest.TestCase):
    def test_d6_column_d8_row(self):  # Frontpapers I
        for floats, want in (((0, 0), ("Aerg-Tval", 1, 1)), ((0, 0.999), ("Daeru", 1, 8)),
                             ((0.2, 0), ("Eldar", 2, 1)), ((0.999, 0.999), ("Wemut", 6, 8))):
            d = fixed(*floats)
            got = creation.random_name(NAMES, dice=d)
            self.assertEqual((got["name"], got["d6"], got["d8"]), want)
            self.assertEqual(d.rolled, list(want[1:]))

    def test_one_name_per_roll(self):  # Frontpapers I: 48 names
        self.assertEqual([r["low"] for r in NAMES], list(range(1, 49)))
        self.assertTrue(all(r["low"] == r["high"] for r in NAMES))


if __name__ == "__main__":
    unittest.main()
