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
