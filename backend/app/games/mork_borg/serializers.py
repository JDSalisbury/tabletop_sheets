from rest_framework import serializers

from games.mork_borg import services
from games.mork_borg.domain import rules
from games.mork_borg.models import Character
from kernel.serializers import ModelSerializer


class CharacterSerializer(ModelSerializer):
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


class HpAmountSerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=1, max_value=999)  # lost or healed


class HpSetSerializer(serializers.Serializer):
    hp = serializers.IntegerField(min_value=-999, max_value=999)


class RestSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(["breath", "night"])


class OmenSerializer(serializers.Serializer):
    use = serializers.ChoiceField(rules.OMEN_USES)


class ScrollReadSerializer(serializers.Serializer):
    scroll = serializers.IntegerField(min_value=0, max_value=999)  # index in `scrolls`


class RerollSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)  # none: reroll both


# Creation (saves nothing). The text fields are the player's, handed back untouched.
class RollSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(["class", "character", "name"])
    mb_class = serializers.IntegerField(min_value=1, max_value=999, required=False)
    name = serializers.CharField(max_length=120, allow_blank=True, default="")
    description = serializers.CharField(
        max_length=10_000, allow_blank=True, trim_whitespace=False, default="")
    # ponytail: a URL or a data: URL; 4 MB of text is our ceiling, not the book's
    image = serializers.CharField(max_length=4_000_000, allow_blank=True, default="")

    def validate(self, data):
        if data["kind"] == "character" and "mb_class" not in data:
            raise serializers.ValidationError({"mb_class": "This field is required."})
        return data
