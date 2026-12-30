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


# Limits on what a player writes; printed pages. No book limit on AC, defenses,
# speed, armor bonus, weight or quantity: those are the app's caps (Q20).
_DEFENSE = (0, services.MAX_DEFENSE_BASE)
_ARMOR = (-services._MAX_ARMOR_BONUS, services._MAX_ARMOR_BONUS)
_CHARACTER_LIMITS = {
    # 3d6 to 20 (p.30, 59); no level gives an ability increase (p.32)
    **dict.fromkeys(services.ABILITIES, (services.MIN_ABILITY, services.MAX_ABILITY)),
    "lvl": (1, services.MAX_LEVEL),  # p.32
    "xp": (0, float("inf")),
    "death_fails": (0, 3),  # p.23
    **dict.fromkeys(("ac", "fort", "ref", "will"), _DEFENSE),
    "speed": (0, services.MAX_BASE_SPEED),
}
# a weight past a float's range would break the JSON of the whole sheet
_WEIGHT = (0, services.MAX_WEIGHT)


def _outside(value, old, low, high):
    """Is `value` a new break of the limits? A saved value already past one may
    be moved toward it, so old sheets stay editable."""
    if value is None:  # unset
        return False
    if old is not None:
        low, high = min(low, old), max(high, old)
    return not low <= value <= high


def _limit_errors(data, saved, limits):
    """{field: problem}; `saved` is None for a new row."""
    errors = {}
    for name, (low, high) in limits.items():
        old = getattr(saved, name, None)
        if name not in data or data[name] == old:  # resent as saved
            continue
        if name in services.ABILITIES and not old:
            old = None  # 0 is unset, not a score to move from
        if _outside(data[name], old, low, high):
            top = "" if high == float("inf") else f" to {high}"
            errors[name] = [f"Must be {low}{top or ' or more'}."]
    return errors


class _LimitedItemSerializer(serializers.ModelSerializer):
    limits = {"weight": _WEIGHT}

    def validate(self, data):
        errors = _limit_errors(data, self.instance, self.limits)
        if errors:
            raise serializers.ValidationError(errors)
        return data


# a blank or whitespace-only name is refused (CharField trims first)
_NAME_REQUIRED = {
    "required": True, "allow_null": False, "allow_blank": False,
    "error_messages": dict.fromkeys(
        ("required", "null", "blank"), "Name is required."),
}


class GearSerializer(_LimitedItemSerializer):
    limits = {"weight": _WEIGHT, "ac_bonus": _ARMOR}

    class Meta:
        model = Gear
        fields = "__all__"
        extra_kwargs = {"name": _NAME_REQUIRED}


class WeaponSerializer(_LimitedItemSerializer):

    class Meta:
        model = Weapon
        fields = "__all__"
        extra_kwargs = {"name": _NAME_REQUIRED}


class InventoryItemSerializer(_LimitedItemSerializer):
    limits = {"weight": _WEIGHT, "quantity": (0, services._MAX_QUANTITY)}

    class Meta:
        model = InventoryItem
        fields = "__all__"
        extra_kwargs = {"name": _NAME_REQUIRED}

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

    def validate(self, data):
        """Player writes only: a command's patch is the server's own, and may
        carry an old bad value along."""
        if getattr(self.context.get("view"), "action", None) in (
                "create", "update", "partial_update"):
            errors = _over_limit(data, self.instance)
            if errors:
                raise serializers.ValidationError(errors)
        return data

    class Meta:
        model = Character
        fields = '__all__'
        read_only_fields = ['id', 'user']


def _number(text):
    """The number in the `temp` text field, or None."""
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def _max_hp(lvl, con):
    """Max HP (p.31, 32) from a level and Constitution held to their limits, as
    the sheet shows it; None while Constitution is unset."""
    if not con:
        return None
    return rules.max_hp({
        "lvl": max(1, min(lvl or 1, services.MAX_LEVEL)),
        "constitution": max(services.MIN_ABILITY, min(con, services.MAX_ABILITY))})


