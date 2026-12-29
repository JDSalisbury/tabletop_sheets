"""ARC check and upgrade commands, with replayed dice."""
from unittest import mock

from rest_framework.test import APIClient

from games.arc import models, views
from kernel import commands
from kernel.domain.dice import Dice
from kernel.models import PlayLog
from kernel.tests.base import ApiCase

TIE = "Tie: succeed with Consequence, or fail with Opportunity"


def rigged(*faces):
    """The command's dice, showing these faces; one roll too many fails."""
    values = iter([(f - 1) / 6 for f in faces])
    return mock.patch("kernel.commands.Dice", lambda: Dice(lambda: next(values)))


class CommandTests(ApiCase):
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

    def check(self, faces, **body):
        r = self.post("checks", {"skill": "academic", "approach": "creative", **body}, faces)
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def assertLogged(self, data, section, kind, text):
        """The response's entry is the one saved, with today's page text."""
        entry = PlayLog.objects.first()
        self.assertEqual(data["log"]["id"], entry.id)
        self.assertEqual((entry.section, entry.kind, entry.text), (section, kind, text))
        self.assertEqual((entry.user, entry.game, entry.character_id),
                         (self.owner, "arc", self.hero.pk))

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
        r = self.as_(self.owner).patch(self.url, {
            "skills": {"weaponry": 999}, "approaches": {"creative": 999},
            "inventory": [{"bonuses": [{"track": "blood", "kind": "damage", "bonus": 999}]}],
        }, format="json")
        self.assertEqual(r.status_code, 200, r.data)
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

    def test_a_malformed_sheet_still_reads_and_rolls(self):
        models.Character.objects.filter(pk=self.hero.pk).update(
            approaches=[1], healthy_approaches="x", skills={"academic": "2"},
            bonds=["x", {"minor": None}], inventory=[1, {"bonuses": [{"bonus": "a"}, 2]}])
        self.assertEqual(self.as_(self.owner).get("/api/arc/characters/").status_code, 200)
        self.check([3], skill="weaponry", attack=True)
