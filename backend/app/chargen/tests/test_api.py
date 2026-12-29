"""Characterization tests: pin today's chargen API before the games move apps.

One TestCase per game. Tests build their own users in Django's test DB.
Lines marked `# pins current behavior:` are known gaps (RF-030/RF-031).
"""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from core import models

ORIGIN_FIELDS = {
    "id", "origin", "ability", "skill", "bonus", "ac", "fort", "ref", "will",
    "defense", "lvl_1", "lvl_2_or_6", "novice", "utility", "expert",
}


class ApiCase(TestCase):
    """Two players with tokens, plus every game's reference data."""

    @classmethod
    def setUpTestData(cls):
        call_command("load_game_data", stdout=StringIO())
        User = get_user_model()
        cls.owner = User.objects.create_user("owner@example.com", "pass-12345")
        cls.other = User.objects.create_user("other@example.com", "pass-12345")

    def as_(self, user):
        c = APIClient()
        key = Token.objects.get_or_create(user=user)[0].key
        c.credentials(HTTP_AUTHORIZATION="token " + key)
        return c

    def assertReference(self, url, count, fields):
        r = APIClient().get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual((len(r.data), set(r.data[0])), (count, fields))


class CharacterContract:
    """Owner-only character endpoints, the same today for every game."""
    url = model = None
    order = []  # list order of names made as "Bran" then "Ash"

    def make(self, user, name, **kw):
        return self.model.objects.create(user=user, name=name, **kw)

    def test_characters_without_token_are_401(self):
        self.assertEqual(APIClient().get(self.url).status_code, 401)

    def test_list_holds_only_my_characters_in_order(self):
        self.make(self.owner, "Bran")
        self.make(self.owner, "Ash")
        self.make(self.other, "Cid")
        names = [c["name"] for c in self.as_(self.owner).get(self.url).data]
        self.assertEqual(names, self.order)

    def test_create_sets_the_caller_as_user(self):
        r = self.as_(self.owner).post(
            self.url, {"name": "New", "user": self.other.id}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.model.objects.get(pk=r.data["id"]).user, self.owner)

    def test_another_users_character_is_404(self):
        c = self.make(self.other, "Theirs")
        self.assertEqual(self.as_(self.owner).get(f"{self.url}{c.id}/").status_code, 404)

    def test_another_user_cannot_patch_my_character(self):
        c = self.make(self.owner, "Mine")
        r = self.as_(self.other).patch(f"{self.url}{c.id}/", {"name": "X"}, format="json")
        self.assertEqual(r.status_code, 404)

    def test_another_user_cannot_delete_my_character(self):
        c = self.make(self.owner, "Mine")
        r = self.as_(self.other).delete(f"{self.url}{c.id}/")
        self.assertEqual(r.status_code, 404)

    def test_delete_removes_my_character(self):
        c = self.make(self.owner, "Mine")
        self.assertEqual(self.as_(self.owner).delete(f"{self.url}{c.id}/").status_code, 204)
        self.assertFalse(self.model.objects.filter(pk=c.id).exists())


class PatchOnlySentFields:
    """Mörk/ARC: PATCH changes only the fields it sends."""

    def test_patch_changes_only_sent_fields(self):
        c = self.make(self.owner, "Old", notes="keep me")
        r = self.as_(self.owner).patch(f"{self.url}{c.id}/", {"name": "New"}, format="json")
        self.assertEqual(r.status_code, 200)
        c.refresh_from_db()
        self.assertEqual((c.name, c.notes), ("New", "keep me"))


