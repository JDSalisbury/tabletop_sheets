from django.apps import apps
from django.core.exceptions import ImproperlyConfigured

from kernel.api import OwnedViewSet
from kernel.models import PlayLog
from kernel.tests.base import ApiCase

SLUGS = ("arc", "mork-borg", "gamma-world")


class PlayLogTests(ApiCase):

    def character(self, slug, user=None):
        model = apps.get_model(slug.replace("-", "_"), "Character")
        c = model.objects.create(user=user or self.owner, name="Ash")
        return c, f"/api/{slug}/characters/{c.id}/"

    def post(self, url, **body):
        return self.as_(self.owner).post(url + "log/", body, format="json")

    def texts(self, url, query=""):
        r = self.as_(self.owner).get(url + "log/" + query)
        self.assertEqual(r.status_code, 200)
        return [e["text"] for e in r.data]

    def test_imported_entries_come_back_newest_first(self):
        for slug in SLUGS:
            with self.subTest(slug):
                c, url = self.character(slug)
                # a local log is imported oldest first; its kind may be ""
                for text in ("one", "two", "three"):
                    r = self.post(url, section="checks", text=text, kind="")
                    self.assertEqual(r.status_code, 201)
                self.assertEqual(self.texts(url), ["three", "two", "one"])
                self.assertEqual(
                    set(PlayLog.objects.filter(character_id=c.id, game=slug)
                        .values_list("user", flat=True)), {self.owner.id})

    def test_limit_defaults_to_30(self):
        _, url = self.character("arc")
        for n in range(31):
            self.post(url, text=str(n))
        self.assertEqual(len(self.texts(url)), 30)
        self.assertEqual(self.texts(url, "?limit=2"), ["30", "29"])
        for bad in ("0", "-1", "x", "201"):
            r = self.as_(self.owner).get(f"{url}log/?limit={bad}")
            self.assertEqual(r.status_code, 400, bad)

    def test_bad_entries_are_400_and_server_fields_are_ignored(self):
        _, url = self.character("arc")
        for body in ({}, {"text": ""}, {"text": "x" * 2001},
                     {"text": "x", "kind": "k" * 21},
                     {"text": "x", "section": "s" * 41}):
            self.assertEqual(self.post(url, **body).status_code, 400, body)
        self.assertFalse(PlayLog.objects.exists())
        self.post(url, text="x", data={"tie": True}, user=self.other.id,
                  game="mork-borg", character_id=999)
        e = PlayLog.objects.get()
        self.assertEqual((e.data, e.user, e.game), ({}, self.owner, "arc"))
        self.assertNotEqual(e.character_id, 999)

    def test_only_the_owner_reads_and_writes(self):
        for slug in SLUGS:
            with self.subTest(slug):
                _, url = self.character(slug, self.other)
                _, mine = self.character(slug)
                self.assertEqual(
                    self.as_(self.owner).get(url + "log/").status_code, 404)
                self.assertEqual(self.post(url, text="x").status_code, 404)
                self.assertEqual(
                    self.client_class().get(mine + "log/").status_code, 401)
                self.assertEqual(
                    self.client_class().post(mine + "log/", {"text": "x"}).status_code, 401)
        self.assertFalse(PlayLog.objects.exists())

    def test_a_viewset_without_a_game_cannot_be_defined(self):
        with self.assertRaises(ImproperlyConfigured):
            type("NoGame", (OwnedViewSet,), {"queryset": PlayLog.objects.all()})

    def test_deleting_a_character_deletes_only_its_log(self):
        # one id in all three games: the game keeps them apart
        chars = {}
        for slug in SLUGS:
            model = apps.get_model(slug.replace("-", "_"), "Character")
            chars[slug] = model.objects.create(pk=500, user=self.owner)
            self.post(f"/api/{slug}/characters/500/", text=slug)
        self.as_(self.owner).delete("/api/arc/characters/500/")
        chars["mork-borg"].delete()  # admin and shell deletes too
        self.assertEqual(
            list(PlayLog.objects.values_list("game", flat=True)), ["gamma-world"])
