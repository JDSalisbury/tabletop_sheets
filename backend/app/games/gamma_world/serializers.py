from collections.abc import Mapping

from rest_framework import serializers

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

    class Meta:
        model = Character
        fields = '__all__'
        read_only_fields = ['id', 'user']
