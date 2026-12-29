"""Shared base classes for the per-game API tests (games/<game>/tests/)."""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient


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

    def assertSameResponse(self, client, old, new, status):
        a, b = client.get(old), client.get(new)
        self.assertEqual((a.status_code, b.status_code), (status, status), new)
        self.assertEqual(a.data, b.data, new)


class CharacterContract:
    """Owner-only character endpoints, the same today for every game."""
    url = model = None
    old_url = new_url = None
    order = []  # list order of names made as "Bran" then "Ash"

    def make(self, user, name, **kw):
        return self.model.objects.create(user=user, name=name, **kw)

    def test_old_and_new_routes_answer_alike(self):
        mine = self.make(self.owner, "Mine")
        theirs = self.make(self.other, "Theirs")
        old, new = self.old_url, self.new_url
        for tail in ("", f"{mine.id}/"):
            self.assertSameResponse(APIClient(), old + tail, new + tail, 401)
            self.assertSameResponse(self.as_(self.owner), old + tail, new + tail, 200)
        self.assertSameResponse(
            self.as_(self.owner), f"{old}{theirs.id}/", f"{new}{theirs.id}/", 404)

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
