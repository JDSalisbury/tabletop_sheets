from functools import partial

from rest_framework import permissions
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.response import Response

from games.mork_borg import models, serializers, services
from games.mork_borg.domain import rules
from kernel import commands
from kernel.api import OwnedViewSet, reference
from kernel.domain.dice import Dice

# The book's reference data is read-only and public; characters belong to the
# logged-in player.
ClassViewSet = reference(models.CharacterClass)
ItemViewSet = reference(models.Item)
ScrollViewSet = reference(models.Scroll)
TableViewSet = reference(models.TableEntry)


def _validated(serializer_class, request):
    s = serializer_class(data=request.data)
    s.is_valid(raise_exception=True)
    return s.validated_data


class CharacterViewSet(OwnedViewSet):
    game = "mork-borg"
    serializer_class = serializers.CharacterSerializer
    queryset = models.Character.objects.select_related("mb_class")
    ordering = ("name",)

    def _command(self, request, handler, serializer_class=None):
        character = self.get_object()  # first: another user's is a 404
        data = _validated(serializer_class, request) if serializer_class else {}
        return commands.run(self, character, partial(handler, **data))

    @action(detail=False, methods=["post"])
    def rolls(self, request):
        data = _validated(serializers.RollSerializer, request)
        dice = Dice()
        return Response({"result": services.roll_draft(dice, **data), "dice": dice.rolled})

    @action(detail=True, methods=["post"])
    def tests(self, request, **kwargs):
        return self._command(request, services.test, serializers.TestSerializer)

    @action(detail=True, methods=["post"])
    def attacks(self, request, **kwargs):
        return self._command(request, services.attack, serializers.AttackSerializer)

    @action(detail=True, methods=["post"])
    def defences(self, request, **kwargs):
        return self._command(request, services.defend)

    @action(detail=True, methods=["post"])
    def initiatives(self, request, **kwargs):
        return self._command(request, services.initiative)

    @action(detail=True, methods=["post"])
    def hits(self, request, **kwargs):
        return self._command(request, services.take_hit, serializers.HitSerializer)

    @action(detail=True, methods=["post"], url_path="hp-losses")
    def hp_losses(self, request, **kwargs):
        return self._command(request, services.lose_hp, serializers.HpAmountSerializer)

    @action(detail=True, methods=["post"])
    def heals(self, request, **kwargs):
        return self._command(request, services.heal, serializers.HpAmountSerializer)

    @action(detail=True, methods=["post"], url_path="hp-sets")
    def hp_sets(self, request, **kwargs):
        return self._command(request, services.set_hp, serializers.HpSetSerializer)

    @action(detail=True, methods=["post"], url_path="shield-breaks")
    def shield_breaks(self, request, **kwargs):
        return self._command(request, services.break_shield)

    @action(detail=True, methods=["post"])
    def rests(self, request, **kwargs):
        return self._command(request, services.rest, serializers.RestSerializer)

    @action(detail=True, methods=["post"], url_path="omen-uses")
    def omen_uses(self, request, **kwargs):
        return self._command(request, services.spend_omen, serializers.OmenSerializer)

    @action(detail=True, methods=["post"], url_path="omen-regains")
    def omen_regains(self, request, **kwargs):
        return self._command(request, services.regain_omens)

    @action(detail=True, methods=["post"])
    def improvements(self, request, **kwargs):
        return self._command(request, services.get_better)

    @action(detail=True, methods=["post"], url_path="scroll-readings")
    def scroll_readings(self, request, **kwargs):
        return self._command(request, services.read_scroll, serializers.ScrollReadSerializer)

    @action(detail=True, methods=["post"], url_path="specialty-rerolls")
    def specialty_rerolls(self, request, **kwargs):
        return self._command(request, services.reroll_specialties, serializers.RerollSerializer)


@api_view()
@authentication_classes([])
@permission_classes([permissions.AllowAny])
def rules_tables(request):
    """The rule tables the Mörk Borg pages show (Q7)."""
    return Response({k: getattr(rules, k)
                     for k in ("ABILITIES", "ABILITY_USE", "DRS", "OMEN_USES")})
