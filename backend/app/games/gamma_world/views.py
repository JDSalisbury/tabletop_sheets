from rest_framework import permissions, viewsets

from games.gamma_world import models, serializers
from kernel.api import reference


class OriginsViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = serializers.OriginsSerializer
    queryset = models.Origin.objects.all()
    permission_classes = (permissions.AllowAny,)


class QuickCharViewSet(OriginsViewSet):
    queryset = models.Origin.objects.order_by('?')[:2]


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
