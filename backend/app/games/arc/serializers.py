from rest_framework import serializers

from games.arc import services
from games.arc.domain import rules
from games.arc.models import Character
from kernel.models import PlayLog
from kernel.serializers import ModelSerializer


class CharacterSerializer(ModelSerializer):
    derived = serializers.SerializerMethodField()

    def get_derived(self, character):
        last = PlayLog.objects.filter(  # the entry `services.upgrade` acts on
            game="arc", character_id=character.pk, data__has_key="check").first()
        award = services.last_award(character.pk)
        return {**services.derived(character),
                # 0 once spent, as `services.xp_award_undo` refuses
                "xp_undo": award[1] if award and character.xp_unspent >= award[1] else 0,
                "can_upgrade": rules.can_upgrade(last.data["check"] if last else None)}

    class Meta:
        model = Character
        fields = "__all__"
        read_only_fields = ["id", "user"]

    def validate(self, data):
        """The book's limits on what a player writes, and the numbers only
        commands change. A command's patch is the server's own: it may go below
        zero (p.80) or carry an old bad value along. A value resent as saved
        passes, so old sheets stay editable."""
        action = getattr(self.context.get("view"), "action", None)
        if action in ("create", "update", "partial_update"):
            errors = _over_limit(data, self.instance or Character())
            if action != "create":  # POST takes these from the checked draft
                errors.update(_locked(data, self.instance))
            if errors:
                raise serializers.ValidationError(errors)
        return data


def _problems(field, value):
    try:
        field.run_validation(value)
    except serializers.ValidationError as e:
        return e.detail


def _dicts(value):
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _over_limit(data, saved):
    """{field: problem} for the values in `data` that are new and out of bounds."""
    errors = {}
    for name in ("approaches", "healthy_approaches", "skills"):  # p.43, p.50
        if name not in data:
            continue
        new, old = data[name], getattr(saved, name)
        if isinstance(new, dict) and isinstance(old, dict):
            new = {k: v for k, v in new.items() if k not in old or v != old[k]}
        bad = _problems(serializers.DictField(child=_ranks()), new)
        if bad:
            errors[name] = bad
    for name in ("bonds", "powers"):
        if name in data and not isinstance(data[name], list) and data[name] != getattr(saved, name):
            errors[name] = ["Expected a list."]
    # Each saved row excuses one row resent as it was. Matched by name, not
    # place, so removing an earlier row doesn't strand an old bad one.
    old = [(b.get("name"), b.get("minor")) for b in _dicts(saved.bonds)]
    for bond in _dicts(data.get("bonds")):
        row = (bond.get("name"), bond.get("minor"))
        if row in old:
            old.remove(row)
            continue
        bad = _problems(BondSerializer().fields["minor"], bond.get("minor", 0))  # p.60
        if bad:
            errors["bonds"] = bad
    old = [(p.get("name"), p.get("have"), p.get("max")) for p in _dicts(saved.powers)]
    for power in _dicts(data.get("powers")):
        have, high = power.get("have", 0), power.get("max")
        row = (power.get("name"), power.get("have"), high)
        if row in old:
            old.remove(row)
            continue
        bad = _problems(serializers.IntegerField(
            min_value=0, max_value=high if type(high) is int else 0), have)  # p.57
        if bad:
            errors["powers"] = bad
    for track in ("blood", "guts"):
        mod = services._clamp(
            data.get(f"{track}_mod", getattr(saved, f"{track}_mod")), services.MAX_MOD)
        # modifiers start at 0 or more (p.46) and XP raises them with no top
        # (p.81), so MAX_MOD is ours; a day's maximum is 2d6 + modifier (p.45)
        limits = {f"{track}_mod": (0, services.MAX_MOD)}
        if saved.pk is not None:  # POST: `perform_create` rolls the maximum
            limits[f"{track}_max"] = (2 + mod, 12 + mod)
        for name, (low, high) in limits.items():
            value, old = data.get(name), getattr(saved, name)
            # resent passes; a saved bad value may move toward the limit
            if name in data and value != old and not min(low, old) <= value <= max(high, old):
                errors[name] = [f"Must be {low} to {high}."]
    if saved.pk is None:  # POST: `perform_create` replaces these with its own
        return errors
    for name, top in (("blood", "blood_max"), ("guts", "guts_max")):
        value, high = data.get(name, getattr(saved, name)), data.get(top, getattr(saved, top))
        changed = value != getattr(saved, name)
        # p.80: Blood & Guts sit at zero or less, so healing toward 0 passes
        healing = value >= getattr(saved, name)
        if changed and value < 0 and not healing:
            errors[name] = ["Can't be below 0."]
        # an old excess may stay or shrink
        elif value > high and value - high > getattr(saved, name) - getattr(saved, top):
            errors[name] = [f"Can't be above {top} ({high})."]
    return errors


def _locked(data, saved):
    """{field: problem} for a change to a number commands own: XP (p.81), a
    power's instances (p.57, p.86) and a bond's level (p.61), or a raise of a
    Blood or Guts modifier, which is bought with XP (p.81). The book gives no
    way to lower one, but a GUIDE's consequence may be a permanent loss (p.117),
    so a player may, within `_over_limit`."""
    errors = {name: ["Use the XP award or advancement command."]
              for name in ("xp_total", "xp_unspent")
              if name in data and data[name] != getattr(saved, name)}
    errors.update({name: ["Raise it with the XP advancement command."]
                   for name in ("blood_mod", "guts_mod")
                   if name in data and data[name] > getattr(saved, name)})
    level = {"minor": 0, "gained": 0}  # `gained`: what a command may undo
    if "bonds" in data and _renumbered(data["bonds"], saved.bonds, level, level):
        errors["bonds"] = ["Use the bond gain or sacrifice command."]
    if "powers" in data and _renumbered(
            data["powers"], saved.powers, {"have": 0, "max": None}, {"have": 1, "max": 1},
            by_name=True):
        errors["powers"] = ["Use the power command."]
    return errors


def _renumbered(new, old, numbers, fresh, by_name=False):
    """Does a row of `new` carry numbers it didn't get from `old`? Each saved
    row excuses one row: itself resent, or else itself renamed. A row that is
    neither is an added one and starts at `fresh`. `by_name`: commands find the
    row by its name, so one not resent as saved can't take any saved row's."""
    def split(rows):
        return [(str(r.get("name") or ""), {k: r.get(k, v) for k, v in numbers.items()}) for r in _dicts(rows)]

    old, changed = split(old), []
    names = [n for n, _ in old]
    for row in split(new):
        if row in old:
            old.remove(row)
        else:
            changed.append(row)
    for name, values in changed:
        if by_name and name in names:  # `services._held` takes the first
            return True
        if any(name == n for n, _ in old):  # same row, other numbers
            return True
        same = next((row for row in old if row[1] == values), None)
        if same:
            old.remove(same)
        elif values != fresh:
            return True
    return False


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
