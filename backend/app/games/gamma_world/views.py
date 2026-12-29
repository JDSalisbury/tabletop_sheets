from functools import partial

from rest_framework import permissions, viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from games.gamma_world import models, serializers, services
from games.gamma_world.domain import character as rules
from kernel import commands
from kernel.api import OwnedViewSet, reference
from kernel.domain.dice import Dice


def _validated(serializer_class, request):
    s = serializer_class(data=request.data)
    s.is_valid(raise_exception=True)
    return s.validated_data


class OriginsViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = serializers.OriginsSerializer
    queryset = models.Origin.objects.all()
    permission_classes = (permissions.AllowAny,)


class QuickCharViewSet(OriginsViewSet):
    # Engineered Human is never rolled, only a doubled origin gives it (p.30)
    queryset = models.Origin.objects.exclude(origin="Engineered Human").order_by('?')[:2]


CatalogViewSet = reference(
    models.CatalogItem,
    "Rulebook gear catalog: armor, weapons, kits, gear and Ancient junk.",
    name="Catalog")
OmegaCardViewSet = reference(
    models.OmegaCard,
    "Omega Tech card checklist; the Game Master's deck to draw from.")
AlphaCardViewSet = reference(
    models.AlphaCard,
    "Alpha Mutation card checklist; the Game Master's deck is the Base set.")


class CharacterViewSet(OwnedViewSet):
    game = "gamma-world"
    serializer_class = serializers.CharacterSerializer
    queryset = models.Character.objects.all()
    ordering = ('-name',)

    @action(detail=False, methods=["post"])
    def rolls(self, request):
        data = _validated(serializers.RollSerializer, request)
        dice = Dice()
        result = services.roll(dice=dice, **data)
        return Response({"result": result, "dice": dice.rolled})

    @action(detail=True, methods=["post"], url_path="level-ups")
    def level_ups(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.LevelUpSerializer, request)
        return commands.run(self, character, partial(services.level_up, **data))


class SheetItemViewSet(viewsets.ModelViewSet):
    """Rows on a Gamma sheet: token required, only the sheet owner's rows
    are visible, and a row can't be put on someone else's sheet."""
    authentication_classes = (TokenAuthentication,)
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        return super().get_queryset().filter(gammaCharacterSheet__user=self.request.user)

    def _own(self, serializer, required=False):
        data = serializer.validated_data
        if required or "gammaCharacterSheet" in data:
            sheet = data.get("gammaCharacterSheet")
            if sheet is None or sheet.user_id != self.request.user.id:
                raise ValidationError({"gammaCharacterSheet": "Not your sheet."})

    def perform_create(self, serializer):
        self._own(serializer, required=True)
        serializer.save()

    def perform_update(self, serializer):
        self._own(serializer)
        serializer.save()


class WeaponViewSet(SheetItemViewSet):
    serializer_class = serializers.WeaponSerializer
    queryset = models.Weapon.objects.all()


class InventoryItemViewSet(SheetItemViewSet):
    serializer_class = serializers.InventoryItemSerializer
    queryset = models.InventoryItem.objects.all()


class GearViewSet(SheetItemViewSet):
    serializer_class = serializers.GearSerializer
    queryset = models.Gear.objects.all()


@api_view()
@authentication_classes([])
@permission_classes([permissions.AllowAny])
def rules_tables(request):
    """The character tables the Gamma World pages show (Q7). UBER_FEATURES is
    left out: its strings are still the book's text, not paraphrases."""
    return Response({k: getattr(rules, k) for k in (
        "SKILLS", "ADVANCEMENT", "POWER_PICKS")})
