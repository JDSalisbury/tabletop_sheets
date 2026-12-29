from django.db import models


class Origin(models.Model):
    origin = models.CharField(max_length=25)
    ability = models.CharField(max_length=5)
    skill = models.CharField(max_length=100)
    bonus = models.CharField(max_length=100)
    ac = models.IntegerField(null=True, default=0)
    fort = models.IntegerField(null=True, default=0)
    ref = models.IntegerField(null=True, default=0)
    will = models.IntegerField(null=True, default=0)
    defense = models.TextField(max_length=1000)
    lvl_1 = models.TextField(max_length=1000)
    lvl_2_or_6 = models.TextField(max_length=1000)
    novice = models.TextField(max_length=1000)
    utility = models.TextField(max_length=1000)
    expert = models.TextField(max_length=1000)

    def __str__(self):
        return self.origin


class CatalogItem(models.Model):
    """Gear from the Gamma World Rulebook, chapter 3 (pp.72-76) and the
    Ancient Junk table (p.81). Seeded by migration 0012_seed_catalog."""
    KINDS = [
        ("armor", "Armor"),
        ("weapon", "Weapon"),
        ("kit", "Kit"),
        ("gear", "Gear"),
        ("junk", "Ancient junk"),
    ]
    name = models.CharField(max_length=255)
    kind = models.CharField(max_length=10, choices=KINDS)
    description = models.TextField(blank=True, default="")
    page = models.IntegerField(null=True, blank=True)
    # armor (p.73)
    armor_type = models.CharField(max_length=10, blank=True, default="")
    ac_bonus = models.IntegerField(default=0)
    # weapons: row of the Weapons table (p.74), e.g. "heavy-melee-2h"
    weapon_category = models.CharField(max_length=40, blank=True, default="")
    # kits: names of the items they include
    contents = models.JSONField(default=list, blank=True)
    # Starting Gear table d20 result (p.75) and Ancient Junk 2d10 roll (p.81)
    starting_roll = models.IntegerField(null=True, blank=True)
    junk_roll = models.CharField(max_length=5, blank=True, default="")
    quantity = models.IntegerField(default=1)

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return self.name


class OmegaCard(models.Model):
    """D&D Gamma World Omega Tech card checklist (catalog facts only, no
    card rules text). Seeded by migration 0015_seed_omega_cards from the
    Omega Tech by Salvage Level chart, oneinchsquare.net (Nov 2010)."""
    name = models.CharField(max_length=255)
    origin = models.CharField(max_length=20, blank=True, default="")  # Area 52 / Ishtar / Xi
    slot = models.CharField(max_length=60, blank=True, default="")
    salvage_level = models.IntegerField(null=True, blank=True)
    set = models.CharField(max_length=40, blank=True, default="")
    rarity = models.CharField(max_length=20, blank=True, default="")
    number = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class AlphaCard(models.Model):
    """D&D Gamma World Alpha Mutation card checklist (catalog facts only, no
    card rules text). Seeded by migration 0017_seed_alpha_cards."""
    name = models.CharField(max_length=255)
    energy = models.CharField(max_length=10, blank=True, default="")  # Bio / Dark / Psi
    keywords = models.CharField(max_length=60, blank=True, default="")
    set = models.CharField(max_length=40, blank=True, default="")
    rarity = models.CharField(max_length=20, blank=True, default="")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
