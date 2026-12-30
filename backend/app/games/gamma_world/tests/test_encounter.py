"""Gamma World encounter commands, with replayed dice. Log lines are the old
encounter dialog's."""
from games.gamma_world import models
from games.gamma_world.tests.test_commands import faces, rigged
from kernel.models import PlayLog
from kernel.tests.base import ApiCase

DICE = "kernel.commands.Dice"
ENDPOINTS = ("attacks", "damage-rolls", "damage-taken", "heals", "ongoing-damage",
             "action-payments", "turn-end-saves", "death-saves")
BODIES = {
    "attacks": {"source": "basic"},
    "damage-rolls": {"source": "basic"},
    "damage-taken": {"amount": 3},
    "heals": {"amount": 3},
    "ongoing-damage": {},
    "action-payments": {"action": "minor", "spent": {}},
    "turn-end-saves": {"effects": ["stunned"]},
    "death-saves": {},
}
FLARE = ("Flare - Encounter Fire Standard Action Close burst 2 "
         "Attack: WIS vs. REF Hit: 2d8 + WIS-MOD fire damage. Miss: Half damage.")


class EncounterCase(ApiCase):
    def setUp(self):
        super().setUp()
        # level 1, Con 14: 26 HP, bloodied 13. Str 16 (+3), Wis 14 (+2)
        self.hero = models.Character.objects.create(
            user=self.owner, name="Ash", lvl=1, constitution=14, strength=16,
            dexterity=10, intelligence=10, wisdom=14, charisma=10, hp=20,
            novice_1=FLARE)
        models.Weapon.objects.create(
            gammaCharacterSheet=self.hero, name="Club", dice="1d8", accuracy=2,
            ability_modifier="Str", equipped=True, category="heavy-melee-1h")

    def post(self, path, body=None, user=None, rolls=(), sheet=None):
        if sheet:
            models.Character.objects.filter(pk=self.hero.pk).update(**sheet)
        url = f"/api/gamma-world/characters/{self.hero.pk}/{path}/"
        with rigged(DICE, *rolls):
            return self.as_(user or self.owner).post(url, body or {}, format="json")

    def ok(self, *args, **kwargs):
        r = self.post(*args, **kwargs)
        self.assertEqual(r.status_code, 200, r.data)
        self.hero.refresh_from_db()
        return r.data

    def refused(self, *args, **kwargs):
        r = self.post(*args, **kwargs)
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(PlayLog.objects.count(), 0)
        return r.data

    def texts(self, data):
        return [line["text"] for line in data["result"]["lines"]]


