"""Gamma World level-up and deck commands and creation rolls, with replayed dice."""
import json
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from rest_framework.test import APIClient

from games.gamma_world import models
from games.gamma_world.domain import character as rules
from games.gamma_world.domain import decks
from kernel.domain.dice import Dice
from kernel.models import PlayLog
from kernel.tests.base import ApiCase

ROLLS = "/api/gamma-world/characters/rolls/"


def rigged(target, *values):
    """Dice at `target` replaying these floats; one roll too many fails."""
    values = iter(values)
    return mock.patch(target, lambda: Dice(lambda: next(values)))


def faces(sides, *shown):
    return [(f - 1) / sides for f in shown]


class LevelUpTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.hero = models.Character.objects.create(
            user=self.owner, name="Ash", lvl=1, xp=500, constitution=14, hp=3,
            origin1_first="Android", origin2_second="Hawkoid",
            critical1="bites", critical2="claws", utility_1="FLY - a", utility_2="DIG - b",
            expert_1="x", expert_2="y")
        self.url = f"/api/gamma-world/characters/{self.hero.pk}/"

    def level(self, body=None, user=None, **sheet):
        if sheet:
            models.Character.objects.filter(pk=self.hero.pk).update(**sheet)
        client = self.as_(user) if user else self.as_(self.owner)
        return client.post(f"{self.url}level-ups/", {"rested": True, **(body or {})},
                           format="json")

    def assertRefused(self, r):
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(PlayLog.objects.count(), 0)

    def test_level_up_saves_answers_and_logs_the_same_thing(self):
        r = self.level({"pick": "Critical hit benefit", "choice": "critical2"})
        self.assertEqual(r.status_code, 200, r.data)
        result = r.data["result"]
        self.assertEqual(result, {
            "lvl": 2, "hp": 31, "death_fails": 0, "critical_choice_lvl_2": "claws",
            "benefit": "Critical hit benefit"})
        self.hero.refresh_from_db()
        for field in ("lvl", "hp", "critical_choice_lvl_2"):
            self.assertEqual(getattr(self.hero, field), result[field])
            self.assertEqual(r.data["character"][field], result[field])
        self.assertEqual(r.data["character"]["derived"]["max_hp"], 31)
        entry = PlayLog.objects.get()
        self.assertEqual(entry.data, {"level_up": result})
        self.assertEqual((entry.section, entry.text, entry.character_id), (
            "level", "Level up to 2: Critical hit benefit. HP 31. "
                     "Critical hit benefit from Hawkoid.", self.hero.pk))
        self.assertEqual(r.data["log"]["id"], entry.id)

    def test_level_up_clears_failed_death_saves(self):
        r = self.level({"pick": "Critical hit benefit", "choice": "critical1"}, death_fails=2)
        self.assertEqual(r.data["character"]["death_fails"], 0)
        self.hero.refresh_from_db()
        self.assertEqual(self.hero.death_fails, 0)

    def test_the_dead_cannot_level(self):
        choice = {"pick": "Critical hit benefit", "choice": "critical1"}
        # level 1, Constitution 14: bloodied is 13
        for sheet in ({"death_fails": 3, "hp": 3}, {"death_fails": 0, "hp": -13}):
            with self.subTest(sheet=sheet):
                r = self.level(choice, **sheet)
                self.assertRefused(r)
                self.assertEqual(r.data["detail"], "This hero is dead.")
                self.hero.refresh_from_db()
                self.assertEqual((self.hero.lvl, self.hero.hp, self.hero.death_fails),
                                 (1, sheet["hp"], sheet["death_fails"]))
        self.assertEqual(self.level(choice, death_fails=2, hp=-12).status_code, 200)

    def test_derived_is_none_where_an_ability_is_unset(self):
        models.Character.objects.filter(pk=self.hero.pk).update(constitution=0, strength=None)
        derived = self.as_(self.owner).get(self.url).data["derived"]
        self.assertEqual((derived["max_hp"], derived["bloodied"]), (None, None))
        self.assertEqual(set(derived["ability_mods"].values()), {None})
        self.assertEqual({(s["mod"], s["total"]) for s in derived["skills"]}, {(None, None)})

    def test_the_second_pick_arrives_without_a_choice(self):
        r = self.level(lvl=6, xp=5000, utility_choice_lvl_3="DIG - b")
        self.assertEqual(r.data["result"]["utility_choice_lvl_7"], "FLY - a")

    def test_a_skipped_first_pick_gives_both(self):
        r = self.level({"pick": "Utility power", "choice": "utility_1"}, lvl=6, xp=5000)
        self.assertEqual((r.data["result"]["utility_choice_lvl_3"],
                          r.data["result"]["utility_choice_lvl_7"]), ("FLY - a", "DIG - b"))

    def test_uber_at_ten_only(self):
        self.assertRefused(self.level(lvl=9, xp=10000, expert_choice_lvl_5="x"))
        r = self.level({"uber": rules.UBER_FEATURES[1]})
        self.assertEqual((r.data["result"]["lvl"], r.data["character"]["uber_feature"]),
                         (10, rules.UBER_FEATURES[1]))

    def test_refusals_change_nothing(self):
        choice = {"pick": "Critical hit benefit", "choice": "critical1"}
        for body, sheet in (
            (choice, {"xp": 499}),
            (choice, {"xp": None}),
            (choice, {"xp": 500, "lvl": 0}),
            (choice, {"lvl": 10, "xp": 10**9}),
            (choice, {"lvl": 10**12}),
            (choice, {"lvl": 1, "constitution": 10**9}),
            (choice, {"constitution": None}),
            ({**choice, "rested": False}, {"constitution": 14}),
            ({}, {}),
            ({"pick": "Utility power", "choice": "utility_1"}, {}),
            ({**choice, "choice": "utility_1"}, {}),
            ({**choice, "uber": rules.UBER_FEATURES[0]}, {}),
            ({**choice, "choice": "hp"}, {}),
            ({**choice, "uber": "fly forever"}, {}),
            (choice, {"critical1": ""}),
        ):
            with self.subTest(body=body, sheet=sheet):
                self.assertRefused(self.level(body, **sheet))
        self.hero.refresh_from_db()
        self.assertEqual(self.hero.hp, 3)

    def test_owner_only(self):
        self.assertEqual(self.level(user=self.other).status_code, 404)
        r = APIClient().post(f"{self.url}level-ups/", {"rested": True}, format="json")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(PlayLog.objects.count(), 0)

    def test_derived_bounds_a_patched_sheet(self):
        # stored before the limits (RF-142); the API refuses these now
        models.Character.objects.filter(pk=self.hero.pk).update(
            lvl=10**9, constitution=10**9, skill1="stealth", skill1_mod=10**9, dexterity=1)
        derived = self.as_(self.owner).get(self.url).data["derived"]
        self.assertEqual((derived["max_hp"], derived["bloodied"]), (77, 38))
        self.assertEqual(derived["ability_mods"]["constitution"], 5)
        self.assertEqual(derived["skills"][-1]["total"], 10 - 4 + 12)
        self.assertEqual(derived["powers"], [])


