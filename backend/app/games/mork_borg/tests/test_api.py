"""Mork Borg API tests (moved from chargen/tests/test_api.py; only imports changed)."""
from rest_framework.test import APIClient

from chargen.tests.test_api import ApiCase, CharacterContract, PatchOnlySentFields
from games.mork_borg import models


class MorkBorgApiTests(CharacterContract, PatchOnlySentFields, ApiCase):
    url = old_url = "/api/mb/character/"
    new_url = "/api/mork-borg/characters/"
    classes, items = "/api/mb/class/", "/api/mb/item/"
    scrolls, tables = "/api/mb/scroll/", "/api/mb/table/"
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

    def test_tables_are_public_with_123_rows(self):
        self.assertReference(self.tables, 123, {"id", "high", "low", "table", "text"})

    def test_reference_data_is_read_only(self):
        for url in (self.classes, self.items, self.scrolls, self.tables):
            self.assertEqual(self.as_(self.owner).post(url, {}).status_code, 405, url)

    def test_old_and_new_reference_routes_answer_alike(self):
        for old, new in (("class", "classes"), ("item", "items"),
                         ("scroll", "scrolls"), ("table", "tables")):
            with self.subTest(new):
                self.assertSameResponse(
                    APIClient(), f"/api/mb/{old}/", f"/api/mork-borg/{new}/", 200)


class MorkBorgSlugApiTests(MorkBorgApiTests):
    """The whole suite again on the plural routes."""
    url = "/api/mork-borg/characters/"
    classes, items = "/api/mork-borg/classes/", "/api/mork-borg/items/"
    scrolls, tables = "/api/mork-borg/scrolls/", "/api/mork-borg/tables/"
