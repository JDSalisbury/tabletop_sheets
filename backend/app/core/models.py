import os
import uuid
from django.db import models
from django.conf import settings
from django.contrib.auth.models import (
    AbstractBaseUser, BaseUserManager, PermissionsMixin
)


class UserManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):

        if not email:
            raise ValueError('Users must have an email address')
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, email, password):
        user = self.create_user(email, password)
        user.is_staff = True
        user.is_superuser = True
        user.save(using=self._db)

        return user


class User(AbstractBaseUser, PermissionsMixin):

    email = models.EmailField(max_length=255, unique=True)
    name = models.CharField(max_length=255, null=True, blank=True)
    is_active = models.BooleanField(null=True, default=True)
    is_staff = models.BooleanField(null=True, default=False)

    objects = UserManager()

    USERNAME_FIELD = 'email'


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


class OriginSecondary(models.Model):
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


class Character(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE
    )

    name = models.CharField(max_length=25, null=True, blank=True)
    origin_primary = models.CharField(max_length=25, null=True, blank=True)
    origin_secondary = models.CharField(max_length=25, null=True, blank=True)
    ability_primary = models.CharField(max_length=5, null=True, blank=True)
    ability_secondary = models.CharField(max_length=5, null=True, blank=True)
    skill_primary = models.CharField(max_length=100, null=True, blank=True)
    skill_secondary = models.CharField(max_length=100, null=True, blank=True)
    random_skill = models.CharField(max_length=100, null=True, blank=True)
    bonus_primary = models.CharField(max_length=100, null=True, blank=True)
    bonus_secondary = models.CharField(max_length=100, null=True, blank=True)
    ac = models.IntegerField(null=True, blank=True)
    fort = models.IntegerField(null=True, blank=True)
    ref = models.IntegerField(null=True, blank=True)
    will = models.IntegerField(null=True, blank=True)
    defense_primary = models.TextField(max_length=1000, null=True, blank=True)
    defense_secondary = models.TextField(
        max_length=1000, null=True, blank=True)
    lvl_1_primary = models.TextField(max_length=1000, null=True, blank=True)
    lvl_1_secondary = models.TextField(max_length=1000, null=True, blank=True)
    lvl_2_or_6_primary = models.TextField(
        max_length=1000, null=True, blank=True)
    lvl_2_or_6_secondary = models.TextField(
        max_length=1000, null=True, blank=True)
    novice_primary = models.TextField(max_length=1000, null=True, blank=True)
    novice_secondary = models.TextField(max_length=1000, null=True, blank=True)
    utility_primary = models.TextField(max_length=1000, null=True, blank=True)
    utility_secondary = models.TextField(
        max_length=1000, null=True, blank=True)
    expert_primary = models.TextField(max_length=1000, null=True, blank=True)
    expert_secondary = models.TextField(max_length=1000, null=True, blank=True)

    def __str__(self):
        return self.name


class Skills(models.Model):
    skill_name = models.CharField(max_length=25)
    key_ability = models.CharField(max_length=25)

    def __str__(self):
        return self.skill_name


