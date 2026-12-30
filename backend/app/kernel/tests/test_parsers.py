import json

from games.arc.models import Character as ArcCharacter
from games.gamma_world.models import Character as GammaCharacter
from games.mork_borg.models import Character as MorkCharacter
from kernel.tests.base import ApiCase

LONE = "\ud800"  # json.dumps sends it as the escape a client would


class LoneSurrogateTests(ApiCase):
    # url, model, a text field, a JSON field holding a list or object
    SHEETS = [
        ("/api/gamma-world/characters/", GammaCharacter, "name",
         "roleplay", lambda text: {"goals": [text]}),
        ("/api/mork-borg/characters/", MorkCharacter, "notes",
         "weapons", lambda text: [{"name": text}]),
        ("/api/arc/characters/", ArcCharacter, "notes",
         "bonds", lambda text: [{"name": text, "minor": 1}]),
    ]

    def patch(self, url, body):
        return self.as_(self.owner).patch(
            url, json.dumps(body), content_type="application/json")

    def test_lone_surrogate_is_400_and_nothing_is_saved(self):
        for url, model, text, field, wrap in self.SHEETS:
            hero = model.objects.create(user=self.owner, name="Ash")
            row = model.objects.filter(pk=hero.pk).values()
            before = row.get()
            for body in ({text: "a" + LONE}, {text: "\udc00"},
                         {field: wrap(LONE)},          # nested value
                         {field: [[{LONE: 1}]]},       # nested key
                         {LONE: "x"}):                 # top-level key
                with self.subTest(url=url, body=ascii(body)):
                    r = self.patch(f"{url}{hero.pk}/", body)
                    self.assertEqual(r.status_code, 400)
                    self.assertEqual(r.data, {"detail": "Text contains an invalid character."})
                    self.assertEqual(row.get(), before)

    def test_surrogate_pair_still_saves(self):
        for url, model, text, field, wrap in self.SHEETS:
            with self.subTest(url=url):
                hero = model.objects.create(user=self.owner, name="Ash")
                body = {text: "\U0001F409", field: wrap("\U0001F409")}
                self.assertIn(r"\ud83d\udc09", json.dumps(body))  # sent as a pair
                self.assertEqual(self.patch(f"{url}{hero.pk}/", body).status_code, 200)
                hero.refresh_from_db()
                self.assertEqual({k: getattr(hero, k) for k in body}, body)
