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
    "improvements": {}, "scroll-readings": {"scroll": 0},
    "specialty-rerolls": {}, "hp-losses": {"amount": 1}, "heals": {"amount": 1},
    "hp-sets": {"hp": 1}, "shield-breaks": {},
}


def rigged(*faces):
    """The command's dice, showing these (face, sides); one roll too many fails."""
    values = iter([(f - 1) / sides for f, sides in faces])
    return mock.patch("kernel.commands.Dice", lambda: Dice(lambda: next(values)))


class Base(ApiCase):
    """A hero and the helpers; no tests of its own."""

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

class CommandTests(Base):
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
        self.run_command("rests", {"kind": "night"}, [(6, 6), (3, 4)], "hp", "good",
                         "A night's sleep: Healed 6 HP. Presence+d4 → 3 Power uses today.")
        self.assertEqual((self.hero.hp, self.hero.powers_today), (6, 3))  # HP capped at max
        self.patch(infected=True)
        # p.34: the uses reroll every morning; infection only stops the healing (p.31)
        self.run_command("rests", {"kind": "night"}, [(2, 6), (1, 4)], "hp", "good",
                         "A night's sleep: Infected: no healing, lost 2 HP. "
                         "Presence+d4 → 1 Power use today.")
        self.assertEqual((self.hero.hp, self.hero.powers_today), (4, 1))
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

    def test_night_rest_of_the_dead_rolls_no_powers(self):
        self.patch(infected=True, hp=1)
        for faces, tail in (([(2, 6)], "lost 2 HP. Below zero HP: dead."),
                            ([(1, 6), (4, 4)], "lost 1 HP. Broken (d4 4): Dead.")):
            self.patch(hp=1)
            self.run_command("rests", {"kind": "night"}, faces, "hp", "bad",
                             f"A night's sleep: Infected: no healing, {tail}")
            self.assertEqual((self.hero.hp, self.hero.powers_today), (-1, None))

    def quiet(self, command, body):
        """A command that rolls and logs nothing."""
        before = PlayLog.objects.count()
        r = self.post(command, body)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["log"], r.data["dice"], PlayLog.objects.count()),
                         (None, [], before))
        self.hero.refresh_from_db()
        self.assertEqual(r.data["result"]["hp"], self.hero.hp)
        return self.hero.hp

    def test_lose_hp_and_heal(self):
        self.assertEqual(self.quiet("hp-losses", {"amount": 3}), 2)
        self.assertEqual(self.quiet("heals", {"amount": 999}), 6)  # capped at max HP
        self.patch(infected=True, hp=0)  # only rest is blocked by infection (p.31)
        self.assertEqual(self.quiet("heals", {"amount": 2}), 2)

    def test_lose_hp_to_zero_is_broken(self):
        r = self.run_command("hp-losses", {"amount": 5}, [(1, 4), (2, 4), (3, 4)], "hp", "bad",
                             "Broken (d4 1): Unconscious for 2 rounds, then awaken with 3 HP.")
        self.assertEqual((r["hp"], r["broken"]["r"], self.hero.hp), (0, 1, 0))
        self.run_command("hp-losses", {"amount": 1}, [], "hp", "bad", "Below zero HP: dead.")
        self.assertEqual(self.hero.hp, -1)
        self.patch(shield=True)  # so shield-breaks is refused for being dead, not shieldless
        for command in ("hp-losses", "heals", "shield-breaks"):
            self.assertEqual(self.post(command, COMMANDS[command]).status_code, 400, command)

    def test_typed_hp(self):
        self.assertEqual(self.quiet("hp-sets", {"hp": 999}), 6)  # capped at max HP
        self.run_command("hp-sets", {"hp": 0}, [(4, 4)], "hp", "bad", "Broken (d4 4): Dead.")
        self.assertEqual(self.hero.hp, -1)
        self.run_command("hp-sets", {"hp": -7}, [], "hp", "bad", "Below zero HP: dead.")
        self.assertEqual(self.quiet("hp-sets", {"hp": 3}), 3)  # a typo can be taken back
        self.patch(hp=0)
        self.assertEqual(self.quiet("hp-sets", {"hp": 0}), 0)  # staying at zero rolls nothing

    def test_hp_bounds(self):
        for command in ("hp-losses", "heals"):
            for body in ({}, {"amount": 0}, {"amount": 1000}, {"amount": "lots"}):
                self.assertRefused(command, body)
        for body in ({}, {"hp": 1000}, {"hp": -1000}, {"hp": 10 ** 30}, {"hp": None}):
            self.assertRefused("hp-sets", body)

    def test_hp_commands_on_wild_sheet_values(self):
        self.patch(hp=-10 ** 12, max_hp=-5)
        self.assertEqual(self.post("hp-losses", {"amount": 1}).status_code, 400)
        self.patch(hp=10 ** 12, max_hp=10 ** 12)
        self.assertEqual(self.quiet("hp-losses", {"amount": 1}), 998)

    def test_break_shield(self):
        self.assertRefused("shield-breaks")
        self.patch(shield=True)
        self.run_command("shield-breaks", {}, [], "violence", "good",
                         "The shield breaks, but you ignore all damage from that attack.")
        self.assertEqual((self.hero.shield, self.hero.hp), (False, 5))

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


