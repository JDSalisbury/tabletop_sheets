"""The sheet's encounter numbers, the draft preview and the rules tables. The
expected numbers are encounter.js's, from the RF-079 golden vectors."""
import json

from django.core.exceptions import ValidationError

from games.gamma_world import models, services
from games.gamma_world.domain.tests.test_encounter import DIVERGES, VECTORS, resolve
from kernel.tests.base import ApiCase

URL = "/api/gamma-world/characters/"
PREVIEW = URL + "rolls/derived/"
ROWS = {"gear": models.Gear, "weapons": models.Weapon, "inventory_items": models.InventoryItem}
# vector fn -> the key of `derived` that must equal its output
SERVED = {"defenses": "defenses", "defenseBreakdown": "defense_breakdown",
          "initiativeMod": "initiative", "speedOf": "speed", "traits": "traits",
          "armorOf": "armor", "carrying": "carrying", "basicAttacks": "basic_attacks"}
# outside what a sheet can hold, or past the book's limits the server clamps to
LIMITS = {"lvl": (1, 10), "speed": (0, 20), **dict.fromkeys(("ac", "fort", "ref", "will"), (0, 14)),
          **dict.fromkeys(("strength", "constitution", "dexterity", "intelligence",
                           "wisdom", "charisma"), (3, 20))}


class DerivedCase(ApiCase):
    def build(self, sheet):
        """A saved row from a vector's sheet, or None if no row can hold it."""
        fields = {f.name for f in models.Character._meta.fields}
        own, rows = {}, []
        for key, value in sheet.items():
            if key in ROWS:
                model = ROWS[key]
                names = {f.name for f in model._meta.fields}
                if not all(isinstance(r, dict) and set(r) <= names for r in value):
                    return None
                rows += [model(**r) for r in value]
            elif key not in fields:
                return None
            elif key in LIMITS:
                low, high = LIMITS[key]
                if type(value) is not int or not low <= value <= high:
                    return None
                own[key] = value
            else:
                own[key] = value
        try:
            hero = models.Character.objects.create(user=self.owner, **{"lvl": None, **own})
            for row in rows:
                row.gammaCharacterSheet = hero
                row.save()
        except (ValueError, TypeError, ValidationError):
            return None
        return hero

    def derived(self, hero):
        r = self.as_(self.owner).get(f"{URL}{hero.pk}/")
        self.assertEqual(r.status_code, 200)
        return r.json()["derived"]


class VectorTests(DerivedCase):
    def test_numbers_match_encounter_js_for_the_same_sheet(self):
        ran = dict.fromkeys(SERVED, 0)
        for i, v in enumerate(VECTORS):
            fn = v["fn"]
            if fn not in SERVED or i in DIVERGES or len(v["args"]) != 1:
                continue
            sheet = resolve(v["args"][0])
            # the server reads an unset level as 1
            if "lvl" not in sheet and fn not in ("traits", "armorOf", "carrying"):
                continue
            hero = self.build(sheet)
            if hero is None:
                continue
            with self.subTest(i=i, fn=fn):
                self.assertEqual(self.derived(hero)[SERVED[fn]], v["out"])
            ran[fn] += 1
            hero.delete()
        self.assertTrue(all(n >= 3 for n in ran.values()), ran)

    def test_power_text_matches_describe_power(self):
        powers = [v for v in VECTORS if v["fn"] == "describePower"]
        ran = 0
        for i, v in enumerate(powers):
            sheet, text = resolve(v["args"])
            if i % 8 or not text:  # ponytail: a sample; the domain tests replay all
                continue
            hero = self.build({**sheet, "novice_1": text})
            if hero is None or "lvl" not in sheet:
                continue
            with self.subTest(i=i):
                self.assertEqual(self.derived(hero)["power_text"]["novice_1"], v["out"])
            ran += 1
            hero.delete()
        self.assertGreaterEqual(ran, 10)


