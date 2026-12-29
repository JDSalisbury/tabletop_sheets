from chargen import serializers
from core import models
from rest_framework import viewsets, permissions
from rest_framework.authentication import TokenAuthentication
from django.views.decorators.csrf import ensure_csrf_cookie


class SkillsViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.SkillsSerializer
    queryset = models.Skills.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class OriginsViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.OriginsSerializer
    queryset = models.Origin.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class CharacterViewSet(viewsets.ModelViewSet):
    serializer_class = serializers.CharacterSerializer
    queryset = models.Character.objects.all()
    authentication_classes = (TokenAuthentication,)
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user).order_by('-name')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    # def perform_destroy(self, serializer):
    #     serializer.delete(user=self.request.user)


class GammaCharacterSheetViewSet(viewsets.ModelViewSet):
    serializer_class = serializers.GammaCharacterSheetSerializer
    queryset = models.GammaCharacterSheet.objects.all()
    authentication_classes = (TokenAuthentication,)
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user).order_by('-name')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class WeaponViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.WeaponSerializer
    queryset = models.Weapon.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class InventoryItemViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.InventoryItemSerializer
    queryset = models.InventoryItem.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class GearViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.GearSerializer
    queryset = models.Gear.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class CampaignViewSet(viewsets.ModelViewSet):

    serializer_class = serializers.CampaignSerializer
    queryset = models.Campaign.objects.all()
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class QuickCharViewSet(OriginsViewSet):
    queryset = models.Origin.objects.order_by('?')[:2]
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class CatalogViewSet(viewsets.ReadOnlyModelViewSet):
    """Rulebook gear catalog: armor, weapons, kits, gear and Ancient junk."""
    serializer_class = serializers.CatalogItemSerializer
    queryset = models.CatalogItem.objects.all()
    permission_classes = (permissions.AllowAny,)


class OmegaCardViewSet(viewsets.ReadOnlyModelViewSet):
    """Omega Tech card checklist; the Game Master's deck to draw from."""
    serializer_class = serializers.OmegaCardSerializer
    queryset = models.OmegaCard.objects.all()
    permission_classes = (permissions.AllowAny,)


class AlphaCardViewSet(viewsets.ReadOnlyModelViewSet):
    """Alpha Mutation card checklist; the Game Master's deck is the Base set."""
    serializer_class = serializers.AlphaCardSerializer
    queryset = models.AlphaCard.objects.all()
    permission_classes = (permissions.AllowAny,)


# MÖRK BORG: the book's reference data is read-only and public; characters
# belong to the logged-in player.


def _reference(model, serializer):
    return type(
        f"{model.__name__}ViewSet",
        (viewsets.ReadOnlyModelViewSet,),
        {
            "serializer_class": serializer,
            "queryset": model.objects.all(),
            "permission_classes": (permissions.AllowAny,),
        },
    )


MorkBorgClassViewSet = _reference(
    models.MorkBorgClass, serializers.MorkBorgClassSerializer)
MorkBorgItemViewSet = _reference(
    models.MorkBorgItem, serializers.MorkBorgItemSerializer)
MorkBorgScrollViewSet = _reference(
    models.MorkBorgScroll, serializers.MorkBorgScrollSerializer)
MorkBorgTableViewSet = _reference(
    models.MorkBorgTableEntry, serializers.MorkBorgTableEntrySerializer)


class MorkBorgCharacterViewSet(viewsets.ModelViewSet):
    serializer_class = serializers.MorkBorgCharacterSerializer
    queryset = models.MorkBorgCharacter.objects.all()
    authentication_classes = (TokenAuthentication,)
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user).order_by("name")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


# ARC: same split as Mörk Borg.

ArcPowerViewSet = _reference(models.ArcPower, serializers.ArcPowerSerializer)
ArcItemViewSet = _reference(models.ArcItem, serializers.ArcItemSerializer)


class ArcCharacterViewSet(MorkBorgCharacterViewSet):
    serializer_class = serializers.ArcCharacterSerializer
    queryset = models.ArcCharacter.objects.all()