class AttackTests(EncounterCase):
    def test_basic_attack_logs_the_dialogs_line(self):
        data = self.ok("attacks", {"source": "basic", "advantage": True}, rolls=faces(20, 11))
        self.assertEqual(self.texts(data),
                         ["Basic attack: Club: 19 vs AC with combat advantage"])
        self.assertEqual(data["dice"], [11])
        entry = PlayLog.objects.get()
        self.assertEqual((entry.section, entry.kind, entry.text),
                         ("actions", "roll", self.texts(data)[0]))

    def test_a_blank_weapon_bonus_is_zero(self):
        models.Weapon.objects.all().update(bonus=None)
        data = self.ok("damage-rolls", {"source": "basic"}, rolls=faces(8, 6))
        self.assertEqual(self.texts(data), ["Basic attack: Club damage: 10 on a hit"])

    def test_burst_rolls_each_target_with_crit_and_flux(self):
        data = self.ok("attacks", {"source": "power", "targets": 2, "conditions": ["prone"]},
                       rolls=faces(20, 20, 1))
        self.assertEqual(self.texts(data)[0], "Flare: 20 (crit!), 1 vs REF")
        self.assertIn("Alpha flux", self.texts(data)[1])
        self.assertEqual(PlayLog.objects.get().kind, "flux")

    def test_melee_and_ranged_powers_take_the_targets_their_text_allows(self):
        judgment = ("Judgment - Encounter Psi Standard Action Ranged 10 TARGET: One, two, "
                    "or three creatures. ATTACK: CHA + LVL VS Ref. HIT: 2d6 damage.")
        food = ("Worm Food - Encounter Bio Standard Action Melee 1 TARGET: Each creature "
                "in burst. ATTACK: CON + LVL VS Fort. HIT: 3d6 damage.")
        body = {"source": "power", "targets": 3}
        data = self.ok("attacks", body, rolls=faces(20, 5, 6, 7), sheet={"novice_1": judgment})
        self.assertEqual(len(data["result"]["attacks"]), 3)
        PlayLog.objects.all().delete()
        self.refused("attacks", {**body, "targets": 4})
        data = self.ok("attacks", {**body, "targets": 4}, rolls=faces(20, 5, 6, 7, 8),
                       sheet={"novice_1": food})
        self.assertEqual(len(data["result"]["attacks"]), 4)

    def test_an_opportunity_attack_is_melee(self):
        models.Weapon.objects.all().delete()
        for name, category in (("Rifle", "light-ranged-2h-gun"), ("Pipe", "heavy-melee-1h")):
            models.Weapon.objects.create(
                gammaCharacterSheet=self.hero, name=name, dice="1d8", accuracy=2,
                ability_modifier="Str", equipped=True, category=category)
        body = {"source": "opportunity"}
        data = self.ok("damage-rolls", body, rolls=faces(8, 6))
        self.assertEqual(data["result"]["name"], "Opportunity attack")
        data = self.ok("attacks", body, rolls=faces(20, 11))
        self.assertEqual(data["result"]["attacks"][0]["total"], 17)  # Str 3 + 1 + 2 + 11
        PlayLog.objects.all().delete()

    def test_an_opportunity_attack_needs_an_equipped_melee_weapon(self):
        club = models.Weapon.objects.filter(name="Club")
        cases = (
            ("unequipped", {"equipped": False}),
            ("ranged only", {"equipped": True, "category": "light-ranged-2h-gun"}),
            ("hand-made with a range", {"category": "", "range": "10 squares"}),
            ("no weapon", None),
        )
        for case, change in cases:
            if change is None:
                club.delete()
            else:
                club.update(**change)
            for path in ("attacks", "damage-rolls"):
                with self.subTest(case=case, path=path):
                    data = self.refused(path, {"source": "opportunity"})
                    self.assertEqual(data["detail"],
                                     "An opportunity attack needs a melee weapon (p.17).")

    def test_a_card_is_marked_used_and_works_once(self):
        cards = {"omega_tech": [{"name": "Laser", "text": FLARE}]}
        data = self.ok("attacks", {"source": "omega"}, rolls=faces(20, 5), sheet=cards)
        self.assertTrue(data["character"]["omega_tech"][0]["used"])
        PlayLog.objects.all().delete()
        self.refused("attacks", {"source": "omega"})

    def test_refusals(self):
        for body, sheet in (
            ({"source": "basic", "targets": 2}, None),
            ({"source": "basic", "conditions": ["stunned"]}, None),
            ({"source": "basic", "index": 5}, None),
            ({"source": "alpha"}, None),
            ({"source": "basic"}, {"hp": 0}),  # dying is unconscious
        ):
            with self.subTest(body=body, sheet=sheet):
                self.refused("attacks", body, sheet=sheet)

    def test_damage_with_crit_extras_weakened_and_miss(self):
        sheet = {"lvl": 2, "critical1": "Burn: 1d6 extra fire damage",
                 "critical_choice_lvl_2": "Burn: 1d6 extra fire damage"}
        rolls = faces(8, 5, 4) + faces(6, 3)
        data = self.ok("damage-rolls", {"source": "power", "crit": True}, rolls=rolls,
                       sheet=sheet)
        # 9 + 2; max 16 + 2 + 3; half of 11
        self.assertEqual(self.texts(data), [
            "Flare damage: 11 on a hit, 21 on the critical, 5 on a miss"])
        PlayLog.objects.all().delete()
        data = self.ok("damage-rolls", {"source": "basic", "conditions": ["weakened"]},
                       rolls=faces(8, 6))
        self.assertEqual(self.texts(data), ["Basic attack: Club damage: 5 on a hit"])


