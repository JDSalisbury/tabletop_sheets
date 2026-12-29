from chargen import serializers
from core import models
from rest_framework import viewsets, permissions
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import ValidationError
from django.views.decorators.csrf import ensure_csrf_cookie
from kernel.api import OwnedViewSet, reference


class SkillsViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.SkillsSerializer
    queryset = models.Skills.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class OriginsViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.OriginsSerializer
    queryset = models.Origin.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class CharacterViewSet(OwnedViewSet):
    serializer_class = serializers.CharacterSerializer
    queryset = models.Character.objects.all()
    ordering = ('-name',)

    # def perform_destroy(self, serializer):
    #     serializer.delete(user=self.request.user)


class GammaCharacterSheetViewSet(OwnedViewSet):
    serializer_class = serializers.GammaCharacterSheetSerializer
    queryset = models.GammaCharacterSheet.objects.all()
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


class CampaignViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.CampaignSerializer
    queryset = models.Campaign.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class QuickCharViewSet(OriginsViewSet):
    queryset = models.Origin.objects.order_by('?')[:2]
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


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
