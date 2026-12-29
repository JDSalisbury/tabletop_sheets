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
        draft = services.infer_rolls(_validated(serializers.DraftSerializer, self.request))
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
        return commands.run(request, character, partial(services.check, **data))

    @action(detail=True, methods=["post"])
    def upgrades(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.UpgradeSerializer, request)
        return commands.run(request, character, partial(services.upgrade, **data))


@api_view()
@authentication_classes([])
@permission_classes([permissions.AllowAny])
def rules_tables(request):
    """The rule tables and numbers the ARC pages show (Q7)."""
    return Response({k: getattr(rules, k) for k in dir(rules) if k.isupper()})
