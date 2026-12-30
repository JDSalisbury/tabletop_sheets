"""ARC API tests (shared bases in kernel/tests/base.py)."""

from django.forms.models import model_to_dict

from kernel.domain.dice import Dice
from kernel.tests.base import ApiCase, CharacterContract, PatchOnlySentFields
from games.arc import models
from games.arc.domain import rules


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


class ArcFixtureTests(ApiCase):
    """The loaded fixtures hold the book's data."""

    def test_book_data(self):
        powers = models.Power.objects
        self.assertEqual(len(rules.SKILLS), 18)
        # 20 Spells and 20 Techniques (p.58-59); 18 per item list
        self.assertEqual(powers.filter(kind="spell").count(), 20)
        self.assertEqual(powers.filter(kind="technique").count(), 20)
        for n in (1, 2, 3):
            self.assertEqual(models.Item.objects.filter(list_no=n).count(), 18, n)
        self.assertFalse(powers.exclude(complexity__in=(1, 2, 3, 4)).exists())
        # enhanced-only powers have no base effect, and Dispel no enhanced one
        self.assertEqual(powers.get(name="True Miracle").effect, "")
        self.assertEqual(powers.get(name="Dispel").enhanced, "")

    def test_rules_read_the_fixtures(self):
        dagger = model_to_dict(models.Item.objects.get(name="Dagger and a toga"))
        self.assertEqual(rules.best_bonus([dagger], "blood", "defense"), 1)
        self.assertEqual(rules.best_bonus([dagger], "guts", "damage"), 0)

        def dice(*faces):
            floats = iter((f - 1) / 6 for f in faces)
            return Dice(lambda: next(floats))

        list1 = [model_to_dict(i) for i in models.Item.objects.filter(list_no=1)]
        self.assertEqual(
            rules.roll_on_list(list1, 3, [], dice=dice(6, 6, 1))["name"], "Sturdy sword")
        # a repeat Guts item rerolls: owned Critical thinking (12) -> next roll 7
        crit = next(i for i in list1 if i["points"] == 12)
        self.assertEqual(
            rules.roll_on_list(list1, 2, [crit], dice=dice(6, 6, 6, 1))["points"], 7)

        # instances of the same power stack (p.57)
        bw = model_to_dict(models.Power.objects.get(name="Bind Weapon"))
        self.assertEqual(rules.add_power(rules.add_power([], bw), bw),
                         [{"name": "Bind Weapon", "kind": "spell", "have": 2, "max": 2}])


