"""Gamma World power text: golden-vector replay (RF-079) plus branch tests ported
from encounter.check.mjs. Pages are the book's printed ones."""
import json
import time
import unittest
from collections import Counter

from games.gamma_world.domain import powers as p
from games.gamma_world.domain.tests.test_character import snake
from games.gamma_world.domain.tests.test_encounter import ORIGINS, VECTORS, resolve

IN_SCOPE = "parsePower basicAttacks powerNumbers fillNumbers describePower".split()

# the check file's sample sheet
ELLAN = {
    "lvl": 6, "constitution": 18, "strength": 16, "dexterity": 15, "intelligence": 4,
    "wisdom": 13, "charisma": 8, "weapons": [],
}
PULSE = (
    "GRAVITATIONAL PULSE - At-Will Dark Physical Standard Action Ranged 10 TARGET: "
    "One creature. ATTACK: CON + LVL VS Fort. HIT: 1d10 + CON-MOD + 2x LVL physical "
    "DMG and the target is slowed until end of your next turn."
)
PUNCH = (
    "RABBIT PUNCH - At-Will • Bio, Physical, Weapon Standard Action Melee weapon "
    "Target: One creature Attack: Strength + your level accuracy vs. AC Hit: 1[W] + "
    "Strength modifier + your level physical damage"
)


# Where the book and the frozen JS differ (RF-133), by index in
# encounter_vectors.json. Only the named keys may differ.
FREQUENCY = ({"frequency"}, "the first keyword says how often (p.24)")
FIXED = ({"attack", "attackBonus"}, "a fixed attack bonus is added (p.18)")
MISS = ({"missHalf"}, '"Half DMG" on a miss is half damage (p.27)')
HIT = ({"hit", "damage", "sections"},
       'flat hits, a modifier without "+", 1(W) and [1W] get numbers (p.27)')
SECOND = ({"hit2", "damage2"}, "a second Hit line gets its own numbers (p.27)")
MOVE = ({"action", "actionLabel", "range", "keywords"}, '"MoveAction" is a move action (p.24)')
DIVERGES = {
    index: rules
    for indices, rules in (
        ((403, 801), (FREQUENCY,)),
        ((423, 491, 543, 555, 569, 573, 577, 597, 621, 669, 677, 693, 701, 813, 881, 933,
          945, 959, 963, 967, 987, 1011, 1059, 1067, 1083, 1091), (FIXED,)),
        ((435, 487, 531, 559, 583, 595, 825, 877, 921, 949, 973, 985), (MISS,)),
        ((465, 855), (HIT, SECOND)),
        ((661, 1051), (SECOND,)),
        ((477, 501, 533, 537, 605, 665, 689, 867, 891, 923, 927, 995, 1055, 1079),
         (HIT,)),
        ((551, 941), (HIT, FIXED)),
        ((602, 666, 992), (MOVE,)),
        ((629, 1019), (MOVE, HIT)),
    )
    for index in indices
}


def labels(parts):
    return [f"{x['label']}={x['value']}" for x in parts if "label" in x]


class VectorTest(unittest.TestCase):
    def test_every_vector(self):
        seen = Counter()
        for i, v in enumerate(VECTORS):
            fn = v["fn"]
            if fn not in IN_SCOPE:
                continue
            seen[fn] += 1
            with self.subTest(i=i, fn=fn):
                args = resolve(v["args"])
                while args and args[-1] is None:
                    args.pop()
                out = getattr(p, snake(fn))(*args)
                got, want = json.loads(json.dumps(out, allow_nan=False)), v["out"]
                if i in DIVERGES:
                    self.assertNotEqual(got, want, "stale allowlist entry")
                    keys = set().union(*(keys for keys, _ in DIVERGES[i]))
                    got = {k: x for k, x in got.items() if k not in keys}
                    want = {k: x for k, x in want.items() if k not in keys}
                self.assertEqual(got, want)
                self.assertEqual(v["random"], [], "power text rolls nothing")
        self.assertEqual(set(seen), set(IN_SCOPE))
        self.assertEqual(sum(seen.values()), 702)

    def test_damage_types(self):
        js = next(v["out"] for v in VECTORS if v["fn"] == "constants")
        self.assertEqual(list(p.DAMAGE_TYPES), js["DAMAGE_TYPES"])


