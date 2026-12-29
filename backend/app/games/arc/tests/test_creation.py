"""ARC creation: rolls, draft checks and create (RF-104)."""
import json
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from games.arc import models
from games.arc.domain import rules
from games.arc.serializers import DraftSerializer
from kernel.domain.dice import Dice
from kernel.tests.base import ApiCase

VECTORS = json.loads(
    (Path(__file__).parents[1] / "domain" / "tests" / "vectors.json").read_text())

ROLLS = "/api/arc/characters/rolls/"
DRAFTS = "/api/arc/characters/drafts/"
CHARACTERS = "/api/arc/characters/"

SKILLS = {"academic": 2, "guile": 2, "focus": 1, "trade": 1, "observe": 1}
HERO = {"name": "Ash", "approaches": {"creative": 2, "careful": 0, "concerted": 1},
        "blood_mod": 4, "guts_mod": 2, "skills": SKILLS}


def fixed(*faces):
    """Patch the view's dice to roll these faces, cycling."""
    state = {"i": 0}

    def rnd():
        v = (faces[state["i"] % len(faces)] - 1) / 6
        state["i"] += 1
        return v
    return mock.patch("games.arc.views.Dice", lambda: Dice(rnd))


class CreationTests(ApiCase):
    def post(self, url, data):
        return self.as_(self.owner).post(url, data, format="json")

    def roll(self, **data):
        r = self.post(ROLLS, data)
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def draft(self, **data):
        r = self.post(DRAFTS, data)
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def test_rolls_with_fixed_dice(self):
        with fixed(2, 1, 6):
            self.assertEqual(self.roll(kind="approaches"), {
                "result": {"creative": 1, "careful": 0, "concerted": 1}, "dice": [2, 1, 6]})
        with fixed(5, 2):
            self.assertEqual(self.roll(kind="mods")["result"], {"blood_mod": 5, "guts_mod": 2})
        with fixed(1, 2, 1, 1, 6, 6):
            self.assertEqual(self.roll(kind="skills")["result"], {"academic": 2, "focus": 1})
        with fixed(6, 2, 3):
            self.assertEqual(self.roll(kind="bonds"), {"result": 11, "dice": [6, 2, 3]})

    def test_list_rolls_use_the_reference_rows(self):
        for list_no in (1, 2, 3, 4, 5):
            with self.subTest(list_no), fixed(3, 4):
                got = self.roll(kind="list", list=list_no, dice=2)
                self.assertEqual((got["result"]["points"], got["dice"]), (7, [3, 4]))

    def test_an_owned_guts_item_is_rerolled(self):
        guts = next(i for i in models.Item.objects.filter(list_no=1, points__range=(2, 12))
                    if rules.is_guts_item({"bonuses": i.bonuses}))
        faces = (min(6, guts.points - 1), max(1, guts.points - 6), 1, 1)
        with fixed(*faces):
            self.assertEqual(self.roll(kind="list", list=1, dice=2)["result"]["name"], guts.name)
        with fixed(*faces):
            got = self.roll(kind="list", list=1, dice=2, owned=[guts.name])
        self.assertEqual(got["result"]["points"], 2)

    def test_huge_or_bad_roll_input_is_400(self):
        base = {"kind": "list", "list": 1, "dice": 2}
        for bad in ({"dice": 999999999}, {"dice": "999999999d6"}, {"dice": 0}, {"list": 6},
                    {"kind": "nope"}, {"owned": ["x"] * 101}, {"owned": ["x" * 121]}):
            with self.subTest(bad=str(bad)[:40]):
                self.assertEqual(self.post(ROLLS, {**base, **bad}).status_code, 400)
        self.assertEqual(self.post(ROLLS, {"kind": "list"}).status_code, 400)

    def test_huge_draft_input_is_400(self):
        for bad in ({"approaches": {"creative": 999999999}}, {"skills": {"focus": "999999999d6"}},
                    {"blood_mod": 10 ** 12}, {"powers": [{"name": "x", "have": 999999999}]},
                    {"inventory": [{"name": "x"}] * 101}, {"dice_spent": 10 ** 9},
                    {"skills": {str(n): 1 for n in range(99)}}, {"xp_total": 10 ** 9}):
            for url in (DRAFTS, CHARACTERS):
                with self.subTest(bad=str(bad)[:40], url=url):
                    self.assertEqual(self.post(url, bad).status_code, 400)

    def test_validity_and_budgets_match_the_vectors(self):
        seen = 0
        for v in VECTORS:
            fn, args, out = v["fn"], v["args"], v["out"]
            if fn == "approachesValid":
                got, step = self.draft(approaches=args[0]), "Step 1"
            elif fn == "modsValid":
                got, step = self.draft(blood_mod=args[0], guts_mod=args[1]), "Step 2"
            elif fn == "skillsValid":
                got, step = self.draft(skills=args[0]), "Step 3"
            elif fn in ("extraShares", "pointBudget", "diceBudget"):
                key = {"extraShares": "extra_shares", "pointBudget": "point_budget",
                       "diceBudget": "dice_budget"}[fn]
                self.assertEqual(self.draft(**args[0])[key], out, v)
                seen += 1
                continue
            else:
                continue
            self.assertEqual(not any(p.startswith(step) for p in got["problems"]), out, v)
            seen += 1
        self.assertGreaterEqual(seen, 20)

    def test_rolled_pools(self):
        spread = {"creative": 3, "careful": 2, "concerted": 0}
        self.assertTrue(self.draft(**{**HERO, "approaches": spread, "approach_pool": 5})["valid"])
        self.assertFalse(self.draft(**{**HERO, "approaches": spread, "approach_pool": 6})["valid"])
        self.assertTrue(self.draft(**{**HERO, "skills": {"focus": 3}, "skill_pool": 3})["valid"])
        self.assertTrue(self.draft(**{**HERO, "blood_mod": 6, "guts_mod": 6,
                                      "mods_rolled": True})["valid"])

    def test_inventory_budget_and_choices(self):
        dear = models.Power.objects.get(kind="spell", points=24).name
        two = {**HERO, "powers": [{"name": dear, "have": 2}]}  # 48 points
        self.assertFalse(self.draft(**two, inv_mode="points")["valid"])
        self.assertTrue(self.draft(**two, inv_mode="dice", dice_spent=8)["valid"])
        self.assertFalse(self.draft(**two, inv_mode="dice", dice_spent=13)["valid"])
        self.assertFalse(self.draft(**HERO, powers=[{"name": dear, "have": 4}])["valid"])
        guts = next(i.name for i in models.Item.objects.all()
                    if rules.is_guts_item({"bonuses": i.bonuses}))
        for inventory in ([{"name": "A free dragon"}], [{"name": guts}] * 2):
            self.assertFalse(self.draft(**HERO, inventory=inventory)["valid"])

    def test_rolls_and_drafts_save_nothing(self):
        before = models.Character.objects.count()
        for kind in ("approaches", "mods", "skills", "bonds"):
            self.roll(kind=kind)
        self.roll(kind="list", list=1, dice=1)
        self.assertTrue(self.draft(**HERO)["valid"])
        self.assertEqual(models.Character.objects.count(), before)

    def test_invalid_create_is_400_with_reasons(self):
        before = models.Character.objects.count()
        r = self.post(CHARACTERS, {**HERO, "blood_mod": 9})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(len(r.data["problems"]), 1)
        self.assertIn("Step 2", r.data["problems"][0])
        self.assertEqual(models.Character.objects.count(), before)

    def test_create_rolls_health_on_the_server(self):
        with fixed(1, 2, 3, 4):
            r = self.post(CHARACTERS, {**HERO, "blood": 99, "xp_total": 15})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(
            {k: r.data[k] for k in ("blood", "blood_max", "guts", "guts_max", "xp_unspent")},
            {"blood": 7, "blood_max": 7, "guts": 9, "guts_max": 9, "xp_unspent": 15})
        self.assertEqual(r.data["healthy_approaches"], HERO["approaches"])
        self.assertEqual((r.data["name"], r.data["skills"]), ("Ash", SKILLS))

    def test_create_counts_as_rolled_only_what_says_so(self):
        """Unflagged means assigned: p.44, p.46 (mods sum to 6), p.50."""
        before = models.Character.objects.count()
        rolled = (
            ({"blood_mod": 6, "guts_mod": 6}, {"mods_rolled": True}, "Step 2"),
            ({"approaches": {"creative": 3, "careful": 3, "concerted": 0}},
             {"approach_pool": 6}, "Step 1"),
            ({"skills": {"focus": 3, "trade": 1}}, {"skill_pool": 4}, "Step 3"),
        )
        for values, flag, step in rolled:
            with self.subTest(step):
                r = self.post(CHARACTERS, {**HERO, **values})
                self.assertEqual(r.status_code, 400, r.data)
                self.assertIn(step, " ".join(r.data["problems"]))
        self.assertEqual(models.Character.objects.count(), before)
        for values, flag, step in rolled:
            r = self.post(CHARACTERS, {**HERO, **values, **flag})
            self.assertEqual(r.status_code, 201, r.data)

    def test_anonymous(self):
        for url, data in ((ROLLS, {"kind": "mods"}), (DRAFTS, HERO), (CHARACTERS, HERO)):
            self.assertEqual(APIClient().post(url, data, format="json").status_code, 401, url)

    def test_rules_payload_is_the_domain_constants_and_public(self):
        r = APIClient().get("/api/arc/rules/")
        self.assertEqual(r.status_code, 200)
        names = ("APPROACHES", "SKILL_GROUPS", "APPROACH_VERBS", "DIFFICULTY", "INITIATIVE",
                 "FALLEN", "QUESTIONS", "RESULT_TEXT", "BOND_GAINS", "XP_AWARDS",
                 "UPGRADE_COST", "START_POINTS", "START_DICE", "EXTRA_POINTS", "MAX_RANK")
        self.assertLessEqual(set(names), set(r.json()))
        for name, value in r.json().items():
            self.assertEqual(value, json.loads(json.dumps(getattr(rules, name))), name)


class DraftDefaultsTests(SimpleTestCase):
    def test_requests_do_not_share_defaults(self):
        def draft():
            s = DraftSerializer(data={})
            s.is_valid(raise_exception=True)
            return s.validated_data

        first = draft()
        first["approaches"]["creative"] = 9
        first["skills"]["guile"] = 1
        first["inventory"].append({"name": "x"})
        second = draft()
        self.assertEqual(second["approaches"], rules.blank_hero()["approaches"])
        self.assertEqual((second["skills"], second["inventory"]), ({}, []))
