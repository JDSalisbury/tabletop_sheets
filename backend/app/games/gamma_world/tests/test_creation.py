"""What the create page reads from the abilities roll (RF-129)."""
from games.gamma_world import models
from games.gamma_world.tests.test_commands import ROLLS, faces, rigged
from kernel.tests.base import ApiCase


class AbilitiesRollTests(ApiCase):
    def roll(self):
        origins = [models.Origin.objects.get(origin=o).pk for o in ("Android", "Hawkoid")]
        # 3d6 each for STR, CON, DEX, CHA; INT and WIS are the origins'
        with rigged("games.gamma_world.views.Dice",
                    *faces(6, 1, 1, 2, 4, 4, 5, 6, 6, 3, 3, 3, 4)):
            r = self.as_(self.owner).post(
                ROLLS, {"kind": "abilities", "origins": origins}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        return r.data["result"]

    def test_hp_modifiers_and_base_defenses_come_with_the_scores(self):  # pp.31, 59
        result = self.roll()
        self.assertEqual(result["scores"],
                         {"STR": 4, "CON": 13, "DEX": 15, "INT": 18, "WIS": 16, "CHA": 10})
        self.assertEqual(result["hp"], 25)
        self.assertEqual(result["ability_mods"],
                         {"STR": -3, "CON": 1, "DEX": 2, "INT": 4, "WIS": 3, "CHA": 0})
        # Android's +2 Fortitude; level and abilities are added later
        self.assertEqual(result["defenses"], {"ac": 10, "fort": 12, "ref": 10, "will": 10})

    def test_a_null_origin_bonus_counts_as_zero(self):
        models.Origin.objects.filter(origin="Hawkoid").update(
            ac=None, fort=None, ref=None, will=None)
        self.assertEqual(self.roll()["defenses"],
                         {"ac": 10, "fort": 12, "ref": 10, "will": 10})