class HitPointTests(EncounterCase):
    def test_temporary_hit_points_go_first_and_traits_adjust(self):
        data = self.ok("damage-taken", {"amount": 12, "type": "fire"},
                       sheet={"temp": "4", "defense1": "You have resist 5 fire."})
        self.assertEqual(self.texts(data),
                         ["Took 7 fire damage (12, resist 5): 17 HP left."])
        self.assertEqual((self.hero.hp, self.hero.temp), (17, ""))

    def test_death_and_the_dead(self):
        data = self.ok("damage-taken", {"amount": 40})
        self.assertEqual(self.texts(data)[-1], "Your character dies.")
        PlayLog.objects.all().delete()
        for path, body in BODIES.items():
            with self.subTest(path=path):
                self.assertEqual(self.refused(path, body)["detail"], "This hero is dead.")

    def test_a_failed_save_dazes(self):
        trait = ("Whenever you take fire damage, make a saving throw. "
                 "If you fail, you become dazed.")
        data = self.ok("damage-taken", {"amount": 2, "type": "fire"}, rolls=faces(20, 4),
                       sheet={"defense1": trait})
        self.assertEqual(data["result"]["add_condition"], "dazed")
        self.assertEqual(self.texts(data)[1],
                         "Saving throw vs being dazed by fire: 4, it continues.")

    def test_heal_temp_and_second_wind(self):
        data = self.ok("heals", {"amount": 50}, sheet={"hp": -5})
        self.assertEqual(self.texts(data), ["Healed 50: 26 HP."])
        data = self.ok("heals", {"amount": 6, "temporary": True}, sheet={"temp": "9"})
        self.assertEqual(self.texts(data), ["Temporary hit points: 15."])
        data = self.ok("heals", {"second_wind": True}, sheet={"hp": 2})
        self.assertEqual(self.texts(data),
                         ["Healed 13 (second wind, +2 to all defenses): 15 HP."])
        self.assertEqual(self.hero.hp, 15)

    def test_temporary_hit_points_stack_up_to_the_cap(self):
        body = {"amount": 6, "temporary": True}
        self.ok("heals", body, sheet={"temp": ""})
        self.ok("heals", body)
        self.assertEqual(self.hero.temp, "12")
        data = self.ok("heals", body, sheet={"temp": "995"})
        self.assertEqual(self.texts(data), ["Temporary hit points: 999."])
        self.assertEqual(self.hero.temp, "999")

    def test_an_ally_triggers_second_wind_on_a_dying_hero(self):
        body = {"second_wind": True, "by_ally": True}
        self.refused("heals", body)  # you can still act
        self.refused("heals", {"amount": 3, "by_ally": True})
        self.refused("heals", {"second_wind": True}, sheet={"hp": -2})
        self.refused("heals", {**body, "second_wind_used": True})
        data = self.ok("heals", body)
        self.assertEqual(self.texts(data),
                         ["Healed 13 (second wind, +2 to all defenses): 13 HP."])

    def test_heal_refusals(self):
        self.refused("heals", {"second_wind": True, "second_wind_used": True})
        self.refused("heals", {})
        self.refused("heals", {"amount": 1001})
        self.refused("heals", {"amount": 1}, sheet={"constitution": 0})

    def test_ongoing_takes_the_highest_of_each_type_then_regenerates(self):
        data = self.ok("ongoing-damage", {"ongoing": [
            {"type": "poison", "amount": 5}, {"type": "poison", "amount": 3},
        ]}, sheet={"defense1": "You have regeneration 2."})
        self.assertEqual(self.texts(data), [
            "Your turn: standard, move and minor actions ready.",
            "Took 5 poison ongoing damage: 15 HP left.",
            "Healed 2 (start of turn): 17 HP."])
        self.assertEqual(self.hero.hp, 17)


