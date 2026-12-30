"""Gamma World API tests (shared bases in kernel/tests/base.py)."""
from io import StringIO

from django.core.management import call_command
from rest_framework.test import APIClient

from kernel.tests.base import ApiCase, CharacterContract
from games.gamma_world import models

ORIGIN_FIELDS = {
    "id", "origin", "ability", "skill", "bonus", "ac", "fort", "ref", "will",
    "defense", "lvl_1", "lvl_2_or_6", "novice", "utility", "expert",
}


class GammaWorldReferenceApiTests(ApiCase):
    origins, quick = "/api/gamma-world/origins/", "/api/gamma-world/quick-characters/"
    catalog = "/api/gamma-world/catalog/"
    omega, alpha = "/api/gamma-world/omega-cards/", "/api/gamma-world/alpha-cards/"

    def test_origins_are_public_with_73_rows(self):
        self.assertReference(self.origins, 73, ORIGIN_FIELDS)
        pk = models.Origin.objects.first().pk
        self.assertEqual(APIClient().get(f"{self.origins}{pk}/").status_code, 200)

    def test_origin_and_quickchar_writes_are_405(self):
        for url in (self.origins, self.quick):
            for client in (APIClient(), self.as_(self.owner)):
                self.assertEqual(client.post(url, {}, format="json").status_code, 405, url)
        o = models.Origin.objects.first()
        for client in (APIClient(), self.as_(self.owner)):
            for base in (self.origins, self.quick):
                for m in ("put", "patch", "delete"):
                    r = getattr(client, m)(f"{base}{o.pk}/", {}, format="json")
                    self.assertEqual(r.status_code, 405, f"{m} {base}")

    def test_catalog_is_public_with_174_rows(self):
        self.assertReference(self.catalog, 174, {
            "id", "ac_bonus", "armor_type", "contents", "description", "junk_roll",
            "kind", "name", "page", "quantity", "starting_roll", "weapon_category"})

    def test_omega_cards_are_public_with_106_rows(self):
        self.assertReference(self.omega, 106, {
            "id", "name", "number", "origin", "rarity", "salvage_level", "set", "slot"})

    def test_alpha_cards_are_public_with_107_rows(self):
        self.assertReference(self.alpha, 107, {
            "id", "energy", "keywords", "name", "rarity", "set"})

    def test_quick_char_returns_two_origins(self):
        r = APIClient().get(self.quick)
        self.assertEqual((r.status_code, len(r.data), set(r.data[0])), (200, 2, ORIGIN_FIELDS))
        # the sliced queryset has no detail
        pk = models.Origin.objects.first().pk
        self.assertEqual(APIClient().get(f"{self.quick}{pk}/").status_code, 404)

    def test_quick_char_never_rolls_engineered_human(self):  # p.30
        # two others left, so an unfiltered pick would show it 2 times in 3
        models.Origin.objects.exclude(
            origin__in=("Yeti", "Giant", "Engineered Human")).delete()
        for _ in range(200):
            names = {o["origin"] for o in APIClient().get(self.quick).data}
            self.assertEqual(names, {"Yeti", "Giant"})

    def test_reference_data_is_read_only(self):
        for url in (self.catalog, self.omega, self.alpha):
            self.assertEqual(self.as_(self.owner).post(url, {}).status_code, 405, url)

    def test_load_game_data_is_idempotent(self):
        before = models.CatalogItem.objects.count(), models.Origin.objects.count()
        call_command("load_game_data", stdout=StringIO())
        after = models.CatalogItem.objects.count(), models.Origin.objects.count()
        self.assertEqual(after, before)

    def test_old_routes_are_404(self):
        for url in (
            "/api/origin/",
            "/api/quickChar/",
            "/api/catalog/",
            "/api/omegacard/",
            "/api/alphacard/",
            "/api/gear/",
            "/api/weapon/",
            "/api/inventoryitem/",
            "/api/gammacharactersheet/",
        ):
            self.assertEqual(self.as_(self.owner).get(url).status_code, 404, url)


