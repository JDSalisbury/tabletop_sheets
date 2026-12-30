from collections.abc import Mapping

from rest_framework import serializers

from games.gamma_world import services
from games.gamma_world.domain import character as rules
from games.gamma_world.domain import encounter, powers
from games.gamma_world.models import (
    AlphaCard, Character, Gear, InventoryItem, OmegaCard, Origin, Weapon,
)
from kernel.serializers import ModelSerializer


class OriginsSerializer(serializers.ModelSerializer):

    class Meta:
        model = Origin
        fields = (
            'id',
            'origin',
            'ability',
            'skill',
            'bonus',
            'ac',
            'fort',
            'ref',
            'will',
            'defense',
            'lvl_1',
            'lvl_2_or_6',
            'novice',
            'utility',
            'expert',
        )
        read_only_fields = ['id', ]


# a weight past a float's range would break the JSON of the whole sheet
_WEIGHT = {"min_value": 0, "max_value": services.MAX_WEIGHT}


class GearSerializer(serializers.ModelSerializer):

    class Meta:
        model = Gear
        fields = "__all__"
        extra_kwargs = {"weight": _WEIGHT, "name": {
            "required": True, "allow_null": False, "allow_blank": False,
            "error_messages": dict.fromkeys(
                ("required", "null", "blank"), "Name is required."),
        }}


class WeaponSerializer(serializers.ModelSerializer):

    class Meta:
        model = Weapon
        fields = "__all__"
        extra_kwargs = {"weight": _WEIGHT}


class InventoryItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = InventoryItem
        fields = "__all__"
        extra_kwargs = {"weight": _WEIGHT}

    def to_internal_value(self, data):
        # an empty quantity, or none on a new row, means one of it
        if isinstance(data, Mapping) and data.get(
                "quantity", None if self.instance is None else 1) in ("", None):
            data = data.copy()
            data["quantity"] = 1
        return super().to_internal_value(data)


# well above either GM deck's size, so a list can't grow without limit
MAX_CARD_IDS = 500


def _card_ids():
    return serializers.ListField(
        # bounded: an id past SQLite's integers would be a 500
        child=serializers.IntegerField(min_value=1, max_value=1_000_000),
        max_length=MAX_CARD_IDS, required=False)


class _DiscardsField(serializers.DictField):
    """DictField reads a form-encoded body as {} when the value is no dict, or
    absent, which would clear the stored discards."""

    def get_value(self, dictionary):
        return dictionary.get(self.field_name, serializers.empty)


class CharacterSerializer(ModelSerializer):
    gm_alpha_boosters = _card_ids()
    gm_discards = _DiscardsField(child=_card_ids(), required=False)
    gear = GearSerializer(many=True, read_only=True,)
    weapons = WeaponSerializer(many=True, read_only=True,)
    inventory_items = InventoryItemSerializer(many=True, read_only=True,)
    derived = serializers.SerializerMethodField()

    def get_derived(self, character):
        return services.derived(character)

    def validate_gm_alpha_boosters(self, ids):
        # an unknown, core or repeated id leaves the count short (p.66)
        boosters = AlphaCard.objects.exclude(set="Core starter").filter(pk__in=ids)
        if boosters.count() != len(ids):
            raise serializers.ValidationError(
                "Booster Alpha card ids only, each one once (p.66).")
        return ids

    def validate_gm_discards(self, value):
        decks = {"alpha": AlphaCard, "omega": OmegaCard}
        if set(value) - set(decks):
            raise serializers.ValidationError('Only "alpha" and "omega".')
        for key, ids in value.items():
            # an unknown or repeated id leaves the count short
            if decks[key].objects.filter(pk__in=ids).count() != len(ids):
                raise serializers.ValidationError(f"Known {key} card ids only, each one once.")
        return value

    class Meta:
        model = Character
        fields = '__all__'
        read_only_fields = ['id', 'user']


# Bounds on everything a client sends to the commands and rolls.
class LevelUpSerializer(serializers.Serializer):
    rested = serializers.BooleanField()
    pick = serializers.ChoiceField([p["name"] for p in rules.POWER_PICKS], required=False)
    # the sheet field holding the chosen origin's option, e.g. "utility_2"
    choice = serializers.ChoiceField(
        [o for p in rules.POWER_PICKS for o in p["options"]], required=False)
    uber = serializers.ChoiceField(rules.UBER_FEATURES, required=False)


class AlphaSlotSerializer(serializers.Serializer):
    # one readied slot per Alpha Mutation the level gives (p.32)
    index = serializers.IntegerField(
        min_value=0, max_value=rules.ADVANCEMENT[-1]["alpha"] - 1)


class AlphaRefreshSerializer(serializers.Serializer):
    rebuild = serializers.BooleanField(default=False)
    gm_only = serializers.BooleanField(default=False)


class ReadiedOmegaSerializer(serializers.Serializer):
    # no book limit on readied Omega cards (p.69); this only bounds the number
    index = serializers.IntegerField(min_value=0, max_value=999)


class OmegaSalvageSerializer(ReadiedOmegaSerializer):
    rested = serializers.BooleanField()  # a short rest (p.77)


# ---- encounter commands; what the page still tracks is bounded here (RF-111)
MAX_DAMAGE = 1000


def _choices(choices):
    return serializers.ListField(
        child=serializers.ChoiceField(list(choices)), max_length=20, default=list)


