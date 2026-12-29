"""Mörk Borg commands, with replayed dice."""
from unittest import mock

from rest_framework.test import APIClient

from games.mork_borg import models
from kernel.domain.dice import Dice
from kernel.models import PlayLog
from kernel.tests.base import ApiCase

COMMANDS = {
    "tests": {"ability": "strength"}, "attacks": {"weapon": 0}, "defences": {},
    "initiatives": {}, "hits": {"damage": 1}, "rests": {"kind": "breath"},
    "omen-uses": {"use": "Lower one test's DR by 4"}, "omen-regains": {},
}


def rigged(*faces):
    """The command's dice, showing these (face, sides); one roll too many fails."""
    values = iter([(f - 1) / sides for f, sides in faces])
    return mock.patch("kernel.commands.Dice", lambda: Dice(lambda: next(values)))


class CommandTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.hero = models.Character.objects.create(
            user=self.owner, name="Grim", strength=2, agility=1, hp=5, max_hp=6, omens=2,
            armor={"name": "Mail", "tier": 2, "current_tier": 2},
            weapons=[{"name": "Sword", "damage": "d6"},
                     {"name": "Bow", "damage": "d6", "ranged": True}])

    def url(self, command):
        return f"/api/mork-borg/characters/{self.hero.pk}/{command}/"

    def patch(self, **fields):
        models.Character.objects.filter(pk=self.hero.pk).update(**fields)

    def post(self, command, body=None, faces=(), user=None):
        client = APIClient() if user is False else self.as_(user or self.owner)
        with rigged(*faces):
            return client.post(self.url(command), body or {}, format="json")

    def run_command(self, command, body, faces, section, kind, text):
        """Response, saved row and the one new log entry agree."""
        before = PlayLog.objects.count()
        r = self.post(command, body, faces)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(PlayLog.objects.count(), before + 1)
        entry = PlayLog.objects.first()
        self.assertEqual(r.data["log"]["id"], entry.id)
        self.assertEqual((entry.section, entry.kind, entry.text), (section, kind, text))
        self.assertEqual((entry.user, entry.game, entry.character_id),
                         (self.owner, "mork-borg", self.hero.pk))
        self.assertEqual(r.data["dice"], [f for f, _ in faces])
        self.hero.refresh_from_db()
        for field in ("hp", "omens", "armor"):
            self.assertEqual(r.data["character"][field], getattr(self.hero, field))
        return r.data["result"]

    def assertRefused(self, command, body=None, status=400):
        self.assertEqual(self.post(command, body).status_code, status)
        self.assertEqual(PlayLog.objects.count(), 0)

    def test_test(self):
        r = self.run_command("tests", {"ability": "strength"}, [(10, 20)], "abilities", "good",
                             "Strength test, d20 10 +2 = 12 vs DR12: success")
        self.assertEqual(r["total"], 12)
        self.run_command("tests", {"ability": "agility", "dr": 8}, [(1, 20)], "abilities", "bad",
                         "Agility test, d20 1 +1 = 2 vs DR10 (+2 medium armor): fail FUMBLE!")

    def test_abilities_are_clamped(self):
        self.patch(strength=1000)
        r = self.post("tests", {"ability": "strength"}, [(2, 20)])
        self.assertEqual(r.data["result"]["total"], 8)

    def test_attack(self):
        r = self.run_command(
            "attacks", {"weapon": 0}, [(20, 20), (3, 6)], "violence", "good",
            "Sword: d20 20 +2 = 22 vs DR12: success CRIT! → 6 damage "
            "(doubled; their armor drops a tier)")
        self.assertEqual(r["damage"], 6)
        self.run_command("attacks", {"weapon": 1}, [(1, 20)], "violence", "bad",
                         "Bow: d20 1 +0 = 1 vs DR12: fail FUMBLE! → the weapon breaks or is lost")

    def test_attack_refuses_bad_weapons(self):
        for body in ({}, {"weapon": -1}, {"weapon": 10 ** 30}, {"weapon": 2}):
            self.assertRefused("attacks", body)
        for damage in ("999999999d6", "d999999", "1+" * 2000 + "d6", 7, ["d6"]):
            self.patch(weapons=[{"name": "Doom", "damage": damage}])
            self.assertRefused("attacks", {"weapon": 0})
        self.patch(weapons=["nonsense"], equipment={"a": 1}, armor=[1])
        self.assertEqual(self.post("attacks", {"weapon": 0}, [(1, 20)]).status_code, 200)

    def test_damage_never_below_zero(self):
        self.patch(weapons=[{"name": "Twig", "damage": "d4-99"}])
        for face, tail in ((15, "success → 0 damage"),
                           (20, "success CRIT! → 0 damage (doubled; their armor drops a tier)")):
            r = self.run_command("attacks", {"weapon": 0}, [(face, 20), (4, 4)], "violence",
                                 "good", f"Twig: d20 {face} +2 = {face + 2} vs DR12: {tail}")
            self.assertEqual(r["damage"], 0)

    def test_defence_fumble_drops_armor(self):
        self.run_command("defences", {}, [(1, 20)], "violence", "bad",
                         "Defence: d20 1 +1 = 2 vs DR14 (+2 medium armor): fail FUMBLE! "
                         "→ you take double damage and your armor drops a tier")
        self.assertEqual(self.hero.armor, {"name": "Mail", "tier": 2, "current_tier": 1})
        self.run_command("defences", {}, [(2, 20)], "violence", "bad",
                         "Defence: d20 2 +1 = 3 vs DR14 (+2 medium armor): fail "
                         "→ you're hit; enter the damage and press Take a hit")
        self.assertEqual(self.hero.armor["current_tier"], 1)

    def test_initiative(self):
        self.run_command("initiatives", {}, [(3, 6), (4, 6)], "violence", "",
                         "Initiative: d6 3 → enemies go first. Your own: Agility+d6 = 5.")

    def test_hit(self):
        self.patch(shield=True)
        r = self.run_command("hits", {"damage": 6}, [(2, 4)], "hp", "bad",
                             "Hit for 6: armor soaks 2, shield 1 → 3 damage.")
        self.assertEqual((r["hp"], self.hero.hp), (2, 2))

    def test_hit_to_zero_is_broken(self):
        r = self.run_command(
            "hits", {"damage": 6}, [(1, 4), (3, 4), (1, 2)], "hp", "bad",
            "Hit for 6: armor soaks 1 → 5 damage. Broken (d4 3): Hemorrhage: death in 1 hours "
            "unless treated. All tests DR16 the first hour, DR18 the last.")
        self.assertEqual((r["hp"], self.hero.hp), (0, 0))

    def test_a_4_on_broken_kills_and_the_dead_stay_dead(self):
        self.run_command("hits", {"damage": 6}, [(1, 4), (4, 4)], "hp", "bad",
                         "Hit for 6: armor soaks 1 → 5 damage. Broken (d4 4): Dead.")
        self.assertEqual(self.hero.hp, -1)
        for command in ("hits", "rests"):
            self.assertEqual(self.post(command, COMMANDS[command]).status_code, 400)
        self.assertEqual(PlayLog.objects.count(), 1)

    def test_below_zero_is_dead(self):
        self.patch(armor={})
        self.run_command("hits", {"damage": 9}, [], "hp", "bad",
                         "Hit for 9: armor soaks 0 → 9 damage. Below zero HP: dead.")
        self.assertEqual(self.hero.hp, -4)

    def test_hit_bounds(self):
        for body in ({}, {"damage": -1}, {"damage": 1000}, {"damage": 10 ** 30}):
            self.assertRefused("hits", body)

    def test_rest(self):
        self.run_command("rests", {"kind": "night"}, [(6, 6)], "hp", "good",
                         "A night's sleep: Healed 6 HP.")
        self.assertEqual(self.hero.hp, 6)  # capped at max
        self.patch(infected=True)
        self.run_command("rests", {"kind": "night"}, [(2, 6)], "hp", "good",
                         "A night's sleep: Infected: no healing, lost 2 HP.")
        self.assertEqual(self.hero.hp, 4)
        self.assertEqual(self.post("rests", {"kind": "week"}).status_code, 400)

    def test_infected_breath_heals_nothing(self):
        self.patch(infected=True)
        r = self.run_command("rests", {"kind": "breath"}, [], "hp", "bad",
                             "Caught your breath: Infected: resting gives no benefit.")
        self.assertEqual((r["hp"], self.hero.hp), (5, 5))

    def test_hp_and_max_hp_are_clamped(self):
        self.patch(hp=10 ** 9, max_hp=10 ** 9)
        self.run_command("rests", {"kind": "breath"}, [(1, 4)], "hp", "good",
                         "Caught your breath: Healed 1 HP.")
        self.assertEqual(self.hero.hp, 999)

    def test_spend_omen(self):
        self.patch(omens=999999)  # classless: d2, so at most 2
        self.run_command("omen-uses", COMMANDS["omen-uses"], [], "omens", "good",
                         "Omen spent: Lower one test's DR by 4.")
        self.assertEqual(self.hero.omens, 1)
        self.patch(omens=0)
        self.assertEqual(self.post("omen-uses", COMMANDS["omen-uses"]).status_code, 400)
        self.assertEqual(self.post("omen-uses", {"use": "Fly"}).status_code, 400)
        self.assertEqual(PlayLog.objects.count(), 1)

    def test_regain_omens_only_when_depleted(self):
        self.assertRefused("omen-regains")
        self.patch(omens=-5)
        self.run_command("omen-regains", {}, [(2, 2)], "omens", "good",
                         "Rested six hours: regained 2 Omens.")
        self.assertEqual(self.hero.omens, 2)

    def test_list_is_not_n_plus_1(self):
        cls = models.CharacterClass.objects.create(number=1, name="Deserter")
        for name in ("Ash", "Bran", "Cole"):
            models.Character.objects.create(user=self.owner, name=name, mb_class=cls)
        client = self.as_(self.owner)
        with self.assertNumQueries(2):  # token, then the list
            r = client.get("/api/mork-borg/characters/")
        self.assertEqual(r.status_code, 200)

    def test_derived(self):
        self.patch(equipment=[{}] * 12)
        d = self.as_(self.owner).get(self.url("")[:-1]).data["derived"]
        self.assertEqual(d["load"], {"items": 14, "limit": 10, "heavy": True, "impossible": False})
        self.assertEqual(d["dr_modifiers"]["agility"],
                         [{"dr": 2, "why": "medium armor"}, {"dr": 2, "why": "heavy load"}])
        self.assertIn("medium", d["can_use_powers"])

    def test_owner_scoping(self):
        for command, body in COMMANDS.items():
            self.assertEqual(self.post(command, body, user=self.other).status_code, 404, command)
        for command, body in COMMANDS.items():
            self.assertEqual(self.post(command, body, user=False).status_code, 401, command)
        self.assertEqual(PlayLog.objects.count(), 0)
