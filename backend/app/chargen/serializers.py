from rest_framework import serializers
from core.models import (
    Origin,
    GammaCharacterSheet, InventoryItem,
    Gear, Weapon,
)


class GearSerializer(serializers.ModelSerializer):

    class Meta:
        model = Gear
        fields = "__all__"


class WeaponSerializer(serializers.ModelSerializer):

    class Meta:
        model = Weapon
        fields = "__all__"


class InventoryItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = InventoryItem
        fields = "__all__"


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


class GammaCharacterSheetSerializer(serializers.ModelSerializer):
    gear = GearSerializer(many=True, read_only=True,)
    weapons = WeaponSerializer(many=True, read_only=True,)
    inventory_items = InventoryItemSerializer(many=True, read_only=True,)

    class Meta:
        model = GammaCharacterSheet
        fields = '__all__'
        read_only_fields = ['id', 'user']


