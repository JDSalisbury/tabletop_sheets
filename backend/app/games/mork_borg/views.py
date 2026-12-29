from games.mork_borg import models, serializers
from kernel.api import OwnedViewSet, reference

# The book's reference data is read-only and public; characters belong to the
# logged-in player.
ClassViewSet = reference(models.CharacterClass)
ItemViewSet = reference(models.Item)
ScrollViewSet = reference(models.Scroll)
TableViewSet = reference(models.TableEntry)


class CharacterViewSet(OwnedViewSet):
    game = "mork-borg"
    serializer_class = serializers.CharacterSerializer
    queryset = models.Character.objects.all()
    ordering = ("name",)
