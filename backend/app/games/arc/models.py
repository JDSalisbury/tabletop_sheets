from django.conf import settings
from django.db import models

# ARC reference data is loaded from games/arc/fixtures/*.json
# (python manage.py load_game_data). Page numbers are the book's.


class Power(models.Model):
    """A Spell (Arcana, p.88-96) or Technique (Focus, p.97-103)."""
    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=10)  # spell / technique
    points = models.IntegerField()          # its value on List 4/5 (p.58-59)
    complexity = models.IntegerField()      # 1-4 daggers (p.87)
    effect = models.CharField(max_length=255, blank=True, default="")  # base; blank = enhanced only
    guts = models.IntegerField(default=0)   # Guts spent on the enhanced version
    enhanced = models.CharField(max_length=255, blank=True, default="")  # blank = none
    ritual = models.CharField(max_length=255)
    as_player = models.BooleanField(default=False)  # ritual is done by the player

    class Meta:
        ordering = ["kind", "points"]

    def __str__(self):
        return self.name


class Item(models.Model):
    """One entry on starting-inventory Lists 1-3 (p.54-56)."""
    list_no = models.IntegerField()  # 1 damage & defense, 2 supplies, 3 oddities
    points = models.IntegerField()  # its number on the list = its cost
    name = models.CharField(max_length=120)
    # damage/defense bonuses it gives: [{track: blood|guts, kind: damage|defense, bonus}]
    bonuses = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["list_no", "points"]

    def __str__(self):
        return self.name


class Character(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
        related_name="arc_characters",
    )
    name = models.CharField(max_length=120, blank=True, default="")
    pronouns = models.CharField(max_length=40, blank=True, default="")
    # {creative, careful, concerted}, +0 to +3 (p.43); healthy = restored on revival (p.80)
    approaches = models.JSONField(default=dict, blank=True)
    healthy_approaches = models.JSONField(default=dict, blank=True)
    blood = models.IntegerField(default=0)
    blood_max = models.IntegerField(default=0)
    blood_mod = models.IntegerField(default=0)
    guts = models.IntegerField(default=0)
    guts_max = models.IntegerField(default=0)
    guts_mod = models.IntegerField(default=0)
    skills = models.JSONField(default=dict, blank=True)  # {academic: 2, ...}
    # [{name, bonuses, notes}]; spells & techniques: [{name, have, max}]
    inventory = models.JSONField(default=list, blank=True)
    powers = models.JSONField(default=list, blank=True)
    bonds = models.JSONField(default=list, blank=True)  # [{name, minor}]
    xp_total = models.IntegerField(default=0)
    xp_unspent = models.IntegerField(default=0)
    answers = models.JSONField(default=dict, blank=True)  # character-building questions (p.60)
    consequences = models.JSONField(default=list, blank=True)  # fallen rolls 1-6 (p.80)
    # the table's Doomsday Clock and Omens, as this player tracks them (p.30-33)
    doom = models.JSONField(default=dict, blank=True)
    dead = models.BooleanField(default=False)
    notes = models.TextField(blank=True, default="")
    image = models.TextField(blank=True, null=True)  # a URL or an uploaded data: URL

    def __str__(self):
        return self.name or "Nameless"