class SaveTests(EncounterCase):
    def test_each_effect_gets_a_d20_and_the_trait_bonuses(self):
        trait = ("You gain a +5 bonus to saving throws to end stunned or dazed. "
                 "You gain a +2 bonus to stealth, perception, and saving throws "
                 "when you are outdoors.")
        data = self.ok("turn-end-saves",
                       {"effects": ["stunned", "ongoing 5 fire", "slowed"],
                        "situations": ["outdoors"]},
                       rolls=faces(20, 3, 7, 1), sheet={"defense1": trait})
        self.assertEqual([e["ends"] for e in data["result"]["effects"]],
                         [True, False, False])
        self.assertEqual(self.texts(data)[:3], [
            "Saving throw vs stunned: 10 (d20 3 +7), it ends.",
            "Saving throw vs ongoing 5 fire: 9 (d20 7 +2), it continues.",
            "Saving throw vs slowed: 3 (d20 1 +2), it continues."])
        self.assertIn("Alpha flux", self.texts(data)[3])
        self.assertEqual(data["dice"], [3, 7, 1])
        entry = PlayLog.objects.get()
        self.assertEqual((entry.section, entry.kind, entry.text),
                         ("turn", "flux", " ".join(self.texts(data))))

    def test_trait_bonus_ignores_case_and_spaces(self):
        trait = "You gain a +5 bonus to saving throws to end stunned or dazed."
        data = self.ok("turn-end-saves", {"effects": [" Stunned"]},
                       rolls=faces(20, 5), sheet={"defense1": trait})
        self.assertEqual(self.texts(data)[0],
                         "Saving throw vs Stunned: 10 (d20 5 +5), it ends.")

    def test_effect_bounds(self):
        for effects in ([], ["a"] * 21, ["a" * 101], [""], "stunned", [{}], None):
            with self.subTest(effects=effects):
                self.refused("turn-end-saves", {"effects": effects})
        self.refused("turn-end-saves", {"effects": ["a"], "situations": ["nope"]})

    def test_a_failed_death_save_counts_and_the_third_kills(self):
        dying = {"hp": 0}
        data = self.ok("death-saves", rolls=faces(20, 9), sheet=dying)
        self.assertEqual(self.texts(data), ["Death saving throw: 9. Failed (1/3)."])
        self.assertEqual((self.hero.death_fails, PlayLog.objects.get().kind), (1, "crit"))
        data = self.ok("death-saves", rolls=faces(20, 10))
        self.assertEqual(self.texts(data), ["Death saving throw: 10. No change."])
        self.assertEqual((self.hero.death_fails, self.hero.hp), (1, 0))
        data = self.ok("death-saves", rolls=faces(20, 1), sheet={"death_fails": 2})
        self.assertEqual(self.texts(data)[0],
                         "Death saving throw: 1. Third failure: your character dies.")
        self.assertIn("Alpha flux", self.texts(data)[1])
        self.assertEqual((self.hero.death_fails, data["result"]["state"]), (3, "dead"))
        self.assertEqual(self.post("death-saves").status_code, 400)

    def test_a_passed_death_save_heals_level_with_the_trait(self):
        trait = "When you pass a death save, you regain hit points equal to your level."
        data = self.ok("death-saves", rolls=faces(20, 15),
                       sheet={"hp": -4, "lvl": 3, "defense1": trait})
        self.assertEqual(self.texts(data), [
            "Death saving throw: 15. No change.",
            "Healed 3 (passed death save): 3 HP."])
        self.assertEqual(self.hero.hp, 3)

    def test_only_the_dying_and_the_living(self):
        self.refused("death-saves")  # 20 HP
        for sheet in ({"hp": -13}, {"hp": 0, "death_fails": 3}):
            with self.subTest(sheet=sheet):
                self.refused("death-saves", sheet=sheet)
                self.refused("turn-end-saves", {"effects": ["dazed"]}, sheet=sheet)