class _ItemSerializer(serializers.Serializer):
    source = serializers.ChoiceField(["basic", "power", "alpha", "omega", "opportunity"])
    # a weapon, unlocked power or readied card, by position
    index = serializers.IntegerField(min_value=0, max_value=999, default=0)
    conditions = _choices(encounter.CONDITIONS)


class AttackSerializer(_ItemSerializer):
    targets = serializers.IntegerField(min_value=1, max_value=12, default=1)
    advantage = serializers.BooleanField(default=False)
    invisible = serializers.BooleanField(default=False)
    target_bloodied = serializers.BooleanField(default=False)
    running = serializers.BooleanField(default=False)
    situations = _choices(encounter.SITUATIONS)


class DamageSerializer(_ItemSerializer):
    crit = serializers.BooleanField(default=False)
    surprise_round = serializers.BooleanField(default=False)


class TakeDamageSerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=0, max_value=MAX_DAMAGE)
    type = serializers.ChoiceField(powers.DAMAGE_TYPES, allow_blank=True, default="")
    attack_kind = serializers.ChoiceField(
        ["melee", "ranged", "close", "area"], allow_blank=True, default="")
    chosen = serializers.ChoiceField(powers.DAMAGE_TYPES, allow_blank=True, default="")
    situations = _choices(encounter.SITUATIONS)


class HealSerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=1, max_value=MAX_DAMAGE, required=False)
    temporary = serializers.BooleanField(default=False)
    second_wind = serializers.BooleanField(default=False)
    second_wind_used = serializers.BooleanField(default=False)
    by_ally = serializers.BooleanField(default=False)
    conditions = _choices(encounter.CONDITIONS)

    def validate(self, data):
        if data["second_wind"]:
            if "amount" in data or data["temporary"]:
                raise serializers.ValidationError(
                    {"second_wind": "Second wind sets its own amount."})
        elif data["by_ally"]:
            raise serializers.ValidationError({"by_ally": "Only for second wind."})
        elif "amount" not in data:
            raise serializers.ValidationError({"amount": "This field is required."})
        return data


class OngoingEffectSerializer(serializers.Serializer):
    type = serializers.ChoiceField(powers.DAMAGE_TYPES)
    amount = serializers.IntegerField(min_value=1, max_value=MAX_DAMAGE)


class OngoingSerializer(serializers.Serializer):
    ongoing = serializers.ListField(
        child=OngoingEffectSerializer(), max_length=20, default=list)
    chosen = serializers.ChoiceField(powers.DAMAGE_TYPES, allow_blank=True, default="")
    situations = _choices(encounter.SITUATIONS)


class SpentSerializer(serializers.Serializer):
    standard = serializers.BooleanField(default=False)
    move = serializers.BooleanField(default=False)
    minor = serializers.BooleanField(default=False)


class ActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        ["standard", "move", "minor", "immediate", "opportunity", "free"])
    spent = SpentSerializer()
    conditions = _choices(encounter.CONDITIONS)
    my_turn = serializers.BooleanField(default=True)
    immediate_used = serializers.BooleanField(default=False)
    opportunity_used = serializers.BooleanField(default=False)
    name = serializers.CharField(max_length=100, default="", allow_blank=True)
    run = serializers.BooleanField(default=False)


# ---- the create page's preview (RF-129): book limits on every number
class _ArmorSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, default="", allow_blank=True, allow_null=True)
    armor_type = serializers.ChoiceField(list(encounter.ARMOR_TABLE))
    ac_bonus = serializers.IntegerField(min_value=0, max_value=10)


def _score():
    return serializers.IntegerField(
        min_value=services.MIN_ABILITY, max_value=services.MAX_ABILITY)


def _base_defense():
    return serializers.IntegerField(
        min_value=0, max_value=services.MAX_DEFENSE_BASE, default=10)


def _trait_text(max_length):
    return serializers.CharField(
        max_length=max_length, default="", allow_blank=True, allow_null=True)


class DraftSerializer(serializers.Serializer):
    strength = _score()
    constitution = _score()
    dexterity = _score()
    intelligence = _score()
    wisdom = _score()
    charisma = _score()
    ac = _base_defense()
    fort = _base_defense()
    ref = _base_defense()
    will = _base_defense()
    defense1 = _trait_text(255)
    defense2 = _trait_text(255)
    defense_ability1 = _trait_text(9255)
    defense_ability2 = _trait_text(9255)
    # the chosen armor and shield
    gear = serializers.ListField(child=_ArmorSerializer(), max_length=2, default=list)


class RollSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(["abilities", "skill", "name", "gear", "junk"])
    origins = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=1_000_000),
        min_length=2, max_length=2, required=False)
    trade_kit = serializers.BooleanField(default=False)

    def validate(self, data):
        if data["kind"] in ("abilities", "skill"):
            if "origins" not in data:
                raise serializers.ValidationError({"origins": "This field is required."})
            found = Origin.objects.in_bulk(data["origins"])
            if not set(data["origins"]) <= set(found):
                raise serializers.ValidationError({"origins": "Unknown origin."})
            # a house ruling, not p.30: a double is rerolled, never Engineered Human
            if data["origins"][0] == data["origins"][1]:
                raise serializers.ValidationError(
                    {"origins": "Same origin twice: reroll the secondary origin."})
            if any(o.origin == "Engineered Human" for o in found.values()):
                raise serializers.ValidationError({"origins": "Engineered Human is never rolled."})
            data["origins"] = [found[pk] for pk in data["origins"]]  # primary first
        return data