class SheetTests(DerivedCase):
    def hero(self, **more):
        return models.Character.objects.create(
            user=self.owner, lvl=1, constitution=14, strength=16, dexterity=10,
            intelligence=10, wisdom=14, charisma=10, ac=10, fort=10, ref=10, will=10, **more)

    def test_power_text_is_filled_in_by_field_and_card_position(self):
        flare = ("Flare - Encounter Fire Standard Action Close burst 2 "
                 "Attack: WIS vs. REF Hit: 2d8 + WIS-MOD fire damage.")
        d = self.derived(self.hero(
            novice_1=flare, omega_tech=[{"name": "Junk"}, {"name": "Flare", "text": flare}]))
        power = d["power_text"]["novice_1"]
        self.assertEqual((power["name"], power["attackBonus"]), ("Flare", 2))
        self.assertIsNone(d["power_text"]["novice_2"])
        self.assertEqual(d["power_text"]["omega_tech"], [None, power])

    def test_trait_tags_say_what_is_applied_and_what_waits(self):
        d = self.derived(self.hero(
            defense1="+2 bonus to initiative.", defense2="You smell of oranges.",
            defense_ability1="While underwater you gain a +2 to attack, +2 Reflex."))
        self.assertEqual(d["trait_tags"], {
            "defense1": {"applied": True, "situation": ""},
            "defense2": {"applied": False, "situation": ""},
            "defense_ability1": {"applied": True, "situation": "Underwater"}})

    def test_wild_sheet_values_are_clamped_not_a_500(self):
        big = 2**62
        hero = self.hero(
            speed=big, hp=big, temp="x", death_fails=big,
            alpha_mutations={"not": "a list"},
            omega_tech=[1, None, {"text": 5}, {"text": "[W] " * 2000}],
            defense1="+999999999999 bonus to initiative.")
        models.Character.objects.filter(pk=hero.pk).update(
            lvl=big, strength=-big, ac=big, fort=-big)
        models.Gear.objects.create(
            gammaCharacterSheet=hero, armor_type="heavy", ac_bonus=big, equipped=True,
            weight=float("inf"))
        models.Weapon.objects.create(
            gammaCharacterSheet=hero, accuracy=big, bonus=-big, dice="9999999d9999999",
            equipped=True, weight=float("-inf"))
        models.InventoryItem.objects.create(
            gammaCharacterSheet=hero, quantity=big, weight=1e308)
        # the nested row's own inf is refused at the door (below), so ask the service
        hero.refresh_from_db()
        d = json.loads(json.dumps(services.derived(hero), allow_nan=False))
        self.assertEqual(d["defenses"]["AC"], 14 + 10 + 10)  # base 14, level 10, heavy +10
        self.assertEqual(d["speed"], 2)  # heavy load (p.77)

    def test_a_weight_past_any_load_is_refused(self):
        hero = self.hero()
        for url in ("gear", "weapons", "inventory-items"):
            for weight in ("inf", 1e308, -1):
                r = self.as_(self.owner).post(
                    f"/api/gamma-world/{url}/",
                    {"gammaCharacterSheet": hero.pk, "name": "Rock", "weight": weight},
                    format="json")
                self.assertEqual(r.status_code, 400, (url, weight))
                self.assertIn("weight", r.data)


DRAFT = {"strength": 16, "constitution": 18, "dexterity": 15, "intelligence": 4,
         "wisdom": 13, "charisma": 8}


class PreviewTests(DerivedCase):
    def test_draft_with_armor_and_shield_matches_encounter_js_and_saves_nothing(self):
        # expected: defenses() and initiativeMod() of config/encounter.js for this draft
        draft = {**DRAFT, "ac": 11, "fort": 12, "ref": 13,
                 "defense1": "+4 bonus to initiative."}
        for kind, bonus, ac in (("light", 3, 18), ("heavy", 7, 20)):
            gear = [{"name": "Vest", "armor_type": kind, "ac_bonus": bonus},
                    {"name": "Sign", "armor_type": "shield", "ac_bonus": 1}]
            r = self.as_(self.owner).post(PREVIEW, {**draft, "gear": gear}, format="json")
            self.assertEqual(r.status_code, 200, r.data)
            self.assertEqual(r.json(), {
                "defenses": {"AC": ac, "FORT": 17, "REF": 16, "WILL": 12}, "initiative": 7})
        self.assertEqual(models.Character.objects.count(), 0)
        self.assertEqual(models.Gear.objects.count(), 0)

    def test_initiative_counts_the_origin_bonus(self):
        draft = {**DRAFT, "defense1": "+4 bonus to initiative."}
        r = self.as_(self.owner).post(PREVIEW, draft, format="json")
        self.assertEqual(r.data["initiative"], 2 + 1 + 4)  # Dex, level, trait (p.31)

    def test_numbers_past_the_book_are_refused(self):
        for bad in ({"strength": 21}, {"ac": 15}, {"dexterity": None},
                    {"gear": [{"armor_type": "heavy", "ac_bonus": 11}]},
                    {"gear": [{"armor_type": "hat", "ac_bonus": 1}]}):
            r = self.as_(self.owner).post(PREVIEW, {**DRAFT, **bad}, format="json")
            self.assertEqual(r.status_code, 400, bad)

    def test_needs_a_token(self):
        self.assertEqual(self.client.post(PREVIEW, DRAFT, format="json").status_code, 401)


class RulesTests(ApiCase):
    def test_rules_carry_the_encounter_tables(self):
        data = self.client.get("/api/gamma-world/rules/").json()
        self.assertEqual(len(data["WEAPON_TABLE"]), 12)  # p.74
        self.assertEqual(data["ARMOR_TABLE"]["heavy"]["bonus"], 7)  # p.72
        self.assertIn("slowed", data["CONDITIONS"])
        self.assertIn("fire", data["DAMAGE_TYPES"])
        self.assertIn("flying", data["SITUATIONS"])