class RollTests(ApiCase):
    def post(self, body, *values, user=None):
        with rigged("games.gamma_world.views.Dice", *values):
            client = self.as_(user or self.owner)
            return client.post(ROLLS, body, format="json")

    def pair(self):
        a = models.Origin.objects.get(origin="Android")
        h = models.Origin.objects.get(origin="Hawkoid")
        return a, h

    def test_abilities(self):
        a, h = self.pair()
        r = self.post({"kind": "abilities", "origins": [a.pk, h.pk]}, *faces(6, *[2] * 12))
        self.assertEqual(r.status_code, 200, r.data)
        scores = r.data["result"]["scores"]
        self.assertEqual((scores[a.ability], scores[h.ability]), (18, 16))
        self.assertEqual(sorted(scores.values()), [6, 6, 6, 6, 16, 18])
        self.assertEqual(r.data["result"]["overcharge"],
                         rules.over_charge(a.bonus, h.bonus))

    def test_skill(self):
        a, h = self.pair()
        r = self.post({"kind": "skill", "origins": [a.pk, h.pk]}, 0.99)
        self.assertEqual(r.data["result"]["skill"], "stealth")
        self.assertEqual(r.data["result"]["skills"], rules.compare_three_skills(
            a.skill.lower(), h.skill.lower(), "stealth"))

    def test_name_gear_and_junk(self):
        self.assertEqual(self.post({"kind": "name"}, 0).data["result"], {"name": "Seymour"})
        r = self.post({"kind": "gear", "trade_kit": True}, *faces(4, 1),
                      *faces(20, 2, 3, 4))
        self.assertEqual((r.data["result"]["rolls"], r.data["dice"]), (3, [1, 2, 3, 4]))
        self.assertEqual([i["starting_roll"] for i in r.data["result"]["items"]], [2, 3, 4])
        r = self.post({"kind": "junk"}, *faces(10, 1, 1))
        self.assertEqual((r.data["result"]["roll"], r.data["result"]["item"]["junk_roll"]),
                         ("1-1", "1-1"))
        self.assertEqual(PlayLog.objects.count(), 0)

    def test_bad_bodies_roll_nothing(self):
        for body in ({}, {"kind": "xp"}, {"kind": "abilities"},
                     {"kind": "skill", "origins": [1]},
                     {"kind": "skill", "origins": [1, 2, 3]},
                     {"kind": "abilities", "origins": [1, 10**30]},
                     {"kind": "abilities", "origins": [1, 999]}):
            with self.subTest(body=body):
                self.assertEqual(self.post(body).status_code, 400)

    def test_doubled_origin_and_engineered_human_are_refused(self):
        a, h = self.pair()
        eh, _ = models.Origin.objects.get_or_create(origin="Engineered Human")
        for kind in ("abilities", "skill"):
            for origins, message in (
                    ([a.pk, a.pk], "Same origin twice: reroll the secondary origin."),
                    ([eh.pk, h.pk], "Engineered Human is never rolled."),
                    ([a.pk, eh.pk], "Engineered Human is never rolled.")):
                with self.subTest(kind=kind, origins=origins):
                    r = self.post({"kind": kind, "origins": origins})
                    self.assertEqual((r.status_code, r.data["origins"]), (400, [message]))

    def test_anonymous_is_401(self):
        self.assertEqual(APIClient().post(ROLLS, {"kind": "name"}).status_code, 401)

    def test_rules_tables_are_public(self):
        r = APIClient().get("/api/gamma-world/rules/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(r.data), {
            "SKILLS", "ADVANCEMENT", "POWER_PICKS", "UBER_FEATURES", "WEAPON_TABLE",
            "ARMOR_TABLE", "CONDITIONS", "SITUATIONS", "DAMAGE_TYPES"})
        self.assertEqual(r.data["UBER_FEATURES"], rules.UBER_FEATURES)

    def test_uber_migration_rewrites_saved_text(self):  # p.33
        migration = import_module("games.gamma_world.migrations.0004_paraphrase_uber")
        vectors = Path(rules.__file__).parent / "tests" / "vectors.json"
        old = next(v["out"] for v in json.loads(vectors.read_text())
                   if v["fn"] == "constants")["UBER_FEATURES"]
        saved = [*old, None, "", "fly forever"]
        pks = [models.Character.objects.create(
            user=self.owner, name="U", uber_feature=text).pk for text in saved]
        users = get_user_model().objects.count()
        migration.paraphrase(apps, SimpleNamespace(connection=connection))
        self.assertEqual(
            [models.Character.objects.get(pk=pk).uber_feature for pk in pks],
            [*rules.UBER_FEATURES, None, "", "fly forever"])
        self.assertEqual(get_user_model().objects.count(), users)