class GammaWorldApiTests(CharacterContract, ApiCase):
    url = "/api/gamma-world/characters/"
    model = models.Character
    order = ["Bran", "Ash"]  # -name

    def test_sheet_nests_gear_weapons_and_inventory(self):
        s = self.make(self.owner, "Sheet")
        r = self.as_(self.owner).get(f"{self.url}{s.id}/")
        nested = {k: r.data[k] for k in ("gear", "weapons", "inventory_items")}
        self.assertEqual(nested, {"gear": [], "weapons": [], "inventory_items": []})

    def test_put_saves_my_sheet(self):
        s = self.make(self.owner, "Old")
        r = self.as_(self.owner).put(f"{self.url}{s.id}/", {"name": "New"}, format="json")
        self.assertEqual(r.status_code, 200)
        s.refresh_from_db()
        self.assertEqual(s.name, "New")

    def test_patch_with_another_user_id_keeps_my_sheet(self):
        s = self.make(self.owner, "Mine")
        self.as_(self.owner).patch(f"{self.url}{s.id}/", {"user": self.other.id}, format="json")
        s.refresh_from_db()
        self.assertEqual(s.user, self.owner)

    def test_put_with_another_user_id_keeps_my_sheet(self):
        s = self.make(self.owner, "Mine")
        self.as_(self.owner).put(
            f"{self.url}{s.id}/", {"name": "Mine", "user": self.other.id}, format="json")
        s.refresh_from_db()
        self.assertEqual(s.user, self.owner)

    # the GM's decks (pp.66-69)

    def test_gm_fields_start_empty_and_save(self):
        url = f"{self.url}{self.make(self.owner, 'Sheet').id}/"
        client = self.as_(self.owner)
        r = client.get(url)
        self.assertEqual((r.data["gm_alpha_boosters"], r.data["gm_discards"]), ([], {}))
        booster = models.AlphaCard.objects.exclude(set="Core starter").first().pk
        body = {"gm_alpha_boosters": [booster],
                "gm_discards": {"alpha": [booster],
                                "omega": [models.OmegaCard.objects.first().pk]}}
        for send, data in ((client.patch, body), (client.put, {"name": "Sheet", **body})):
            self.assertEqual(send(url, data, format="json").status_code, 200)
            r = client.get(url)
            self.assertEqual({k: r.data[k] for k in body}, body)
        # one deck alone, and emptying both, are fine
        for data in ({"gm_discards": {"alpha": []}}, {"gm_discards": {}},
                     {"gm_alpha_boosters": []}):
            self.assertEqual(client.patch(url, data, format="json").status_code, 200, data)

    def test_bad_gm_fields_are_400(self):
        sheet = self.make(self.owner, "Sheet")
        client = self.as_(self.owner)
        core = models.AlphaCard.objects.filter(set="Core starter").first().pk
        booster = models.AlphaCard.objects.exclude(set="Core starter").first().pk
        junk = (None, 1, "x", [None], ["x"], [[]], [{}], [True], [0], [-1], [10**30],
                [999999], [1] * 501)
        bad = [("gm_alpha_boosters", v) for v in (*junk, {}, [core], [booster, booster])]
        bad += [("gm_discards", v) for v in (None, 1, "x", [], {"beta": []})]
        bad += [("gm_discards", {k: v}) for k in ("alpha", "omega") for v in junk]
        for field, value in bad:
            r = client.patch(f"{self.url}{sheet.id}/", {field: value}, format="json")
            self.assertEqual((r.status_code, list(r.data)), (400, [field]), (field, value))
        sheet.refresh_from_db()
        self.assertEqual((sheet.gm_alpha_boosters, sheet.gm_discards), ([], {}))

    def test_repeated_gm_discards_are_400(self):
        sheet = self.make(self.owner, "Sheet")
        for key, model in (("alpha", models.AlphaCard), ("omega", models.OmegaCard)):
            pk = model.objects.first().pk
            r = self.as_(self.owner).patch(
                f"{self.url}{sheet.id}/", {"gm_discards": {key: [pk] * 3}}, format="json")
            self.assertEqual((r.status_code, list(r.data)), (400, ["gm_discards"]))

    def test_a_form_patch_never_clears_gm_discards(self):
        sheet = self.make(self.owner, "Sheet")
        url = f"{self.url}{sheet.id}/"
        client = self.as_(self.owner)
        kept = {"alpha": [models.AlphaCard.objects.first().pk]}
        client.patch(url, {"gm_discards": kept}, format="json")
        for form in ("multipart/form-data", "application/x-www-form-urlencoded"):
            for body, status in (("gm_discards=x", 400), ("gm_discards=", 400), ("name=New", 200)):
                with self.subTest(form=form, body=body):
                    data = dict([body.split("=")])
                    if form == "multipart/form-data":
                        r = client.patch(url, data, format="multipart")
                    else:
                        r = client.patch(url, body, content_type=form)
                    self.assertEqual(r.status_code, status, r.data)
                    sheet.refresh_from_db()
                    self.assertEqual(sheet.gm_discards, kept)

    # the book's limits on what a player writes (Q15, Q20)

    def hero(self, **fields):
        # level 2, Constitution 14: max HP 31
        sheet = self.make(self.owner, "Sheet")
        scores = dict.fromkeys(("strength", "dexterity", "intelligence", "wisdom", "charisma"), 10)
        models.Character.objects.filter(pk=sheet.pk).update(
            **{**scores, "lvl": 2, "constitution": 14, "hp": 31, **fields})
        return f"{self.url}{sheet.pk}/"

    OUT = {
        "lvl": (0, 11, None), "xp": (-1,), "death_fails": (-1, 4), "hp": (32,),
        **dict.fromkeys(("strength", "constitution", "dexterity", "intelligence",
                         "wisdom", "charisma"), (0, 2, 21)),
        **dict.fromkeys(("ac", "fort", "ref", "will"), (-1, 15)),
        "speed": (-1, 21), "temp": ("-1", "1000", "lots"),
        "alpha_mutations": ({}, "x", 1, [1]), "omega_tech": ({"a": 1},),
        "omega_cards": ([[]],), "alpha_cards": (["x"],), "roleplay": ([], "x", 1),
    }

    def test_a_write_outside_a_limit_is_400(self):
        url, client = self.hero(), self.as_(self.owner)
        before = models.Character.objects.values().get()
        for field, values in self.OUT.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    r = client.patch(url, {field: value}, format="json")
                    self.assertEqual((r.status_code, list(r.data)), (400, [field]), r.data)
                    body = {"name": "New", "constitution": 14, "lvl": 2, field: value}
                    r = client.post(self.url, body, format="json")
                    self.assertEqual((r.status_code, list(r.data)), (400, [field]), r.data)
        self.assertEqual(models.Character.objects.values().get(), before)

    def test_the_limits_themselves_save(self):
        url, client = self.hero(), self.as_(self.owner)
        for body in ({"lvl": 10, "hp": 71, "xp": 0, "death_fails": 3, "temp": "999"},
                     {"strength": 3, "wisdom": 20, "ac": 14, "speed": 0, "temp": ""},
                     {"hp": -999, "roleplay": {}, "omega_tech": [{}]}):
            r = client.patch(url, body, format="json")
            self.assertEqual(r.status_code, 200, r.data)
        r = client.post(self.url, {"name": "New"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)

    def test_lowering_max_hp_below_hp_is_400(self):
        url, client = self.hero(), self.as_(self.owner)
        for body in ({"lvl": 1}, {"constitution": 10}):
            r = client.patch(url, body, format="json")
            self.assertEqual((r.status_code, list(r.data)), (400, ["hp"]), body)

    def test_a_set_ability_cannot_be_cleared(self):
        url, client = self.hero(), self.as_(self.owner)
        r = client.patch(url, {"constitution": None, "hp": 5000}, format="json")
        self.assertEqual((r.status_code, list(r.data)), (400, ["constitution"]), r.data)
        r = client.patch(url, {"wisdom": None}, format="json")
        self.assertEqual((r.status_code, list(r.data)), (400, ["wisdom"]), r.data)

    def test_a_rest_saves_a_damaged_old_sheet_at_the_servers_max(self):
        url = self.hero(constitution=25, hp=5)
        client = self.as_(self.owner)
        top = client.get(url).data["derived"]["max_hp"]
        self.assertEqual(top, 37)
        # the sheet's rest PUT: the stored level, and HP at derived.max_hp
        rest = {"name": "Sheet", "lvl": 2, "temp": "", "hp": top, "xp": 0, "death_fails": 0}
        r = client.put(url, rest, format="json")
        self.assertEqual((r.status_code, r.data.get("hp")), (200, 37), r.data)
        # and its level-up: the next level, 5 more HP (p.32)
        r = client.put(url, {**rest, "lvl": 3, "hp": top + 5}, format="json")
        self.assertEqual((r.status_code, r.data.get("hp")), (200, 42), r.data)

    def test_an_old_bad_value_may_stay_or_move_toward_the_limit(self):
        url = self.hero(strength=99, lvl=15, hp=500, temp="soon", xp=-5,
                        omega_tech=["x"], roleplay=[1])
        client = self.as_(self.owner)
        saved = client.get(url).data
        same = {k: saved[k] for k in (
            "strength", "lvl", "hp", "temp", "xp", "omega_tech", "roleplay")}
        for body in (same, {"name": "New"}, {"strength": 50, "lvl": 12, "hp": 100, "xp": -1},
                     {"omega_tech": [{}, "x"]}):
            r = client.patch(url, body, format="json")
            self.assertEqual(r.status_code, 200, (body, r.data))
        for body, field in (({"strength": 60}, "strength"), ({"hp": 101}, "hp"),
                            ({"omega_tech": ["x", "x"]}, "omega_tech")):
            r = client.patch(url, body, format="json")
            self.assertEqual((r.status_code, list(r.data)), (400, [field]), body)

    def test_a_command_patches_a_saved_bad_field(self):
        # a rest is what clears these; level-up writes lvl, hp and death_fails
        url = self.hero(lvl=1, xp=500, death_fails=-4, hp=500, strength=99,
                        utility_1="a", critical1="bites", critical2="claws")
        r = self.as_(self.owner).post(
            f"{url}level-ups/",
            {"rested": True, "pick": "Critical hit benefit", "choice": "critical1"},
            format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["character"]["death_fails"], r.data["character"]["hp"]), (0, 31))
        r = self.as_(self.owner).post(
            f"{url}heals/", {"amount": 1, "temporary": True}, format="json")
        self.assertEqual(r.status_code, 200, r.data)

    def test_item_limits(self):
        client = self.as_(self.owner)
        for url, field, bad, worse, better in (
                ("gear", "ac_bonus", 11, 60, 40), ("gear", "weight", -1, -9, -2),
                ("weapons", "weight", "nan", 100_002, 100_001),
                ("inventory-items", "quantity", -1, -9, -2),
                ("inventory-items", "weight", 100_001, "inf", 100_000)):
            with self.subTest(url=url, field=field):
                url = f"/api/gamma-world/{url}/"
                sheet = self.make(self.owner, "Sheet")
                body = {"gammaCharacterSheet": sheet.id, "name": "Rope"}
                r = client.post(url, {**body, field: bad}, format="json")
                self.assertEqual((r.status_code, list(r.data)), (400, [field]), r.data)
                pk = client.post(url, body, format="json").data["id"]
                r = client.patch(f"{url}{pk}/", {field: bad}, format="json")
                self.assertEqual((r.status_code, list(r.data)), (400, [field]), r.data)
                if bad == "nan":
                    continue
                model = self.ITEMS[url][1]
                old = {11: 50, -1: -5, 100_001: 100_003}[bad]
                model.objects.filter(pk=pk).update(**{field: old})
                for value, status in ((old, 200), (worse, 400), (better, 200)):
                    r = client.patch(f"{url}{pk}/", {field: value}, format="json")
                    self.assertEqual(r.status_code, status, (value, r.data))

    # gear, weapons and inventory rows

    ITEMS = {
        "/api/gamma-world/gear/": ("gear", models.Gear),
        "/api/gamma-world/weapons/": ("weapons", models.Weapon),
        "/api/gamma-world/inventory-items/": ("inventory_items", models.InventoryItem),
    }

    def row(self, model):
        sheet = self.make(self.owner, "Sheet")
        return model.objects.create(gammaCharacterSheet=sheet, name="Rope")

    def test_inventory_quantity_empty_or_missing_is_one(self):
        sheet = self.make(self.owner, "Sheet")
        client = self.as_(self.owner)
        row = {"gammaCharacterSheet": sheet.id, "name": "Rope"}
        for extra in ({}, {"quantity": ""}, {"quantity": None}):
            r = client.post(
                "/api/gamma-world/inventory-items/", {**row, **extra}, format="json")
            self.assertEqual((r.status_code, r.data.get("quantity")), (201, 1), extra)
        # form encoded
        r = client.post("/api/gamma-world/inventory-items/", {**row, "quantity": ""})
        self.assertEqual((r.status_code, r.data.get("quantity")), (201, 1))
        url = f"/api/gamma-world/inventory-items/{r.data['id']}/"
        client.patch(url, {"quantity": 3}, format="json")
        self.assertEqual(client.patch(url, {"name": "Net"}, format="json").data["quantity"], 3)
        self.assertEqual(client.patch(url, {"quantity": ""}, format="json").data["quantity"], 1)

    def test_gear_without_a_name_is_400_with_a_message(self):
        sheet = self.make(self.owner, "Sheet")
        client = self.as_(self.owner)
        for extra in ({}, {"name": ""}, {"name": None}, {"name": "  "}):
            r = client.post(
                "/api/gamma-world/gear/", {"gammaCharacterSheet": sheet.id, **extra},
                format="json")
            self.assertEqual(
                (r.status_code, r.data.get("name")), (400, ["Name is required."]), extra)
        self.assertEqual(sheet.gear.count(), 0)

    def test_inventory_and_weapon_blank_name_is_400_on_create_and_update(self):
        for path, other in (("inventory-items", "quantity"), ("weapons", "bonus")):
            with self.subTest(path=path):
                self.check_blank_name(f"/api/gamma-world/{path}/", other)

    def check_blank_name(self, url, other):
        rows, model = self.ITEMS[url]
        sheet = self.make(self.owner, "Sheet")
        client = self.as_(self.owner)
        body = {"gammaCharacterSheet": sheet.id}
        refused = (400, {"name": ["Name is required."]})
        for extra in ({}, {"name": ""}, {"name": None}, {"name": " \t\n "}):
            r = client.post(url, {**body, **extra}, format="json")
            self.assertEqual((r.status_code, r.data), refused, extra)
        self.assertEqual(getattr(sheet, rows).count(), 0)

        item = self.row(model)
        url = f"{url}{item.id}/"
        body = {"gammaCharacterSheet": item.gammaCharacterSheet_id}
        for name in ("", None, "   "):
            for method in (client.put, client.patch):
                r = method(url, {**body, "name": name}, format="json")
                self.assertEqual((r.status_code, r.data), refused, name)
        r = client.put(url, body, format="json")  # a PUT that leaves it out
        self.assertEqual((r.status_code, r.data), refused)
        item.refresh_from_db()
        self.assertEqual(item.name, "Rope")
        r = client.patch(url, {other: 2}, format="json")
        self.assertEqual((r.status_code, r.data["name"]), (200, "Rope"))
        for name in (["x"], {"a": 1}, "x" * 256, "a\x00"):
            r = client.patch(url, {"name": name}, format="json")
            self.assertEqual((r.status_code, list(r.data)), (400, ["name"]), repr(name))
        # a lone surrogate can only arrive escaped
        r = client.patch(url, '{"name": "\\ud800"}', content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_inventory_and_weapon_non_object_body_is_400(self):
        client = self.as_(self.owner)
        for path in ("inventory-items", "weapons"):
            for body in ([], "x", 5):
                r = client.post(f"/api/gamma-world/{path}/", body, format="json")
                self.assertEqual(r.status_code, 400, (path, body))

    def test_gear_patch_without_name_keeps_it(self):
        item = self.row(models.Gear)
        url = f"/api/gamma-world/gear/{item.id}/"
        r = self.as_(self.owner).patch(url, {}, format="json")
        item.refresh_from_db()
        self.assertEqual((r.status_code, item.name), (200, "Rope"))

    def test_anonymous_item_read_is_401(self):
        for url, (_, model) in self.ITEMS.items():
            for u in (url, f"{url}{self.row(model).id}/"):
                self.assertEqual(APIClient().get(u).status_code, 401, u)

    def test_item_list_holds_only_my_items(self):
        for url, (_, model) in self.ITEMS.items():
            mine = self.row(model)
            theirs = model.objects.create(
                gammaCharacterSheet=self.make(self.other, "Theirs"), name="Net")
            r = self.as_(self.owner).get(url)
            self.assertEqual(len(r.data), 1, url)
            self.assertEqual(self.as_(self.owner).get(f"{url}{mine.id}/").status_code, 200, url)
            self.assertEqual(self.as_(self.owner).get(f"{url}{theirs.id}/").status_code, 404, url)

    def test_item_cannot_go_on_another_users_sheet(self):
        theirs = self.make(self.other, "Theirs")
        for url, (_, model) in self.ITEMS.items():
            r = self.as_(self.owner).post(
                url, {"gammaCharacterSheet": theirs.id, "name": "Rope"}, format="json")
            self.assertEqual(r.status_code, 400, url)
            item = self.row(model)
            r = self.as_(self.owner).patch(
                f"{url}{item.id}/", {"gammaCharacterSheet": theirs.id}, format="json")
            self.assertEqual(r.status_code, 400, url)
            self.assertEqual(model.objects.filter(gammaCharacterSheet=theirs).count(), 0, url)

    def test_item_without_a_sheet_is_400_and_not_saved(self):
        for url, (_, model) in self.ITEMS.items():
            r = self.as_(self.owner).post(url, {"name": "Rope"}, format="json")
            self.assertEqual(r.status_code, 400, url)
            self.assertEqual(model.objects.count(), 0, url)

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

    def test_another_user_cannot_patch_my_items(self):
        for url, (_, model) in self.ITEMS.items():
            item = self.row(model)
            r = self.as_(self.other).patch(f"{url}{item.id}/", {"name": "Stolen"}, format="json")
            item.refresh_from_db()
            self.assertEqual((r.status_code, item.name), (404, "Rope"), url)

    def test_another_user_cannot_delete_my_items(self):
        for url, (_, model) in self.ITEMS.items():
            item = self.row(model)
            self.assertEqual(self.as_(self.other).delete(f"{url}{item.id}/").status_code, 404, url)
            self.assertTrue(model.objects.filter(pk=item.id).exists(), url)