# 6d10 all 1s (6, under max HP 6 -> gain), then d6 gain, four ability d6, debris d6
def better(debris, hp=(1,) * 6, gain=((3, 6),), abilities=(6, 6, 1, 1)):
    return [*((f, 10) for f in hp), *gain, *((f, 6) for f in abilities), (debris, 6)]


class BetterAndPowerTests(Base):
    def command(self, command, body, faces, picks=()):
        """Post with `faces` then `picks` (i, n): random() draws that are not dice."""
        values = iter([(f - 1) / sides for f, sides in faces] + [i / n for i, n in picks])
        with mock.patch("kernel.commands.Dice", lambda: Dice(lambda: next(values))):
            r = self.as_(self.owner).post(self.url(command), body, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["dice"], [f for f, _ in faces])
        self.assertIsNone(next(values, None))
        self.assertEqual(r.data["log"]["text"], PlayLog.objects.first().text)
        self.hero.refresh_from_db()
        return r.data

    def scum(self, *features):
        cls = models.CharacterClass.objects.create(
            number=2, name="Scum", rules="Getting better rolls another specialty.",
            features=[{"name": n} for n in "ABCD"])
        self.patch(mb_class=cls, features=[{"name": n} for n in features])

    def names(self):
        return [f["name"] for f in self.hero.features]

    def test_better_nothing(self):
        self.patch(silver=5)
        r = self.command("improvements", {}, better(1))
        self.assertEqual(r["log"]["text"], "Getting better: Max HP +3 (6d10 rolled 6); "
                         "Strength +2 → +3 (d6 6); Agility +1 → +2 (d6 6); "
                         "Presence +0 → -1 (d6 1); Toughness +0 → -1 (d6 1); "
                         "In the debris: nothing.")
        self.assertEqual((r["log"]["section"], r["log"]["kind"]), ("better", "good"))
        h = self.hero
        self.assertEqual((h.max_hp, h.hp, h.strength, h.agility, h.presence, h.toughness,
                          h.silver), (9, 5, 3, 2, -1, -1, 5))

    def test_better_max_hp_unchanged_and_silver(self):
        self.patch(max_hp=100, silver=10 ** 9)
        r = self.command("improvements", {}, [
            *better(4, gain=()), (1, 10), (2, 10), (3, 10)])
        self.assertIn("Max HP unchanged (6d10 rolled 6)", r["log"]["text"])
        self.assertIn("In the debris: 6 silver", r["log"]["text"])
        self.assertEqual((self.hero.max_hp, self.hero.silver), (100, 999999))

    def test_better_scrolls(self):
        models.Scroll.objects.all().delete()
        for kind in ("unclean", "sacred"):
            for i in (1, 2):
                models.Scroll.objects.create(name=f"{kind} {i}", kind=kind, roll=i, effect="Boo")
        for debris, kind, words in ((5, "unclean", "an unclean"), (6, "sacred", "a sacred")):
            self.patch(max_hp=6, strength=2, agility=1, presence=0, toughness=0)
            r = self.command("improvements", {}, better(debris), picks=[(1, 2)])
            self.assertIn(f"In the debris: {words} scroll.", r["log"]["text"])
            self.assertEqual(self.hero.scrolls[-1],
                             {"name": f"{kind} 2", "kind": kind, "effect": "Boo"})
        self.assertEqual(len(self.hero.scrolls), 2)

    def test_scum_gets_a_specialty_then_may_reroll_once(self):
        self.scum("A")
        self.assertRefused("specialty-rerolls")
        r = self.command("improvements", {}, better(1), picks=[(0, 3)])
        self.assertTrue(r["log"]["text"].endswith("nothing; New specialty: B."))
        self.assertEqual((self.names(), r["result"]["can_reroll"]), (["A", "B"], False))
        self.assertEqual(self.post("specialty-rerolls").status_code, 400)
        r = self.command("improvements", {}, better(1, gain=()))
        self.assertTrue(r["result"]["can_reroll"])
        self.assertEqual(self.post("specialty-rerolls", {"name": "Z"}).status_code, 400)
        r = self.command("specialty-rerolls", {"name": "A"}, [], picks=[(2, 3)])
        self.assertEqual((self.names(), r["log"]["text"]),
                         (["B", "D"], "Specialties now: B, D."))
        self.assertEqual(self.post("specialty-rerolls").status_code, 400)
        self.command("improvements", {}, better(1, gain=()))
        self.command("specialty-rerolls", {}, [], picks=[(3, 4), (0, 3)])
        self.assertEqual(self.names(), ["D", "A"])

    def test_dead_scum_cannot_reroll(self):
        self.scum("A", "B")
        self.patch(max_hp=100)
        r = self.command("improvements", {}, better(1, gain=()))
        self.assertTrue(r["result"]["can_reroll"])
        self.patch(hp=-1)
        before = PlayLog.objects.count()
        self.assertEqual(self.post("specialty-rerolls", {"name": "A"}).status_code, 400)
        self.assertEqual(PlayLog.objects.count(), before)
        self.assertEqual(self.names(), ["A", "B"])

    def test_night_rest_rerolls_daily_powers(self):
        for presence, die, uses, words in ((1000, 1, 7, "7 Power uses"),
                                           (-3, 4, 1, "1 Power use")):
            self.patch(presence=presence)
            r = self.command("rests", {"kind": "night"}, [(1, 6), (die, 4)])
            self.assertTrue(r["log"]["text"].endswith(f"Presence+d4 → {words} today."))
            self.assertEqual((r["result"]["powers_today"], self.hero.powers_today), (uses, uses))

    def scrolls(self, **fields):
        self.patch(armor={}, scrolls=[{"name": "Tongue", "effect": "Talk."}],
                   **{"powers_today": 2, **fields})

    def test_read_scroll(self):
        self.scrolls()
        r = self.command("scroll-readings", {"scroll": 0}, [(12, 20)])
        self.assertEqual((r["log"]["text"], r["log"]["kind"]),
                         ("Tongue: d20 12 +0 = 12 vs DR12: success → Talk.", "good"))
        self.assertEqual((self.hero.powers_today, self.hero.hp), (1, 5))

    def test_read_scroll_failure(self):
        self.scrolls(powers_today=10 ** 9)
        r = self.command("scroll-readings", {"scroll": 0}, [(2, 20), (2, 2)])
        self.assertEqual((r["log"]["text"], r["log"]["kind"]), (
            "Tongue: d20 2 +0 = 2 vs DR12: fail → it fails, you lose 2 HP and are dizzy "
            "for an hour (Powers fail in the worst way).", "bad"))
        self.assertEqual((self.hero.powers_today, self.hero.hp), (4, 3))

    def test_read_scroll_failure_to_zero_is_broken(self):
        self.scrolls(hp=1)
        r = self.command("scroll-readings", {"scroll": 0}, [(2, 20), (1, 2), (4, 4)])
        self.assertTrue(r["log"]["text"].endswith("worst way). Broken (d4 4): Dead."))
        self.assertEqual(self.hero.hp, -1)
        for command in ("improvements", "scroll-readings"):
            self.assertEqual(self.post(command, COMMANDS[command]).status_code, 400, command)

    def test_read_scroll_refusals(self):
        for fields, body in (
                ({"powers_today": 0}, {"scroll": 0}), ({"powers_today": None}, {"scroll": 0}),
                ({}, {"scroll": 1}), ({}, {"scroll": -1}), ({}, {"scroll": 10 ** 30}), ({}, {})):
            self.scrolls(**fields)
            self.assertRefused("scroll-readings", body)
        self.scrolls()
        self.patch(armor={"current_tier": 2, "tier": 2})
        self.assertRefused("scroll-readings", {"scroll": 0})