class DeckTests(ApiCase):
    """Omega Tech and Alpha Mutation deck commands (pp.66-69)."""

    def setUp(self):
        super().setUp()
        self.hero = models.Character.objects.create(user=self.owner, name="Ash", lvl=1)
        self.url = f"/api/gamma-world/characters/{self.hero.pk}/"

    def post(self, action, *values, body=None, user=None, **sheet):
        if sheet:
            models.Character.objects.filter(pk=self.hero.pk).update(**sheet)
        with rigged("kernel.commands.Dice", *values):
            return self.as_(user or self.owner).post(
                f"{self.url}{action}/", body or {}, format="json")

    def ok(self, *args, **kwargs):
        r = self.post(*args, **kwargs)
        self.assertEqual(r.status_code, 200, r.data)
        self.hero.refresh_from_db()
        return r.data

    def refused(self, message, *args, **kwargs):
        before = PlayLog.objects.count()
        r = self.post(*args, **kwargs)
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn(message, str(r.data))
        self.assertEqual(PlayLog.objects.count(), before)

    def assertLogged(self, section, text):
        entry = PlayLog.objects.first()
        self.assertEqual((entry.section, entry.text), (section, text))

    def deck(self, *names):
        return [{"uid": f"u{i}", "name": n, "in_deck": True, "drawn": False}
                for i, n in enumerate(names)]

    def starters(self, model):
        return [c for c in model.objects.order_by("pk") if c.set == "Core starter"]

    def check(self, face=10, **sheet):
        return self.ok("omega-checks", *faces(20, face), **sheet)

    SEVEN = "ABCDEFG"

    def test_check_then_one_gm_draw(self):
        self.refused("Omega check first", "omega-draws")
        data = self.check(9)
        self.assertEqual(data["result"], {"roll": 9, "ownDeckAllowed": False})
        self.assertEqual(data["dice"], [9])
        self.assertLogged("omega", "Omega check: 9.")
        self.refused("last Omega check", "omega-checks")
        self.refused("Game Master's deck (p.69)", "omega-blind-draws",
                     omega_cards=self.deck(*self.SEVEN))
        name = self.starters(models.OmegaCard)[-1].name
        card = self.ok("omega-draws", 0.999)["result"]["card"]
        self.assertEqual((card["name"], card["source"]), (name, "gm"))
        self.assertEqual(self.hero.omega_tech, [card])
        self.assertLogged("omega", f"{name}: readied.")
        self.refused("Omega check first", "omega-draws")

    def test_blind_draw(self):
        self.refused("Omega check first", "omega-blind-draws")
        self.check(10)
        self.refused("at least 7", "omega-blind-draws", omega_cards=self.deck(*"ABCDEF"))
        self.refused("at least 7", "omega-blind-draws",
                     omega_cards=[{"in_deck": True}] * 7)
        self.refused("No more than 2", "omega-blind-draws",
                     omega_cards=self.deck(*"AAABCDE"))
        self.refused("rebuild it first", "omega-blind-draws",
                     omega_cards=[{**c, "drawn": True} for c in self.deck(*self.SEVEN)])
        card = self.ok("omega-blind-draws", 0, omega_cards=self.deck(*self.SEVEN))["result"]["card"]
        self.assertEqual((card["name"], card["source"], card["owned_uid"]), ("A", "deck", "u0"))
        self.assertEqual([c["drawn"] for c in self.hero.omega_cards], [True] + [False] * 6)
        self.assertLogged("omega", "Drew A from your deck.")
        self.refused("Omega check first", "omega-blind-draws")

    def test_rebuild_keeps_readied_cards_out_and_a_waiting_check(self):
        self.check(10, omega_cards=[{**c, "drawn": True} for c in self.deck("A", "B")],
                   omega_tech=[{"name": "B", "owned_uid": "u1"}])
        self.ok("omega-rebuilds")
        self.assertEqual([c["drawn"] for c in self.hero.omega_cards], [False, True])
        self.assertLogged("omega", "Rebuilt your Omega Tech deck.")
        self.refused("last Omega check", "omega-checks")

    def test_a_client_log_entry_is_not_a_check(self):
        self.as_(self.owner).post(f"{self.url}log/", {
            "text": "Omega check: 20.", "section": "omega",
            "data": {"omega": {"allowed": True}}}, format="json")
        self.refused("Omega check first", "omega-draws")

    def test_salvage_uses_the_catalog_level(self):
        card = models.OmegaCard.objects.filter(salvage_level=4).first()
        entry = {"name": "x", "card_id": card.pk, "salvage_level": 1, "discharged": True}
        body = {"index": 0, "rested": True}
        for charged in ({}, {"discharged": False}, {"discharged": "yes"}):
            bad = {**entry, **charged}
            if not charged:
                del bad["discharged"]
            self.refused("Only a discharged item", "omega-salvages", body=body,
                         omega_tech=[bad], lvl=10)
        self.refused("short rest", "omega-salvages", body={"index": 0, "rested": False},
                     omega_tech=[entry])
        self.assertEqual(self.post("omega-salvages", body={"index": 0}).status_code, 400)
        self.refused("needs level 4", "omega-salvages", body=body, omega_tech=[entry], lvl=3)
        # an origin trait adds to your level; the book gives no cap
        trait = "your effective level is increased by 2 for the purposes of salvaging"
        self.refused("needs level 4", "omega-salvages", body=body, lvl=1, defense1=trait)
        # unreadable numbers are no bonus, not a crash
        for n in ("Infinity", "9" * 400):
            self.refused("needs level 4", "omega-salvages", body=body, lvl=2,
                         defense1=trait.replace("2", n))
        self.ok("omega-salvages", body=body, lvl=2, defense1=trait)
        self.assertTrue(self.hero.omega_tech[0]["salvaged"])
        self.assertLogged("omega", f"{card.name}: salvaged.")
        self.refused("already salvaged", "omega-salvages", body=body)
        self.refused("no readied card", "omega-salvages", body={"index": 1, "rested": True})
        for bad in ({"name": "hand"}, {"card_id": 10**30}, {"card_id": [1]}):
            self.refused("can't be salvaged", "omega-salvages", body=body,
                         omega_tech=[{**bad, "discharged": True}],
                         lvl=10**9)
        for bad in ({}, {"index": -1}, {"index": 1000}):
            self.assertEqual(self.post("omega-salvages", body=bad).status_code, 400)

    def test_an_empty_gm_deck_is_refused(self):
        self.check(9)
        models.OmegaCard.objects.all().delete()
        models.AlphaCard.objects.all().delete()
        self.refused("deck is empty", "omega-draws")
        self.refused("deck is empty", "alpha-draws", body={"index": 0})

    def test_every_gm_card_readied_is_refused(self):  # user ruling Q18
        self.check(9)
        omega = self.starters(models.OmegaCard)
        self.refused("Every GM card is in play", "omega-draws",
                     omega_tech=[{"name": c.name, "source": "gm"} for c in omega])
        held = [{"name": c.name, "source": "gm"} for c in self.starters(models.AlphaCard)]
        # level 10: three slots, the first two hold the whole GM deck
        models.AlphaCard.objects.exclude(name__in=[c["name"] for c in held[:2]]).delete()
        sheet = {"lvl": 10, "alpha_mutations": held[:2]}
        self.refused("Every GM card is in play", "alpha-draws", body={"index": 2}, **sheet)
        self.refused("Every GM card is in play", "alpha-fills", **sheet)
        self.refused("Every GM card is in play", "alpha-fluxes", body={"index": 2},
                     lvl=10, alpha_mutations=[*held[:2], {"name": "Old"}])

    def test_alpha_draw_and_fill(self):
        gm = self.starters(models.AlphaCard)
        self.refused("1 readied Alpha card slot", "alpha-draws", body={"index": 1})
        data = self.ok("alpha-draws", 0, body={"index": 0}, lvl=1)
        self.assertEqual((data["result"]["card"]["name"], data["result"]["card"]["source"]),
                         (gm[0].name, "gm"))
        self.assertLogged("alpha", f"Drew {gm[0].name}.")
        self.refused("already holds", "alpha-draws", body={"index": 0})
        self.refused("waiting for a draw", "alpha-fills")
        # level 10**9 is level 10: three slots, never more
        self.ok("alpha-fills", 0, 0, lvl=10**9, alpha_cards=self.deck(*self.SEVEN))
        self.assertEqual([c["name"] for c in self.hero.alpha_mutations], [gm[0].name, "A", "B"])
        self.assertEqual([c["drawn"] for c in self.hero.alpha_cards][:3], [True, True, False])
        self.assertLogged("alpha", f"Readied: {gm[0].name}, A, B.")
        self.refused("No more than 2", "alpha-fills", alpha_mutations=[],
                     alpha_cards=self.deck(*"AAABCDE"))
        self.assertEqual(self.post("alpha-draws", body={"index": 3}).status_code, 400)

    def test_alpha_flux_and_discard(self):
        gm = self.starters(models.AlphaCard)
        body = {"index": 0}
        self.refused("no card", "alpha-fluxes", body=body)
        self.refused("no card", "alpha-discards", body=body)
        self.ok("alpha-fluxes", 0, body=body, alpha_mutations=[{"name": "Old"}],
                alpha_cards=self.deck(*self.SEVEN))
        self.assertEqual(self.hero.alpha_mutations[0]["name"], gm[0].name)
        self.assertLogged("alpha", f"Alpha flux: discarded Old, drew {gm[0].name} "
                                   "from the GM's deck.")
        self.ok("alpha-discards", body=body)
        self.assertEqual(self.hero.alpha_mutations,
                         [{**decks.blank_alpha(), "discarded": True}])
        self.assertLogged("alpha", f"Discarded {gm[0].name}.")
        # no free redraw until the encounter ends (p.67)
        self.refused("no new draw", "alpha-draws", body=body)
        self.refused("waiting for a draw", "alpha-fills")
        self.ok("alpha-refreshes", 0)
        self.assertTrue(self.hero.alpha_mutations[0]["name"])

    def test_alpha_refresh(self):
        drawn = [{**c, "drawn": True} for c in self.deck(*self.SEVEN)]
        kept = [{"name": "Old", "keep": True}]
        # a PATCHed Keep feature does nothing below level 10 (p.33)
        self.ok("alpha-refreshes", 0, alpha_mutations=kept, alpha_cards=drawn,
                uber_feature=rules.UBER_FEATURES[2], body={"rebuild": True})
        self.assertEqual([c["name"] for c in self.hero.alpha_mutations], ["A"])
        self.assertLogged("alpha", "Alpha cards refreshed: A.")
        gm = self.starters(models.AlphaCard)
        self.ok("alpha-refreshes", 0, body={"gm_only": True})
        self.assertEqual(self.hero.alpha_mutations[0]["name"], gm[0].name)
        self.ok("alpha-refreshes", 0, 0, lvl=10, alpha_mutations=kept)
        self.assertEqual(self.hero.alpha_mutations[0]["name"], "Old")

    def cards(self, model, *names):
        return [model.objects.get(name=n) for n in names]

    def test_a_booster_is_drawn_only_when_listed(self):  # p.66
        booster = models.AlphaCard.objects.exclude(set="Core starter").order_by("pk").last()
        card = self.ok("alpha-draws", 0.999, body={"index": 0})["result"]["card"]
        self.assertNotEqual(card["card_id"], booster.pk)
        # a catalog of one core card and one booster
        core = self.starters(models.AlphaCard)[0]
        models.AlphaCard.objects.exclude(pk__in=[core.pk, booster.pk]).delete()
        for action, body in (("alpha-draws", {"index": 0}), ("alpha-fills", {}),
                             ("alpha-fluxes", {"index": 0}), ("alpha-refreshes", {})):
            with self.subTest(action=action):
                start = [{"name": "Old"}] if action == "alpha-fluxes" else []
                self.ok(action, 0.999, body=body, alpha_mutations=start,
                        gm_alpha_boosters=[booster.pk], gm_discards={})
                self.assertEqual(self.hero.alpha_mutations[0]["card_id"], booster.pk)
                self.ok(action, 0.999, body=body, alpha_mutations=start,
                        gm_alpha_boosters=[], gm_discards={})
                self.assertEqual(self.hero.alpha_mutations[0]["card_id"], core.pk)

    def test_a_discarded_alpha_card_waits_for_the_rebuild(self):  # p.67
        first, second = self.starters(models.AlphaCard)[:2]
        self.ok("alpha-draws", 0, body={"index": 0})
        self.ok("alpha-discards", body={"index": 0})
        self.assertEqual(self.hero.gm_discards["alpha"], [first.pk])
        self.ok("alpha-refreshes", 0)
        self.assertEqual(self.hero.alpha_mutations[0]["card_id"], second.pk)
        self.ok("alpha-fluxes", 0, body={"index": 0})
        self.assertNotIn(self.hero.alpha_mutations[0]["card_id"], (first.pk, second.pk))
        self.assertEqual(self.hero.gm_discards["alpha"], [first.pk, second.pk])
        self.ok("alpha-refreshes", 0, body={"rebuild": True})
        self.assertEqual(self.hero.alpha_mutations[0]["card_id"], first.pk)
        self.assertEqual(self.hero.gm_discards["alpha"], [])

    def test_flux_never_returns_the_card_with_the_rest_readied(self):  # p.67, Q18
        gm = self.starters(models.AlphaCard)[:2]
        models.AlphaCard.objects.exclude(pk__in=[c.pk for c in gm]).delete()
        held = [{"name": c.name, "card_id": c.pk, "source": "gm"} for c in gm]
        self.refused("Every GM card is in play", "alpha-fluxes", body={"index": 0},
                     lvl=4, alpha_mutations=held)
        # your own copy of a card leaves the GM's in its deck (p.15)
        self.ok("alpha-fluxes", 0, body={"index": 0},
                alpha_mutations=[held[0], {**held[1], "source": "deck"}])
        self.assertEqual(self.hero.alpha_mutations[0]["card_id"], gm[1].pk)

    def used(self, card, source="gm", **extra):
        return {"name": card.name, "card_id": card.pk, "source": source, "used": True, **extra}

    def test_charge_check(self):  # p.69, step 4
        one, two = self.starters(models.OmegaCard)[:2]
        url, body = "omega-charge-checks", {"index": 0}
        data = self.ok(url, *faces(20, 10), body=body, omega_tech=[self.used(one)])
        self.assertEqual((data["result"]["kept"], data["dice"]), (True, [10]))
        self.assertEqual(self.hero.omega_tech, [self.used(one, used=False, discharged=False)])
        self.assertEqual(self.hero.gm_discards, {})
        self.assertLogged("omega", f"{one.name}: charge check 10, it keeps its charge.")
        self.refused("Only a used card", url, body=body)
        self.ok(url, *faces(20, 9), body=body, omega_tech=[self.used(one)])
        self.assertEqual(self.hero.omega_tech, [self.used(one, used=False, discharged=True)])
        self.assertEqual(self.hero.gm_discards, {"alpha": [], "omega": [one.pk]})
        self.assertLogged("omega", f"{one.name}: charge check 9, discharged.")
        self.refused("already discharged", url, body=body)
        zap = "Standard Action Ranged 5 Attack: Dexterity + your level vs. Reflex"
        self.refused("discharged", "attacks", body={"source": "omega", "index": 0}, hp=10,
                     constitution=10, omega_tech=[{**self.hero.omega_tech[0], "text": zap}])
        # your own card is not the GM's discard
        self.ok(url, 0, body=body, omega_tech=[self.used(two, "deck")])
        self.assertEqual(self.hero.gm_discards["omega"], [one.pk])
        self.refused("needs no charge check", url, body=body,
                     omega_tech=[self.used(two, salvaged=True)])
        for bad in ([], [{"used": True}], ["junk"]):
            self.refused("no readied card", url, body=body, omega_tech=bad)
        for bad in ({}, {"index": -1}, {"index": 1000}):
            self.assertEqual(self.post(url, body=bad).status_code, 400)

    def test_charge_check_adds_the_origin_bonus(self):
        one = self.starters(models.OmegaCard)[0]
        for trait, face, kept in (
                ("You gain a +2 bonus to Omega Charge checks.", 8, True),
                ("You take a -2 penalty to Omega Charge rolls.", 11, False)):
            data = self.ok("omega-charge-checks", *faces(20, face), body={"index": 0},
                           defense_ability1=trait, omega_tech=[self.used(one)])
            self.assertEqual(data["result"]["kept"], kept)

    def test_a_discarded_omega_card_waits_for_the_rebuild(self):  # p.69
        one, two = self.starters(models.OmegaCard)[:2]
        self.check(9)
        self.ok("omega-draws", 0)
        self.assertEqual(self.hero.omega_tech[0]["card_id"], one.pk)
        self.ok("omega-charge-checks", 0, body={"index": 0},
                omega_tech=[{**self.hero.omega_tech[0], "used": True}])
        # off the sheet: only the discards keep it out now
        self.check(9, omega_tech=[])
        self.ok("omega-draws", 0)
        self.assertEqual(self.hero.omega_tech[0]["card_id"], two.pk)
        lost = self.used(one, used=False, discharged=True)
        salvaged = self.used(two, discharged=False, salvaged=True)
        self.ok("omega-rebuilds", omega_tech=[lost, salvaged])
        self.assertEqual(self.hero.omega_tech, [salvaged])
        self.assertEqual(self.hero.gm_discards["omega"], [])
        self.check(9)
        self.ok("omega-draws", 0)
        self.assertEqual(self.hero.omega_tech[1]["card_id"], one.pk)

    def test_rebuild_returns_a_discharged_deck_card(self):  # p.69, step 5
        owned = [{**c, "drawn": True} for c in self.deck("A")]
        self.ok("omega-rebuilds", omega_cards=owned,
                omega_tech=[{"name": "A", "owned_uid": "u0", "discharged": True}])
        self.assertEqual((self.hero.omega_tech, self.hero.omega_cards[0]["drawn"]), ([], False))

    def test_junk_on_the_sheet_is_no_500(self):  # every card field is PATCHable
        junk = [{"name": "x", "source": "gm", "card_id": bad, "used": True}
                for bad in ([1], {"a": 1}, 10**30, -1, "7", True, 999999)]
        # ids of cards since removed from the catalog
        stored = {"alpha": [999999], "omega": [999999]}
        for action, body in (("alpha-discards", {"index": 0}), ("alpha-fluxes", {"index": 0}),
                             ("alpha-refreshes", {}), ("omega-rebuilds", {}),
                             ("alpha-fills", {}), ("alpha-draws", {"index": 0})):
            for card in junk:
                with self.subTest(action=action, card=card["card_id"]):
                    readied = action in ("alpha-discards", "alpha-fluxes", "alpha-refreshes")
                    models.Character.objects.filter(pk=self.hero.pk).update(
                        alpha_mutations=[card] if readied else [],
                        gm_discards=stored, gm_alpha_boosters=[999999])
                    self.ok(action, *[0] * 3, body=body)
        for card in junk:
            self.ok("omega-charge-checks", 0, body={"index": 0}, omega_tech=[card],
                    gm_discards=stored)
            self.assertEqual(self.hero.gm_discards["omega"], [])

    def test_personality_is_not_saved(self):
        data = self.ok("personality-rolls", *[0] * 20)
        answers = data["result"]["personality"]
        self.assertEqual(len(answers), 2)
        self.assertEqual(self.hero.roleplay, {})
        self.assertLogged("roleplay", f"Personality: {', '.join(answers.values())}.")

    def twin(self, **sheet):
        models.Character.objects.filter(pk=self.hero.pk).update(
            origin2_second="Doppelganger", **sheet)

    def offered(self, data):
        offer = data["result"]["offer"]
        self.assertEqual(data["log"]["data"], {"alpha_offer": offer})
        self.assertEqual(data["character"]["derived"]["alpha_offer"], offer)
        return offer["slot"], [c["name"] for c in offer["cards"]]

    def keep(self, slot, pick, *values):
        return self.ok("alpha-keeps", *values, body={"slot": slot, "pick": pick})

    def names(self):
        return [c["name"] for c in self.hero.alpha_mutations]

    def test_doppelganger_draws_two_and_keeps_one(self):  # p.38
        self.twin(alpha_cards=self.deck(*self.SEVEN))
        body = {"slot": 0, "pick": 1}
        self.refused("No Alpha card offer", "alpha-keeps", body=body)
        data = self.ok("alpha-draws", 0, 0, body={"index": 0})
        self.assertEqual(self.offered(data), (0, ["A", "B"]))
        self.assertLogged("alpha", "Choose: A or B (p.38).")
        self.assertEqual(self.names(), [""])
        self.assertFalse(any(c["drawn"] for c in self.hero.alpha_cards))
        # no second offer while this one waits
        for action, sent in (("alpha-draws", {"index": 0}), ("alpha-fills", {})):
            self.refused("offered Alpha cards first", action, body=sent)
        self.refused("No Alpha card offer", "alpha-keeps", body={"slot": 1, "pick": 0})
        for bad in ({}, {"slot": 0}, {"pick": 0}, {"slot": 0, "pick": 2},
                    {"slot": -1, "pick": 0}, {"slot": 3, "pick": 0},
                    {"slot": 0, "pick": "B"}, {"slot": [0], "pick": {}}):
            self.assertEqual(self.post("alpha-keeps", body=bad).status_code, 400, bad)
        # a client can neither name a card nor forge an offer
        self.as_(self.owner).post(f"{self.url}log/", {
            "text": "x", "data": {"alpha_offer": {"slot": 0, "cards": []}}}, format="json")
        # a reload still finds it
        self.assertEqual(self.as_(self.owner).get(self.url).data["derived"]["alpha_offer"],
                         data["result"]["offer"])
        data = self.ok("alpha-keeps", body={**body, "name": "G", "card": {"name": "G"}})
        self.assertIsNone(data["character"]["derived"]["alpha_offer"])
        self.assertEqual((data["result"]["card"]["name"], data["result"]["offer"]), ("B", None))
        self.assertEqual(self.names(), ["B"])
        self.assertEqual([(c["drawn"], c.get("bottom")) for c in self.hero.alpha_cards][:2],
                         [(False, 1), (True, None)])
        self.assertLogged("alpha", "Kept B.")
        self.refused("No Alpha card offer", "alpha-keeps", body=body)
        # emptied by a PATCH, the slot doesn't bring the used offer back
        self.twin(alpha_mutations=[])
        self.refused("No Alpha card offer", "alpha-keeps", body=body)

    def test_doppelganger_refresh_replaces_an_open_offer(self):  # p.67, steps 4 and 6
        self.twin(alpha_cards=self.deck(*self.SEVEN))
        self.ok("alpha-draws", 0, 0, body={"index": 0})
        for body in ({}, {"rebuild": True}):
            self.assertEqual(self.offered(self.ok("alpha-refreshes", 0, 0, body=body))[0], 0)

    def test_doppelganger_discard_keeps_a_voided_offer_void(self):  # p.67
        self.twin(alpha_cards=self.deck(*self.SEVEN))
        self.ok("alpha-draws", 0, 0, body={"index": 0})
        self.as_(self.owner).patch(self.url, {"alpha_mutations": [{"name": "X"}]}, format="json")
        data = self.ok("alpha-discards", body={"index": 0})
        self.assertIsNone(data["character"]["derived"]["alpha_offer"])
        self.refused("No Alpha card offer", "alpha-keeps", body={"slot": 0, "pick": 0})

    def test_doppelganger_discard_leaves_another_slots_offer_open(self):  # p.38
        self.twin(lvl=4, alpha_cards=self.deck(*self.SEVEN),
                  alpha_mutations=[{"name": ""}, {"name": "X"}])
        offer = self.ok("alpha-draws", 0, 0, body={"index": 0})["result"]["offer"]
        data = self.ok("alpha-discards", body={"index": 1})
        self.assertEqual(data["character"]["derived"]["alpha_offer"], offer)

    def test_doppelganger_fill_offers_slot_by_slot(self):  # p.38, 67
        self.twin(lvl=4, alpha_cards=self.deck(*self.SEVEN))
        self.assertEqual(self.offered(self.ok("alpha-fills", 0, 0)), (0, ["A", "B"]))
        # A went to the bottom, so the next offer is from the rest
        data = self.keep(0, 1, 0, 0)
        self.assertEqual(data["result"]["offer"]["slot"], 1)
        self.assertEqual([c["name"] for c in data["result"]["offer"]["cards"]], ["C", "D"])
        self.assertLogged("alpha", "Kept B. Choose: C or D (p.38).")
        self.assertIsNone(self.keep(1, 0)["result"]["offer"])
        self.assertEqual(self.names(), ["B", "C"])

    def test_doppelganger_refresh_keeps_the_gm_deck_choice(self):  # p.38, 67
        gm = [c.name for c in self.starters(models.AlphaCard)]
        self.twin(lvl=4, alpha_cards=self.deck(*self.SEVEN),
                  alpha_mutations=[{"name": "Old"}])
        data = self.ok("alpha-refreshes", 0, 0, body={"gm_only": True})
        self.assertEqual(self.offered(data), (0, gm[:2]))
        self.assertEqual(self.names(), ["", ""])
        data = self.keep(0, 0, 0, 0)
        self.assertEqual([c["source"] for c in data["result"]["offer"]["cards"]], ["gm", "gm"])
        self.assertEqual(data["result"]["offer"]["cards"][0]["name"], gm[1])
        self.keep(1, 0)
        self.assertEqual(self.names(), gm[:2])
        self.assertFalse(any(c["drawn"] or c.get("bottom") for c in self.hero.alpha_cards))

    def test_doppelganger_flux_offers_two_gm_cards(self):  # p.38, p.67 step 5
        gm = self.starters(models.AlphaCard)
        self.twin(alpha_mutations=[{"name": gm[0].name, "card_id": gm[0].pk, "source": "gm"}])
        data = self.ok("alpha-fluxes", 0, 0, body={"index": 0})
        self.assertEqual(self.offered(data), (0, [gm[1].name, gm[2].name]))
        self.assertEqual(self.hero.gm_discards["alpha"], [gm[0].pk])
        self.assertEqual(self.hero.alpha_mutations,
                         [{**decks.blank_alpha(), "discarded": True}])
        self.refused("offered Alpha cards first", "alpha-fluxes", body={"index": 0})
        self.refused("offered Alpha cards first", "alpha-draws", body={"index": 0})
        self.keep(0, 1)
        self.assertEqual(self.names(), [gm[2].name])

    def test_doppelganger_single_candidate_and_none(self):  # book silent, Q18
        owned = [{**c, "drawn": i > 0} for i, c in enumerate(self.deck(*self.SEVEN))]
        self.twin(alpha_cards=owned)
        self.assertEqual(self.offered(self.ok("alpha-draws", 0, body={"index": 0})),
                         (0, ["A"]))
        self.refused("Only one card", "alpha-keeps", body={"slot": 0, "pick": 1})
        self.keep(0, 0)
        self.assertEqual(self.names(), ["A"])
        models.AlphaCard.objects.all().delete()
        self.twin(alpha_mutations=[], alpha_cards=[])
        self.refused("deck is empty", "alpha-draws", body={"index": 0})
        self.refused("deck is empty", "alpha-fills")
        self.assertIsNone(self.ok("alpha-refreshes")["result"]["offer"])

    def test_doppelganger_junk_is_no_500(self):
        junk = [1, "x", {"in_deck": True}, *({"name": "J", "in_deck": True, "uid": bad,
                "bottom": bad, "card_id": bad} for bad in ([1], {"a": 1}, 10**30, "7"))]
        self.twin(lvl=10**9, alpha_cards=junk * 2, alpha_mutations=junk,
                  gm_discards="x", gm_alpha_boosters="x")
        for cards in ("x", {"a": 1}, []):
            self.twin(alpha_mutations=cards)
            if self.post("alpha-fills", *[0] * 2).status_code == 200:
                self.assertIn(self.post("alpha-keeps", *[0] * 2,
                                        body={"slot": 0, "pick": 0}).status_code, (200, 400))

    def test_owner_only(self):
        for action in ("omega-checks", "omega-draws", "omega-blind-draws", "omega-rebuilds",
                       "omega-salvages", "alpha-draws", "alpha-keeps", "alpha-fills",
                       "alpha-fluxes",
                       "alpha-refreshes", "alpha-discards", "personality-rolls",
                       "omega-charge-checks"):
            with self.subTest(action=action):
                self.assertEqual(self.post(action, user=self.other).status_code, 404)
                self.assertEqual(APIClient().post(f"{self.url}{action}/").status_code, 401)
        self.assertEqual(PlayLog.objects.count(), 0)