class ArcLimitTests(ApiCase):
    """RF-141: a player's writes stay inside the book's limits."""

    def setUp(self):
        super().setUp()
        self.hero = models.Character.objects.create(
            user=self.owner, name="Ash", blood=5, blood_max=10, guts=5, guts_max=8,
            xp_total=10, xp_unspent=4,
            powers=[{"name": "A", "kind": "spell", "have": 1, "max": 2}],
            bonds=[{"name": "Bo", "minor": 3}])
        self.url = f"/api/arc/characters/{self.hero.pk}/"

    def patch(self, body):
        return self.as_(self.owner).patch(self.url, body, format="json")

    def power(self, have, top=2):
        return {"powers": [{"name": "A", "kind": "spell", "have": have, "max": top}]}

    def bad_writes(self):
        for name in ("approaches", "healthy_approaches"):
            for value in (-1, 4, None, "x"):
                yield name, {name: {"creative": value}}
            yield name, {name: [1]}
        for value in (-1, 4):
            yield "skills", {"skills": {"focus": value}}
        for value in (-1, 13, None):
            yield "bonds", {"bonds": [{"name": "Bo", "minor": value}]}
        for value in (-1, 3, "x"):
            yield "powers", self.power(value)
        yield "bonds", {"bonds": {"x": {"minor": 500}}}
        yield "powers", {"powers": {"x": {"have": 50, "max": 1}}}
        for name, value in (("blood", -1), ("blood", 11), ("guts", -1), ("guts", 9),
                            ("xp_unspent", -1), ("xp_unspent", 11), ("xp_total", -1)):
            yield name, {name: value}
        for track in ("blood", "guts"):  # mod 0 saved: maximum is 2 to 12
            for name, values in ((f"{track}_mod", (-1, 101, 999999)),
                                 (f"{track}_max", (1, 13, 999))):
                for value in (*values, 10 ** 30, None, "x", [1], {}):
                    yield name, {name: value}

    def test_patch_out_of_range_is_400_and_saves_nothing(self):
        before = models.Character.objects.values().get(pk=self.hero.pk)
        for name, body in self.bad_writes():
            with self.subTest(body=body):
                r = self.patch(body)
                self.assertEqual(r.status_code, 400, r.data)
                self.assertIn(name, r.data)
        self.assertEqual(models.Character.objects.values().get(pk=self.hero.pk), before)

    def test_cross_field_checks_read_the_saved_value(self):
        self.assertEqual(self.patch({"blood_max": 4}).status_code, 400)  # blood is 5
        self.assertEqual(self.patch({"blood_max": 12, "blood": 12}).status_code, 200)

    def test_a_saved_bad_row_excuses_only_itself(self):
        bo = {"name": "Bo", "minor": 99}
        cy = {"name": "Cy", "minor": 1}
        bad = {"name": "A", "kind": "spell", "have": 9, "max": 2}
        models.Character.objects.filter(pk=self.hero.pk).update(bonds=[cy, bo], powers=[bad])
        for body in ({"bonds": [{**cy, "minor": 99}, bo]}, {"bonds": [cy, bo, bo]},
                     {"bonds": [cy, bo, {"name": "New", "minor": 99}]},
                     {"powers": [bad, bad]}, {"powers": [bad, {**bad, "name": "B"}]}):
            with self.subTest(body=body):
                self.assertEqual(self.patch(body).status_code, 400)
        r = self.patch({"bonds": [bo]})  # an earlier bond removed
        self.assertEqual(r.status_code, 200, r.data)

    def test_negative_blood_and_guts_may_only_heal(self):
        """p.80: they sit at zero or less, so a write toward 0 passes."""
        for track in ("blood", "guts"):
            models.Character.objects.filter(pk=self.hero.pk).update(**{track: -7})
            for value, status in ((-9, 400), (-7, 200), (-4, 200), (0, 200), (-1, 400)):
                with self.subTest(track=track, value=value):
                    r = self.patch({track: value})
                    self.assertEqual(r.status_code, status, r.data)

    def test_the_limits_themselves_are_allowed(self):
        r = self.patch({"approaches": {"creative": 3, "careful": 0}, "skills": {"focus": 3},
                        "blood": 0, "guts": 8})
        self.assertEqual(r.status_code, 200, r.data)

    def test_mod_and_maximum_limits_follow_the_modifier(self):
        """p.45-46: the maximum is 2d6 + modifier."""
        models.Character.objects.filter(pk=self.hero.pk).update(blood_mod=100)
        for body in ({"blood_mod": 100}, {"blood_mod": 6, "blood_max": 18},
                     {"blood_max": 8}, {"guts_mod": 0, "guts_max": 12}):
            with self.subTest(body=body):
                r = self.patch(body)
                self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self.patch({"blood_max": 19}).status_code, 400)  # mod is 6

    def test_a_mod_is_raised_only_by_spending_xp(self):
        """RF-171 (p.81): PATCH and PUT may resend or lower it, never raise it."""
        for track in ("blood", "guts"):
            name = f"{track}_mod"
            with self.subTest(name):
                models.Character.objects.filter(pk=self.hero.pk).update(**{name: 3, "xp_unspent": 4})
                for value in (4, "4"):
                    r = self.patch({name: value})
                    self.assertEqual(r.status_code, 400, r.data)
                    self.assertIn("command.", r.data[name][0])
                r = self.as_(self.owner).put(self.url, {"name": "Ash", name: 4}, format="json")
                self.assertEqual(r.status_code, 400, r.data)
                self.assertEqual(self.patch({name: 3}).status_code, 200)  # resent
                r = self.as_(self.owner).post(
                    f"{self.url}advancements/", {"kind": "mod", "name": track}, format="json")
                self.assertEqual(r.status_code, 200, r.data)
                self.assertEqual(r.data["character"][name], 4)
                r = self.patch({name: 2})
                self.assertEqual((r.status_code, r.data[name]), (200, 2))
        # a saved bad value below zero is no exception
        models.Character.objects.filter(pk=self.hero.pk).update(blood_mod=-5)
        self.assertEqual(self.patch({"blood_mod": 0}).status_code, 400)

    def test_a_saved_bad_mod_or_maximum_may_only_move_toward_the_limit(self):
        models.Character.objects.filter(pk=self.hero.pk).update(blood_mod=999999, blood_max=999)
        for body, status in (({"blood_mod": 999999, "blood_max": 999}, 200),
                             ({"blood_mod": 1000000}, 400), ({"blood_max": 1000}, 400),
                             ({"blood_max": 500}, 200), ({"blood_max": 501}, 400),
                             ({"blood_mod": 500}, 200), ({"blood_mod": 3, "blood_max": 15}, 200),
                             ({"blood_max": 16}, 400)):
            with self.subTest(body=body):
                r = self.patch(body)
                self.assertEqual(r.status_code, status, r.data)

    def test_post_out_of_range_is_400(self):
        hero = {"approaches": {"creative": 2, "careful": 1, "concerted": 0},
                "skills": {"academic": 2, "guile": 2, "focus": 1, "trade": 1, "observe": 1}}
        for body in ({"bonds": [{"minor": 13}]}, self.power(3), {"blood_mod": 999999},
                     {"approaches": {"creative": 4}}, {"skills": {"focus": 4}}):
            with self.subTest(body=body):
                r = self.as_(self.owner).post(
                    "/api/arc/characters/", {**hero, **body}, format="json")
                self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(models.Character.objects.count(), 1)
        # blood, guts and XP are the server's on POST: what's sent is dropped
        r = self.as_(self.owner).post(
            "/api/arc/characters/", {**hero, "blood": -1, "xp_unspent": 99}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual((r.data["blood"], r.data["xp_unspent"]), (r.data["blood_max"], 0))

    def test_a_saved_bad_value_loads_stays_editable_and_works_in_commands(self):
        bad = {"name": "A", "kind": "spell", "have": 9, "max": 2}
        models.Character.objects.filter(pk=self.hero.pk).update(
            blood=-7, skills={"focus": 9}, approaches={"creative": 9},
            bonds=[{"name": "Bo", "minor": 99}, {"name": "Cy", "minor": 1}],
            powers=[bad], xp_total=1, xp_unspent=5)
        self.assertEqual(self.as_(self.owner).get(self.url).status_code, 200)
        # resent as saved, beside a good edit
        r = self.patch({"skills": {"focus": 9, "guile": 1}, "blood": -7, "blood_max": 11,
                        "bonds": [{"name": "Bo", "minor": 99}, {"name": "Cyn", "minor": 1}],
                        "powers": [bad]})
        self.assertEqual(r.status_code, 200, r.data)
        # each command patches the field that holds the bad value
        for command, body in (("damages", {"track": "blood", "amount": 1}),
                              ("heals", {"amount": 1}),
                              ("bond-sacrifices", {"bond": 0}),
                              ("xp-awards", {"amount": 3})):
            with self.subTest(command=command):
                r = self.as_(self.owner).post(f"{self.url}{command}/", body, format="json")
                self.assertEqual(r.status_code, 200, r.data)


class ArcLockTests(ApiCase):
    """RF-146: XP, power instances and bond levels change only by command (Q19)."""

    BO = {"name": "Bo", "minor": 3}
    CY = {"name": "Cy", "minor": 1}
    A = {"name": "A", "kind": "spell", "have": 1, "max": 2}

    def setUp(self):
        super().setUp()
        self.hero = models.Character.objects.create(
            user=self.owner, name="Ash", xp_total=10, xp_unspent=4,
            bonds=[self.BO, self.CY], powers=[self.A])
        self.url = f"/api/arc/characters/{self.hero.pk}/"

    def patch(self, body):
        return self.as_(self.owner).patch(self.url, body, format="json")

    def test_changing_a_locked_number_is_400_and_saves_nothing(self):
        bo, cy, a = self.BO, self.CY, self.A
        new = {"name": "New", "kind": "spell", "have": 1, "max": 1}
        before = models.Character.objects.values().get(pk=self.hero.pk)
        for name, value in (
            ("xp_unspent", 5), ("xp_unspent", 0), ("xp_total", 13),
            ("bonds", [{**bo, "minor": 4}, cy]),
            ("bonds", [{**bo, "minor": 0}, cy]),
            ("bonds", [{"name": "Bob", "minor": 4}, cy]),  # renamed and raised
            ("bonds", [bo, cy, {"name": "New", "minor": 2}]),  # added with levels
            ("bonds", [bo, cy, bo]),
            ("powers", [{**a, "have": 2}]),
            ("powers", [{**a, "max": 3}]),
            ("powers", [{"name": "A", "kind": "spell"}]),
            ("powers", [a, {**new, "have": 2, "max": 2}]),
        ):
            with self.subTest(name=name, value=value):
                r = self.patch({name: value})
                self.assertEqual(r.status_code, 400, r.data)
                self.assertIn(name, r.data)
                self.assertIn("command.", r.data[name][0])
        r = self.as_(self.owner).put(self.url, {"name": "Ash", "xp_unspent": 9}, format="json")
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(models.Character.objects.values().get(pk=self.hero.pk), before)

    def test_a_row_cannot_take_a_saved_powers_name(self):
        a = {**self.A, "have": 0}
        b = {"name": "B", "kind": "spell", "have": 1, "max": 1}
        models.Character.objects.filter(pk=self.hero.pk).update(powers=[a, b])
        twin = {**a, "have": 1, "max": 1}
        for powers in (
            [twin, a, b],  # added ahead of the spent one
            [a, b, twin],
            [{**b, "name": "A"}, a],  # another row renamed onto it
        ):
            with self.subTest(powers=powers):
                r = self.patch({"powers": powers})
                self.assertEqual(r.status_code, 400, r.data)
        self.hero.refresh_from_db()
        self.assertEqual(self.hero.powers, [a, b])

    def test_names_adding_and_removing_stay_plain_edits(self):
        bo, cy, a = self.BO, self.CY, self.A
        new = {"name": "New", "kind": "spell", "have": 1, "max": 1}
        for body in (
            {"name": "Ashe", "xp_total": 10, "xp_unspent": 4},  # resent as saved
            {"bonds": [{**bo, "name": "Cy"}, cy], "powers": [{**a, "name": "B"}]},  # renamed
            {"bonds": [bo, cy, {"name": "", "minor": 0}], "powers": [a, new]},  # added
            {"bonds": [cy], "powers": []},  # removed
        ):
            models.Character.objects.filter(pk=self.hero.pk).update(bonds=[bo, cy], powers=[a])
            with self.subTest(body=body):
                r = self.patch(body)
                self.assertEqual(r.status_code, 200, r.data)

    def test_commands_still_change_the_locked_numbers(self):
        for command, body in (("xp-awards", {"amount": 3}),
                              ("bond-sacrifices", {"bond": 0}),
                              ("power-rituals", {"name": "A"})):
            with self.subTest(command=command):
                r = self.as_(self.owner).post(f"{self.url}{command}/", body, format="json")
                self.assertEqual(r.status_code, 200, r.data)
        self.hero.refresh_from_db()
        self.assertEqual(
            (self.hero.xp_total, self.hero.xp_unspent, self.hero.bonds[0]["minor"],
             self.hero.powers[0]["have"]), (13, 7, 2, 2))
