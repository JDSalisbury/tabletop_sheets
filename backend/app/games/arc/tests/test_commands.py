"""ARC check and upgrade commands, with replayed dice."""
from unittest import mock

from rest_framework.test import APIClient

from games.arc import models, services, views
from kernel import commands
from kernel.domain.dice import Dice
from kernel.models import PlayLog
from kernel.tests.base import ApiCase

TIE = "Tie: succeed with Consequence, or fail with Opportunity"


def rigged(*faces):
    """The command's dice, showing these faces; one roll too many fails."""
    values = iter([(f - 1) / 6 for f in faces])
    return mock.patch("kernel.commands.Dice", lambda: Dice(lambda: next(values)))


class HeroCase(ApiCase):
    """A saved hero, rigged dice and the log assertion; no tests of its own."""

    def setUp(self):
        super().setUp()
        self.hero = models.Character.objects.create(
            user=self.owner, name="Ash", blood=10, guts=2, blood_mod=4, guts_mod=2,
            approaches={"creative": 2, "careful": 1, "concerted": 0},
            healthy_approaches={"creative": 2, "careful": 1, "concerted": 0},
            skills={"academic": 2, "weaponry": 1},
            bonds=[{"name": "Bo", "minor": 9}],
            inventory=[{"name": "Sword", "bonuses": [
                {"track": "blood", "kind": "damage", "bonus": 2}]}])
        self.url = f"/api/arc/characters/{self.hero.pk}/"

    def post(self, command, body, faces=(), user=None):
        with rigged(*faces):
            return self.as_(user or self.owner).post(
                f"{self.url}{command}/", body, format="json")

    def assertLogged(self, data, section, kind, text):
        """The response's entry is the one saved, with today's page text."""
        entry = PlayLog.objects.first()
        self.assertEqual(data["log"]["id"], entry.id)
        self.assertEqual((entry.section, entry.kind, entry.text), (section, kind, text))
        self.assertEqual((entry.user, entry.game, entry.character_id),
                         (self.owner, "arc", self.hero.pk))


