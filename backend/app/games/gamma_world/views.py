from rest_framework import permissions, viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import ValidationError

from games.gamma_world import models, serializers
from kernel.api import OwnedViewSet, reference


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