class ParseTest(unittest.TestCase):
    def test_reads_stored_power(self):  # p.24, 26
        power = p.parse_power(
            "SINGULARITY - Enounter Dark Physical Standard Action Area burst 2 within "
            "10 squares ATTACK: CON + LVL VS Fort. HIT: 2d8 + CON-MOD + LVL physical DMG."
        )
        self.assertEqual((power["name"], power["frequency"]), ("SINGULARITY", "encounter"))
        self.assertEqual(power["action"], "standard")
        self.assertEqual(
            power["attack"],
            {"ability": "constitution", "level": True, "accuracy": False, "vs": "FORT"},
        )
        self.assertEqual(
            p.power_numbers(ELLAN, power),
            {"attackBonus": 10, "damage": {"dice": {"count": 2, "sides": 8}, "flat": 10}},
        )

    def test_action_types(self):  # p.17
        for text, action in (
            ("A - Encounter Dark Immediate Reaction Personal", "immediate"),
            ("B - Encounter • Bio Move Action Personal", "move"),
            ("C - Encounter Dark Psychic Minor Action Ranged 5", "minor"),
        ):
            self.assertEqual(p.parse_power(text)["action"], action)
        self.assertIsNone(p.parse_power("SINGULARITY - x")["attack"])

    def test_weapon_keyword_adds_accuracy(self):  # p.24
        slam = p.parse_power(
            "SLAM - At-Will Bio, Weapon Standard Action Melee weapon "
            "Attack: STR + LVL vs. AC Hit: 1[W] + STR-MOD"
        )
        self.assertTrue(slam["attack"]["accuracy"])

    def test_miss_half_damage(self):  # p.27
        self.assertTrue(p.parse_power("X - Hit: 2d10 damage Miss: Half damage.")["missHalf"])

    def test_js_whitespace(self):
        self.assertEqual(p.parse_power("A\ufeff-\xa0Daily")["name"], "A")
        self.assertEqual(p.parse_power("A\x1c-\x1cDaily")["name"], "A\x1c-\x1cDaily")

    def test_long_text_is_cut_and_fast(self):
        # the cut comes first: without it the calls below would run for hours
        long = "a" * 5000
        self.assertEqual(len(p.parse_power(long)["text"]), 2000)
        self.assertEqual(sum(len(x["text"]) for x in p.fill_numbers(ELLAN, long)), 2000)
        # CPU time and a ceiling far above the real cost, so a loaded machine passes
        n = 100_000
        for text in ("hit:" + "1" * n, "attack:" + "a" * n, "hit:" + " " * n, " " * n):
            for call in (p.parse_power, lambda t: p.fill_numbers(ELLAN, t)):
                with self.subTest(text=text[:8]):
                    start = time.process_time()
                    call(text)
                    self.assertLess(time.process_time() - start, 1)

    def test_not_a_string(self):
        for bad in (5, ["x"]):
            with self.assertRaises(TypeError):
                p.parse_power(bad)
        with self.assertRaises(TypeError):
            p.fill_numbers(ELLAN, None)


