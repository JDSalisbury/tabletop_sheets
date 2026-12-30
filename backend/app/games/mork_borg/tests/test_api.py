"""Mork Borg API tests (shared bases in kernel/tests/base.py)."""

from kernel.tests.base import ApiCase, CharacterContract, PatchOnlySentFields
from games.mork_borg import models


class MorkBorgApiTests(CharacterContract, PatchOnlySentFields, ApiCase):
    url = "/api/mork-borg/characters/"
    classes, items = "/api/mork-borg/classes/", "/api/mork-borg/items/"
    scrolls, tables = "/api/mork-borg/scrolls/", "/api/mork-borg/tables/"
    model = models.Character
    order = ["Ash", "Bran"]  # name

    def test_classes_are_public_with_7_rows(self):
        self.assertReference(self.classes, 7, {
            "id", "abilities", "armor_die", "features", "features_count", "hp_die",
            "name", "number", "omens_die", "rules", "silver", "weapon_die"})

    def test_items_are_public_with_82_rows(self):
        self.assertReference(self.items, 82, {
            "id", "damage", "kind", "name", "notes", "price", "ranged", "tier"})

    def test_scrolls_are_public_with_20_rows(self):
        self.assertReference(self.scrolls, 20, {"id", "effect", "kind", "name", "roll"})

    def test_tables_are_public_with_171_rows(self):
        self.assertReference(self.tables, 171, {"id", "high", "low", "table", "text"})

    def test_reference_data_is_read_only(self):
        for url in (self.classes, self.items, self.scrolls, self.tables):
            self.assertEqual(self.as_(self.owner).post(url, {}).status_code, 405, url)

    def test_old_routes_are_404(self):
        for url in (
            "/api/mb/character/",
            "/api/mb/class/",
            "/api/mb/item/",
            "/api/mb/scroll/",
            "/api/mb/table/",
        ):
            self.assertEqual(self.as_(self.owner).get(url).status_code, 404, url)

    # ---- the book's limits on player writes (RF-140)
    def refused(self, body, field, saved=None):
        """POST (no `saved`) or PATCH answers 400 naming `field`, and saves nothing."""
        api = self.as_(self.owner)
        before = self.model.objects.count()
        if saved is None:
            r = api.post(self.url, body, format="json")
        else:
            c = self.model.objects.create(user=self.owner, **saved)
            r = api.patch(f"{self.url}{c.pk}/", body, format="json")
            row = self.model.objects.filter(pk=c.pk).values(*body).get()
            self.assertEqual(row, {k: getattr(c, k) for k in body}, body)
            c.delete()
        self.assertEqual(r.status_code, 400, (body, r.content))
        self.assertIn(field, r.data, body)
        self.assertEqual(self.model.objects.count(), before)

    def accepted(self, body, **saved):
        c = self.model.objects.create(user=self.owner, **saved)
        r = self.as_(self.owner).patch(f"{self.url}{c.pk}/", body, format="json")
        self.assertEqual(r.status_code, 200, (saved, body, r.content))

    def test_new_writes_outside_the_limits_are_400(self):
        for field, value in (
            ("strength", 7), ("agility", -4), ("presence", 99), ("toughness", -99),
            ("silver", -5), ("omens", -1), ("max_hp", 0), ("hp", 2), ("powers_today", -1),
            ("silver", 10**30), ("hp", -10**30), ("mb_class", 10**30),
            ("strength", "x"), ("max_hp", None), ("hp", None),
            ("weapons", {}), ("weapons", "axe"), ("weapons", [1]), ("equipment", [None]),
            ("scrolls", 3), ("features", [[]]), ("armor", []), ("traits", "grim"),
            ("armor", None),
        ):
            self.refused({field: value}, field)
            self.refused({field: value}, field, saved={})

    def test_limit_edges_and_negative_hp_save(self):
        body = {"strength": -3, "agility": 6, "max_hp": 1, "hp": -999, "silver": 0,
                "omens": 0, "powers_today": 0}
        r = self.as_(self.owner).post(self.url, body, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.accepted({"hp": -50, "powers_today": None}, powers_today=2)

    def test_hp_and_max_hp_are_checked_against_the_saved_one(self):
        self.refused({"hp": 6}, "hp", saved={"hp": 5, "max_hp": 5})
        self.refused({"max_hp": 3}, "hp", saved={"hp": 5, "max_hp": 5})
        self.accepted({"max_hp": 3, "hp": 3}, hp=5, max_hp=5)
        self.accepted({"hp": 8}, hp=2, max_hp=8)

    def test_saved_bad_values_may_stay_or_move_toward_the_limit(self):
        bad = {"strength": 99, "silver": -5, "hp": 9, "max_hp": 4, "weapons": [1, {}],
               "armor": []}
        self.accepted({"strength": 99, "silver": -5, "hp": 9, "max_hp": 4, "armor": [],
                       "weapons": [1, {}], "name": "Old"}, **bad)
        self.accepted({"strength": 50, "silver": -1, "hp": 8, "weapons": [1]}, **bad)
        self.accepted({"max_hp": 9}, **bad)
        self.accepted({"max_hp": 1}, max_hp=0, hp=0)
        self.refused({"strength": 100}, "strength", saved=bad)
        self.refused({"silver": -6}, "silver", saved=bad)
        self.refused({"hp": 10}, "hp", saved=bad)
        self.refused({"weapons": [1, 1]}, "weapons", saved=bad)

    def test_a_saved_bad_hero_loads_and_runs_commands_that_patch_bad_fields(self):
        c = self.model.objects.create(
            user=self.owner, strength=99, agility=-9, presence=50, toughness=-50,
            hp=5000, max_hp=-2, silver=-5, omens=-3, powers_today=-4,
            armor={"tier": 9, "current_tier": 9}, weapons="axe", scrolls={})
        api, url = self.as_(self.owner), f"{self.url}{c.pk}/"
        self.assertEqual(api.get(url).status_code, 200)
        for command, body in (
            ("improvements", {}), ("heals", {"amount": 1}), ("hp-sets", {"hp": 1}),
            ("rests", {"kind": "night"}), ("defences", {}),
        ):
            r = api.post(f"{url}{command}/", body, format="json")
            self.assertEqual(r.status_code, 200, (command, r.content))
