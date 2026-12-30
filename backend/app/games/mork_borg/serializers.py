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

    def validate(self, data):
        """The book's limits on what a player writes. A command's patch is the
        server's own, and may carry an old bad value along."""
        if getattr(self.context.get("view"), "action", None) in (
                "create", "update", "partial_update"):
            errors = _over_limit(data, self.instance or Character())
            if errors:
                raise serializers.ValidationError(errors)
        return data


_LIMITS = {
    **dict.fromkeys(rules.ABILITIES, (-3, 6)),  # p.26
    "max_hp": (1, None),  # p.28
    # counts of things held or left to use
    "silver": (0, None),  # p.18
    "omens": (0, None),  # p.38
    "powers_today": (0, None),  # p.34
}


def _over_limit(data, saved):
    """{field: problem} for what `data` newly puts out of bounds. A value
    resent as saved passes, and a saved one already past a limit may move
    toward it, so old sheets stay editable."""
    errors = {}
    for name, (low, high) in _LIMITS.items():
        value, old = data.get(name), getattr(saved, name)
        if value is None or value == old:  # not sent, unset or resent
            continue
        floor, top = low, high
        if old is not None:
            floor = min(low, old)
            top = None if high is None else max(high, old)
        if value < floor or (top is not None and value > top):
            errors[name] = [f"Must be {low} {'or more' if high is None else f'to {high}'}."]

    # no floor: negative HP is dead (p.28), and a big hit must save
    hp, max_hp = data.get("hp", saved.hp), data.get("max_hp", saved.max_hp)
    # an old excess may stay or shrink; a refused max HP is no max to check against
    if "max_hp" not in errors and hp - max_hp > max(0, saved.hp - saved.max_hp):
        errors["hp"] = [f"Can't be above max HP ({max_hp})."]

    for name in ("weapons", "equipment", "scrolls", "features"):
        new, old = data.get(name), getattr(saved, name)
        if name not in data or new == old:
            continue
        if not isinstance(new, list):
            errors[name] = ["Expected a list of objects."]
            continue
        # each saved bad row excuses one resent
        bad = [r for r in old if not isinstance(r, dict)] if isinstance(old, list) else []
        for row in new:
            if isinstance(row, dict):
                continue
            if row in bad:
                bad.remove(row)
            else:
                errors[name] = ["Expected a list of objects."]
    for name in ("armor", "traits"):
        if name in data and data[name] != getattr(saved, name) and not isinstance(data[name], dict):
            errors[name] = ["Expected an object."]
    return errors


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
