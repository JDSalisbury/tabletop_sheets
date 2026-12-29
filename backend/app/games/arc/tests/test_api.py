"""ARC API tests (shared bases in kernel/tests/base.py)."""

from kernel.tests.base import ApiCase, CharacterContract, PatchOnlySentFields
from games.arc import models


class ArcApiTests(CharacterContract, PatchOnlySentFields, ApiCase):
    url = "/api/arc/characters/"
    powers, items = "/api/arc/powers/", "/api/arc/items/"
    model = models.Character
    order = ["Ash", "Bran"]  # name

    def test_create_sets_the_caller_as_user(self):
        """As the shared contract, with a draft that passes the creation checks."""
        hero = {"name": "New", "user": self.other.id,
                "approaches": {"creative": 2, "careful": 1, "concerted": 0},
                "skills": {"academic": 2, "guile": 2, "focus": 1, "trade": 1, "observe": 1}}
        r = self.as_(self.owner).post(self.url, hero, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.model.objects.get(pk=r.data["id"]).user, self.owner)

    def test_powers_are_public_with_40_rows(self):
        self.assertReference(self.powers, 40, {
            "id", "as_player", "complexity", "effect", "enhanced", "guts", "kind",
            "name", "points", "ritual"})

    def test_items_are_public_with_54_rows(self):
        self.assertReference(self.items, 54, {"id", "bonuses", "list_no", "name", "points"})

    def test_reference_data_is_read_only(self):
        for url in (self.powers, self.items):
            self.assertEqual(self.as_(self.owner).post(url, {}).status_code, 405, url)

    def test_old_routes_are_404(self):
        for url in (
            "/api/arc/character/",
            "/api/arc/power/",
            "/api/arc/item/",
        ):
            self.assertEqual(self.as_(self.owner).get(url).status_code, 404, url)
