"""Gamma World level-up command and creation rolls, with replayed dice."""
from unittest import mock

from rest_framework.test import APIClient

from games.gamma_world import models
from games.gamma_world.domain import character as rules
from kernel.domain.dice import Dice
from kernel.models import PlayLog
from kernel.tests.base import ApiCase

ROLLS = "/api/gamma-world/characters/rolls/"


def rigged(target, *values):
    """Dice at `target` replaying these floats; one roll too many fails."""
    values = iter(values)
    return mock.patch(target, lambda: Dice(lambda: next(values)))


def faces(sides, *shown):
    return [(f - 1) / sides for f in shown]


class LevelUpTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.hero = models.Character.objects.create(
            user=self.owner, name="Ash", lvl=1, xp=500, constitution=14, hp=3,
            origin1_first="Android", origin2_second="Hawkoid",
            critical1="bites", critical2="claws", utility_1="FLY - a", utility_2="DIG - b",
            expert_1="x", expert_2="y")
        self.url = f"/api/gamma-world/characters/{self.hero.pk}/"

    def level(self, body=None, user=None, **sheet):
        if sheet:
            models.Character.objects.filter(pk=self.hero.pk).update(**sheet)
        client = self.as_(user) if user else self.as_(self.owner)
        return client.post(f"{self.url}level-ups/", {"rested": True, **(body or {})},
                           format="json")

    def assertRefused(self, r):
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(PlayLog.objects.count(), 0)

    def test_level_up_saves_answers_and_logs_the_same_thing(self):
        r = self.level({"pick": "Critical hit benefit", "choice": "critical2"})
        self.assertEqual(r.status_code, 200, r.data)
        result = r.data["result"]
        self.assertEqual(result, {
            "lvl": 2, "hp": 31, "death_fails": 0, "critical_choice_lvl_2": "claws",
            "benefit": "Critical hit benefit"})
        self.hero.refresh_from_db()
        for field in ("lvl", "hp", "critical_choice_lvl_2"):
            self.assertEqual(getattr(self.hero, field), result[field])
            self.assertEqual(r.data["character"][field], result[field])
        self.assertEqual(r.data["character"]["derived"]["max_hp"], 31)
        entry = PlayLog.objects.get()
        self.assertEqual(entry.data, {"level_up": result})
        self.assertEqual((entry.section, entry.text, entry.character_id), (
            "level", "Level up to 2: Critical hit benefit. HP 31. "
                     "Critical hit benefit from Hawkoid.", self.hero.pk))
        self.assertEqual(r.data["log"]["id"], entry.id)

    def test_level_up_clears_failed_death_saves(self):
        r = self.level({"pick": "Critical hit benefit", "choice": "critical1"}, death_fails=2)
        self.assertEqual(r.data["character"]["death_fails"], 0)
        self.hero.refresh_from_db()
        self.assertEqual(self.hero.death_fails, 0)

    def test_the_dead_cannot_level(self):
        choice = {"pick": "Critical hit benefit", "choice": "critical1"}
        # level 1, Constitution 14: bloodied is 13
        for sheet in ({"death_fails": 3, "hp": 3}, {"death_fails": 0, "hp": -13}):
            with self.subTest(sheet=sheet):
                r = self.level(choice, **sheet)
                self.assertRefused(r)
                self.assertEqual(r.data["detail"], "This hero is dead.")
                self.hero.refresh_from_db()
                self.assertEqual((self.hero.lvl, self.hero.hp, self.hero.death_fails),
                                 (1, sheet["hp"], sheet["death_fails"]))
        self.assertEqual(self.level(choice, death_fails=2, hp=-12).status_code, 200)

    def test_derived_is_none_where_an_ability_is_unset(self):
        models.Character.objects.filter(pk=self.hero.pk).update(constitution=0, strength=None)
        derived = self.as_(self.owner).get(self.url).data["derived"]
        self.assertEqual((derived["max_hp"], derived["bloodied"]), (None, None))
        self.assertEqual(set(derived["ability_mods"].values()), {None})
        self.assertEqual({(s["mod"], s["total"]) for s in derived["skills"]}, {(None, None)})

    def test_the_second_pick_arrives_without_a_choice(self):
        r = self.level(lvl=6, xp=5000, utility_choice_lvl_3="DIG - b")
        self.assertEqual(r.data["result"]["utility_choice_lvl_7"], "FLY - a")

    def test_a_skipped_first_pick_gives_both(self):
        r = self.level({"pick": "Utility power", "choice": "utility_1"}, lvl=6, xp=5000)
        self.assertEqual((r.data["result"]["utility_choice_lvl_3"],
                          r.data["result"]["utility_choice_lvl_7"]), ("FLY - a", "DIG - b"))

    def test_uber_at_ten_only(self):
        self.assertRefused(self.level(lvl=9, xp=10000, expert_choice_lvl_5="x"))
        r = self.level({"uber": rules.UBER_FEATURES[1]})
        self.assertEqual((r.data["result"]["lvl"], r.data["character"]["uber_feature"]),
                         (10, rules.UBER_FEATURES[1]))

    def test_refusals_change_nothing(self):
        choice = {"pick": "Critical hit benefit", "choice": "critical1"}
        for body, sheet in (
            (choice, {"xp": 499}),
            (choice, {"xp": None}),
            (choice, {"xp": 500, "lvl": 0}),
            (choice, {"lvl": 10, "xp": 10**9}),
            (choice, {"lvl": 10**12}),
            (choice, {"lvl": 1, "constitution": 10**9}),
            (choice, {"constitution": None}),
            ({**choice, "rested": False}, {"constitution": 14}),
            ({}, {}),
            ({"pick": "Utility power", "choice": "utility_1"}, {}),
            ({**choice, "choice": "utility_1"}, {}),
            ({**choice, "uber": rules.UBER_FEATURES[0]}, {}),
            ({**choice, "choice": "hp"}, {}),
            ({**choice, "uber": "fly forever"}, {}),
            (choice, {"critical1": ""}),
        ):
            with self.subTest(body=body, sheet=sheet):
                self.assertRefused(self.level(body, **sheet))
        self.hero.refresh_from_db()
        self.assertEqual(self.hero.hp, 3)

    def test_owner_only(self):
        self.assertEqual(self.level(user=self.other).status_code, 404)
        r = APIClient().post(f"{self.url}level-ups/", {"rested": True}, format="json")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(PlayLog.objects.count(), 0)

    def test_derived_bounds_a_patched_sheet(self):
        self.as_(self.owner).patch(
            self.url, {"lvl": 10**9, "constitution": 10**9, "skill1": "stealth",
                       "skill1_mod": 10**9, "dexterity": 1, "derived": {"max_hp": 1}}, format="json")
        derived = self.as_(self.owner).get(self.url).data["derived"]
        self.assertEqual((derived["max_hp"], derived["bloodied"]), (77, 38))
        self.assertEqual(derived["ability_mods"]["constitution"], 5)
        self.assertEqual(derived["skills"][-1]["total"], 10 - 4 + 12)
        self.assertEqual(derived["powers"], [])


