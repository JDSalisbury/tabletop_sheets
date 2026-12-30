from rest_framework import serializers

from games.arc import services
from games.arc.domain import rules
from games.arc.models import Character
from kernel.models import PlayLog


class CharacterSerializer(serializers.ModelSerializer):
    derived = serializers.SerializerMethodField()

    def get_derived(self, character):
        last = PlayLog.objects.filter(  # the entry `services.upgrade` acts on
            game="arc", character_id=character.pk, data__has_key="check").first()
        return {**services.derived(character),
                "can_upgrade": rules.can_upgrade(last.data["check"] if last else None)}

    class Meta:
        model = Character
        fields = "__all__"
        read_only_fields = ["id", "user"]


# Bounds on everything a client sends to the creation endpoints, so no request
# can make the server roll or count without limit.
class RollSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(["approaches", "mods", "skills", "list", "bonds"])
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


# Commands (kernel/commands.py).
class CheckSerializer(serializers.Serializer):
    """A skill check or attack, or with `concentration` (which attack this is
    while holding a power) a concentration roll. Ranked comes from the sheet."""
    skill = serializers.ChoiceField(rules.SKILLS, required=False)
    approach = serializers.ChoiceField(rules.APPROACHES, required=False)
    difficulty = serializers.ChoiceField([n for n, _ in rules.DIFFICULTY], default=0)
    assist = serializers.IntegerField(  # one ally's major Bond levels (p.70)
        min_value=0, max_value=rules.MAX_MINOR // rules.MINOR_PER_MAJOR, default=0)
    attack = serializers.BooleanField(default=False)
    defense = serializers.IntegerField(min_value=0, max_value=20, default=0)
    concentration = serializers.IntegerField(min_value=1, max_value=20, required=False)

    def validate(self, data):
        if "concentration" not in data:
            missing = {k: "This field is required." for k in ("skill", "approach") if k not in data}
            if missing:
                raise serializers.ValidationError(missing)
        return data


class UpgradeSerializer(serializers.Serializer):
    track = serializers.ChoiceField(["blood", "guts"])


class DamageSerializer(serializers.Serializer):
    track = serializers.ChoiceField(["blood", "guts"])
    amount = serializers.IntegerField(min_value=1, max_value=100)  # no book limit


class LongRestHealSerializer(serializers.Serializer):
    blood = serializers.IntegerField(min_value=0, max_value=rules.LONG_REST_HEAL)
    guts = serializers.IntegerField(min_value=0, max_value=rules.LONG_REST_HEAL)

    def validate(self, data):
        if data["blood"] + data["guts"] != rules.LONG_REST_HEAL:  # p.81
            raise serializers.ValidationError(
                f"Split exactly {rules.LONG_REST_HEAL} points.")
        return data


class AmountSerializer(serializers.Serializer):
    """Points healed, or XP awarded."""
    amount = serializers.IntegerField(min_value=1, max_value=99)


class BondSacrificeSerializer(serializers.Serializer):
    bond = serializers.IntegerField(min_value=0, max_value=99)  # its place in `bonds`


class BondGainSerializer(BondSacrificeSerializer):
    gain = serializers.IntegerField(min_value=0, max_value=len(rules.BOND_GAINS) - 1)


class SpendXpSerializer(serializers.Serializer):
    NAMES = {"approach": rules.APPROACHES, "skill": rules.SKILLS, "mod": ("blood", "guts")}
    kind = serializers.ChoiceField(list(NAMES))
    name = serializers.CharField(max_length=20)

    def validate(self, data):
        if data["name"] not in self.NAMES[data["kind"]]:
            raise serializers.ValidationError({"name": f"Not a {data['kind']}."})
        return data


class AddPowerSerializer(serializers.Serializer):
    """Also the body of a base performance and a ritual."""
    name = serializers.CharField(max_length=60)


class PowerRestSerializer(AddPowerSerializer):
    approach = serializers.ChoiceField(rules.APPROACHES)
    difficulty = serializers.ChoiceField([n for n, _ in rules.DIFFICULTY], default=0)


class ClockSetupSerializer(serializers.Serializer):
    sessions = serializers.IntegerField(min_value=1, max_value=services.MAX_SESSIONS)
    hours = serializers.FloatField(min_value=1, max_value=services.MAX_HOURS)  # each
    softer = serializers.BooleanField(required=False)  # p.33

    def validate_hours(self, value):
        if value != value:  # NaN passes min and max
            raise serializers.ValidationError("A valid number is required.")
        return value


class OmenSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=services.MAX_OMEN_TEXT, allow_blank=True, default="")


class OmenResolveSerializer(serializers.Serializer):
    omen = serializers.IntegerField(  # its place in `doom.omens`
        min_value=0, max_value=999)  # the page can add past MAX_OMENS