class GammaCharacterSheet(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE
    )   # Placed on Create

    # A Choice after Character Creation
    image = models.TextField(blank=True, null=True)  # a URL or an uploaded data: URL
    archived = models.BooleanField(
        null=True, default=False)  # In place of delete
    temp = models.CharField(max_length=255, blank=True, null=True)

    # Auto Generated then editable
    name = models.CharField(max_length=255, blank=True, null=True)
    lvl = models.IntegerField(null=True, default=1)  # Auto generated
    xp = models.IntegerField(null=True, default=0)
    # Level 10 Uber feature (Rulebook p.34)
    uber_feature = models.CharField(max_length=255, blank=True, null=True)
    # Readied Alpha Mutation cards: [{"name": str, "used": bool}]
    alpha_mutations = models.JSONField(default=list, blank=True)
    # Readied Omega Tech cards (Rulebook p.69-70): [{"name", "text", "used"}]
    omega_tech = models.JSONField(default=list, blank=True)
    # Omega Tech cards the player owns (p.69): [{"uid", "card_id", "name",
    # "origin", "slot", "salvage_level", "in_deck", "drawn"}]. Up to 7 are
    # in the player's deck; the rest are their collection.
    omega_cards = models.JSONField(default=list, blank=True)
    alpha_cards = models.JSONField(default=list, blank=True)
    # Ammunition is abstract: you have it or you don't (p.74)
    has_ammo = models.BooleanField(default=True)
    # Failed death saves; reset by a short or extended rest (p.24)
    death_fails = models.IntegerField(default=0)
    # Roleplaying details (Rulebook pp.65-66): personality answers,
    # mannerism, appearance and background questions
    roleplay = models.JSONField(default=dict, blank=True)
    origin1_first = models.CharField(
        max_length=255, blank=True, null=True)  # Placed
    origin2_second = models.CharField(
        max_length=255, blank=True, null=True)  # Placed

    strength = models.IntegerField(null=True, default=0)  # Set
    dexterity = models.IntegerField(null=True, default=0)  # Set
    wisdom = models.IntegerField(null=True, default=0)  # Set
    constitution = models.IntegerField(null=True, default=0)  # Set
    intelligence = models.IntegerField(null=True, default=0)  # Set
    charisma = models.IntegerField(null=True, default=0)  # Set

    skill1 = models.CharField(max_length=255, blank=True, null=True)  # Set
    skill2 = models.CharField(max_length=255, blank=True, null=True)  # Set
    skill3 = models.CharField(max_length=255, blank=True, null=True)  # Set
    skill1_mod = models.IntegerField(null=True, default=0)  # Set
    skill2_mod = models.IntegerField(null=True, default=0)  # Set
    skill3_mod = models.IntegerField(null=True, default=0)  # Set
    hp = models.IntegerField(null=True, default=0)  # Set
    speed = models.IntegerField(null=True, default=6)
    ac = models.IntegerField(null=True, default=0)
    fort = models.IntegerField(null=True, default=0)  # Set
    ref = models.IntegerField(null=True, default=0)  # Set
    will = models.IntegerField(null=True, default=0)  # Set

    overcharge_bonus1 = models.CharField(
        max_length=255, blank=True, null=True)  # Set
    overcharge_bonus2 = models.CharField(
        max_length=255, blank=True, null=True)  # Set

    defense1 = models.CharField(max_length=255, blank=True, null=True)  # Sent
    defense2 = models.CharField(max_length=255, blank=True, null=True)  # Sent
    defense_ability1 = models.CharField(
        max_length=9255, blank=True, null=True)  # Sent
    defense_ability2 = models.CharField(
        max_length=9255, blank=True, null=True)  # Sent

    critical_choice_lvl_2 = models.CharField(
        max_length=2955, blank=True, null=True)
    critical_choice_lvl_6 = models.CharField(
        max_length=2955, blank=True, null=True)

    critical1 = models.CharField(
        max_length=2955, blank=True, null=True)  # Sent
    critical2 = models.CharField(
        max_length=2955, blank=True, null=True)  # Sent

    novice_1 = models.CharField(max_length=9255, blank=True, null=True)  # Set
    novice_2 = models.CharField(max_length=9255, blank=True, null=True)  # Set

    utility_choice_lvl_3 = models.CharField(
        max_length=9255, blank=True, null=True)
    utility_choice_lvl_7 = models.CharField(
        max_length=9255, blank=True, null=True)

    utility_1 = models.CharField(
        max_length=9255, blank=True, null=True)  # Sent
    utility_2 = models.CharField(
        max_length=9255, blank=True, null=True)  # Sent

    expert_choice_lvl_5 = models.CharField(
        max_length=9255, blank=True, null=True)
    expert_choice_lvl_9 = models.CharField(
        max_length=9255, blank=True, null=True)

    expert_1 = models.CharField(max_length=9255, blank=True, null=True)  # Sent
    expert_2 = models.CharField(max_length=9255, blank=True, null=True)  # Sent

    campaign = models.ManyToManyField('Campaign')

    def __str__(self):
        return self.name


