import json
from urllib.parse import urlencode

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
         "bonds", lambda text: [{"name": text, "minor": 0}]),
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

    def test_json_string_in_a_form_or_multipart_field(self):
        # decoded by the serializer field, so the parser never sees the escape
        for url, model, _, field, wrap in self.SHEETS:
            hero = model.objects.create(user=self.owner, name="Ash")
            row = model.objects.filter(pk=hero.pk).values()
            before = row.get()
            send = self.as_(self.owner).patch
            forms = {
                "form": lambda v: send(f"{url}{hero.pk}/", urlencode({field: v}),
                                       content_type="application/x-www-form-urlencoded"),
                "multipart": lambda v: send(f"{url}{hero.pk}/", {field: v},
                                            format="multipart"),
            }
            for kind, patch in forms.items():
                with self.subTest(url=url, kind=kind):
                    for bad in (wrap(LONE), [[{LONE: 1}]]):
                        r = patch(json.dumps(bad))
                        self.assertEqual(r.status_code, 400)
                        self.assertEqual(r.data, {field: ["Text contains an invalid character."]})
                        self.assertEqual(row.get(), before)
                    good = wrap("\U0001F409")
                    self.assertEqual(patch(json.dumps(good)).status_code, 200)
                    self.assertEqual(row.get()[field], good)
                    row.update(**{field: before[field]})

    def test_nesting_past_100_is_400(self):
        hero = ArcCharacter.objects.create(user=self.owner, name="Ash")
        url = f"/api/arc/characters/{hero.pk}/"
        row = ArcCharacter.objects.filter(pk=hero.pk).values()
        send = self.as_(self.owner).patch

        def nested(n):  # lists and dicts in turn, n containers in all
            text = "1"
            for i in range(n):
                text = f"[{text}]" if i % 2 else f'{{"a":{text}}}'
            return text

        # the limit is on the JSON document: a body's own object is one level
        bodies = {
            "json": lambda n: send(url, '{"answers":%s}' % nested(n - 1),
                                   content_type="application/json"),
            "multipart": lambda n: send(url, {"answers": nested(n)}, format="multipart"),
        }
        for kind, patch in bodies.items():
            with self.subTest(kind=kind):
                self.assertEqual(patch(100).status_code, 200)
                before = row.get()
                for n in (101, 1500, 100_000):
                    r = patch(n)
                    self.assertEqual(r.status_code, 400, n)
                    self.assertIn("JSON is nested too deeply.", str(r.data))
                self.assertEqual(row.get(), before)
                self.assertEqual(self.as_(self.owner).get(url).status_code, 200)

    def test_token_signup_and_log_bodies(self):
        hero = ArcCharacter.objects.create(user=self.owner, name="Ash")
        deep = "[" * 100_000 + "]" * 100_000
        lone = json.dumps({"email": LONE, "password": LONE, "text": LONE})
        for url in ("/api/user/token/", "/api/user/create/",
                    f"/api/arc/characters/{hero.pk}/log/"):
            for body, detail in ((deep, "JSON is nested too deeply."),
                                 (lone, "Text contains an invalid character.")):
                with self.subTest(url=url, detail=detail):
                    r = self.as_(self.owner).post(url, body, content_type="application/json")
                    self.assertEqual(r.status_code, 400)
                    self.assertEqual(r.data, {"detail": detail})

    def test_surrogate_pair_still_saves(self):
        for url, model, text, field, wrap in self.SHEETS:
            with self.subTest(url=url):
                hero = model.objects.create(user=self.owner, name="Ash")
                body = {text: "\U0001F409", field: wrap("\U0001F409")}
                self.assertIn(r"\ud83d\udc09", json.dumps(body))  # sent as a pair
                self.assertEqual(self.patch(f"{url}{hero.pk}/", body).status_code, 200)
                hero.refresh_from_db()
                self.assertEqual({k: getattr(hero, k) for k in body}, body)
