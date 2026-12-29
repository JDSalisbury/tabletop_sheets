"""Gamma World reference API tests (moved from chargen/tests/test_api.py; only imports changed)."""
from io import StringIO

from django.core.management import call_command
from rest_framework.test import APIClient

from chargen.tests.test_api import ApiCase
from games.gamma_world import models

ORIGIN_FIELDS = {
    "id", "origin", "ability", "skill", "bonus", "ac", "fort", "ref", "will",
    "defense", "lvl_1", "lvl_2_or_6", "novice", "utility", "expert",
}


class GammaWorldReferenceApiTests(ApiCase):
    def test_origins_are_public_with_72_rows(self):
        self.assertReference("/api/origin/", 72, ORIGIN_FIELDS)

    def test_origin_and_quickchar_writes_are_405(self):
        for url in ("/api/origin/", "/api/quickChar/"):
            for client in (APIClient(), self.as_(self.owner)):
                self.assertEqual(client.post(url, {}, format="json").status_code, 405, url)
        o = models.Origin.objects.first()
        for client in (APIClient(), self.as_(self.owner)):
            for base in ("origin", "quickChar"):
                for m in ("put", "patch", "delete"):
                    r = getattr(client, m)(f"/api/{base}/{o.pk}/", {}, format="json")
                    self.assertEqual(r.status_code, 405, f"{m} {base}")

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
