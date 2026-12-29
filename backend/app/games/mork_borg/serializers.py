from rest_framework import serializers

from games.mork_borg import services
from games.mork_borg.domain import rules
from games.mork_borg.models import Character


class CharacterSerializer(serializers.ModelSerializer):
    derived = serializers.SerializerMethodField()

    def get_derived(self, character):
        return services.derived(character)

    class Meta:
        model = Character
        fields = "__all__"
        read_only_fields = ["id", "user"]


# Commands (kernel/commands.py).
class TestSerializer(serializers.Serializer):
    ability = serializers.ChoiceField(rules.ABILITIES)
    dr = serializers.ChoiceField([n for n, _ in rules.DRS], default=12)


class AttackSerializer(serializers.Serializer):
    weapon = serializers.IntegerField(min_value=0, max_value=999)  # index in `weapons`


class HitSerializer(serializers.Serializer):
    damage = serializers.IntegerField(min_value=0, max_value=999)


class RestSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(["breath", "night"])


class OmenSerializer(serializers.Serializer):
    use = serializers.ChoiceField(rules.OMEN_USES)


class ScrollReadSerializer(serializers.Serializer):
    scroll = serializers.IntegerField(min_value=0, max_value=999)  # index in `scrolls`


class RerollSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)  # none: reroll both