class CommandTests(HeroCase):
    def check(self, faces, **body):
        r = self.post("checks", {"skill": "academic", "approach": "creative", **body}, faces)
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def test_check(self):
        data = self.check([3])
        self.assertEqual(data["result"], {
            "roll": 3, "second": None, "target": 4, "result": "success", "hit": None})
        self.assertEqual(data["dice"], [3])
        self.assertEqual(data["character"]["id"], self.hero.pk)
        self.assertEqual(data["log"]["data"], {"check": data["result"]})
        self.assertLogged(data, "check", "success",
                          "creative academic: rolled 3 vs TN 4. Success.")
        self.assertEqual(PlayLog.objects.count(), 1)

    def test_a_ranked_one_rolls_again(self):
        data = self.check([1, 1], difficulty=-1, assist=2)
        self.assertEqual(data["dice"], [1, 1])
        self.assertLogged(data, "check", "flawless", "creative academic: rolled 1, then 1 "
                          "vs TN 5. Flawless: success with Opportunity.")

    def test_an_unranked_one_does_not(self):
        data = self.check([1], skill="guile")
        self.assertEqual(data["dice"], [1])

    def test_attack_uses_defense_and_the_damage_item(self):
        data = self.check([2], skill="weaponry", attack=True, defense=1)
        self.assertLogged(data, "check", "tie", f"creative weaponry: rolled 2 vs TN 2. {TIE}. "
                          "If you take the success: hit for 4 blood damage.")
        data = self.check([1, 2], attack=True)
        self.assertEqual(data["result"]["hit"], "for 4 damage.")  # no track, no bonus
        self.assertTrue(data["log"]["text"].endswith(" Hit for 4 damage."))

    def test_an_upgraded_hit_below_tn_1_does_no_damage(self):
        self.check([6], skill="weaponry", approach="concerted", attack=True,
                   difficulty=-3, defense=20)
        r = self.post("upgrades", {"track": "blood"})
        self.assertEqual(r.data["result"]["result"], "tie")
        self.assertTrue(r.data["log"]["text"].endswith(" hit for 0 blood damage."),
                        r.data["log"]["text"])

    def test_a_concentration_tie_is_the_players_choice(self):
        r = self.post("checks", {"concentration": 1}, [6])
        self.assertIsNone(r.data["result"]["held"])
        self.assertLogged(r.data, "powers", "tie", "Concentration (attack #1): rolled 6 "
                          f"vs TN 6. {TIE}. If you fail, no instance is used.")

    def test_concentration(self):
        for attack_number, face, kind, end in ((1, 5, "success", "TN 6. Held."),
                                               (3, 5, "fail", "TN 4. Lost; no instance used.")):
            r = self.post("checks", {"concentration": attack_number}, [face])
            self.assertEqual(r.data["result"]["held"], kind == "success")
            self.assertLogged(r.data, "powers", kind,
                              f"Concentration (attack #{attack_number}): rolled {face} vs {end}")

    def test_upgrade_spends_once_and_keeps_the_hit(self):
        self.check([6], skill="weaponry", attack=True)
        # a concentration roll is not a check; the check stays the last one
        self.post("checks", {"concentration": 1}, [1])
        r = self.post("upgrades", {"track": "blood"})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["result"]["result"], r.data["dice"]), ("tie", []))
        self.assertEqual(r.data["character"]["blood"], 7)
        self.hero.refresh_from_db()
        self.assertEqual(self.hero.blood, 7)
        self.assertLogged(r.data, "check", "tie", f"Spent 3 blood: now {TIE}. "
                          "If you take the success: hit for 5 blood damage.")
        self.assertRefused({"track": "blood"})  # a fail goes to a tie, no further

    def assertRefused(self, body):
        entries, blood = PlayLog.objects.count(), self.blood()
        self.assertEqual(self.post("upgrades", body).status_code, 400)
        self.assertEqual((PlayLog.objects.count(), self.blood()), (entries, blood))

    def blood(self):
        self.hero.refresh_from_db()
        return (self.hero.blood, self.hero.guts)

    def test_upgrade_refusals(self):
        self.assertRefused({"track": "blood"})  # no check yet
        # a plain entry a client writes is not a check, whatever it claims
        self.as_(self.owner).post(self.url + "log/", {
            "section": "check", "kind": "fail", "text": "x",
            "data": {"check": {"result": "fail"}}}, format="json")
        self.assertRefused({"track": "blood"})
        self.check([6])
        self.assertRefused({"track": "guts"})  # only 2
        self.assertRefused({"track": "xp"})
        self.check([1, 2])  # a success is now the last check
        self.assertRefused({"track": "blood"})

    def test_bad_input_rolls_and_logs_nothing(self):
        ok = {"skill": "academic", "approach": "creative"}
        for body in ({}, {"skill": "academic"}, {**ok, "skill": "999999999d6"},
                     {**ok, "approach": "bold"}, {**ok, "difficulty": 999999999},
                     {**ok, "assist": 999999999}, {**ok, "assist": -1},
                     {**ok, "defense": "999999999d6"}, {"concentration": 999999999},
                     {"concentration": 0}, [ok]):
            with self.subTest(body=body):
                self.assertEqual(self.post("checks", body).status_code, 400)
        self.assertFalse(PlayLog.objects.exists())

    def test_a_failure_leaves_no_save_and_no_log(self):
        self.check([6])
        with mock.patch("kernel.commands.PlayLog.objects.create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.post("upgrades", {"track": "blood"})
        self.assertEqual(self.blood(), (10, 2))
        self.assertEqual(PlayLog.objects.count(), 1)

    def test_owner_only(self):
        for command, body in (("checks", {"concentration": 1}), ("upgrades", {"track": "blood"})):
            with self.subTest(command):
                self.assertEqual(self.post(command, body, user=self.other).status_code, 404)
                self.assertEqual(self.post(command, {}, user=self.other).status_code, 404)
                r = APIClient().post(f"{self.url}{command}/", body, format="json")
                self.assertEqual(r.status_code, 401)
        self.assertFalse(PlayLog.objects.exists())

    def test_a_patched_sheet_cannot_inflate_a_check(self):
        models.Character.objects.filter(pk=self.hero.pk).update(  # saved before RF-141's limits
            skills={"weaponry": 999}, approaches={"creative": 999},
            inventory=[{"bonuses": [{"track": "blood", "kind": "damage", "bonus": 999}]}])
        data = self.check([2], skill="weaponry", attack=True)
        self.assertEqual((data["result"]["target"], data["result"]["hit"]),
                         (6, "for 9 blood damage."))

    def test_assist_is_at_most_three(self):
        body = {"skill": "academic", "approach": "creative"}
        self.assertEqual(self.post("checks", {**body, "assist": 4}).status_code, 400)
        self.assertEqual(self.check([3], assist=3)["result"]["target"], 7)

    def test_run_locks_only_the_views_own_rows(self):
        view = views.CharacterViewSet()
        view.request = mock.Mock(user=self.other)
        with self.assertRaises(models.Character.DoesNotExist):
            commands.run(view, self.hero, mock.Mock())

    def test_a_bad_server_patch_is_not_the_clients_fault(self):
        bad = ({}, {"blood": "abc"}, {"text": "x"})
        with mock.patch("games.arc.services.upgrade", return_value=bad):
            with self.assertRaisesMessage(RuntimeError, "bad command patch"):
                self.post("upgrades", {"track": "blood"})
        self.assertEqual(self.blood(), (10, 2))
        self.assertFalse(PlayLog.objects.exists())

    def test_derived(self):
        d = self.as_(self.owner).get(self.url).data["derived"]
        self.assertFalse(d["fallen"])
        self.assertEqual(d["major_levels"], [2])
        self.assertEqual(d["costs"]["approach"], {"creative": 9, "careful": 6, "concerted": 3})
        self.assertEqual((d["costs"]["skill"]["academic"], d["costs"]["skill"]["guile"]), (6, 2))
        self.assertEqual(d["costs"]["mod"], {"blood": 5, "guts": 3})

    def test_derived_can_upgrade_follows_the_last_check(self):
        def read():
            return self.as_(self.owner).get(self.url).data["derived"]["can_upgrade"]

        self.assertFalse(read())  # no check yet
        data = self.check([6])
        self.assertTrue(data["character"]["derived"]["can_upgrade"])
        self.assertTrue(read())
        r = self.post("upgrades", {"track": "blood"})
        self.assertFalse(r.data["character"]["derived"]["can_upgrade"])
        self.assertFalse(self.check([1, 2])["character"]["derived"]["can_upgrade"])

    def test_a_malformed_sheet_still_reads_and_rolls(self):
        models.Character.objects.filter(pk=self.hero.pk).update(
            approaches=[1], healthy_approaches="x", skills={"academic": "2"},
            bonds=["x", {"minor": None}], inventory=[1, {"bonuses": [{"bonus": "a"}, 2]}])
        self.assertEqual(self.as_(self.owner).get("/api/arc/characters/").status_code, 200)
        self.check([3], skill="weaponry", attack=True)


class HarmAndAdvancementTests(HeroCase):
    """RF-102: one test per command, plus the refusals."""
    def run_command(self, command, body=None, faces=()):
        r = self.post(command, body or {}, faces)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(PlayLog.objects.count(), 1)
        self.hero.refresh_from_db()
        for field, value in r.data["character"].items():
            if field not in ("derived", "user"):
                self.assertEqual(getattr(self.hero, field), value, field)
        return r.data

    def assertRefused(self, command, body=None, **sheet):
        if sheet:
            models.Character.objects.filter(pk=self.hero.pk).update(**sheet)
        before = models.Character.objects.filter(pk=self.hero.pk).values().get()
        entries = PlayLog.objects.count()
        r = self.post(command, body or {})  # no faces: nothing may be rolled
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(models.Character.objects.filter(pk=self.hero.pk).values().get(), before)
        self.assertEqual(PlayLog.objects.count(), entries)

    def patch(self, **sheet):
        models.Character.objects.filter(pk=self.hero.pk).update(**sheet)

    def test_damage(self):
        data = self.run_command("damages", {"track": "blood", "amount": 4})
        self.assertEqual(data["result"], {"track": "blood", "value": 6, "toApproaches": 0})
        self.assertEqual(self.hero.blood, 6)
        self.assertLogged(data, "health", "harm", "Took 4 blood damage (now 6).")

    def test_damage_at_zero_goes_to_the_approaches(self):
        self.patch(guts=0)
        data = self.run_command("damages", {"track": "guts", "amount": 3})
        self.assertEqual(data["result"]["toApproaches"], 3)
        self.assertEqual(self.hero.guts, 0)
        self.assertLogged(data, "health", "harm", "3 guts damage goes to your Approaches.")

    def test_fall_rolls_a_new_consequence_and_revives(self):
        self.patch(approaches={"creative": 0, "careful": 0, "concerted": 0}, consequences=[2])
        data = self.run_command("falls", faces=(2, 6))  # a repeat rerolls
        self.assertEqual(data["dice"], [2, 6])
        self.assertEqual(self.hero.consequences, [2, 6])
        self.assertEqual(self.hero.approaches, {"creative": 2, "careful": 1, "concerted": 0})
        self.assertFalse(self.hero.dead)
        self.assertLogged(data, "health", "harm", "Revived. Rolled 6: Can speak to the dead.")

    def test_the_sixth_consequence_kills(self):
        self.patch(approaches={}, consequences=[1, 2, 3, 4, 5])
        data = self.run_command("falls", faces=(6,))
        self.assertTrue(self.hero.dead)
        self.assertLogged(data, "health", "fail", "The sixth consequence: your hero dies.")
        self.assertRefused("falls", approaches={})

    def test_fall_refusals(self):
        self.assertRefused("falls")  # still standing
        self.assertRefused("falls", approaches={}, consequences=[1, 2, 3, 4, 5, 6])

    def test_short_rest(self):
        self.patch(blood=1, guts=1, blood_max=10, guts_max=5)
        data = self.run_command("short-rests", faces=(3, 6))
        self.assertEqual((self.hero.blood, self.hero.guts), (4, 5))
        self.assertLogged(data, "health", "success", "Short rest: +3 Blood, +6 Guts.")

    def test_long_rest_roll(self):
        self.patch(guts_mod=-50)  # patched sheets are clamped
        data = self.run_command("long-rest-rolls", faces=(3, 4, 1, 2))
        self.assertEqual((self.hero.blood, self.hero.blood_max, self.hero.guts, self.hero.guts_max),
                         (11, 11, 3, 3))
        self.assertLogged(data, "health", "success", "Long rest: today's Blood 11, Guts 3.")

    def test_long_rest_heal(self):
        self.patch(blood=1, guts=1, blood_max=10, guts_max=3)
        data = self.run_command("long-rest-heals", {"blood": 4, "guts": 3})
        self.assertEqual((self.hero.blood, self.hero.guts), (5, 3))
        self.assertLogged(data, "health", "success", "Long rest: +4 Blood, +3 Guts.")
        for body in ({"blood": 4, "guts": 4}, {"blood": 8, "guts": -1}, {"blood": 7}):
            self.assertRefused("long-rest-heals", body)

    def test_bond_gain(self):
        data = self.run_command("bond-gains", {"bond": 0, "gain": 2})
        self.assertEqual(self.hero.bonds, [{"name": "Bo", "minor": 12, "gained": 3}])
        self.assertLogged(data, "bonds", "success", "Bond with Bo: +3 minor (now 12).")
        self.assertRefused("bond-gains", {"bond": 0, "gain": 2})  # full
        self.assertRefused("bond-gains", {"bond": 0, "gain": 0})  # 1st box only
        self.assertRefused("bond-gains", {"bond": 1, "gain": 2})

    def test_bond_gain_keeps_rows_that_are_not_bonds(self):
        bonds = [{"name": "Bo", "minor": 0}, "junk", {"name": "Cy", "minor": 0}]
        self.patch(bonds=bonds)
        self.assertRefused("bond-gains", {"bond": 1, "gain": 2})
        self.run_command("bond-gains", {"bond": 2, "gain": 2})
        self.assertEqual(self.hero.bonds, [bonds[0], "junk", {"name": "Cy", "minor": 4, "gained": 4}])

    def test_power_commands_keep_rows_that_are_not_powers(self):
        row, body = self.held()
        self.patch(powers=["junk", *models.Character.objects.get(pk=self.hero.pk).powers])
        self.run_command("powers", {"name": row.name})
        PlayLog.objects.all().delete()
        self.run_command("power-rests", body, faces=(5,))
        self.assertEqual(self.hero.powers[0], "junk")
        self.assertEqual((len(self.hero.powers), self.hero.powers[1]["have"]), (2, 1))

    def test_fall_loses_every_instance(self):
        self.patch(approaches={}, powers=[
            {"name": "A", "kind": "spell", "have": 2, "max": 3}, "junk",
            {"name": "B", "kind": "technique", "have": 1, "max": 1}])
        data = self.run_command("falls", faces=(6,))
        self.assertEqual(data["result"]["instances_lost"], 3)
        self.assertEqual(self.hero.powers, [
            {"name": "A", "kind": "spell", "have": 0, "max": 3}, "junk",
            {"name": "B", "kind": "technique", "have": 0, "max": 1}])
        self.assertLogged(data, "health", "harm", "Revived. Rolled 6: Can speak to the dead. "
                                                  "All Spell and Technique instances are lost.")

    def test_spend_xp(self):
        for body, cost, field, value, text in (
                ({"kind": "approach", "name": "careful"}, 6, "healthy_approaches",
                 {"creative": 2, "careful": 2, "concerted": 0}, "careful now +2"),
                ({"kind": "skill", "name": "academic"}, 6, "skills",
                 {"academic": 3, "weaponry": 1}, "academic now +3"),
                ({"kind": "mod", "name": "blood"}, 5, "blood_mod", 5, "blood modifier now +5")):
            with self.subTest(body["kind"]):
                PlayLog.objects.all().delete()
                self.patch(xp_unspent=cost)
                data = self.run_command("advancements", body)
                self.assertEqual((self.hero.xp_unspent, getattr(self.hero, field)), (0, value))
                self.assertLogged(data, "", "success", f"Spent {cost} XP: {text}.")
        self.assertEqual(self.hero.approaches["careful"], 2)

    def test_spend_xp_refusals(self):
        self.patch(xp_unspent=1)
        self.assertRefused("advancements", {"kind": "mod", "name": "blood"})  # short
        self.patch(xp_unspent=999)
        self.assertRefused("advancements", {"kind": "skill", "name": "academic"},
                           skills={"academic": 3})
        self.assertRefused("advancements", {"kind": "approach", "name": "creative"},
                           healthy_approaches={"creative": 500})
        self.assertRefused("advancements", {"kind": "mod", "name": "guts"}, guts_mod=999)
        for body in ({"kind": "skill", "name": "blood"}, {"kind": "xp", "name": "guts"}, {}):
            self.assertRefused("advancements", body)

    def test_a_negative_patched_score_costs_no_less_than_zero(self):
        self.patch(xp_unspent=1, blood_mod=-900)
        self.run_command("advancements", {"kind": "mod", "name": "blood"})
        self.assertEqual((self.hero.blood_mod, self.hero.xp_unspent), (1, 0))

    def test_add_power(self):
        name = models.Power.objects.filter(kind="spell").first().name
        data = self.run_command("powers", {"name": name})
        self.assertEqual(self.hero.powers,
                         [{"name": name, "kind": "spell", "have": 1, "max": 1}])
        self.assertLogged(data, "powers", "success", f"{name}: learned.")
        PlayLog.objects.all().delete()
        data = self.run_command("powers", {"name": name})
        self.assertEqual(self.hero.powers[0]["max"], 2)
        self.assertLogged(data, "powers", "success", f"{name}: gained an instance (now 2).")
        self.assertRefused("powers", {"name": "Wish"})
        self.assertRefused("powers", {"name": name},
                           powers=[{"name": name, "have": 1, "max": 30}])

    def held(self, **power):
        row = models.Power.objects.filter(kind="spell").exclude(enhanced="").filter(
            guts__gt=0).first()
        self.patch(guts=20, skills={"arcana": 1},
                   powers=[{"name": row.name, "kind": "spell", "have": 1, "max": 1, **power}])
        return row, {"name": row.name, "approach": "creative"}

    def test_power_rest(self):
        row, body = self.held()
        with mock.patch("games.arc.services.time.time_ns", return_value=1_000_000 * 1_000_000):
            data = self.run_command("power-rests", body, faces=(5,))
        self.assertEqual(self.hero.powers[0]["rest_until"], 1_000_000 + 15 * 60 * 1000)
        # a failed check still spends the Guts and the instance (p.86)
        self.assertEqual((self.hero.powers[0]["have"], self.hero.guts), (0, 20 - row.guts))
        self.assertLogged(data, "powers", "fail",
                          f"{row.name} enhanced: spent {row.guts} Guts, rolled 5 vs TN 3. "
                          "It fizzles; the instance is used. Not again for 15 real-time minutes.")

    def test_power_rest_refusals(self):
        row, body = self.held()
        self.assertRefused("power-rests", body, guts=row.guts - 1)
        row, body = self.held(have=0)
        self.assertRefused("power-rests", body)
        row, body = self.held(rest_until=10 ** 15)
        self.assertRefused("power-rests", body)
        self.assertRefused("power-rests", body, powers=[])
        self.assertRefused("power-rests", {**body, "name": "Wish"})

    def test_bad_input(self):
        for command, body in (
                ("damages", {"track": "blood", "amount": 0}),
                ("damages", {"track": "blood", "amount": -5}),
                ("damages", {"track": "blood", "amount": 10 ** 30}),
                ("damages", {"track": "xp", "amount": 1}),
                ("bond-gains", {"bond": -1, "gain": 0}),
                ("bond-gains", {"bond": 0, "gain": 3}),
                ("powers", {"name": "x" * 61}),
                ("power-rests", {"name": "x", "approach": "bold"})):
            with self.subTest(command=command, body=body):
                self.assertRefused(command, body)

    def test_owner_only(self):
        for command in ("damages", "falls", "short-rests", "long-rest-rolls", "long-rest-heals",
                        "bond-gains", "advancements", "powers", "power-rests"):
            with self.subTest(command):
                self.assertEqual(self.post(command, {}, user=self.other).status_code, 404)
                r = APIClient().post(f"{self.url}{command}/", {}, format="json")
                self.assertEqual(r.status_code, 401)
        self.assertFalse(PlayLog.objects.exists())


class SheetCommandTests(HeroCase):
    """RF-145: heal, perform, ritual, sacrifice, death and XP."""
    run_command = HarmAndAdvancementTests.run_command
    assertRefused = HarmAndAdvancementTests.assertRefused
    patch = HarmAndAdvancementTests.patch

    def test_heal_stops_at_the_maximum(self):
        self.patch(blood=3, blood_max=12, guts=6, guts_max=7)
        data = self.run_command("heals", {"amount": 5})
        self.assertEqual((self.hero.blood, self.hero.guts), (8, 7))
        self.assertLogged(data, "health", "success", "Healed 5 Blood and 5 Guts.")

    def powers(self, name, **held):
        self.patch(powers=["junk", {"name": name, "kind": "spell", "have": 1, "max": 3, **held}])

    def test_power_perform(self):
        name = models.Power.objects.exclude(effect="").first().name
        self.powers(name)
        data = self.run_command("power-performs", {"name": name})
        self.assertEqual((self.hero.powers[0], self.hero.powers[1]["have"]), ("junk", 0))
        self.assertLogged(data, "powers", "success", f"{name}: performed.")
        self.assertRefused("power-performs", {"name": name})  # none left
        self.assertRefused("power-performs", {"name": "Nope"})
        self.powers(name, rest_until=10 ** 15)
        self.assertRefused("power-performs", {"name": name})
        enhanced_only = models.Power.objects.filter(effect="").first().name
        self.powers(enhanced_only)
        self.assertRefused("power-performs", {"name": enhanced_only})

    def test_power_ritual(self):
        self.powers("Homebrew", have=0)
        data = self.run_command("power-rituals", {"name": "Homebrew"})
        self.assertEqual(self.hero.powers[1]["have"], 3)
        self.assertLogged(data, "powers", "success", "Homebrew: ritual done, all 3 restored.")
        self.assertRefused("power-rituals", {"name": "Nope"})

    def test_bond_sacrifice(self):
        self.patch(bonds=[{"name": "Bo", "minor": 1}, "junk"])
        data = self.run_command("bond-sacrifices", {"bond": 0})
        self.assertEqual(self.hero.bonds, [{"name": "Bo", "minor": 0}, "junk"])
        self.assertLogged(data, "bonds", "", "Sacrificed a bond level with Bo: reroll.")
        for bond in (0, 1, 2):
            self.assertRefused("bond-sacrifices", {"bond": bond})

    DIED = ("Your hero dies. Each ally gains XP equal to 3x their minor bond "
            "levels with you (p.81).")

    def test_death(self):
        self.assertRefused("deaths")  # still standing
        self.patch(approaches={})
        data = self.run_command("deaths")
        self.assertTrue(self.hero.dead)
        self.assertEqual(self.hero.bonds, [{"name": "Bo", "minor": 9}])
        self.assertLogged(data, "health", "fail", self.DIED)  # no clock built
        self.assertRefused("deaths")

    def test_death_takes_a_moment_without_omen_dice(self):
        omens = [{"text": "Crows", "resolved": False}]
        self.patch(approaches={}, doom={"moments": 6, "used": 2, "omens": omens})
        data = self.run_command("deaths")  # no faces: nothing may be rolled
        self.assertEqual(self.hero.doom["used"], 3)
        self.assertEqual(self.hero.doom["omens"], omens)
        self.assertLogged(data, "health", "fail", f"{self.DIED} The Doomsday Clock "
                          "consumes a moment. 3 moments left.")

    def test_death_stops_at_the_last_moment(self):
        self.patch(approaches={}, doom={"moments": 3, "used": 2})
        data = self.run_command("deaths")
        self.assertEqual(self.hero.doom["used"], 3)
        self.assertTrue(data["log"]["text"].endswith("Every moment is gone: the Doom arrives."))
        for doom in ({"moments": 3, "used": 3}, {}):  # spent, or never built
            with self.subTest(doom=doom):
                PlayLog.objects.all().delete()
                self.patch(dead=False, doom=doom)
                data = self.run_command("deaths")
                self.assertEqual(self.hero.doom, doom)
                self.assertFalse(data["result"]["moment"])
                self.assertEqual(data["log"]["text"], self.DIED)

    def test_xp_award(self):
        self.patch(xp_total=10, xp_unspent=4)
        data = self.run_command("xp-awards", {"amount": 12})
        self.assertEqual((self.hero.xp_total, self.hero.xp_unspent), (22, 16))
        self.assertLogged(data, "xp", "success", "Gained 12 XP (total 22, 16 unspent).")
        self.assertRefused("xp-awards", {"amount": 1}, xp_total=2 ** 63 - 1)

    def test_best_bonuses(self):
        def bonus(track, kind, n):
            return {"track": track, "kind": kind, "bonus": n}
        self.patch(inventory=[
            {"name": "Sword", "bonuses": [bonus("blood", "damage", 2)]},
            {"name": "Axe", "bonuses": [bonus("blood", "damage", 1), bonus("guts", "defense", 3)]},
            "junk", {"name": "Fake", "bonuses": [bonus("blood", "defense", 50), "junk"]}])
        data = self.as_(self.owner).get(self.url).data
        self.assertEqual(data["derived"]["best_bonuses"], {
            "blood": {"damage": 2, "defense": 3}, "guts": {"damage": 0, "defense": 3}})

    def test_bad_input_and_owners(self):
        for command in ("heals", "xp-awards"):
            for amount in (0, 100, -1, "x", None):
                with self.subTest(command=command, amount=amount):
                    self.assertRefused(command, {"amount": amount})
        for command, body in (("power-performs", {}), ("power-rituals", {"name": "x" * 61}),
                              ("bond-sacrifices", {"bond": 100})):
            with self.subTest(command):
                self.assertRefused(command, body)
        for command in ("heals", "power-performs", "power-rituals", "bond-sacrifices",
                        "deaths", "xp-awards"):
            with self.subTest(command):
                self.assertEqual(self.post(command, {}, user=self.other).status_code, 404)
                r = APIClient().post(f"{self.url}{command}/", {}, format="json")
                self.assertEqual(r.status_code, 401)
        self.assertFalse(PlayLog.objects.exists())


class UndoTests(HeroCase):
    """RF-146: taking back a mistaken XP award or bond gain."""

    def ok(self, command, body=None):
        r = self.post(command, body or {})
        self.assertEqual(r.status_code, 200, r.data)
        self.hero.refresh_from_db()
        return r.data

    def refused(self, command, body=None):
        before = models.Character.objects.values().get(pk=self.hero.pk)
        r = self.post(command, body or {})
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(models.Character.objects.values().get(pk=self.hero.pk), before)

    def xp(self):
        return self.hero.xp_total, self.hero.xp_unspent

    def test_awards_are_undone_newest_first_once_each(self):
        models.Character.objects.filter(pk=self.hero.pk).update(xp_total=10, xp_unspent=4)
        self.refused("xp-award-undos")
        self.ok("xp-awards", {"amount": 3})
        self.assertEqual(self.ok("xp-awards", {"amount": 12})["character"]["derived"]["xp_undo"], 12)
        data = self.ok("xp-award-undos")
        self.assertEqual((self.xp(), data["character"]["derived"]["xp_undo"]), ((13, 7), 3))
        self.assertEqual(data["log"]["text"], "Undid an award of 12 XP (total 13, 7 unspent).")
        self.assertEqual(self.ok("xp-award-undos")["character"]["derived"]["xp_undo"], 0)
        self.assertEqual(self.xp(), (10, 4))
        self.refused("xp-award-undos")

    def test_spent_xp_cannot_be_undone(self):
        self.ok("xp-awards", {"amount": 3})
        models.Character.objects.filter(pk=self.hero.pk).update(xp_unspent=2)
        self.refused("xp-award-undos")
        r = self.as_(self.owner).get(f"/api/arc/characters/{self.hero.pk}/")
        self.assertEqual(r.data["derived"]["xp_undo"], 0)  # no Undo to offer

    def test_a_deleted_or_edited_log_entry_does_not_crash(self):
        log = PlayLog.objects.filter(game="arc", character_id=self.hero.pk)
        self.ok("xp-awards", {"amount": 3})
        for data in ([1], "x", {"xp_award": "9"}, {"xp_award": -5}, {"xp_award": [1]},
                     {"xp_undo": [{}]}, {}):
            with self.subTest(data=data):
                log.update(data=data)
                self.refused("xp-award-undos")
        log.delete()
        self.refused("xp-award-undos")

    def test_only_gained_levels_are_undone(self):
        self.hero.bonds = [{"name": "Bo", "minor": 1}, {"name": "Cy", "minor": 0}]
        self.hero.save()
        body = {"bond": 0}
        self.refused("bond-gain-undos", body)  # its level was never gained
        self.ok("bond-gains", {"bond": 0, "gain": 1})  # +2
        self.refused("bond-gain-undos", {"bond": 1})
        data = self.ok("bond-gain-undos", body)
        self.assertEqual(data["character"]["derived"]["bond_undos"], [True, False])
        self.assertEqual(data["log"]["text"], "Undid a bond level with Bo (now 2).")
        self.ok("bond-sacrifices", body)  # spends the other gained level
        self.assertEqual(self.hero.bonds[0], {"name": "Bo", "minor": 1, "gained": 0})
        self.refused("bond-gain-undos", body)
        r = self.as_(self.owner).get(f"/api/arc/characters/{self.hero.pk}/")
        self.assertEqual(r.data["derived"]["bond_undos"], [False, False])
        self.refused("bond-gain-undos", {"bond": 9})
        for bad in ({}, {"bond": -1}, {"bond": 100}, {"bond": "x"}):
            self.refused("bond-gain-undos", bad)

    def test_gained_follows_a_rename_and_cannot_be_written(self):
        self.hero.bonds = [{"name": "Bo", "minor": 0}]
        self.hero.save()
        self.ok("bond-gains", {"bond": 0, "gain": 0})
        url = f"/api/arc/characters/{self.hero.pk}/"
        for bonds, status in (([{"name": "Bo", "minor": 1, "gained": 5}], 400),
                              ([{"name": "Bo", "minor": 1}], 400),
                              ([{"name": "", "minor": 0, "gained": 2}], 400),
                              ([{"name": "Bea", "minor": 1, "gained": 1}], 200)):
            with self.subTest(bonds=bonds):
                r = self.as_(self.owner).patch(url, {"bonds": bonds}, format="json")
                self.assertEqual(r.status_code, status, r.data)
        self.ok("bond-gain-undos", {"bond": 0})
        self.refused("bond-gain-undos", {"bond": 0})  # level 0

    def test_another_users_hero_is_404(self):
        for command in ("xp-award-undos", "bond-gain-undos"):
            r = self.post(command, {"bond": 0}, user=self.other)
            self.assertEqual(r.status_code, 404, command)


class ClockTests(HeroCase):
    """RF-103: the Doomsday Clock and Omens (p.30-33)."""

    def doom(self, **fields):
        self.hero.doom = fields
        self.hero.save()

    def run_command(self, command, body=None, faces=()):
        r = self.post(command, body or {}, faces)
        self.assertEqual(r.status_code, 200, r.data)
        self.hero.refresh_from_db()
        self.assertEqual(r.data["character"]["doom"], self.hero.doom)
        return r.data

    def assertRefused(self, command, body=None):
        before, logs = models.Character.objects.get(pk=self.hero.pk).doom, PlayLog.objects.count()
        r = self.post(command, body or {})  # no faces: nothing may be rolled
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(models.Character.objects.get(pk=self.hero.pk).doom, before)
        self.assertEqual(PlayLog.objects.count(), logs)

    def test_setup(self):
        data = self.run_command("clock-setups", {"sessions": 2, "hours": 5, "softer": True})
        self.assertEqual(data["result"], {"moments": 15, "every": "hour"})
        self.assertEqual(self.hero.doom, {
            "moments": 15, "used": 0, "every": "hour", "softer": True,
            "omens": [{"text": "", "resolved": False}] * 3})
        self.assertLogged(data, "doom", "",
                          "New Doomsday Clock: 15 moments, one every hour.")
        self.assertRefused("clock-setups", {"sessions": 1, "hours": 4})  # one running

    def test_setup_keeps_omens_and_softer(self):
        self.doom(softer=True, omens=[{"text": "Cult", "resolved": True}])
        self.run_command("clock-setups", {"sessions": 1, "hours": 2.5})
        self.assertEqual((self.hero.doom["moments"], self.hero.doom["softer"]), (8, True))
        self.assertEqual(self.hero.doom["omens"], [{"text": "Cult", "resolved": True}])

    def test_advance_logs_the_pages_line(self):
        self.doom(moments=9, used=2, every="30 minutes")  # no omens key: 3 blank ones
        data = self.run_command("clock-advances", faces=[2, 5, 5])
        self.assertEqual(data["result"],
                         {"used": 5, "dice": [2, 5, 5], "extra": 2, "doomed": False})
        self.assertEqual(data["dice"], [2, 5, 5])
        self.assertLogged(data, "doom", "harm", "The clock advances. Omen dice: 2 5 5. "
                          "2 more consumed. 4 moments left.")

    def test_softer_doom_and_resolved_omens(self):
        self.doom(moments=4, used=2, softer=True,
                  omens=[{"resolved": True}, {}, {}])
        data = self.run_command("clock-advances", faces=[6, 6])
        self.assertLogged(data, "doom", "fail", "The clock advances. Omen dice: 6 6. "
                          "1 more consumed. Every moment is gone: the Doom arrives.")
        self.assertRefused("clock-advances")

    def test_advance_without_omens(self):
        self.doom(moments=9, omens=[])
        data = self.run_command("clock-advances")
        self.assertLogged(data, "doom", "", "The clock advances. 8 moments left.")

    def test_a_patched_clock_is_clamped(self):
        for moments in (0, -3, "9", None):
            with self.subTest(moments=moments):
                self.doom(moments=moments)
                self.assertRefused("clock-advances")
        self.doom(moments=999, used=-50, omens=[{}] * 500 + ["junk"])
        data = self.run_command("clock-advances", faces=[1] * services.MAX_OMENS)
        self.assertEqual((self.hero.doom["moments"], self.hero.doom["used"]), (150, 1))
        self.assertEqual(len(data["dice"]), services.MAX_OMENS)
        self.assertRefused("omens")

    def test_resolved_omens_do_not_crowd_out_open_ones(self):
        self.doom(moments=9, omens=[{"resolved": True}] * services.MAX_OMENS + [{}])
        data = self.run_command("clock-advances", faces=[1])
        self.assertEqual(len(data["dice"]), 1)

    def test_resolve_an_omen_the_page_added_past_the_cap(self):
        self.doom(omens=[{}] * (services.MAX_OMENS + 2))
        self.run_command("omen-resolves", {"omen": services.MAX_OMENS + 1})
        self.assertTrue(self.hero.doom["omens"][-1]["resolved"])
        self.assertRefused("omen-resolves", {"omen": services.MAX_OMENS + 2})

    def test_add_and_resolve_omens(self):
        data = self.run_command("omens", {"text": "A red moon"})
        self.assertEqual(data["result"], {"omen": 3})  # after the 3 blank ones
        self.assertLogged(data, "", "", "Omen added: A red moon")
        data = self.run_command("omen-resolves", {"omen": 3})
        self.assertEqual(self.hero.doom["omens"][3], {"text": "A red moon", "resolved": True})
        self.assertLogged(data, "", "success", "Omen resolved: A red moon")
        self.assertRefused("omen-resolves", {"omen": 3})
        self.assertRefused("omen-resolves", {"omen": 4})

    def test_bad_input(self):
        for command, body in (
                ("clock-setups", {}),
                ("clock-setups", {"sessions": 0, "hours": 4}),
                ("clock-setups", {"sessions": 101, "hours": 4}),
                ("clock-setups", {"sessions": 1, "hours": 25}),
                ("clock-setups", {"sessions": 1, "hours": "nan"}),
                ("clock-setups", {"sessions": 1, "hours": "inf"}),
                ("omens", {"text": "x" * 201}),
                ("omen-resolves", {"omen": -1}),
                ("omen-resolves", {"omen": 1000})):
            with self.subTest(command=command, body=body):
                self.assertRefused(command, body)

    def test_owner_only(self):
        for command in ("clock-setups", "clock-advances", "omens", "omen-resolves"):
            with self.subTest(command):
                self.assertEqual(self.post(command, {}, user=self.other).status_code, 404)
                r = APIClient().post(f"{self.url}{command}/", {}, format="json")
                self.assertEqual(r.status_code, 401)
        self.assertFalse(PlayLog.objects.exists())