class Gear(models.Model):
    gammaCharacterSheet = models.ForeignKey(
        "core.GammaCharacterSheet", on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name="gear")
    name = models.CharField(max_length=255, blank=True, null=True)
    note = models.CharField(max_length=255, blank=True, null=True)
    ac_bonus = models.IntegerField(null=True, default=0)
    equipped = models.BooleanField(max_length=255, blank=True, null=True)
    # "light", "heavy" or "shield" (Rulebook p.73); blank for other gear
    armor_type = models.CharField(max_length=10, blank=True, default="")
    weight = models.FloatField(null=True, blank=True)  # lb, for carrying (p.77)

    def __str__(self):
        return self.name


class InventoryItem(models.Model):
    gammaCharacterSheet = models.ForeignKey(
        "core.GammaCharacterSheet", on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name="inventory_items")
    name = models.CharField(max_length=255, blank=True, null=True)
    note = models.CharField(max_length=255, blank=True, null=True)
    cost = models.CharField(max_length=255, blank=True, null=True)
    quantity = models.IntegerField(null=True, default=0)
    weight = models.FloatField(null=True, blank=True)  # lb each, for carrying (p.77)

    def __str__(self):
        return self.name


class Weapon(models.Model):
    gammaCharacterSheet = models.ForeignKey(
        "core.GammaCharacterSheet", on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name="weapons")
    name = models.CharField(max_length=255, blank=True, null=True)
    note = models.CharField(max_length=255, blank=True, null=True)
    dice = models.CharField(max_length=255, blank=True, null=True)
    bonus = models.IntegerField(null=True, default=0)
    accuracy = models.IntegerField(null=True, default=0)
    ability_modifier = models.CharField(max_length=255, blank=True, null=True)
    # Weapons table row (Rulebook p.74), e.g. "heavy-ranged-2h-gun"
    category = models.CharField(max_length=40, blank=True, default="")
    range = models.CharField(max_length=40, blank=True, default="")
    weight = models.FloatField(null=True, blank=True)  # lb, for carrying (p.77)
    equipped = models.BooleanField(max_length=255, blank=True, null=True)

    def __str__(self):
        return self.name


class Campaign(models.Model):
    name = models.CharField(max_length=255, blank=True, null=True)
    note = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return self.name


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


# ---------------------------------------------------------------- MÖRK BORG
# Reference data is loaded from core/fixtures/mork_borg/*.json
# (python manage.py load_game_data). Page numbers are the book's.

class MorkBorgClass(models.Model):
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


class MorkBorgItem(models.Model):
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


class MorkBorgScroll(models.Model):
    """Sacred and unclean scrolls (p.35)."""
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=10)  # sacred / unclean
    roll = models.IntegerField()            # d10
    effect = models.CharField(max_length=255)

    class Meta:
        ordering = ["kind", "roll"]

    def __str__(self):
        return self.name


class MorkBorgTableEntry(models.Model):
    """One row of a random table: starting gear, traits, tales..."""
    table = models.CharField(max_length=40, db_index=True)
    low = models.IntegerField()
    high = models.IntegerField()
    text = models.CharField(max_length=255)

    class Meta:
        ordering = ["table", "low"]

    def __str__(self):
        return f"{self.table} {self.low}: {self.text}"


class MorkBorgCharacter(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE
    )
    name = models.CharField(max_length=120, blank=True, default="")
    mb_class = models.ForeignKey(
        MorkBorgClass, null=True, blank=True, on_delete=models.SET_NULL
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


# ---------------------------------------------------------------- ARC
# Reference data is loaded from core/fixtures/arc/*.json
# (python manage.py load_game_data). Page numbers are the book's.

class ArcPower(models.Model):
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


class ArcItem(models.Model):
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


class ArcCharacter(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE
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
