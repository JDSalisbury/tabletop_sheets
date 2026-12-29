from rest_framework import serializers

from games.arc.domain import rules
from games.arc.models import Character


class CharacterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Character
        fields = "__all__"
        read_only_fields = ["id", "user"]


# Bounds on everything a client sends to the creation endpoints, so no request
# can make the server roll or count without limit.
class RollSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(["approaches", "mods", "skills", "list"])
    list = serializers.IntegerField(min_value=1, max_value=5, required=False)
    dice = serializers.IntegerField(min_value=1, max_value=3, required=False)
    owned = serializers.ListField(
        child=serializers.CharField(max_length=120), max_length=100, default=lambda: [])  # `list` is a field here

    def validate(self, data):
        if data["kind"] == "list":
            missing = {k: "This field is required." for k in ("list", "dice") if k not in data}
            if missing:
                raise serializers.ValidationError(missing)
        return data


class TakenItemSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)


class TakenPowerSerializer(TakenItemSerializer):
    have = serializers.IntegerField(min_value=1, max_value=30, default=1)


class BondSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, allow_blank=True, default="")
    minor = serializers.IntegerField(min_value=0, max_value=rules.MAX_MINOR, default=0)


def _ranks():
    return serializers.IntegerField(min_value=0, max_value=rules.MAX_RANK)


class DraftSerializer(serializers.Serializer):
    """The rules-bearing part of a new hero; other fields are not looked at."""
    approaches = serializers.DictField(child=_ranks(), default=lambda: rules.blank_hero()["approaches"])
    skills = serializers.DictField(child=_ranks(), default=dict)
    blood_mod = serializers.IntegerField(min_value=-100, max_value=100, default=3)
    guts_mod = serializers.IntegerField(min_value=-100, max_value=100, default=3)
    inventory = serializers.ListField(child=TakenItemSerializer(), max_length=100, default=list)
    powers = serializers.ListField(child=TakenPowerSerializer(), max_length=40, default=list)
    bonds = serializers.ListField(child=BondSerializer(), max_length=30, default=list)
    xp_total = serializers.IntegerField(min_value=0, max_value=30, default=0)
    # how it was made: the rolled totals, and what was spent on the lists
    approach_pool = serializers.IntegerField(min_value=1, max_value=6, required=False)
    skill_pool = serializers.IntegerField(min_value=2, max_value=12, required=False)
    mods_rolled = serializers.BooleanField(required=False)
    inv_mode = serializers.ChoiceField(["points", "dice"], required=False)
    dice_spent = serializers.IntegerField(min_value=0, max_value=1000, required=False)

    def validate_approaches(self, value):
        if not set(value) <= set(rules.APPROACHES):
            raise serializers.ValidationError("Unknown approach.")
        return value

    def validate_skills(self, value):
        if len(value) > len(rules.SKILLS):
            raise serializers.ValidationError("Too many skills.")
        return value
