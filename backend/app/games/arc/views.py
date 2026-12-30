from functools import partial

from rest_framework import permissions
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from games.arc import models, serializers, services
from games.arc.domain import rules
from kernel import commands
from kernel.api import OwnedViewSet, reference
from kernel.domain.dice import Dice


def _validated(serializer_class, request):
    s = serializer_class(data=request.data)
    s.is_valid(raise_exception=True)
    return s.validated_data


PowerViewSet = reference(models.Power)
ItemViewSet = reference(models.Item)


class CharacterViewSet(OwnedViewSet):
    game = "arc"
    serializer_class = serializers.CharacterSerializer
    queryset = models.Character.objects.all()
    ordering = ("name",)

    def perform_create(self, serializer):
        """Check the draft, then roll the first day's Blood & Guts (p.45)."""
        draft = _validated(serializers.DraftSerializer, self.request)
        check = services.check_draft(draft)
        if not check["valid"]:
            raise ValidationError({"problems": check["problems"]})
        serializer.save(user=self.request.user, **services.finish(draft, Dice()))

    @action(detail=False, methods=["post"])
    def rolls(self, request):
        data = _validated(serializers.RollSerializer, request)
        dice = Dice()
        result = services.roll(data["kind"], dice, data.get("list"), data.get("dice"), data["owned"])
        return Response({"result": result, "dice": dice.rolled})

    @action(detail=False, methods=["post"])
    def drafts(self, request):
        return Response(services.check_draft(_validated(serializers.DraftSerializer, request)))

    @action(detail=True, methods=["post"])
    def checks(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.CheckSerializer, request)
        return commands.run(self, character, partial(services.check, **data))

    @action(detail=True, methods=["post"])
    def upgrades(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.UpgradeSerializer, request)
        return commands.run(self, character, partial(services.upgrade, **data))

    @action(detail=True, methods=["post"])
    def damages(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.DamageSerializer, request)
        return commands.run(self, character, partial(services.damage, **data))

    @action(detail=True, methods=["post"])
    def falls(self, request, **kwargs):
        return commands.run(self, self.get_object(), services.fall)

    @action(detail=True, methods=["post"])
    def heals(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.AmountSerializer, request)
        return commands.run(self, character, partial(services.heal, **data))

    @action(detail=True, methods=["post"])
    def deaths(self, request, **kwargs):
        return commands.run(self, self.get_object(), services.death)

    @action(detail=True, methods=["post"], url_path="bond-sacrifices")
    def bond_sacrifices(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.BondSacrificeSerializer, request)
        return commands.run(self, character, partial(services.bond_sacrifice, **data))

    @action(detail=True, methods=["post"], url_path="xp-awards")
    def xp_awards(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.AmountSerializer, request)
        return commands.run(self, character, partial(services.award_xp, **data))

    @action(detail=True, methods=["post"], url_path="xp-award-undos")
    def xp_award_undos(self, request, **kwargs):
        return commands.run(self, self.get_object(), services.xp_award_undo)

    @action(detail=True, methods=["post"], url_path="power-performs")
    def power_performs(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.AddPowerSerializer, request)
        return commands.run(self, character, partial(services.power_perform, **data))

    @action(detail=True, methods=["post"], url_path="power-rituals")
    def power_rituals(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.AddPowerSerializer, request)
        return commands.run(self, character, partial(services.power_ritual, **data))

    @action(detail=True, methods=["post"], url_path="short-rests")
    def short_rests(self, request, **kwargs):
        return commands.run(self, self.get_object(), services.short_rest)

    @action(detail=True, methods=["post"], url_path="long-rest-rolls")
    def long_rest_rolls(self, request, **kwargs):
        return commands.run(self, self.get_object(), services.long_rest_roll)

    @action(detail=True, methods=["post"], url_path="long-rest-heals")
    def long_rest_heals(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.LongRestHealSerializer, request)
        return commands.run(self, character, partial(services.long_rest_heal, **data))

    @action(detail=True, methods=["post"], url_path="bond-gains")
    def bond_gains(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.BondGainSerializer, request)
        return commands.run(self, character, partial(services.bond_gain, **data))

    @action(detail=True, methods=["post"], url_path="bond-gain-undos")
    def bond_gain_undos(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.BondSacrificeSerializer, request)
        return commands.run(self, character, partial(services.bond_gain_undo, **data))

    @action(detail=True, methods=["post"])
    def advancements(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.SpendXpSerializer, request)
        return commands.run(self, character, partial(services.spend_xp, **data))

    @action(detail=True, methods=["post"])
    def powers(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.AddPowerSerializer, request)
        return commands.run(self, character, partial(services.add_power, **data))

    @action(detail=True, methods=["post"], url_path="power-rests")
    def power_rests(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.PowerRestSerializer, request)
        return commands.run(self, character, partial(services.power_rest, **data))

    @action(detail=True, methods=["post"], url_path="clock-setups")
    def clock_setups(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.ClockSetupSerializer, request)
        return commands.run(self, character, partial(services.clock_setup, **data))

    @action(detail=True, methods=["post"], url_path="clock-advances")
    def clock_advances(self, request, **kwargs):
        return commands.run(self, self.get_object(), services.clock_advance)

    @action(detail=True, methods=["post"])
    def omens(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.OmenSerializer, request)
        return commands.run(self, character, partial(services.omen_add, **data))

    @action(detail=True, methods=["post"], url_path="omen-resolves")
    def omen_resolves(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.OmenResolveSerializer, request)
        return commands.run(self, character, partial(services.omen_resolve, **data))


@api_view()
@authentication_classes([])
@permission_classes([permissions.AllowAny])
def rules_tables(request):
    """The rule tables and numbers the ARC pages show (Q7)."""
    return Response({k: getattr(rules, k) for k in dir(rules) if k.isupper()})
