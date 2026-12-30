"""What the create page reads from the abilities roll (RF-129)."""
from games.gamma_world import models
from games.gamma_world.domain import character as rules
from kernel.tests.base import ApiCase


class AbilitiesRollTests(ApiCase):
    def test_hp_modifiers_and_base_defenses_come_with_the_scores(self):  # pp.31, 59
        first = models.Origin.objects.get(origin="Android")
        second = models.Origin.objects.get(origin="Hawkoid")
        r = self.as_(self.owner).post(
            "/api/gamma-world/characters/rolls/",
            {"kind": "abilities", "origins": [first.pk, second.pk]}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        result = r.data["result"]
        scores = result["scores"]
        self.assertEqual(result["hp"], 12 + scores["CON"])
        self.assertEqual(result["ability_mods"],
                         {a: int(rules.ability_mod(v)) for a, v in scores.items()})
        self.assertEqual(result["defenses"],
                         {k: 10 + getattr(first, k) + getattr(second, k)
                          for k in ("ac", "fort", "ref", "will")})