class BookTest(unittest.TestCase):
    """Where the frozen JS differs from the book (RF-133)."""

    def test_first_keyword_is_the_frequency_p24(self):  # p.24
        power = p.parse_power("A - Daily Standard Action Effect: once this encounter.")
        self.assertEqual(power["frequency"], "daily")

    def test_move_action_without_a_space_p24(self):  # p.24
        power = p.parse_power("B - Encounter MoveAction Personal Effect: a free action.")
        self.assertEqual(power["action"], "move")
        self.assertEqual(p.describe_power(ELLAN, power["text"])["range"], "Personal")

    def test_fixed_attack_bonus_p18(self):  # p.18, 56
        power = p.parse_power("C - At-Will Attack: CON + LVL + 2 VS AC.")
        self.assertEqual(p.power_numbers(ELLAN, power), {"attackBonus": 12})  # 4 + 6 + 2
        level_only = p.parse_power(
            "D - At-Will Weapon Standard Action Attack: Your level + 4 + weapon accuracy vs. AC")
        self.assertEqual(p.power_numbers(ELLAN, level_only), {"attackBonus": 13})  # 6+4+3

    def test_hits_without_dice_or_plus_p27(self):  # p.27
        for text, damage in (
            ("Hit: CHA-MOD psychic DMG.", {"flat": -1, "dice": None}),
            ("Hit: Your level physical damage.", {"flat": 6, "dice": None}),
            ("Hit: Constitution modifier plus your level damage.", {"flat": 10, "dice": None}),
            ("Hit: 1d10 CON-MOD + 2x LVL radiation DMG.",
             {"flat": 16, "dice": {"count": 1, "sides": 10}}),
            ("Hit:(one attack) 1d6 + DEX-MOD damage.",
             {"flat": 2, "dice": {"count": 1, "sides": 6}}),
            ("Hit: 1(W) + STR-MOD damage.", {"flat": 3, "dice": {"count": 1, "sides": 4}}),
            ("Hit: [2W] + LVL damage.", {"flat": 6, "dice": {"count": 2, "sides": 4}}),
        ):
            with self.subTest(text):
                self.assertEqual(p.power_numbers(ELLAN, p.parse_power(text))["damage"], damage)
        self.assertEqual(labels(p.fill_numbers(ELLAN, "1(W) and [2W]")),
                         ["1[W]=1d4", "2[W]=2d4"])

    def test_second_hit_line_p27(self):  # p.27
        power = p.parse_power(ORIGINS["Felinoid"]["novice"])
        got = p.power_numbers(ELLAN, power)
        self.assertEqual(got["damage"], {"dice": {"count": 1, "sides": 6}, "flat": 14})
        self.assertEqual(got["damage2"], {"dice": {"count": 2, "sides": 6}, "flat": 14})
        self.assertEqual(p.describe_power(ELLAN, power["text"])["damage2"], got["damage2"])
        self.assertNotIn("hit2", p.parse_power(PULSE))

    def test_effect_modifier_is_not_damage_p27(self):  # p.27
        power = p.parse_power("Hit: 1d6 damage and a penalty equal to your CON-MOD.")
        self.assertIsNone(power["hit"]["ability"])

    def test_half_dmg_on_a_miss_p27(self):  # p.27
        self.assertTrue(p.parse_power("MISS: Half DMG.")["missHalf"])

    def test_choice_of_weapon_p74(self):  # p.24, 74
        power = p.parse_power("E - At-Will Weapon Standard Action Hit: 1[W] damage.")
        powerful = p.power_numbers(ELLAN, power, weapon=1)
        self.assertEqual(powerful["damage"]["dice"], {"count": 1, "sides": 8})
        self.assertEqual(labels(p.fill_numbers(ELLAN, "[W] accuracy", weapon=1)),
                         ["1[W]=1d8", "ACC=2"])
        described = p.describe_power(ELLAN, power["text"], weapon=1)
        self.assertEqual(described["damage"], powerful["damage"])


class NumbersTest(unittest.TestCase):
    def test_level_multiplier(self):  # p.27
        self.assertEqual(p.power_numbers(ELLAN, p.parse_power(PULSE))["damage"]["flat"], 16)

    def test_weapon_power_unarmed(self):  # p.31, 74
        got = p.power_numbers(ELLAN, p.parse_power(PUNCH))
        self.assertEqual(got["attackBonus"], 12)
        self.assertEqual(got["damage"], {"dice": {"count": 1, "sides": 4}, "flat": 9})

    def test_none_multiplier_counts_zero(self):  # JS: lvl * null
        hit = {"dice": "weapon", "weaponTimes": None, "ability": None, "levelTimes": None}
        got = p.power_numbers(ELLAN, {"hit": hit})["damage"]
        self.assertEqual(got, {"flat": 0, "dice": {"count": 0, "sides": 4}})

    def test_missing_keys(self):
        self.assertEqual(p.power_numbers(ELLAN, {}), {})
        self.assertEqual(p.power_numbers(ELLAN, {"hit": {}}), {"damage": {"flat": None}})

    def test_unreadable_level_is_nan(self):
        quick = p.basic_attacks(ELLAN | {"lvl": "x"})[0]
        self.assertIsNone(quick["attackBonus"])
        self.assertIn("LVL NaN", quick["text"])


