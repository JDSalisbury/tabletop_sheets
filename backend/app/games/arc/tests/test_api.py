"""ARC API tests (moved from chargen/tests/test_api.py; only imports changed)."""
from chargen.tests.test_api import ApiCase, CharacterContract, PatchOnlySentFields
from games.arc import models


class ArcApiTests(CharacterContract, PatchOnlySentFields, ApiCase):
    url = "/api/arc/character/"
    model = models.Character
    order = ["Ash", "Bran"]  # name

    def test_powers_are_public_with_40_rows(self):
        self.assertReference("/api/arc/power/", 40, {
            "id", "as_player", "complexity", "effect", "enhanced", "guts", "kind",
            "name", "points", "ritual"})

    def test_items_are_public_with_54_rows(self):
        self.assertReference("/api/arc/item/", 54, {"id", "bonuses", "list_no", "name", "points"})

    def test_reference_data_is_read_only(self):
        for url in ("/api/arc/power/", "/api/arc/item/"):
            self.assertEqual(self.as_(self.owner).post(url, {}).status_code, 405, url)
