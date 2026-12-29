from django.conf import settings
from django.db import models

# ---------------------------------------------------------------- MÖRK BORG
# Reference data is loaded from games/mork_borg/fixtures/*.json
# (python manage.py load_game_data). Page numbers are the book's.

class CharacterClass(models.Model):
    """An optional class (p.46-56), or the classless rules (p.18-28)."""
    name = models.CharField(max_length=60)
    number = models.IntegerField(null=True, blank=True)  # d6 roll, null = classless
    silver = models.CharField(max_length=20)      # e.g. "2d6x10"
    omens_die = models.CharField(max_length=10)   # "d2" / "d4"
    hp_die = models.CharField(max_length=10)      # Toughness + this
    weapon_die = models.CharField(max_length=10)  # roll on the weapons table
    armor_die = models.CharField(max_length=10)   # roll on the armor table
    # ability roll per ability when it isn't plain 3d6, e.g. {"strength": "3d6+2"}
    abilities = models.JSONField(default=dict, blank=True)
    rules = models.TextField(blank=True, default="")
    features_count = models.IntegerField(default=1)  # how many features to roll
    features = models.JSONField(default=list, blank=True)  # [{roll, name, text}]

    class Meta:
        ordering = ["number"]

    def __str__(self):
        return self.name


class Item(models.Model):
    """Weapons, armor, equipment, beasts and services (p.20-25)."""
    KINDS = [(k, k) for k in
             ("weapon", "armor", "shield", "equipment", "ammo", "beast", "service")]
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=12, choices=KINDS)
    price = models.CharField(max_length=20, blank=True, default="")
    damage = models.CharField(max_length=10, blank=True, default="")
    tier = models.IntegerField(null=True, blank=True)  # armor tier 0-3
    ranged = models.BooleanField(default=False)
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return self.name


class Scroll(models.Model):
    """Sacred and unclean scrolls (p.35)."""
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=10)  # sacred / unclean
    roll = models.IntegerField()            # d10
    effect = models.CharField(max_length=255)

    class Meta:
        ordering = ["kind", "roll"]

    def __str__(self):
        return self.name


class TableEntry(models.Model):
    """One row of a random table: starting gear, traits, tales..."""
    table = models.CharField(max_length=40, db_index=True)
    low = models.IntegerField()
    high = models.IntegerField()
    text = models.CharField(max_length=255)

    class Meta:
        ordering = ["table", "low"]

    def __str__(self):
        return f"{self.table} {self.low}: {self.text}"


class Character(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
        related_name="mork_borg_characters",
    )
    name = models.CharField(max_length=120, blank=True, default="")
    mb_class = models.ForeignKey(
        CharacterClass, null=True, blank=True, on_delete=models.SET_NULL
    )
    # ability modifiers, -3 to +6 (p.26)
    strength = models.IntegerField(default=0)
    agility = models.IntegerField(default=0)
    presence = models.IntegerField(default=0)
    toughness = models.IntegerField(default=0)
    hp = models.IntegerField(default=1)
    max_hp = models.IntegerField(default=1)
    omens = models.IntegerField(default=0)
    silver = models.IntegerField(default=0)
    powers_today = models.IntegerField(null=True, blank=True)  # Presence + d4 each morning
    infected = models.BooleanField(default=False)
    # what you carry; each list entry is a dict, e.g. {"name", "damage", "notes"}
    weapons = models.JSONField(default=list, blank=True)
    armor = models.JSONField(default=dict, blank=True)  # {name, tier, current_tier}
    shield = models.BooleanField(default=False)
    equipment = models.JSONField(default=list, blank=True)
    scrolls = models.JSONField(default=list, blank=True)
    features = models.JSONField(default=list, blank=True)  # rolled class features
    # terrible traits, broken body, bad habit, troubling tale (p.39-43)
    traits = models.JSONField(default=dict, blank=True)
    description = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")
    image = models.TextField(blank=True, null=True)  # a URL or an uploaded data: URL

    def __str__(self):
        return self.name or "Nameless"