class RollTests(ApiCase):
    def post(self, body, *values, user=None):
        with rigged("games.gamma_world.views.Dice", *values):
            client = self.as_(user or self.owner)
            return client.post(ROLLS, body, format="json")

    def pair(self):
        a = models.Origin.objects.get(origin="Android")
        h = models.Origin.objects.get(origin="Hawkoid")
        return a, h

    def test_abilities(self):
        a, h = self.pair()
        r = self.post({"kind": "abilities", "origins": [a.pk, h.pk]}, *faces(6, *[2] * 12))
        self.assertEqual(r.status_code, 200, r.data)
        scores = r.data["result"]["scores"]
        self.assertEqual((scores[a.ability], scores[h.ability]), (18, 16))
        self.assertEqual(sorted(scores.values()), [6, 6, 6, 6, 16, 18])
        self.assertEqual(r.data["result"]["overcharge"],
                         rules.over_charge(a.bonus, h.bonus))

    def test_skill(self):
        a, h = self.pair()
        r = self.post({"kind": "skill", "origins": [a.pk, h.pk]}, 0.99)
        self.assertEqual(r.data["result"]["skill"], "stealth")
        self.assertEqual(r.data["result"]["skills"], rules.compare_three_skills(
            a.skill.lower(), h.skill.lower(), "stealth"))

    def test_name_gear_and_junk(self):
        self.assertEqual(self.post({"kind": "name"}, 0).data["result"], {"name": "Seymour"})
        r = self.post({"kind": "gear", "trade_kit": True}, *faces(4, 1),
                      *faces(20, 2, 3, 4))
        self.assertEqual((r.data["result"]["rolls"], r.data["dice"]), (3, [1, 2, 3, 4]))
        self.assertEqual([i["starting_roll"] for i in r.data["result"]["items"]], [2, 3, 4])
        r = self.post({"kind": "junk"}, *faces(10, 1, 1))
        self.assertEqual((r.data["result"]["roll"], r.data["result"]["item"]["junk_roll"]),
                         ("1-1", "1-1"))
        self.assertEqual(PlayLog.objects.count(), 0)

    def test_bad_bodies_roll_nothing(self):
        for body in ({}, {"kind": "xp"}, {"kind": "abilities"},
                     {"kind": "skill", "origins": [1]},
                     {"kind": "skill", "origins": [1, 2, 3]},
                     {"kind": "abilities", "origins": [1, 10**30]},
                     {"kind": "abilities", "origins": [1, 999]}):
            with self.subTest(body=body):
                self.assertEqual(self.post(body).status_code, 400)

    def test_doubled_origin_and_engineered_human_are_refused(self):
        a, h = self.pair()
        eh, _ = models.Origin.objects.get_or_create(origin="Engineered Human")
        for kind in ("abilities", "skill"):
            for origins, message in (
                    ([a.pk, a.pk], "Same origin twice: reroll the secondary origin."),
                    ([eh.pk, h.pk], "Engineered Human is never rolled."),
                    ([a.pk, eh.pk], "Engineered Human is never rolled.")):
                with self.subTest(kind=kind, origins=origins):
                    r = self.post({"kind": kind, "origins": origins})
                    self.assertEqual((r.status_code, r.data["origins"]), (400, [message]))

    def test_anonymous_is_401(self):
        self.assertEqual(APIClient().post(ROLLS, {"kind": "name"}).status_code, 401)

    def test_rules_tables_are_public(self):
        r = APIClient().get("/api/gamma-world/rules/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(r.data), {"SKILLS", "ADVANCEMENT", "POWER_PICKS"})
        for text in rules.UBER_FEATURES:
            self.assertNotIn(text, r.content.decode())