class BasicAttackTest(unittest.TestCase):
    def test_unarmed_uses_better_of_pair(self):  # p.74, 75
        quick, powerful = p.basic_attacks(ELLAN)
        self.assertEqual((quick["attackBonus"], powerful["attackBonus"]), (11, 12))
        self.assertEqual(
            quick["text"],
            "Attack: DEX +2 + LVL 6 + accuracy 3 vs. AC. "
            "Hit: 1d4 +2 + LVL 6 physical damage (DEX/INT weapon).",
        )

    def test_equipped_weapon(self):  # p.75
        rebar = {"name": "Rebar", "equipped": True, "ability_modifier": "Str/Con",
                 "accuracy": 2, "dice": "1d10", "bonus": 1}
        (sword,) = p.basic_attacks(ELLAN | {"weapons": [rebar]})
        self.assertEqual(sword["damage"], {"dice": {"count": 1, "sides": 10}, "flat": 11})

    def test_gun(self):  # p.74
        glock = {"name": "Glock", "equipped": True, "ability_modifier": "Dex/Int",
                 "accuracy": 4, "dice": "1d8", "category": "light-ranged-1h-gun"}
        (gun,) = p.basic_attacks(ELLAN | {"weapons": [glock]})
        self.assertTrue(gun["gun"])
        self.assertEqual(gun["attackBonus"], 12)


class DescribeTest(unittest.TestCase):
    def test_header_and_sections(self):  # p.24
        got = p.describe_power(ELLAN, PULSE)
        self.assertEqual((got["name"], got["frequency"]), ("GRAVITATIONAL PULSE", "at-will"))
        self.assertEqual(got["keywords"], ["Dark", "Physical"])
        self.assertEqual((got["actionLabel"], got["range"]), ("Standard Action", "Ranged 10"))
        self.assertEqual(
            [s["label"] for s in got["sections"]], ["target", "attack", "hit"]
        )
        self.assertEqual(labels(got["sections"][2]["parts"]), ["CON=4", "2×LVL=12"])
        self.assertEqual(
            "".join(x["text"] for x in got["sections"][2]["parts"]),
            "1d10 + CON-MOD + 2x LVL physical DMG and the target is slowed "
            "until end of your next turn",
        )

    def test_weapon_power_labels(self):  # p.27, 31
        got = p.describe_power(ELLAN, PUNCH)
        self.assertEqual(got["keywords"], ["Bio", "Physical", "Weapon"])
        self.assertEqual(got["range"], "Melee weapon")
        self.assertEqual(labels(got["sections"][1]["parts"]), ["STR=3", "LVL=6", "ACC=3"])
        self.assertEqual(labels(got["sections"][2]["parts"]), ["1[W]=1d4", "STR=3", "LVL=6"])

    def test_effect_not_filled_in(self):  # p.27
        got = p.describe_power(
            ELLAN,
            "BUNNY HOP - Encounter • Bio Move Action Personal Effect: You jump a number "
            "of squares equal to your speed.",
        )
        self.assertEqual((got["frequency"], got["range"]), ("encounter", "Personal"))
        self.assertEqual(
            got["sections"][0]["parts"],
            [{"text": "You jump a number of squares equal to your speed"}],
        )

    def test_plain_sentence(self):  # p.18
        got = p.describe_power(
            ELLAN, "When you score a critical hit, the target takes ongoing 10 physical."
        )
        self.assertTrue(got["plain"])
        self.assertEqual(labels(p.fill_numbers(ELLAN, "twice your level")), ["2×LVL=12"])


if __name__ == "__main__":
    unittest.main()
