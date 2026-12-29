from chargen import serializers
from core import models
from rest_framework import viewsets, permissions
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


# MÖRK BORG: the book's reference data is read-only and public; characters
# belong to the logged-in player.

MorkBorgClassViewSet = reference(models.MorkBorgClass)
MorkBorgItemViewSet = reference(models.MorkBorgItem)
MorkBorgScrollViewSet = reference(models.MorkBorgScroll)
MorkBorgTableViewSet = reference(models.MorkBorgTableEntry)


class MorkBorgCharacterViewSet(OwnedViewSet):
    serializer_class = serializers.MorkBorgCharacterSerializer
    queryset = models.MorkBorgCharacter.objects.all()
    ordering = ("name",)


# ARC: same split as Mörk Borg.

ArcPowerViewSet = reference(models.ArcPower)
ArcItemViewSet = reference(models.ArcItem)


class ArcCharacterViewSet(OwnedViewSet):
    serializer_class = serializers.ArcCharacterSerializer
    queryset = models.ArcCharacter.objects.all()
    ordering = ("name",)
