from games.arc import models, serializers
from kernel.api import OwnedViewSet, reference

PowerViewSet = reference(models.Power)
ItemViewSet = reference(models.Item)


class CharacterViewSet(OwnedViewSet):
    game = "arc"
    serializer_class = serializers.CharacterSerializer
    queryset = models.Character.objects.all()
    ordering = ("name",)
