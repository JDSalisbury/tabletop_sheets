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


class GammaWorldApiTests(ApiCase):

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


class MorkBorgApiTests(ApiCase):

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


class ArcApiTests(ApiCase):

    def test_powers_are_public_with_40_rows(self):
        self.assertReference("/api/arc/power/", 40, {
            "id", "as_player", "complexity", "effect", "enhanced", "guts", "kind",
            "name", "points", "ritual"})

    def test_items_are_public_with_54_rows(self):
        self.assertReference("/api/arc/item/", 54, {"id", "bonuses", "list_no", "name", "points"})

    def test_reference_data_is_read_only(self):
        for url in ("/api/arc/power/", "/api/arc/item/"):
            self.assertEqual(self.as_(self.owner).post(url, {}).status_code, 405, url)