def _over_limit(data, saved):
    """{field: problem} for what `data` newly puts out of bounds on a character;
    `saved` is None on create."""
    errors = _limit_errors(data, saved, _CHARACTER_LIMITS)
    old = saved or Character()
    if "lvl" in data and data["lvl"] is None and (saved is None or saved.lvl is not None):
        errors["lvl"] = [f"Must be 1 to {services.MAX_LEVEL}."]
    for name in services.ABILITIES:  # clearing CON would lift the HP limit
        if name in data and data[name] is None and getattr(old, name):
            errors[name] = [f"Must be {services.MIN_ABILITY} to {services.MAX_ABILITY}."]

    # no floor: damage stores HP below the death line (p.23)
    hp = data.get("hp", old.hp)
    top = _max_hp(data.get("lvl", old.lvl), data.get("constitution", old.constitution))
    bad_top = "lvl" in errors or "constitution" in errors  # no max to check against
    if not bad_top and hp is not None and top is not None and hp > top:
        was = _max_hp(old.lvl, old.constitution)
        excused = 0 if saved is None or was is None else max(0, (saved.hp or 0) - was)
        if hp - top > excused:  # as in ARC: an old excess may stay or shrink
            errors["hp"] = [f"Can't be above max HP ({top})."]

    temp = data.get("temp")
    if temp not in (None, "", old.temp):  # Q17
        number = _number(temp)
        if number is None or _outside(number, _number(old.temp), 0, services._MAX_TEMP):
            errors["temp"] = [f"Must be blank or 0 to {services._MAX_TEMP}."]

    for name in ("alpha_mutations", "omega_tech", "omega_cards", "alpha_cards"):
        new, was = data.get(name), getattr(old, name)
        if name not in data or new == was:
            continue
        # each saved bad row excuses one resent
        bad = [r for r in was if not isinstance(r, dict)] if isinstance(was, list) else []
        for row in new if isinstance(new, list) else [new]:
            if isinstance(new, list) and isinstance(row, dict):
                continue
            if isinstance(new, list) and row in bad:
                bad.remove(row)
            else:
                errors[name] = ["Expected a list of objects."]
    if ("roleplay" in data and data["roleplay"] != old.roleplay
            and not isinstance(data["roleplay"], dict)):
        errors["roleplay"] = ["Expected an object."]
    return errors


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


class AlphaKeepSerializer(serializers.Serializer):
    """Which of the two offered cards (p.38); the client can't name one."""
    slot = serializers.IntegerField(
        min_value=0, max_value=rules.ADVANCEMENT[-1]["alpha"] - 1)
    pick = serializers.IntegerField(min_value=0, max_value=1)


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


class EncounterStateSerializer(serializers.Serializer):
    conditions = _choices(encounter.CONDITIONS)
    situations = _choices(encounter.SITUATIONS)
    running = serializers.BooleanField(default=False)
    second_wind_active = serializers.BooleanField(default=False)  # +2 defenses (p.22)
    second_wind_used = serializers.BooleanField(default=False)
    heal_penalty = serializers.BooleanField(default=False)  # a trait's, after healing


class OngoingEffectSerializer(serializers.Serializer):
    type = serializers.ChoiceField(powers.DAMAGE_TYPES)
    amount = serializers.IntegerField(min_value=1, max_value=MAX_DAMAGE)


class OngoingSerializer(serializers.Serializer):
    ongoing = serializers.ListField(
        child=OngoingEffectSerializer(), max_length=20, default=list)
    chosen = serializers.ChoiceField(powers.DAMAGE_TYPES, allow_blank=True, default="")
    situations = _choices(encounter.SITUATIONS)


class DeathSaveSerializer(serializers.Serializer):
    situations = _choices(encounter.SITUATIONS)


class TurnEndSaveSerializer(DeathSaveSerializer):
    # what each "save ends" effect is, e.g. "stunned" or "ongoing 5 fire"
    effects = serializers.ListField(
        child=serializers.CharField(max_length=100), min_length=1, max_length=20)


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
