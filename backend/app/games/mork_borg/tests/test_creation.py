"""Mörk Borg creation: rolls and rule tables (RF-107)."""
import json
import random
from unittest import mock

from rest_framework.test import APIClient

from games.mork_borg import models
from games.mork_borg.domain import rules
from kernel.domain.dice import Dice
from kernel.models import PlayLog
from kernel.tests.base import ApiCase

ROLLS = "/api/mork-borg/characters/rolls/"
CHARACTERS = "/api/mork-borg/characters/"


def fixed(*floats):
    """Patch the view's dice: these floats first, then a seeded stream."""
    first, rest = iter(floats), random.Random(1)
    return mock.patch("games.mork_borg.views.Dice",
                      lambda: Dice(lambda: next(first, rest.random())))


class CreationTests(ApiCase):
    def post(self, url, data):
        return self.as_(self.owner).post(url, data, format="json")

    def roll(self, **data):
        r = self.post(ROLLS, data)
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def test_every_class_drafts_and_nothing_is_saved(self):
        counts = models.Character.objects.count(), PlayLog.objects.count()
        for cls in models.CharacterClass.objects.all():
            for seed in range(20):
                dice = random.Random(seed)
                with self.subTest(cls=cls.name, seed=seed), mock.patch(
                        "games.mork_borg.views.Dice", lambda: Dice(dice.random)):
                    draft = self.roll(kind="character", mb_class=cls.pk)["result"]
                    self.assertEqual(draft["mb_class"], cls.pk)
                    self.assertTrue(draft["name"] and draft["weapons"] and draft["equipment"])
                    self.assertEqual(draft["hp"], draft["max_hp"])
                    self.assertTrue(all(-3 <= draft[a] <= 3 for a in rules.ABILITIES))
        self.assertEqual((models.Character.objects.count(), PlayLog.objects.count()), counts)

    def test_new_character_has_power_uses_p34(self):  # p.34: Presence+d4
        with fixed():
            got = self.roll(kind="character", mb_class=1, name="Vera")
        draft = got["result"]
        self.assertEqual(draft["powers_today"], max(0, draft["presence"] + got["dice"][-1]))
        r = self.post(CHARACTERS, draft)
        self.assertEqual(r.data["powers_today"], draft["powers_today"])

    def test_class_roll_is_a_d6(self):
        for face in range(1, 7):
            with self.subTest(face), fixed((face - 1) / 6):
                got = self.roll(kind="class", mb_class=1)  # the d6 wins over an id
            self.assertEqual(got["dice"][0], face)
            self.assertEqual(
                models.CharacterClass.objects.get(pk=got["result"]["mb_class"]).number, face)

    def test_name_kind_rolls_d6_d8_and_saves_nothing(self):  # Frontpapers I
        counts = models.Character.objects.count(), PlayLog.objects.count()
        with fixed(0.999, 0):
            got = self.roll(kind="name")
        self.assertEqual(got, {"result": {"name": "Urm", "d6": 6, "d8": 1}, "dice": [6, 1]})
        self.assertEqual((models.Character.objects.count(), PlayLog.objects.count()), counts)

    def test_blank_name_rolls_on_the_name_table(self):
        with fixed():
            draft = self.roll(kind="character", mb_class=1)
        d6, d8 = draft["dice"][-2:]
        self.assertEqual(draft["result"]["name"], models.TableEntry.objects.get(
            table="names", low=(d6 - 1) * 8 + d8).text)

    def test_no_name_table_is_400(self):
        models.TableEntry.objects.filter(table="names").delete()
        for data in ({"kind": "name"}, {"kind": "character", "mb_class": 1}):
            with self.subTest(data["kind"]):
                r = self.post(ROLLS, data)
                self.assertEqual(r.status_code, 400)
                self.assertIn("load_game_data", str(r.data["name"]))
        self.roll(kind="character", mb_class=1, name="Vera")  # a given name needs no table

    def test_name_description_and_image_are_kept(self):
        kept = {"name": "Vera", "description": " one eye\n",
                "image": "data:image/png;base64,AAAA"}
        draft = self.roll(kind="class", **kept)["result"]
        self.assertEqual({k: draft[k] for k in kept}, kept)

    def test_client_numbers_are_ignored(self):
        with fixed():
            plain = self.roll(kind="character", mb_class=1)
        with fixed():
            padded = self.roll(kind="character", mb_class=1, hp=999, silver=999999, strength=6)
        self.assertEqual(plain, padded)

    def test_bad_input_is_400(self):
        for bad in ({}, {"kind": "nope"}, {"kind": "character"},
                    {"kind": "character", "mb_class": 0},
                    {"kind": "character", "mb_class": 999},
                    {"kind": "character", "mb_class": 10 ** 30},
                    {"kind": "class", "name": "x" * 121},
                    {"kind": "class", "description": "x" * 10_001},
                    {"kind": "class", "image": "x" * 4_000_001}):
            with self.subTest(str(bad)[:60]):
                self.assertEqual(self.post(ROLLS, bad).status_code, 400)

    def test_anonymous_is_401(self):
        self.assertEqual(APIClient().post(ROLLS, {"kind": "class"}).status_code, 401)

    def test_a_draft_saves_as_it_is(self):
        draft = self.roll(kind="class")["result"]
        r = self.post(CHARACTERS, draft)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual({k: r.data[k] for k in draft}, json.loads(json.dumps(draft)))
        self.assertEqual(self.as_(self.other).get(f"{CHARACTERS}{r.data['id']}/").status_code, 404)

    def test_rules_tables_are_public_and_the_domain_constants(self):
        r = APIClient().get("/api/mork-borg/rules/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), json.loads(json.dumps(
            {k: getattr(rules, k) for k in ("ABILITIES", "ABILITY_USE", "DRS", "OMEN_USES")})))