class GammaWorldApiTests(CharacterContract, ApiCase):
    url = "/api/gammacharactersheet/"
    model = models.GammaCharacterSheet
    order = ["Bran", "Ash"]  # -name

    def test_sheet_nests_gear_weapons_inventory_and_campaign(self):
        s = self.make(self.owner, "Sheet")
        r = self.as_(self.owner).get(f"{self.url}{s.id}/")
        nested = {k: r.data[k] for k in ("gear", "weapons", "inventory_items", "campaign")}
        self.assertEqual(nested, {"gear": [], "weapons": [], "inventory_items": [], "campaign": []})

    def test_put_saves_my_sheet(self):
        s = self.make(self.owner, "Old")
        r = self.as_(self.owner).put(f"{self.url}{s.id}/", {"name": "New"}, format="json")
        self.assertEqual(r.status_code, 200)
        s.refresh_from_db()
        self.assertEqual(s.name, "New")

    def test_patch_with_another_user_id_moves_my_sheet(self):
        # pins current behavior: GammaCharacterSheetSerializer leaves `user`
        # writable, so an update hands the sheet away (create ignores it)
        s = self.make(self.owner, "Mine")
        self.as_(self.owner).patch(f"{self.url}{s.id}/", {"user": self.other.id}, format="json")
        s.refresh_from_db()
        self.assertEqual(s.user, self.other)

    def test_put_with_another_user_id_moves_my_sheet(self):
        # pins current behavior: GammaCharacterSheetSerializer leaves `user`
        # writable, so an update hands the sheet away (create ignores it)
        s = self.make(self.owner, "Mine")
        self.as_(self.owner).put(
            f"{self.url}{s.id}/", {"name": "Mine", "user": self.other.id}, format="json")
        s.refresh_from_db()
        self.assertEqual(s.user, self.other)

    # origins

    def test_origins_are_public_with_72_rows(self):
        self.assertReference("/api/origin/", 72, ORIGIN_FIELDS)

    def test_anonymous_post_to_origin_is_401(self):
        self.assertEqual(APIClient().post("/api/origin/", {}).status_code, 401)

    def test_authenticated_post_creates_an_origin(self):
        # pins current behavior: origins are rulebook data, yet any logged-in
        # player can add one (OriginsViewSet is a full ModelViewSet)
        data = {f: "x" for f in ("origin", "ability", "skill", "bonus", "defense",
                                 "lvl_1", "lvl_2_or_6", "novice", "utility", "expert")}
        r = self.as_(self.owner).post("/api/origin/", data, format="json")
        self.assertEqual(r.status_code, 201)

    # gear, weapons and inventory rows

    ITEMS = {
        "/api/gear/": ("gear", models.Gear),
        "/api/weapon/": ("weapons", models.Weapon),
        "/api/inventoryitem/": ("inventory_items", models.InventoryItem),
    }

    def row(self, model):
        sheet = self.make(self.owner, "Sheet")
        return model.objects.create(gammaCharacterSheet=sheet, name="Rope")

    def test_anonymous_can_read_items(self):
        for url, (_, model) in self.ITEMS.items():
            self.row(model)
            r = APIClient().get(url)
            self.assertEqual((r.status_code, len(r.data)), (200, 1), url)

    def test_anonymous_item_post_is_401(self):
        for url in self.ITEMS:
            self.assertEqual(APIClient().post(url, {}).status_code, 401, url)

    def test_owner_creates_an_item_nested_in_the_sheet(self):
        for url, (key, _) in self.ITEMS.items():
            sheet = self.make(self.owner, "Sheet")
            r = self.as_(self.owner).post(
                url, {"gammaCharacterSheet": sheet.id, "name": "Rope"}, format="json")
            self.assertEqual(r.status_code, 201, url)
            nested = self.as_(self.owner).get(f"{self.url}{sheet.id}/").data[key]
            self.assertEqual([i["id"] for i in nested], [r.data["id"]], url)

    def test_owner_updates_an_item(self):
        for url, (_, model) in self.ITEMS.items():
            item = self.row(model)
            r = self.as_(self.owner).patch(f"{url}{item.id}/", {"name": "Net"}, format="json")
            item.refresh_from_db()
            self.assertEqual((r.status_code, item.name), (200, "Net"), url)

    def test_owner_deletes_an_item(self):
        for url, (_, model) in self.ITEMS.items():
            item = self.row(model)
            self.assertEqual(self.as_(self.owner).delete(f"{url}{item.id}/").status_code, 204, url)
            self.assertFalse(model.objects.filter(pk=item.id).exists(), url)

    def test_another_user_can_patch_my_items(self):
        # pins current behavior: the item viewsets never check who owns the sheet
        for url, (_, model) in self.ITEMS.items():
            item = self.row(model)
            r = self.as_(self.other).patch(f"{url}{item.id}/", {"name": "Stolen"}, format="json")
            item.refresh_from_db()
            self.assertEqual((r.status_code, item.name), (200, "Stolen"), url)

    def test_another_user_can_delete_my_items(self):
        # pins current behavior: the item viewsets never check who owns the sheet
        for url, (_, model) in self.ITEMS.items():
            item = self.row(model)
            self.assertEqual(self.as_(self.other).delete(f"{url}{item.id}/").status_code, 204, url)
            self.assertFalse(model.objects.filter(pk=item.id).exists(), url)

    # reference data

    def test_catalog_is_public_with_174_rows(self):
        self.assertReference("/api/catalog/", 174, {
            "id", "ac_bonus", "armor_type", "contents", "description", "junk_roll",
            "kind", "name", "page", "quantity", "starting_roll", "weapon_category"})

    def test_omega_cards_are_public_with_106_rows(self):
        self.assertReference("/api/omegacard/", 106, {
            "id", "name", "number", "origin", "rarity", "salvage_level", "set", "slot"})

    def test_alpha_cards_are_public_with_107_rows(self):
        self.assertReference("/api/alphacard/", 107, {
            "id", "energy", "keywords", "name", "rarity", "set"})

    def test_quick_char_returns_two_origins(self):
        r = APIClient().get("/api/quickChar/")
        self.assertEqual((r.status_code, len(r.data), set(r.data[0])), (200, 2, ORIGIN_FIELDS))

    def test_reference_data_is_read_only(self):
        for url in ("/api/catalog/", "/api/omegacard/", "/api/alphacard/"):
            self.assertEqual(self.as_(self.owner).post(url, {}).status_code, 405, url)

    def test_load_game_data_is_idempotent(self):
        before = models.CatalogItem.objects.count(), models.Origin.objects.count()
        call_command("load_game_data", stdout=StringIO())
        after = models.CatalogItem.objects.count(), models.Origin.objects.count()
        self.assertEqual(after, before)


class MorkBorgApiTests(CharacterContract, PatchOnlySentFields, ApiCase):
    url = "/api/mb/character/"
    model = models.MorkBorgCharacter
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


class ArcApiTests(CharacterContract, PatchOnlySentFields, ApiCase):
    url = "/api/arc/character/"
    model = models.ArcCharacter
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
