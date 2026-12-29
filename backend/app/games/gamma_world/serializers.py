from collections.abc import Mapping

from rest_framework import serializers

from games.gamma_world import services
from games.gamma_world.domain import character as rules
from games.gamma_world.models import Character, Gear, InventoryItem, Origin, Weapon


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


class GearSerializer(serializers.ModelSerializer):

    class Meta:
        model = Gear
        fields = "__all__"
        extra_kwargs = {"name": {
            "required": True, "allow_null": False, "allow_blank": False,
            "error_messages": dict.fromkeys(
                ("required", "null", "blank"), "Name is required."),
        }}


class WeaponSerializer(serializers.ModelSerializer):

    class Meta:
        model = Weapon
        fields = "__all__"


class InventoryItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = InventoryItem
        fields = "__all__"

    def to_internal_value(self, data):
        # an empty quantity, or none on a new row, means one of it
        if isinstance(data, Mapping) and data.get(
                "quantity", None if self.instance is None else 1) in ("", None):
            data = data.copy()
            data["quantity"] = 1
        return super().to_internal_value(data)


class CharacterSerializer(serializers.ModelSerializer):
    gear = GearSerializer(many=True, read_only=True,)
    weapons = WeaponSerializer(many=True, read_only=True,)
    inventory_items = InventoryItemSerializer(many=True, read_only=True,)
    derived = serializers.SerializerMethodField()

    def get_derived(self, character):
        return services.derived(character)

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
    rested = serializers.BooleanField()  # a short rest (p.77)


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