class ActionTests(EncounterCase):
    def test_trading_down_and_dazed(self):
        data = self.ok("action-payments", {
            "action": "move", "spent": {"move": True}, "name": "Walk 6 squares"})
        self.assertEqual(data["result"]["slot"], "standard")
        self.assertEqual(self.texts(data), [
            "Used your standard action as a move action.", "Walk 6 squares."])
        data = self.ok("action-payments", {
            "action": "minor", "spent": {}, "conditions": ["dazed"]})
        self.assertTrue(all(data["result"]["spent"].values()))

    def test_one_opportunity_action_a_turn_and_silent_payments(self):
        body = {"action": "opportunity", "spent": {}, "my_turn": False}
        data = self.ok("action-payments", body)
        self.assertTrue(data["result"]["opportunity_used"])
        self.assertEqual((data["result"]["lines"], data["log"]), ([], None))
        self.assertFalse(PlayLog.objects.exists())
        self.refused("action-payments", {**body, "opportunity_used": True})

    def test_refusals(self):
        for body in (
            {"action": "minor", "spent": {"minor": True, "move": True, "standard": True}},
            {"action": "immediate", "spent": {}},
            {"action": "immediate", "spent": {}, "my_turn": False, "immediate_used": True},
            {"action": "move", "spent": {}, "conditions": ["stunned"]},
            {"action": "fly", "spent": {}},
        ):
            with self.subTest(body=body):
                self.refused("action-payments", body)


class GuardTests(EncounterCase):
    def test_only_the_owner(self):
        for path, body in BODIES.items():
            with self.subTest(path=path):
                self.assertEqual(self.post(path, body, user=self.other).status_code, 404)
                r = self.client.post(
                    f"/api/gamma-world/characters/{self.hero.pk}/{path}/", body,
                    format="json")
                self.assertEqual(r.status_code, 401)

    def test_salvage_with_a_5000_digit_trait_is_no_500(self):
        card = models.OmegaCard.objects.create(name="Gizmo", salvage_level=4)
        trait = ("your effective level is increased by " + "9" * 5000
                 + " for the purposes of salvaging")
        r = self.post("omega-salvages", {"index": 0, "rested": True}, sheet={
            "defense1": trait,
            "omega_tech": [{"name": "Gizmo", "card_id": card.pk, "discharged": True}]})
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("needs level 4", r.data["detail"])

    def test_a_hostile_sheet_is_never_a_500(self):
        big, long = "9" * 1900, "1" * 9000
        models.Weapon.objects.all().update(
            dice=f"{'9' * 100}d{'9' * 100}", accuracy=10**15, bonus=-(10**15))
        sheet = {
            "lvl": 10**15, "hp": 10**15, "temp": "1e999", "death_fails": -(10**15),
            "novice_1": f"X - Close Action Attack: your level + {big} vs AC "
                        f"Hit: {big}[W] + {big}d6",
            "novice_2": long, "critical1": long + " extra", "defense1":
                f"resist {long} to all. vulnerable {long} fire. regeneration {long}. "
                f"-{long} to speed. +{long} bonus to saving throws.",
            "alpha_mutations": {"a": 1}, "omega_tech": [{"name": 5, "text": []}, "x"],
        }
        models.Character.objects.filter(pk=self.hero.pk).update(**sheet)
        bodies = [
            *BODIES.items(),
            ("attacks", {"source": "power"}),
            ("damage-rolls", {"source": "power", "crit": True}),
            ("attacks", {"source": "alpha"}),
            ("attacks", {"source": "omega"}),
            ("damage-taken", {"amount": 1000, "type": "fire"}),
            ("turn-end-saves", {"effects": ["stunned"] * 20}),
        ]
        for path, body in bodies:
            with self.subTest(path=path, body=body):
                hp = 0 if path == "death-saves" else 10**15
                models.Character.objects.filter(pk=self.hero.pk).update(hp=hp)
                url = f"/api/gamma-world/characters/{self.hero.pk}/{path}/"
                r = self.as_(self.owner).post(url, body, format="json")
                self.assertIn(r.status_code, (200, 400), r.data)
