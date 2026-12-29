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

    def test_tables_are_public_with_123_rows(self):
        self.assertReference(self.tables, 123, {"id", "high", "low", "table", "text"})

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
