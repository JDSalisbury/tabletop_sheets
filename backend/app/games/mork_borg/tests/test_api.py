"""Mork Borg API tests (moved from chargen/tests/test_api.py; only imports changed)."""
from chargen.tests.test_api import ApiCase, CharacterContract, PatchOnlySentFields
from games.mork_borg import models


class MorkBorgApiTests(CharacterContract, PatchOnlySentFields, ApiCase):
    url = "/api/mb/character/"
    model = models.Character
    order = ["Ash", "Bran"]  # name

    def test_classes_are_public_with_7_rows(self):
        self.assertReference("/api/mb/class/", 7, {
            "id", "abilities", "armor_die", "features", "features_count", "hp_die",
            "name", "number", "omens_die", "rules", "silver", "weapon_die"})

    def test_items_are_public_with_82_rows(self):
        self.assertReference("/api/mb/item/", 82, {
            "id", "damage", "kind", "name", "notes", "price", "ranged", "tier"})

    def test_scrolls_are_public_with_20_rows(self):
        self.assertReference("/api/mb/scroll/", 20, {"id", "effect", "kind", "name", "roll"})

    def test_tables_are_public_with_123_rows(self):
        self.assertReference("/api/mb/table/", 123, {"id", "high", "low", "table", "text"})

    def test_reference_data_is_read_only(self):
        for url in ("/api/mb/class/", "/api/mb/item/", "/api/mb/scroll/", "/api/mb/table/"):
            self.assertEqual(self.as_(self.owner).post(url, {}).status_code, 405, url)
